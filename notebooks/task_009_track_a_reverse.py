"""Research-only forecast of nominal sales, not an ML-03 or serving path."""

import argparse
import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import log, log1p, sqrt
from pathlib import Path

from loconomy_etl.normalize import SALE_COLUMNS, field, number, parse_quarter, source_csv
from loconomy_etl.source_index import hash_file
from loconomy_ml.contract import quarter_start
from sklearn.ensemble import HistGradientBoostingRegressor
from task_009_track_a_input import build_observations, qi, tag, verify_sources
from task_009_track_a_ml02 import PROTOCOL_SHA, available, planned_quarter
from threadpoolctl import threadpool_limits

FREEZE = "4bf005f9f45b5be0417d5a12bf4dfe7b0752dc4edb71b5765a01ee66bd2c3b02"
ANCHOR_CUTOFF = 2024 * 4
COFFEE = "CS100010"
NAMES = {
    "CS100010": "커피·음료",
    "CS100001": "한식",
    "CS200028": "미용실",
    "CS300001": "슈퍼마켓",
    "CS100008": "분식",
}
ARMS = {
    "commercial": (0, 1),
    "plus_count": (0, 1, 2),
    "plus_price": (0, 1, 3),
    "plus_both": (0, 1, 2, 3),
}


@dataclass(frozen=True)
class Observation:
    anchor: int
    as_of: datetime
    label_at: datetime
    target: float
    sales_base: int
    features: tuple[float, float, float, float]
    seasonal: float | None


def change(a, b):
    return None if a is None or b is None or a <= 0 or b < 0 else b / a - 1


def all_sales(raw, repo, years, known_coffee):
    specs, _ = verify_sources(repo, raw, years)
    obs = {}
    for year in years:
        row = specs["C-SALES-DONG", year]
        with source_csv(raw / row["path"], "C-SALES-DONG", row["encoding"]) as (_, entries):
            seen = 0
            for entry in entries:
                seen += 1
                i = field(entry, "서비스_업종_코드", "SVC_INDUTY_CD")
                if i not in NAMES:
                    continue
                d = field(entry, "행정동_코드", "ADSTRD_CD")
                q = qi(parse_quarter(field(entry, "기준_년분기_코드", "STDR_YYQU_CD")))
                k = (i, d, q)
                if len(d) != 8 or not d.isdigit() or q // 4 != year or k in obs:
                    raise ValueError("invalid or duplicate industry-quarter-dong")
                obs[k] = number(field(entry, *SALE_COLUMNS["estimated_sales_krw"]), integer=True)
            if seen != row["expected_rows"]:
                raise ValueError("annual row count mismatch")
    assert {(d, q): v for (i, d, q), v in obs.items() if i == COFFEE} == known_coffee
    return obs


def build(housing, sales, feature_lag, label_lag):
    rows = {}
    reason = {i: Counter() for i in NAMES}
    for (i, d, q), base in sorted(sales.items(), key=lambda x: (x[0][2], x[0][1], x[0][0])):
        issue = quarter_start(q + 1) - timedelta(seconds=1)
        label_at = available(q + 1, label_lag)
        if q + 1 >= ANCHOR_CUTOFF or label_at >= quarter_start(ANCHOR_CUTOFF):
            reason[i]["late_target_or_release"] += 1
            continue
        target = change(base, sales.get((i, d, q + 1)))
        if target is None:
            reason[i]["target_missing_or_nonpositive_base"] += 1
            continue
        mature = planned_quarter(q, feature_lag)
        old = sales.get((i, d, mature - 1))
        last = sales.get((i, d, mature))
        native = change(old, last)
        home = housing.get((d, q - 1))
        if native is None:
            reason[i]["commercial_history_missing"] += 1
            continue
        if home is None:
            reason[i]["housing_history_missing"] += 1
            continue
        assert (
            available(q - 1, 30) <= issue
            and available(mature, feature_lag) <= issue
            and last is not None
        )
        assert base is not None
        seasonal = (
            change(sales.get((i, d, q - 4)), sales.get((i, d, q - 3)))
            if available(q - 3, feature_lag) <= issue
            else None
        )
        rows[i, d, q] = Observation(
            q,
            issue,
            label_at,
            target,
            base,
            (log1p(last), native, log1p(home[1]), log(home[0])),
            seasonal,
        )
        reason[i]["paired"] += 1
    return rows, {i: dict(x) for i, x in reason.items()}


def folds(keys, panel, minimums):
    # Every key's observations are identical in timing across compared panels except
    # feature vintage. A single reference panel determines the common split.
    out = []
    possible = sorted({q for _, q in keys})
    for q in possible:
        test = sorted(k for k in keys if k[1] == q)
        cutoff = panel[test[0]].as_of
        train = sorted(k for k in keys if k[1] + 1 < q and panel[k].label_at <= cutoff)
        origins = len({i[1] for i in train})
        ready = (
            len(train) >= minimums["train_rows"]
            and len(test) >= minimums["test_rows"]
            and origins >= minimums["train_origins"]
        )
        out.append((q, train, test, origins, ready))
    return out


def estimator():
    return HistGradientBoostingRegressor(
        random_state=17, max_iter=30, max_leaf_nodes=8, min_samples_leaf=4, early_stopping=False
    )


def scores(y, preds):
    assert len(y) == len(preds)
    if not y:
        return {"n": 0, "mae_pp": None, "rmse_pp": None}
    dif = [abs(a - b) for a, b in zip(y, preds, strict=True)]
    return {
        "n": len(y),
        "mae_pp": 100 * sum(dif) / len(y),
        "rmse_pp": 100 * sqrt(sum(x * x for x in dif) / len(y)),
    }


