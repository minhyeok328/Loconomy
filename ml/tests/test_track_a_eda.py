import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "notebooks"))

from task_009_eda import coverage, fractional_change, lead_lag, volume_groups


def test_missing_and_zero_are_different():
    assert fractional_change(200, 0) == -1
    assert fractional_change(0, 0) is None
    assert fractional_change(10, None) is None
    d = coverage({("d1", 1): (100, 2)}, {("d2", 1, "CS100010"): 0}, [1])
    assert d[0]["denominator"] == 2
    assert d[0]["series"]["coffee"]["observed"] == 1
    assert d[0]["series"]["coffee"]["zero"] == 1
    assert d[0]["series"]["coffee"]["missing"] == 1


def test_volume_uses_prior_count_and_excludes_year_mix():
    q = 2023 * 4
    panel = {
        ("d1", q): (100, 12),
        ("d1", q + 1): (110, 80),
        ("d1", q + 3): (110, 80),
        ("d1", q + 4): (120, 12),
    }
    out = volume_groups(panel)
    assert out[0]["rows"][0]["n"] == 1
    assert out[0]["rows"][2]["n"] == 0
    assert out[1]["rows"][2]["n"] == 0


def test_lag_keeps_the_same_anchor_rows_and_excludes_2024():
    q = 2023 * 4
    housing = {("a", q + i): (100 + i, 12) for i in range(5)}
    sales = {("a", q + i, "CS100010"): 100 + i for i in range(-1, 5)}
    result = lead_lag(housing, sales)
    assert result["n"] == 2
    assert {r["n"] for r in result["lags"]} == {2}
