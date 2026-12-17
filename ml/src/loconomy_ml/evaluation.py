"""Local model comparison. One sample and fold for both ablation arms."""

from collections import Counter
from hashlib import sha256
from math import isfinite, sqrt

from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .contract import Model, Row, Track, decline, walk_forward

NATIVE = ("control", "native")
CROSS = (*NATIVE, "cross")
BENCH = {"ML-01": "similar_price", "ML-02": "seasonal_change", "ML-03": "prior_decline"}
# Engineering floor for a synthetic run, not a service minimum or approval threshold.
MIN_FIXTURE_TRAIN = 12
MIN_FIXTURE_TEST = 4


def value(row: Row, field: str) -> float:
    feature = row.features.get(field)
    if feature is not None and feature.eligible(row.anchor, row.as_of, row.track):
        assert feature.value is not None
        return feature.value
    return float("nan")


def exclude(row: Row) -> str | None:
    actual = row.target
    if not row.label_version or not row.label_evidence:
        return "LABEL_EVIDENCE_MISSING"
    if row.model == "ML-03":
        classification = decline(row.signals) if row.signals is not None else None
        if classification is None or classification.default is None:
            return "LABEL_INCOMPLETE"
        if actual != classification.default:
            return "LABEL_CONFLICT"
    if actual is None or not isfinite(actual):
        return "LABEL_MISSING"
    if row.model == "ML-01" and actual <= 0:
        return "LABEL_INVALID"
    if row.model == "ML-02" and actual <= -1:
        return "LABEL_INVALID"
    for f in NATIVE + (BENCH[row.model],):
        if not isfinite(value(row, f)):
            return "REQUIRED_FEATURE_OR_BASELINE_UNAVAILABLE"
    baseline = value(row, BENCH[row.model])
    if (
        row.model == "ML-01"
        and baseline <= 0
        or row.model == "ML-02"
        and baseline <= -1
        or row.model == "ML-03"
        and baseline not in (0.0, 1.0)
    ):
        return "BASELINE_INVALID"
    return None


def partition(rows: tuple[Row, ...]) -> tuple[list[Row], dict[str, int], dict[str, int]]:
    keep, by_reason, excluded_regions = [], Counter(), Counter()
    for row in rows:
        reason = exclude(row)
        if reason is None:
            keep.append(row)
        else:
            by_reason[reason] += 1
            excluded_regions[row.region] += 1
    return keep, dict(by_reason), dict(excluded_regions)


def score(estimates: list[float], rows: list[Row], model: Model) -> dict:
    y = [float(r.target) for r in rows if r.target is not None]
    assert len(y) == len(rows) == len(estimates)
    r = {
        "n": len(y),
        "keys_sha256": sha256("\n".join(x.key for x in rows).encode()).hexdigest(),
    }
    if model == "ML-03":
        pred = [int(p >= 0.5) for p in estimates]
        positives = sum(y)
        predicted_positives = sum(pred)
        hits = sum(1 for a, b in zip(y, pred, strict=True) if a == b == 1)
        precision = hits / predicted_positives if predicted_positives else None
        recall = hits / positives if positives else None
        f1 = (
            2 * hits / (positives + predicted_positives)
            if positives + predicted_positives
            else None
        )
        return {
            **r,
            "accuracy": float(accuracy_score(y, pred)),
            "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
            "pr_auc": float(average_precision_score(y, estimates)),
            "roc_auc": float(roc_auc_score(y, estimates)),  # pyright: ignore[reportArgumentType]
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "brier": float(brier_score_loss(y, estimates)),
            "classification_cutoff": 0.5,
            "calibration_bins": calibration(estimates, y),
        }
    r.update(
        {
            "mae": float(mean_absolute_error(y, estimates)),
            "rmse": sqrt(float(mean_squared_error(y, estimates))),
        }
    )
    if model == "ML-01":
        relative = [abs(a - b) / a for a, b in zip(y, estimates, strict=True)]
        r.update(
            {
                "r2": float(r2_score(y, estimates)) if len(set(y)) > 1 else None,
                "mape": sum(relative) / len(y),
                "within_20pct_diagnostic": sum(x <= 0.20 for x in relative) / len(y),
            }
        )
    else:

        def direction(x: float) -> int:
            return int(x > 0) - int(x < 0)

        r["direction_accuracy"] = sum(
            direction(a) == direction(b) for a, b in zip(y, estimates, strict=True)
        ) / len(y)
    return r