def diagnostic(x):
    return (
        "under_100m"
        if x < 100_000_000
        else "100m_to_under_500m"
        if x < 500_000_000
        else "500m_plus"
    )


def experiment(panels, minimums, seasonal=False):
    keys = set.intersection(*(set(p) for p in panels.values()))
    if seasonal:
        keys = {k for k in keys if all(p[k].seasonal is not None for p in panels.values())}
    reference = next(iter(panels.values()))
    assert all(
        all(
            (p[k].as_of, p[k].label_at) == (reference[k].as_of, reference[k].label_at) for k in keys
        )
        for p in panels.values()
    )
    fset = folds(keys, reference, minimums)
    ready_folds = sum(x[-1] for x in fset)
    result = {
        "candidate_keys": len(keys),
        "independent_scored_quarters": 0,
        "scored_rows": 0,
        "ready_windows": ready_folds,
        "status": "insufficient_time_windows",
        "windows": [],
        "pooled": {},
        "baseline_size_diagnostic": {},
    }
    for q, train, test, origins, ready in fset:
        result["windows"].append(
            {
                "anchor": tag(q),
                "target": tag(q + 1),
                "train": len(train),
                "test": len(test),
                "train_origins": origins,
                "eligible": ready,
                "scores": {},
            }
        )
    if ready_folds < minimums["score_folds"]:
        return result
    out = {
        name: {
            a: []
            for a in ("target", "base", "no_change", *ARMS) + (("seasonal",) if seasonal else ())
        }
        for name in panels
    }
    with threadpool_limits(limits=1):
        for entry, (_, train, test, _, ready) in zip(result["windows"], fset, strict=True):
            if not ready:
                continue
            result["independent_scored_quarters"] += 1
            result["scored_rows"] += len(test)
            for name, p in panels.items():
                target = [p[k].target for k in test]
                forecasts = {"no_change": [0.0] * len(test)}
                if seasonal:
                    forecasts["seasonal"] = [p[k].seasonal for k in test]
                for arm, fields in ARMS.items():
                    est = estimator()
                    est.fit(
                        [[p[k].features[j] for j in fields] for k in train],
                        [p[k].target for k in train],
                    )
                    forecasts[arm] = [
                        float(x)
                        for x in est.predict([[p[k].features[j] for j in fields] for k in test])
                    ]
                entry["scores"][name] = {a: scores(target, v) for a, v in forecasts.items()}
                combined = out[name]
                combined["target"].extend(target)
                combined["base"].extend(p[k].sales_base for k in test)
                for a, v in forecasts.items():
                    combined[a].extend(v)
    result["status"] = "scored_development"
    for name, p in out.items():
        result["pooled"][name] = {
            a: scores(p["target"], v) for a, v in p.items() if a not in ("target", "base")
        }
        result["baseline_size_diagnostic"][name] = {}
        for label in ("under_100m", "100m_to_under_500m", "500m_plus"):
            idx = [i for i, b in enumerate(p["base"]) if diagnostic(b) == label]
            result["baseline_size_diagnostic"][name][label] = {
                a: scores([p["target"][j] for j in idx], [v[j] for j in idx])
                for a, v in p.items()
                if a not in ("target", "base")
            }
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    repo = Path.cwd()
    orig = repo / "docs/ml/task-009-track-a-protocol.json"
    protocol = repo / "docs/ml/task-009-reverse-protocol.json"
    if hash_file(orig) != PROTOCOL_SHA or hash_file(protocol) != FREEZE:
        raise ValueError("changed research protocol")
    if args.out.exists() or args.out.resolve().is_relative_to(args.raw.resolve()):
        raise ValueError("new aggregate output must be outside raw")
    spec = json.loads(protocol.read_text(encoding="utf-8"))
    settings = json.loads(orig.read_text(encoding="utf-8"))
    settings["sources_years"] = spec["years"]
    if settings["sources_years"] != [2021, 2022, 2023]:
        raise ValueError("exclude 2024 boundary and later raw files")
    housing, coffee, _, verified = build_observations(repo, args.raw, settings)
    sales = all_sales(args.raw, repo, spec["years"], coffee)
    panel, coverage = build(housing, sales, 90, 90)
    panels = {i: {(d, q): row for (code, d, q), row in panel.items() if code == i} for i in NAMES}
    delayed = {}
    for lag in spec["commercial_lag_sensitivity_days"]:
        temp, _ = build(housing, sales, lag, 180)
        delayed[str(lag)] = {(d, q): row for (i, d, q), row in temp.items() if i == COFFEE}
    report = {
        "track": "A",
        "research_only": True,
        "holdout_opened": False,
        "years": spec["years"],
        "protocol_sha256": FREEZE,
        "verified_files": verified,
        "coverage": coverage,
        "coffee_90": experiment({COFFEE: panels[COFFEE]}, spec["minimums"]),
        "primary_common": experiment(
            {i: panels[i] for i in spec["industries_primary_common"]}, spec["minimums"]
        ),
        "five_common": experiment(panels, spec["minimums"]),
        "lag_sensitivity": experiment(delayed, spec["minimums"]),
        "seasonal_coffee": experiment({COFFEE: panels[COFFEE]}, spec["minimums"], seasonal=True),
    }
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, allow_nan=False, indent=2)
        f.write("\n")
    for key in ("coffee_90", "primary_common", "five_common", "lag_sensitivity", "seasonal_coffee"):
        part = report[key]
        print(
            key,
            part["status"],
            part["scored_rows"],
            part["independent_scored_quarters"],
            {
                k: {arm: round(x["mae_pp"], 3) for arm, x in val.items()}
                for k, val in part["pooled"].items()
            },
        )


if __name__ == "__main__":
    main()
