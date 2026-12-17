"""Read-only Track A ML-02 pilot. Only an aggregate evaluation report leaves the process."""

import argparse
import json
from collections import Counter
from datetime import timedelta
from math import log, log1p
from pathlib import Path

from loconomy_etl.source_index import hash_file
from loconomy_ml.contract import Feature, Row, forecast_change, quarter_start, walk_forward
from loconomy_ml.evaluation import CROSS, NATIVE, predict, score
from task_009_track_a_input import build_observations, tag

PROTOCOL_SHA = "275508b86f8920005f4a378713d033ebbf1014470e1e1d27b33e9690bada635a"


def available(observed_quarter, delay):
    return quarter_start(observed_quarter + 1) + timedelta(days=delay)


def planned_quarter(anchor, lag):
    as_of = quarter_start(anchor + 1) - timedelta(seconds=1)
    return next(q for q in range(anchor - 1, anchor - 6, -1) if available(q, lag) <= as_of)


def feature(v, q, delay, lineage):
    return Feature(
        value=v,
        observed_end=quarter_start(q + 1),
        source_version=lineage,
        available_at=None,
        assumed_available_at=available(q, delay),
    )


def panel(prices, sales, settings):
    grouped = Counter()
    paired = []
    delays = settings["commercial_lags_days"]
    res_delay = settings["residential_delay_days_assumed"]
    for (dong, anchor), (current, _) in sorted(prices.items(), key=lambda x: (x[0][1], x[0][0])):
        hq = anchor + 1
        if hq >= 2025 * 4:
            continue
        as_of = quarter_start(anchor + 1) - timedelta(seconds=1)
        if available(hq, res_delay) >= quarter_start(2025 * 4):
            continue
        to_price, last, prev = (
            prices.get((dong, hq)),
            prices.get((dong, anchor - 1)),
            prices.get((dong, anchor - 2)),
        )
        if to_price is None:
            grouped[anchor, "missing_target"] += 1
            continue
        if last is None or prev is None:
            grouped[anchor, "missing_history"] += 1
            continue
        y = forecast_change(current, to_price[0])
        native = forecast_change(prev[0], last[0])
        assert native is not None and y is not None
        grouped[anchor, "residential_eligible"] += 1
        sales_inputs = {}
        for delay in delays:
            q = planned_quarter(anchor, delay)
            v = sales.get((dong, q))
            if v is None:
                grouped[anchor, f"coffee_missing_{delay}"] += 1
            else:
                sales_inputs[delay] = feature(log1p(v), q, delay, "OA-22175-latest-export")
        if len(sales_inputs) != len(delays):
            continue
        features = {
            "control": feature(log(last[0]), anchor - 1, res_delay, "MOLIT-latest-export"),
            "native": feature(native, anchor - 1, res_delay, "MOLIT-latest-export"),
            "volume": feature(log1p(last[1]), anchor - 1, res_delay, "MOLIT-latest-export"),
        }
        assert all(
            f.eligible(anchor, as_of, "A") for f in [*features.values(), *sales_inputs.values()]
        )
        paired.append(
            (
                Row(
                    key=f"{dong}:{anchor}",
                    track="A",
                    model="ML-02",
                    scope="APARTMENT",
                    region=dong[:5],
                    anchor=anchor,
                    horizon=1,
                    as_of=as_of,
                    target_quarter=hq,
                    label_end=quarter_start(hq + 1),
                    label_available=available(hq, res_delay),
                    label_version="MOLIT-latest-export",
                    label_evidence="TRACK_A_ASSUMPTION",
                    target=y,
                    features=features,
                ),
                sales_inputs,
            )
        )
        grouped[anchor, "paired_all_lags"] += 1
    outcomes = {}
    for (quarter, reason), n in sorted(grouped.items()):
        outcomes.setdefault(tag(quarter), {})[reason] = n
    return paired, outcomes


