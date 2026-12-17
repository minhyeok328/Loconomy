from dataclasses import replace

import pytest
from loconomy_ml.contract import decline, forecast_change, quarter_start, walk_forward
from loconomy_ml.evaluation import evaluate
from loconomy_ml.fixture import synthetic


def test_complete_labels_and_explicit_horizon():
    assert decline((True, True, None)).default is None
    assert decline((True, True, None)).sensitivity == 1
    assert decline((False, False, None)).sensitivity == 0
    assert decline((False, True, None)).sensitivity is None
    assert decline((False, True, True)).default == 1
    assert forecast_change(100, 104.5) == pytest.approx(0.045)
    assert forecast_change(0, 104.5) is None


def test_track_b_rejects_assumptions_future_and_spatial_evidence():
    row = synthetic("B", "ML-02", 1)[-20]
    f = next(iter(row.features.values()))
    assert f.eligible(row.anchor, row.as_of, "B")
    assert not replace(f, available_at=None, assumed_available_at=f.available_at).eligible(
        row.anchor, row.as_of, "B"
    )
    assert not replace(f, available_at=quarter_start(row.anchor + 2)).eligible(
        row.anchor, row.as_of, "B"
    )
    assert not replace(f, space_verified=False).eligible(row.anchor, row.as_of, "B")
    assert not replace(f, observed_end=quarter_start(row.anchor + 2)).eligible(
        row.anchor, row.as_of, "B"
    )
    rejected = replace(row, as_of=quarter_start(row.anchor + row.horizon))
    with pytest.raises(ValueError, match="future target"):
        walk_forward([rejected], "B", "ML-02", 1, holdout_start=row.anchor + 3)


def test_walk_forward_purges_overlaps_and_never_unseals_holdout():
    rows = synthetic("B", "ML-02", 4)
    holdout = max(x.anchor for x in rows) - 1
    folds = walk_forward(rows, "B", "ML-02", 4, holdout_start=holdout)
    assert len(folds) >= 2
    for part in folds:
        assert all(
            x.target_quarter < part.anchor and x.label_available <= part.cutoff for x in part.train
        )
        assert all(x.anchor == part.anchor and x.target_quarter < holdout for x in part.test)
        assert not {x.key for x in part.train} & {x.key for x in part.test}
    with pytest.raises(ValueError, match="mixed"):
        walk_forward(rows + [replace(rows[0], track="A")], "B", "ML-02", 4, holdout_start=holdout)
    with pytest.raises(ValueError, match="duplicate"):
        walk_forward(rows + [rows[0]], "B", "ML-02", 4, holdout_start=holdout)


def test_ablation_uses_identical_samples_and_reports_missing_without_fabrication():
    rows = synthetic("A", "ML-03", 2)
    holdout = max(r.anchor for r in rows) - 1
    report = evaluate(rows, "A", "ML-03", 2, holdout_start=holdout)
    assert report["serve_approved"] is False
    assert report["folds"]
    results = [f for f in report["folds"] if f["status"] == "SCORED"]
    assert results
    for f in results:
        assert f["scores"]["native_tree"]["n"] == f["scores"]["cross_tree"]["n"]
        assert f["scores"]["native_tree"]["keys_sha256"] == f["scores"]["cross_tree"]["keys_sha256"]
        assert {"pr_auc", "recall", "f1", "brier"} <= set(f["scores"]["cross_tree"])
    assert any(f["excluded_test"] > 0 for f in report["folds"])


def test_single_class_and_missing_mandatory_are_not_model_metrics():
    rows = synthetic("B", "ML-03", 1)
    holdout = max(x.anchor for x in rows) - 1
    empty = evaluate([replace(r, target=1.0) for r in rows], "B", "ML-03", 1, holdout_start=holdout)
    assert all(f["status"] != "SCORED" and not f.get("scores") for f in empty["folds"])
    empty = evaluate(
        [replace(r, features={}) for r in rows], "B", "ML-03", 1, holdout_start=holdout
    )
    assert all(f["status"] != "SCORED" for f in empty["folds"])


def test_korean_quarter_boundary_is_not_utc_midnight():
    assert quarter_start(2025 * 4 + 3).isoformat() == "2025-09-30T15:00:00+00:00"


def test_real_observations_remain_locked_and_late_label_is_not_scored():
    from datetime import timedelta

    rows = synthetic("B", "ML-02", 1)
    holdout = max(r.anchor for r in rows) - 1
    with pytest.raises(ValueError, match="real data is locked"):
        evaluate([replace(rows[0], synthetic=False)], "B", "ML-02", 1, holdout_start=holdout)
    late = replace(rows[0], label_available=quarter_start(holdout) + timedelta(days=40))
    folds = walk_forward([late, *rows[1:]], "B", "ML-02", 1, holdout_start=holdout)
    assert folds and all(late.key not in {r.key for r in f.train + f.test} for f in folds)


def test_cross_track_purging_keeps_same_fold_membership_for_both_arms():
    from datetime import timedelta

    rows = synthetic("B", "ML-03", 1)
    holdout = max(r.anchor for r in rows) - 1
    moved = []
    for r in rows:
        features = dict(r.features)
        cross = features["cross"]
        features["cross"] = replace(cross, available_at=r.as_of + timedelta(days=1))
        moved.append(replace(r, features=features))
    report = evaluate(moved, "B", "ML-03", 1, holdout_start=holdout)
    assert report["folds"]
    for f in report["folds"]:
        if f["status"] == "SCORED":
            assert f["scores"]["cross_tree"]["n"] == f["scores"]["native_tree"]["n"]
            assert f["optional_cross_unavailable"]["test"] == f["n_test"]
