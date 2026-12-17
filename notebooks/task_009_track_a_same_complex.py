"""Compare equally timed dong and conservative same-complex-candidate prices (Track A)."""

import argparse
import json
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from statistics import median
from unicodedata import normalize

from loconomy_etl.normalize import source_csv, transaction
from loconomy_etl.source_index import hash_file
from loconomy_ml.contract import quarter_start
from task_009_track_a_avm import BOUNDARY, Trade, evaluate, key_for
from task_009_track_a_input import numbers, qi, read_addresses, tag, txn_key
from task_009_track_a_ml02 import PROTOCOL_SHA, available

FREEZE_SHA = "4329208d7470d93add4a234b85bfea1e7687c042b11225aa3e52e93d4cb91964"
YEARS = (2021, 2022, 2023, 2024)
SCORED = range(2022 * 4 + 1, 2025 * 4)
MISSING_NAMES = {"", "-", "--", "(공란)", "미상", "없음", "비공개", "nan", "null", "none", "n/a"}


@dataclass(frozen=True)
class CandidateSale:
    trade: Trade
    address: tuple[str, str, str, str, str] | None
    identity_issue: str | None


@dataclass(frozen=True)
class PricePair:
    sale: Trade
    regional: float | None
    regional_n: int
    local: float | None
    local_n: int
    prior: tuple[int, ...]
    reason: str


def candidate_address(row, source):
    reported = row["raw_address"].split(maxsplit=2)
    lot = txn_key(row)
    if len(reported) != 3 or reported[0] != "서울특별시" or not lot:
        return None, "missing_candidate_parcel"
    main = (source.get("본번") or "").strip()
    sub = (source.get("부번") or "").strip()
    if not main or not sub or numbers(main, sub) != lot[-1]:
        return None, "candidate_parcel_disagrees"
    name = " ".join(normalize("NFC", row["raw_property_name"]).split()).casefold()
    if name in MISSING_NAMES:
        return None, "missing_candidate_name"
    return (*lot, name), None


def load_housing(repo, raw, settings):
    if tuple(settings["sources_years"]) != YEARS:
        raise ValueError("development years required")
    loc = repo / "data/manifests"
    idx = json.loads((loc / "task-008-seoul-apt-index.json").read_text(encoding="utf8"))
    items = [r for r in idx["inputs"] if r["source"] == "R-APT" and int(r["start"][:4]) in YEARS]
    specs = {int(r["start"][:4]): r for r in items}
    if list(sorted(specs)) != list(YEARS) or len(items) != len(YEARS):
        raise ValueError("missing or duplicate historical year")
    manifest = json.loads((loc / "task-002-existing.json").read_text(encoding="utf8"))
    address_names = {"address-seoul.txt", "address-seoul-related-lots.txt"}
    addr = [r for r in manifest["files"] if Path(r["path"]).name in address_names]
    if {Path(r["path"]).name for r in addr} != address_names or len(addr) != len(address_names):
        raise ValueError("missing approved address snapshot files")
    required = [*specs.values(), *addr]
    for spec in required:
        relative = Path(spec["path"]).name
        if hash_file(raw / relative) != spec["sha256"]:
            raise ValueError("approved source hash mismatch")
    primary, related = read_addresses(raw)
    excluded_geo = set(settings["known_unresolved_geo_codes"])
    result = []
    source_counts = {}
    scanned_schemas = {}
    for y in YEARS:
        spec = specs[y]
        counts = Counter()
        n = 0
        with source_csv(raw / Path(spec["path"]).name, "R-APT", spec["encoding"]) as (
            header,
            entries,
        ):
            for line, entry in enumerate(entries, header + 1):
                if not n:
                    scanned_schemas[str(y)] = list(entry)
                    if not {"시군구", "번지", "본번", "부번", "단지명", "건축년도"} <= set(entry):
                        raise ValueError("candidate identity columns missing")
                n += 1
                row = transaction(entry, line)
                q = qi(row["quarter"])
                if q // 4 != y:
                    raise ValueError("row outside declared year")
                status = row["transaction_status"]
                counts[status.lower()] += 1
                if status != "ACTIVE":
                    continue
                lot = txn_key(row)
                mapped = primary.get(lot) or related.get(lot) or set()
                if len(mapped) != 1 or next(iter(mapped)) in excluded_geo:
                    counts["mapping_excluded"] += 1
                    continue
                built, floor = row["construction_year"], row["floor"]
                age = None if built is None else y - built
                if age is None or not 0 <= age <= 120 or floor is None:
                    counts["property_characteristics_excluded"] += 1
                    continue
                trade = Trade(
                    (y, line),
                    q,
                    next(iter(mapped)),
                    row["sale_price_krw"],
                    float(row["exclusive_area_m2"]),
                    age,
                    floor,
                )
                address, issue = candidate_address(row, entry)
                counts["regional_eligible"] += 1
                counts[issue or "candidate_key_present"] += 1
                result.append(CandidateSale(trade, address, issue))
        if n != spec["expected_rows"]:
            raise ValueError("source row count mismatch")
        assert counts["active"] == sum(
            counts[x]
            for x in ("mapping_excluded", "property_characteristics_excluded", "regional_eligible")
        )
        source_counts[str(y)] = dict(counts)
    return result, source_counts, scanned_schemas, len(required)