def calibration(probabilities: list[float], targets: list[float]) -> list[dict]:
    result = []
    for group in range(5):
        selected = [
            (p, t)
            for p, t in zip(probabilities, targets, strict=True)
            if min(int(p * 5), 4) == group
        ]
        result.append(
            {
                "lo": group / 5,
                "hi": (group + 1) / 5,
                "n": len(selected),
                "mean_probability": sum(p for p, _ in selected) / len(selected)
                if selected
                else None,
                "observed_share": sum(t for _, t in selected) / len(selected) if selected else None,
            }
        )
    return result


def matrix(rows: list[Row], fields: tuple[str, ...]) -> list[list[float]]:
    return [[value(r, f) for f in fields] for r in rows]


def predict(
    train: list[Row], test: list[Row], fields: tuple[str, ...], model: Model, *, tree: bool
) -> list[float]:
    y = [r.target for r in train if r.target is not None]
    classifier = model == "ML-03"
    if tree:
        cls = HistGradientBoostingClassifier if classifier else HistGradientBoostingRegressor
        estimator = cls(
            random_state=17,
            max_iter=30,
            max_leaf_nodes=8,
            min_samples_leaf=4,
            early_stopping=False,  # pyright: ignore[reportArgumentType]
        )
    elif classifier:
        estimator = LogisticRegression(random_state=17, class_weight="balanced")
    else:
        estimator = LinearRegression()
    # Fit medians, missing flags and scaling on train only; no fallback to observed zeros.
    preprocessing = SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)
    pipe = (
        make_pipeline(preprocessing, estimator)
        if tree
        else make_pipeline(preprocessing, StandardScaler(), estimator)
    )
    with threadpool_limits(limits=1):
        pipe.fit(matrix(train, fields), y)
        test_data = matrix(test, fields)
        return (
            [float(p[1]) for p in pipe.predict_proba(test_data)]
            if classifier
            else [float(p) for p in pipe.predict(test_data)]
        )


def evaluate(
    rows: list[Row], track: Track, model: Model, horizon: int, *, holdout_start: int
) -> dict:
    # Fail closed while actual training snapshots/label decisions are not approved.
    if any(not row.synthetic for row in rows):
        raise ValueError("real data is locked pending admissible snapshots and owner decisions")
    rows_out = []
    for f in walk_forward(rows, track, model, horizon, holdout_start=holdout_start):
        train, reason_train, train_excluded_reg = partition(f.train)
        test, reason_test, test_excluded_reg = partition(f.test)
        entry = {
            "anchor": f.anchor,
            "fold_cutoff": f.cutoff.isoformat(),
            "n_train": len(train),
            "n_test": len(test),
            "excluded_train": len(f.train) - len(train),
            "excluded_test": len(f.test) - len(test),
            "exclusion_train": reason_train,
            "exclusion_test": reason_test,
            "excluded_train_by_region": train_excluded_reg,
            "excluded_test_by_region": test_excluded_reg,
            "test_by_region": dict(Counter(r.region for r in test)),
            "optional_cross_unavailable": {
                "train": sum(not isfinite(value(r, "cross")) for r in train),
                "test": sum(not isfinite(value(r, "cross")) for r in test),
            },
        }
        if model == "ML-03":
            entry.update(
                {
                    "train_labels": dict(Counter(str(r.target) for r in train)),
                    "test_labels": dict(Counter(str(r.target) for r in test)),
                }
            )
        if len(train) < MIN_FIXTURE_TRAIN or len(test) < MIN_FIXTURE_TEST:
            entry["status"] = "INSUFFICIENT_SAMPLE"
        elif model == "ML-03" and (
            len({r.target for r in train}) < 2 or len({r.target for r in test}) < 2
        ):
            entry["status"] = "INSUFFICIENT_CLASS_COVERAGE"
        else:
            entry["status"] = "SCORED"
            scores = {
                "domain_baseline": score([value(x, BENCH[model]) for x in test], test, model),
                "native_linear": score(
                    predict(train, test, NATIVE, model, tree=False), test, model
                ),
                "native_tree": score(predict(train, test, NATIVE, model, tree=True), test, model),
                "cross_tree": score(predict(train, test, CROSS, model, tree=True), test, model),
            }
            if model == "ML-02":
                scores["last_price"] = score([0.0 for _ in test], test, model)
            entry["scores"] = scores
        rows_out.append(entry)
    return {
        "schema_version": 1,
        "data_mode": "SYNTHETIC_ONLY",
        "track": track,
        "model": model,
        "horizon": horizon,
        "scope": rows[0].scope if rows else None,
        "folds": rows_out,
        "holdout_start": holdout_start,
        "holdout_opened": False,
        "serve_approved": False,
        "quality_gate": "NOT_ASSESSED",
        "uncertainty": "fixture reliability bins only; prediction intervals are not assessed",
    }
