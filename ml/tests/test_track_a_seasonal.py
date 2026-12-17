import sys
from datetime import timedelta
from math import log1p
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "notebooks"))

from loconomy_ml.contract import quarter_start  # noqa: E402
from task_009_track_a_ml02 import available, feature  # noqa: E402
from task_009_track_a_seasonal import metrics, seasonal, tier  # noqa: E402


def test_previous_year_same_target_uses_both_earlier_quarters_and_checks_release():
    q = 2023 * 4
    prices = {
        ("d", q - 4): (100, 12),
        ("d", q - 3): (125, 50),
        ("d", q): (400, 90),
        ("d", q + 1): (25, 120),
    }
    release = available(q - 3, 30)
    assert seasonal(prices, "d", q, release - timedelta(seconds=1)) is None
    assert seasonal(prices, "d", q, release) == 0.25
    prices.pop(("d", q - 4))
    assert seasonal(prices, "d", q, release) is None


def test_volume_cutoffs_from_earlier_known_feature_only():
    anchor = 2024 * 4
    cutoff = quarter_start(anchor + 1)
    for n, s in ((10, "10–19"), (19, "10–19"), (20, "20–49"), (49, "20–49"), (50, "50+")):
        row = SimpleNamespace(
            anchor=anchor,
            as_of=cutoff,
            features={"volume": feature(log1p(n), anchor - 1, 30, "MOLIT")},
        )
        assert tier(row) == s
    row.features["volume"] = feature(log1p(30), anchor, 30, "MOLIT")
    with pytest.raises(ValueError, match="knowable"):
        tier(row)


def test_mae_uses_percentage_points_and_no_sample_reweighting():
    assert metrics([0.0, 0.25], [0.125, 0.25])["mae_pp"] == 6.25