def mature_quarters(q):
    return tuple(z for z in range(q - 5, q) if available(z, 30) <= quarter_start(q))[-4:]


def match_prices(records):
    region_prices, local_prices, years = defaultdict(list), defaultdict(list), defaultdict(set)
    for record in records:
        t, a = record.trade, record.address
        region, area, age = key_for(t)
        value = t.amount / t.area
        region_prices[region, area, age, t.q].append(value)
        if a is not None:
            year = t.q // 4 - t.age
            years[a, t.q].add(year)
            local_prices[a, region, area, age, t.q].append(value)

    @cache
    def regional_price(region, area, age, prior):
        values = [v for q in prior for v in region_prices.get((region, area, age, q), ())]
        return median(values) if len(values) >= 5 else None, len(values)

    @cache
    def local_price(a, region, area, age, year, prior):
        old_years = set().union(*(years.get((a, q), set()) for q in prior))
        if old_years - {year}:
            return None, 0, "candidate_year_conflict"
        values = [v for q in prior for v in local_prices.get((a, region, area, age, q), ())]
        if len(values) < 5:
            return None, len(values), "candidate_comparables_below_five"
        return median(values), len(values), "paired"

    for record in records:
        t, a = record.trade, record.address
        region, area, age = key_for(t)
        prior = mature_quarters(t.q)
        assert all(q < t.q and available(q, 30) <= quarter_start(t.q) for q in prior)
        r, rn = regional_price(region, area, age, prior)
        if r is None:
            yield PricePair(t, None, rn, None, 0, prior, "regional_comparables_below_five")
        elif a is None:
            yield PricePair(t, r * t.area, rn, None, 0, prior, record.identity_issue)
        else:
            c, cn, reason = local_price(a, region, area, age, t.q // 4 - t.age, prior)
            assert 0 <= cn <= rn
            yield PricePair(t, r * t.area, rn, None if c is None else c * t.area, cn, prior, reason)


def key_stats(records):
    by_name, by_lot, by_key_year = defaultdict(set), defaultdict(set), defaultdict(set)
    for rec in records:
        if rec.address is None:
            continue
        gu, dong, mt, lot, name = rec.address
        by_name[gu, dong, name].add((mt, lot))
        by_lot[gu, dong, mt, lot].add(name)
        by_key_year[rec.address].add(rec.trade.q // 4 - rec.trade.age)
    return {
        "candidate_base_key_count": len(by_key_year),
        "same_name_in_one_legal_dong_with_multiple_lots_kept_separate": sum(
            len(x) > 1 for x in by_name.values()
        ),
        "lot_with_multiple_names_kept_separate": sum(len(x) > 1 for x in by_lot.values()),
        "base_keys_with_multiple_reported_years_across_window_diagnostic_only": sum(
            len(x) > 1 for x in by_key_year.values()
        ),
    }


def score(rows, fallback=False, n_floor=100):
    picked = [m for m in rows if m.regional is not None and (fallback or m.local is not None)]
    if len(picked) < n_floor:
        return {"n": len(picked), "status": "below_reporting_floor"}
    y = [m.sale.amount for m in picked]
    return {
        "n": len(picked),
        "regional": evaluate(y, [m.regional for m in picked]),
        "candidate_with_regional_fallback" if fallback else "same_complex_candidate": evaluate(
            y,
            [m.local if m.local is not None else m.regional for m in picked],
        ),
    }


def grouped(rows, attr, cutoffs, names):
    group = [[] for _ in names]
    for r in rows:
        if r.local is not None:
            group[bisect_right(cutoffs, getattr(r, attr))].append(r)
    return {name: score(g) for name, g in zip(names, group, strict=True)}


def summarize(matches):
    all_rows = list(matches)
    assert len({m.sale.k for m in all_rows}) == len(all_rows)
    bins = defaultdict(list)
    for m in all_rows:
        bins[m.sale.q].append(m)
    quarter_results, regimes = {}, {}
    for begin, end, label in (
        (SCORED.start, BOUNDARY, "2022Q2_2023Q4"),
        (BOUNDARY, SCORED.stop, "2024_separate"),
    ):
        rr = []
        for q in range(begin, end):
            rows = bins[q]
            rr.extend(rows)
            reasons = dict(sorted(Counter(m.reason for m in rows).items()))
            quarter_results[tag(q)] = {
                "eligible_before_comparables": len(rows),
                "availability": reasons,
                "paired": score(rows),
                "full_regional_coverage": score(rows, fallback=True),
            }
        reasons = dict(sorted(Counter(m.reason for m in rr).items()))
        regimes[label] = {
            "eligible_before_comparables": len(rr),
            "n_quarters": end - begin,
            "availability": reasons,
            "paired": score(rr),
            "full_regional_coverage": score(rr, fallback=True),
            "by_known_regional_price": grouped(
                rr,
                "regional",
                (500_000_000, 1_000_000_000),
                ("below_500m", "500m_to_below_1b", "1b_plus"),
            ),
            "by_known_regional_count": grouped(
                rr, "regional_n", (10, 20), ("5_to_9", "10_to_19", "20_plus")
            ),
            "by_known_candidate_count": grouped(
                rr, "local_n", (10, 20), ("5_to_9", "10_to_19", "20_plus")
            ),
        }
    return {"quarters": quarter_results, "regimes": regimes}


def run(root, raw, out):
    workflow = root / "docs/ml"
    freeze = workflow / "task-009-same-complex-protocol.json"
    shared = workflow / "task-009-track-a-protocol.json"
    if hash_file(freeze) != FREEZE_SHA or hash_file(shared) != PROTOCOL_SHA:
        raise ValueError("research settings must match frozen protocol")
    if out.exists() or out.resolve().is_relative_to(raw.resolve()):
        raise ValueError("new output outside Raw required")
    settings = json.loads(shared.read_text(encoding="utf8"))
    records, counts, schemas, verified = load_housing(root, raw, settings)
    result = {
        "track": "A_RESEARCH_ONLY",
        "model_family": "ML-01",
        "final_holdout_opened": False,
        "is_model_approved": False,
        "fitted_models": 0,
        "checked_years": list(YEARS),
        "verified_inputs_count": verified,
        "frozen_protocol_sha256": FREEZE_SHA,
        "source_columns": schemas,
        "source_counts": counts,
        "key_diagnostics": {
            "pre_2024": key_stats(r for r in records if r.trade.q < BOUNDARY),
            "2024": key_stats(r for r in records if r.trade.q >= BOUNDARY),
        },
        **summarize(match_prices(records)),
    }
    with out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    result = run(Path.cwd(), a.raw, a.out)
    print(
        json.dumps(
            {
                key: {"paired": v["paired"], "full": v["full_regional_coverage"]}
                for key, v in result["regimes"].items()
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
