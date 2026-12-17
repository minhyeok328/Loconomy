"""Second ML-02 development comparison: seasonal naïve and known volume by fold."""

import argparse
import json
from collections import Counter
from dataclasses import replace
from math import expm1, isclose, sqrt
from pathlib import Path
from statistics import median

from loconomy_etl.source_index import hash_file
from loconomy_ml.contract import forecast_change, walk_forward
from loconomy_ml.evaluation import CROSS, NATIVE, predict
from task_009_track_a_input import build_observations, tag
from task_009_track_a_ml02 import PROTOCOL_SHA, available, panel

FREEZE = "f62970ea047e69776fad0a70f7ea4f3748b296ccb648feaff462bcf1d0e7f48b"
ARMS = ("persistence", "seasonal_naive", "residential", "plus_coffee_90")
TIERS = ("10–19", "20–49", "50+")


def seasonal(prices, dong, anchor, as_of, lag=30):
    earlier, later = anchor - 4, anchor - 3
    if available(later, lag) > as_of:
        return None
    a, b = prices.get((dong, earlier)), prices.get((dong, later))
    if a is None or b is None:
        return None
    return forecast_change(a[0], b[0])


def tier(row):
    f = row.features["volume"]
    if not f.eligible(row.anchor, row.as_of, "A") or f.value is None:
        raise ValueError("volume must be knowable at the prediction date")
    value = expm1(f.value)
    n = round(value)
    if not isclose(value, n, abs_tol=1e-7) or n < 10:
        raise ValueError("volume outside first-pilot grain")
    return TIERS[2 if n >= 50 else 1 if n >= 20 else 0]


def qualifies(fold, floors):
    return (
        len(fold.train) >= floors["training_rows"]
        and len(fold.test) >= floors["test_rows"]
        and len({r.anchor for r in fold.train}) >= floors["train_origins"]
    )


def metrics(y, guesses):
    errors = [abs(a - b) for a, b in zip(y, guesses, strict=True)]
    return {
        "n": len(y),
        "mae_pp": 100 * sum(errors) / len(y),
        "rmse_pp": 100 * sqrt(sum(x * x for x in errors) / len(y)),
    }


def summary(rows, preds):
    if not rows:
        return {"n": 0, "median_abs_move_pct": None, "scores": {}}
    y = [r.target for r in rows]
    assert all(v is not None for v in y)
    return {
        "n": len(y),
        "median_abs_move_pct": 100 * median(abs(i) for i in y),
        "scores": {k: metrics(y, v) for k, v in preds.items()},
    }


