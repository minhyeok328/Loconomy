import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "notebooks"))

from loconomy_ml.contract import quarter_start  # noqa: E402
from task_009_track_a_reverse import Observation, change, experiment, folds  # noqa: E402


def test_zero_observation_does_not_replace_absence_or_zero_denominator():
    assert change(25, 0) == -1
    assert change(0, 5) is None
    assert change(25, None) is None


def simple_panel():
    first = 2022 * 4
    return {
        ("d", q): Observation(
            q,
            quarter_start(q + 1) - timedelta(seconds=1),
            quarter_start(q + 2) + timedelta(days=90),
            0.1,
            50_000_000,
            (1.0, 2.0, 3.0, 4.0),
            None,
        )
        for q in range(first, first + 7)
    }


def test_time_split_purges_targets_overlapping_forecast_and_late_releases():
    p = simple_panel()
    minimums = {"train_rows": 1, "test_rows": 1, "train_origins": 1, "score_folds": 2}
    windows = folds(set(p), p, minimums)
    for q, train, test, _, _ in windows:
        assert all(k[1] + 1 < q and p[k].label_at <= p[test[0]].as_of for k in train)
        assert len({k[1] for k in test}) == 1


def test_experiment_does_not_fit_when_too_few_distinct_quarters():
    p = simple_panel()
    q = max(i[1] for i in p)
    common = {k: v for k, v in p.items() if k[1] < q - 1}
    x = experiment(
        {"coffee": p, "food": common},
        {"train_rows": 1, "test_rows": 1, "train_origins": 1, "score_folds": 8},
    )
    assert x["candidate_keys"] == len(common)
    assert x["independent_scored_quarters"] == 0 and not x["pooled"]
