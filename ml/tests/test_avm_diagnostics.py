import sys
from math import log1p
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "notebooks"))

from task_009_track_a_avm import Match, Trade  # noqa: E402
from task_009_track_a_avm_diagnostics import categories, outcomes  # noqa: E402


def sample(target=2_000_000_000, prediction=480_000_000, n=7, age=21):
    return Match(
        Trade((2023, 2), 2023 * 4, "d", target, 80, age, 4),
        (0, 0, 0, 0, log1p(n), 0),
        prediction,
        2022 * 4,
        (2022 * 4,),
    )


def test_price_bucket_uses_available_value_not_realized_price():
    assert categories(sample(target=2_000_000_000)) == ("under_500m", "5_to_9", "20_to_34")
    assert categories(sample(target=400_000_000, prediction=1_200_000_000, n=20, age=9)) == (
        "1bn_plus",
        "20_plus",
        "0_to_9",
    )


def test_small_cells_expose_only_n_and_larger_scores_are_normalized():
    rows = [sample(target=400_000_000, prediction=500_000_000)] * 100
    assert outcomes(rows[:99], 99) == {"n": 99, "status": "too_small"}
    r = outcomes(rows, 200)
    assert r["large_errors"] == 100 and r["share_of_group_errors"] == 0.5
    assert r["mae_krw"] == 100_000_000 and r["median_absolute_percent"] == 25
