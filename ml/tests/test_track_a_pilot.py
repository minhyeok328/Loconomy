import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "notebooks"))

from loconomy_ml.contract import quarter_start  # noqa: E402
from task_009_track_a_input import numbers  # noqa: E402
from task_009_track_a_ml02 import available, planned_quarter  # noqa: E402


def test_lag_choice_is_newest_quarter_strictly_known_at_cutoff():
    first = 2022 * 4
    for q in range(first, first + 11):
        for lag in (60, 90, 141, 180):
            chosen = planned_quarter(q, lag)
            as_of = quarter_start(q + 1) - timedelta(seconds=1)
            assert available(chosen, lag) <= as_of < available(chosen + 1, lag)


def test_parcel_numbers_preserve_base_subdivision_identity():
    assert numbers("004", "021") == "4:21"
    assert numbers("004", "") == "4:0"
    assert numbers("m", "2") == ""


def test_year_end_target_matures_after_the_holdout_starts():
    assert available(2024 * 4 + 3, 30) > quarter_start(2025 * 4)
