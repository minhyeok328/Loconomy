"""Grouped errors for the original matched comparables; no training path is called."""

import argparse
import json
from bisect import bisect_right
from collections import defaultdict
from math import expm1
from pathlib import Path

from loconomy_etl.source_index import hash_file
from loconomy_ml.contract import quarter_start
from task_009_track_a_avm import AVM_SHA, BOUNDARY, build_pairs, evaluate, load
from task_009_track_a_input import tag
from task_009_track_a_ml02 import PROTOCOL_SHA, available

FREEZE = "4fe4b70eb92eec5bcbaf0b419a4eccadbf621ed3636f2dde53c2e199e858b280"
PRICES = ("under_500m", "500m_to_under_1bn", "1bn_plus")
SUPPORT = ("5_to_9", "10_to_19", "20_plus")
AGES = ("0_to_9", "10_to_19", "20_to_34", "35_plus")
MIN_CELL = 100


def categories(m):
    # The benchmark price and its historical count are both known at forecast time.
    count = round(expm1(m.features[4]))
    if count < 5:
        raise ValueError("comparison count below first-run inclusion floor")
    return (
        PRICES[bisect_right((500_000_000, 1_000_000_000), m.comparable)],
        SUPPORT[bisect_right((10, 20), count)],
        AGES[bisect_right((10, 20, 35), m.sale.age)],
    )


def outcomes(rows, total_error, min_cell=MIN_CELL):
    if len(rows) < min_cell:
        return {"n": len(rows), "status": "too_small"}
    t = [x.sale.amount for x in rows]
    p = [x.comparable for x in rows]
    s = evaluate(t, p)
    big = sum(abs(g - a) / a > 0.2 for a, g in zip(t, p, strict=True))
    s.update(
        {
            "status": "observed",
            "large_errors": big,
            "share_of_group_errors": big / total_error if total_error else None,
        }
    )
    return s


def split(matches, prior):
    groups = defaultdict(list)
    expected = {x["quarter"]: x for x in prior["windows"] if x["status"] == "scored"}
    scored_windows = []
    for q in sorted({x.sale.q for x in matches}):
        label = tag(q)
        test = [x for x in matches if x.sale.q == q]
        permissible = min(q, BOUNDARY) if q >= BOUNDARY else q
        train_count = sum(
            x.sale.q < permissible and available(x.sale.q, 30) <= quarter_start(q) for x in matches
        )
        if label not in expected:
            continue
        assert expected[label]["train_n"] == train_count and expected[label]["test_n"] == len(test)
        regime = "2024_stress" if q >= BOUNDARY else "2021_23_development"
        groups[regime].extend(test)
        scored_windows.append({"quarter": label, "n": len(test), "phase": regime})
    return groups, scored_windows


def report_groups(groups, prior):
    all_report = {}
    for regime, rows in groups.items():
        denom = sum(abs(x.comparable - x.sale.amount) / x.sale.amount > 0.2 for x in rows)
        total = outcomes(rows, denom)
        assert total["n"] == prior["regimes"][regime]["comparable"]["n"]
        if abs(total["mae_krw"] - prior["regimes"][regime]["comparable"]["mae_krw"]) > 1e-5:
            raise ValueError("baseline aggregate drift")
        per_axis = {0: defaultdict(list), 1: defaultdict(list), 2: defaultdict(list)}
        cross = defaultdict(list)
        for row in rows:
            labels = categories(row)
            for i, k in enumerate(labels):
                per_axis[i][k].append(row)
            cross[labels[:2]].append(row)
        result = {
            label: {k: outcomes(per_axis[i][k], denom) for k in keys}
            for i, (label, keys) in enumerate(
                (("prediction_price", PRICES), ("comparison_count", SUPPORT), ("age", AGES))
            )
        }
        result["price_by_count"] = {
            a: {b: outcomes(cross[a, b], denom) for b in SUPPORT} for a in PRICES
        }
        result["total"] = total
        all_report[regime] = result
    return all_report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    repo = Path.cwd()
    check = [
        ("task-009-avm-diagnostic-protocol.json", FREEZE),
        ("task-009-avm-protocol.json", AVM_SHA),
        ("task-009-track-a-protocol.json", PROTOCOL_SHA),
    ]
    for source, digest in check:
        if hash_file(repo / "docs/ml" / source) != digest:
            raise ValueError("pre-registered contents changed")
    if a.out.exists() or a.out.resolve().is_relative_to(a.raw.resolve()):
        raise ValueError("new aggregate output outside of raw sources")
    settings = json.loads((repo / "docs/ml" / check[-1][0]).read_text(encoding="utf-8"))
    assert settings["sources_years"] == [2021, 2022, 2023, 2024]
    old = json.loads(
        (repo / "data/profiling/task-009-track-a-avm.json").read_text(encoding="utf-8")
    )
    assert not old["holdout_opened"]
    trades, coffee, _, checked = load(repo, a.raw, settings)
    matches, _ = build_pairs(trades, coffee)
    groups, windows = split(matches, old)
    results = report_groups(groups, old)
    summary = {
        "track": "A",
        "model": "ML-01",
        "holdout_opened": False,
        "model_fit": False,
        "verified_files": checked,
        "protocol_sha256": FREEZE,
        "windows": windows,
        "groups": results,
    }
    with a.out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, ensure_ascii=False, allow_nan=False, indent=2)
        f.write("\n")
    print("Baseline reconciled, no fit:", [(k, v["total"]["n"]) for k, v in results.items()])


if __name__ == "__main__":
    main()
