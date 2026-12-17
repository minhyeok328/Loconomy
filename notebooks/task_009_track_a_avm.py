"""Aggregate-only, equally matched Track A ML-01 individual sale-price comparison."""

import argparse
import json
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cache
from math import exp, log, log1p, sqrt
from pathlib import Path
from statistics import median

from loconomy_etl.normalize import commercial, source_csv, transaction
from loconomy_etl.source_index import hash_file
from loconomy_ml.contract import quarter_start
from sklearn.ensemble import HistGradientBoostingRegressor
from task_009_track_a_input import qi, read_addresses, tag, txn_key, verify_sources
from task_009_track_a_ml02 import PROTOCOL_SHA, available, planned_quarter
from threadpoolctl import threadpool_limits

AVM_SHA = "b0d2d74b36f26afdcbc0f295440f95cb7081e87f7b33db2329c2a53a8ccba71d"
BOUNDARY = 2024 * 4


@dataclass(frozen=True)
class Trade:
    k: tuple[int, int]
    q: int
    dong: str
    amount: int
    area: float
    age: int
    floor: int


@dataclass(frozen=True)
class Match:
    sale: Trade
    features: tuple[float, ...]
    comparable: float
    coffee_quarter: int
    comparison_quarters: tuple[int, ...]


def key_for(t):
    return t.dong, bisect_right((60, 85, 102), t.area), bisect_right((10, 20, 35), t.age)


def load(repo, raw, settings):
    specs, checked = verify_sources(repo, raw, settings["sources_years"])
    primary, related = read_addresses(raw)
    masked = set(settings["known_unresolved_geo_codes"])
    trades, coffee, stats = [], {}, {}
    for y in settings["sources_years"]:
        counts = Counter()
        fingerprints = set()
        for source in ("R-APT", "C-SALES-DONG"):
            spec = specs[source, y]
            with source_csv(raw / spec["path"], source, spec["encoding"]) as (header, entries):
                n = 0
                for line, entry in enumerate(entries, header + 1):
                    n += 1
                    if source == "R-APT":
                        fields = tuple(entry.values())
                        if fields in fingerprints:
                            counts["exact_equal_source_rows"] += 1
                        fingerprints.add(fields)
                        row = transaction(entry, line)
                        counts[row["transaction_status"].lower()] += 1
                        if qi(row["quarter"]) // 4 != y:
                            raise ValueError("row outside declared year")
                        if row["transaction_status"] != "ACTIVE":
                            continue
                        lot = txn_key(row)
                        candidates = primary.get(lot) or related.get(lot) or set()
                        if (
                            not candidates
                            or len(candidates) != 1
                            or next(iter(candidates)) in masked
                        ):
                            counts["mapping_excluded"] += 1
                            continue
                        age = (
                            None
                            if row["construction_year"] is None
                            else y - row["construction_year"]
                        )
                        fl = row["floor"]
                        if age is None or age < 0 or age > 120 or fl is None:
                            counts["property_characteristics_excluded"] += 1
                            continue
                        trades.append(
                            Trade(
                                (y, line),
                                qi(row["quarter"]),
                                next(iter(candidates)),
                                row["sale_price_krw"],
                                float(row["exclusive_area_m2"]),
                                age,
                                fl,
                            )
                        )
                        counts["eligible_before_matching"] += 1
                    else:
                        row = commercial(entry, source, line)
                        if row is None or row["industry_code"] != "CS100010":
                            continue
                        d, q = row["raw_space_code"], qi(row["quarter"])
                        if q // 4 != y or (d, q) in coffee:
                            raise ValueError("invalid coffee observation key")
                        coffee[d, q] = row["estimated_sales_krw"]
                if n != spec["expected_rows"]:
                    raise ValueError("source row count mismatch")
        assert counts["active"] == sum(
            counts[x]
            for x in (
                "mapping_excluded",
                "property_characteristics_excluded",
                "eligible_before_matching",
            )
        )
        stats[str(y)] = dict(counts)
    return trades, coffee, stats, checked


def build_pairs(trades, coffee):
    by_q = defaultdict(list)
    for t in trades:
        by_q[key_for(t), t.q].append(t.amount / t.area)

    @cache
    def comparable(k, q):
        prior = tuple(z for z in range(q - 5, q) if available(z, 30) <= quarter_start(q))[-4:]
        assert all(z < q for z in prior)
        v = [a for old in prior for a in by_q[k, old]]
        return (median(v) if len(v) >= 5 else None), len(v), prior

    matched, audit = [], defaultdict(Counter)
    for t in trades:
        c, n, prior = comparable(key_for(t), t.q)
        if c is None:
            audit[t.q]["comparison_count_below_five"] += 1
            continue
        # Same issue time as the AVM request: start of quarter, not previous quarter end.
        as_of = quarter_start(t.q)
        cq = planned_quarter(t.q - 1, 90)
        assert available(cq, 90) <= as_of and cq < t.q
        sell = coffee.get((t.dong, cq))
        if sell is None:
            audit[t.q]["coffee_missing"] += 1
            continue
        matched.append(
            Match(
                t,
                (log(t.area), float(t.age), float(t.floor), log(c), log1p(n), log1p(sell)),
                c * t.area,
                cq,
                prior,
            )
        )
        audit[t.q]["paired"] += 1
    assert len({r.sale.k for r in matched}) == len(matched)
    return matched, {tag(k): dict(a) for k, a in sorted(audit.items())}