def evaluation(pairs, settings, coverage):
    from dataclasses import replace

    rows = [r for r, _ in pairs]
    coffee = {r.key: mapping for r, mapping in pairs}
    samples = walk_forward(rows, "A", "ML-02", 1, holdout_start=2025 * 4)
    basefields = (*NATIVE, "volume")
    fullfields = (*CROSS, "volume")
    floors = settings["coverage_floors"]
    entries = []
    for f in samples:
        ntrain, ntest, origins = len(f.train), len(f.test), len({r.anchor for r in f.train})
        entry = {
            "anchor": tag(f.anchor),
            "target_quarter": tag(f.anchor + 1),
            "as_of": f.cutoff.isoformat(),
            "train_origins": origins,
            "training_rows": ntrain,
            "test_rows": ntest,
        }
        if (
            ntrain < floors["training_rows"]
            or ntest < floors["test_rows"]
            or origins < floors["train_origins"]
        ):
            entry["status"] = "INSUFFICIENT_SAMPLE"
            entries.append(entry)
            continue
        entry["status"] = "SCORED"
        train, test = list(f.train), list(f.test)
        scores = {
            "persistence": score([0.0] * ntest, test, "ML-02"),
            "residential": score(
                predict(train, test, basefields, "ML-02", tree=True), test, "ML-02"
            ),
        }
        for delay in settings["commercial_lags_days"]:
            both = [
                [replace(r, features={**r.features, "cross": coffee[r.key][delay]}) for r in group]
                for group in (train, test)
            ]
            cscore = score(predict(both[0], both[1], fullfields, "ML-02", tree=True), test, "ML-02")
            assert cscore["keys_sha256"] == scores["residential"]["keys_sha256"]
            scores[f"plus_coffee_{delay}"] = cscore
        entry["scores"] = scores
        entries.append(entry)
    no_fold = sorted(set(coverage) - {f["anchor"] for f in entries})
    pool = {}
    total = sum(f["test_rows"] for f in entries if f["status"] == "SCORED")
    if total:
        for arm in (
            entries[-1]["scores"]
            if entries[-1]["status"] == "SCORED"
            else next(f["scores"] for f in entries if f["status"] == "SCORED")
        ):
            supports = [f["scores"][arm] for f in entries if f["status"] == "SCORED"]
            pool[arm] = {
                "n": total,
                "mae_pct_points": 100 * sum(x["n"] * x["mae"] for x in supports) / total,
                "rmse_pct_points": 100
                * (sum(x["n"] * x["rmse"] ** 2 for x in supports) / total) ** 0.5,
                "direction_accuracy": sum(x["n"] * x["direction_accuracy"] for x in supports)
                / total,
            }
    return entries, pool, no_fold


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--coverage-only", action="store_true")
    args = p.parse_args()
    repo = Path.cwd()
    protocol = repo / "docs/ml/task-009-track-a-protocol.json"
    if hash_file(protocol) != PROTOCOL_SHA:
        raise ValueError("the preregistered protocol differs")
    settings = json.loads(protocol.read_text(encoding="utf-8"))
    if args.out.resolve().is_relative_to(args.raw.resolve()) or args.out.exists():
        raise ValueError("require a new output file outside the raw tree")
    prices, sales, mapping, n_hashes = build_observations(repo, args.raw, settings)
    pairs, coverage = panel(prices, sales, settings)
    folds, pool, no_fold = (
        evaluation(pairs, settings, coverage) if not args.coverage_only else ([], {}, [])
    )
    report = {
        "track": "A",
        "model": "ML-02",
        "horizon": 1,
        "scope": "APARTMENT",
        "protocol_sha256": PROTOCOL_SHA,
        "evidence": "TRACK_A_RESEARCH_ASSUMPTIONS_ONLY",
        "holdout_start": "2025-01-01",
        "holdout_opened": False,
        "serve_approved": False,
        "source_files_verified": n_hashes,
        "mapping_by_year": mapping,
        "coffee_keys": len(sales),
        "housing_keys_min_10": len(prices),
        "paired_rows": len(pairs),
        "coverage": coverage,
        "folds": folds,
        "fold_not_constructed": no_fold,
        "pooled_scored_folds": pool,
        "held_out_target_data_read": False,
    }
    with args.out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    print(
        json.dumps(
            {
                "coverage_rows": len(pairs),
                "folds": len(folds),
                "scored": sum(f["status"] == "SCORED" for f in folds),
                "holdout_opened": False,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