def compare(prices, pairs, settings, reference):
    rows = [r for r, _ in pairs]
    sales = {r.key: v[90] for r, v in pairs}
    seasonal_by_key = {}
    for r in rows:
        dong = r.key.split(":", 1)[0]
        change = seasonal(
            prices, dong, r.anchor, r.as_of, settings["residential_delay_days_assumed"]
        )
        if change is not None:
            seasonal_by_key[r.key] = change
    common_rows = [r for r in rows if r.key in seasonal_by_key]
    floors = settings["coverage_floors"]
    orig = [
        f
        for f in walk_forward(rows, "A", "ML-02", 1, holdout_start=2025 * 4)
        if qualifies(f, floors)
    ]
    assert (
        sum(len(f.test) for f in orig)
        == reference["pooled_scored_folds"]["persistence"]["n"]
        == 903
    )
    comparable = {
        f.anchor: f for f in walk_forward(common_rows, "A", "ML-02", 1, holdout_start=2025 * 4)
    }
    all_test, pool_predictions, events = [], {k: [] for k in ARMS}, []
    reference_by_anchor = {f["anchor"]: f for f in reference["folds"] if f["status"] == "SCORED"}
    for before in orig:
        current = comparable.get(before.anchor)
        if current:
            assert current.cutoff == before.cutoff
            assert {r.key for r in current.train}.issubset({r.key for r in before.train})
            assert {r.key for r in current.test}.issubset({r.key for r in before.test})
        overlap = sum(r.key in seasonal_by_key for r in before.test)
        rec = {
            "anchor": tag(before.anchor),
            "target": tag(before.anchor + 1),
            "cutoff": before.cutoff.isoformat(),
            "first_n": len(before.test),
            "seasonal_overlap": overlap,
            "seasonal_history_missing": len(before.test) - overlap,
            "eligible_train": 0 if current is None else len(current.train),
            "training_origins": 0 if current is None else len({r.anchor for r in current.train}),
        }
        first = reference_by_anchor[rec["anchor"]]
        assert first["test_rows"] == rec["first_n"]
        rec["first_model_mae_pp"] = 100 * first["scores"]["residential"]["mae"]
        if current is None or not qualifies(current, floors):
            rec["status"] = "insufficient_common_training_or_test"
            events.append(rec)
            continue
        assert len(current.test) == overlap
        train, test = list(current.train), list(current.test)
        forecast = {
            "persistence": [0.0] * len(test),
            "seasonal_naive": [seasonal_by_key[r.key] for r in test],
            "residential": predict(train, test, (*NATIVE, "volume"), "ML-02", tree=True),
        }
        cross = [
            [replace(r, features={**r.features, "cross": sales[r.key]}) for r in group]
            for group in (train, test)
        ]
        assert [r.key for r in cross[1]] == [r.key for r in test]
        forecast["plus_coffee_90"] = predict(
            cross[0], cross[1], (*CROSS, "volume"), "ML-02", tree=True
        )
        rec["status"] = "scored"
        rec.update(summary(test, forecast))
        rec["by_volume"] = {}
        for k in TIERS:
            idx = [i for i, r in enumerate(test) if tier(r) == k]
            rec["by_volume"][k] = summary(
                [test[i] for i in idx], {name: [forecast[name][i] for i in idx] for name in ARMS}
            )
        events.append(rec)
        all_test.extend(test)
        for k, v in forecast.items():
            pool_predictions[k].extend(v)
    assert len({r.key for r in all_test}) == len(all_test)
    volume = {}
    first_volume = Counter(tier(r) for f in orig for r in f.test)
    for k in TIERS:
        idx = [i for i, r in enumerate(all_test) if tier(r) == k]
        volume[k] = {
            "first_n": first_volume[k],
            **summary(
                [all_test[i] for i in idx], {a: [pool_predictions[a][i] for i in idx] for a in ARMS}
            ),
        }
    return {
        "track": "A",
        "scope": "APARTMENT",
        "horizon": 1,
        "years": [2021, 2022, 2023, 2024],
        "holdout_opened": False,
        "protocol_sha256": FREEZE,
        "first_n": 903,
        "candidate_rows_first": len(rows),
        "candidate_rows_seasonal": len(common_rows),
        "seasonal_overlap": sum(x["seasonal_overlap"] for x in events),
        "comparison": summary(all_test, pool_predictions),
        "folds": events,
        "by_volume": volume,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    repo = Path.cwd()
    previous = repo / "docs/ml/task-009-track-a-protocol.json"
    current = repo / "docs/ml/task-009-track-a-seasonal-protocol.json"
    if hash_file(previous) != PROTOCOL_SHA or hash_file(current) != FREEZE:
        raise ValueError("pre-registered experiment settings differ")
    if args.out.exists() or args.out.resolve().is_relative_to(args.raw.resolve()):
        raise ValueError("choose a new report file outside Raw")
    settings = json.loads(previous.read_text(encoding="utf-8"))
    assert settings["sources_years"] == [2021, 2022, 2023, 2024]
    ref = json.loads(
        (repo / "data/profiling/task-009-track-a-ml02.json").read_text(encoding="utf-8")
    )
    prices, sales, mapping, checked = build_observations(repo, args.raw, settings)
    pairs, _ = panel(prices, sales, settings)
    aggregate = compare(prices, pairs, settings, ref)
    aggregate["verified_files"] = checked
    with args.out.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(aggregate, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")
    print(
        json.dumps(
            {key: aggregate[key] for key in ("seasonal_overlap", "comparison", "by_volume")},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