def new_tree():
    return HistGradientBoostingRegressor(
        random_state=17, max_iter=30, max_leaf_nodes=8, min_samples_leaf=4, early_stopping=False
    )


def evaluate(y, p):
    assert len(y) == len(p)
    if not y:
        return {"n": 0}
    err = [abs(a - b) for a, b in zip(y, p, strict=True)]
    ape = [e / a for e, a in zip(err, y, strict=True)]
    return {
        "n": len(y),
        "mae_krw": sum(err) / len(y),
        "rmse_krw": sqrt(sum(e * e for e in err) / len(y)),
        "median_absolute_percent": 100 * median(ape),
        "within_20_percent_share": sum(a <= 0.2 for a in ape) / len(y),
    }


def compare(matches):
    periods = sorted({row.sale.q for row in matches})
    arm_names = ("comparable", "residential", "plus_coffee")

    def pool():
        return {**{a: [] for a in arm_names}, "y": []}

    main, stress = pool(), pool()
    windows = []
    with threadpool_limits(limits=1):
        for q in periods:
            as_of = quarter_start(q)
            test = [r for r in matches if r.sale.q == q]
            # The secondary 2024 report uses only older-definition training sales.
            limit = min(q, BOUNDARY) if q >= BOUNDARY else q
            train = [r for r in matches if r.sale.q < limit and available(r.sale.q, 30) <= as_of]
            origins = len({r.sale.q for r in train})
            entry = {
                "quarter": tag(q),
                "train_n": len(train),
                "test_n": len(test),
                "train_origins": origins,
                "regime": "2024_stress" if q >= BOUNDARY else "2021_23_development",
                "post_definition_coffee_feature_rows": sum(
                    r.coffee_quarter >= BOUNDARY for r in test
                ),
            }
            windows.append(entry)
            if len(train) < 300 or len(test) < 100 or origins < 2:
                entry["status"] = "insufficient"
                continue
            assert not {t.sale.k for t in train} & {r.sale.k for r in test}
            assert all(
                q > base and available(base, 30) <= as_of
                for r in test
                for base in r.comparison_quarters
            )
            y = [r.sale.amount for r in test]
            yp = {"comparable": [r.comparable for r in test]}
            for name, length in (("residential", 5), ("plus_coffee", 6)):
                m = new_tree()
                m.fit([t.features[:length] for t in train], [log(r.sale.amount) for r in train])
                yp[name] = [exp(v) for v in m.predict([t.features[:length] for t in test])]
            entry["status"] = "scored"
            entry["scores"] = {a: evaluate(y, v) for a, v in yp.items()}
            target = stress if q >= BOUNDARY else main
            target["y"].extend(y)
            for a, v in yp.items():
                target[a].extend(v)
    return windows, {
        name: {a: evaluate(p["y"], p[a]) for a in arm_names}
        for name, p in (("2021_23_development", main), ("2024_stress", stress))
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    root = Path.cwd()
    current = root / "docs/ml/task-009-avm-protocol.json"
    old = root / "docs/ml/task-009-track-a-protocol.json"
    if hash_file(current) != AVM_SHA or hash_file(old) != PROTOCOL_SHA:
        raise ValueError("research settings must match registered content")
    if a.out.exists() or a.out.resolve().is_relative_to(a.raw.resolve()):
        raise ValueError("new output outside Raw required")
    settings = json.loads(old.read_text(encoding="utf8"))
    assert settings["sources_years"] == [2021, 2022, 2023, 2024]
    trades, coffee, stats, checked = load(root, a.raw, settings)
    matched, exclusions = build_pairs(trades, coffee)
    windows, pooled = compare(matched)
    result = {
        "track": "A",
        "model": "ML-01",
        "holdout_opened": False,
        "production_approved": False,
        "protocol_sha256": AVM_SHA,
        "verified_files": checked,
        "checked_years": settings["sources_years"],
        "source_counts": stats,
        "eligibility": exclusions,
        "windows": windows,
        "regimes": pooled,
    }
    with a.out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps(pooled, ensure_ascii=False))


if __name__ == "__main__":
    main()
