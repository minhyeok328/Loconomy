import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "notebooks"))

from task_009_eda_five import INDUSTRIES, summarize_quarter


def test_common_sample_requires_all_ten_observations_but_allows_observed_zero():
    q = 2023 * 4
    full = {(d, q, k): 7 for d in ("A", "B") for k in INDUSTRIES}
    sales = dict(full)
    stores: dict[tuple[str, int, str], int | None] = dict(full)
    code = next(iter(INDUSTRIES))
    sales["A", q, code] = 0
    stores["B", q, code] = None
    sales["C", q, code] = 13
    out = summarize_quarter(sales, stores, q)
    assert out["denominator"] == 3
    assert out["common"] == 1
    assert out["industries"][code]["sales"] == {
        "observed": 3,
        "zero": 1,
        "missing": 0,
        "explicit_null": 0,
        "total_all": 20,
        "total_common": 0,
    }
    assert out["industries"][code]["stores"]["observed"] == 1
    assert out["industries"][code]["stores"]["missing"] == 2
    assert out["industries"][code]["stores"]["explicit_null"] == 1


def test_common_total_is_null_if_not_observed_not_zero():
    q = 2024 * 4
    key = next(iter(INDUSTRIES))
    out = summarize_quarter({("A", q, key): 0}, {}, q)
    assert out["common"] == 0
    assert out["industries"][key]["sales"]["total_all"] == 0
    assert out["industries"][key]["sales"]["total_common"] is None
    assert out["industries"][key]["stores"]["total_all"] is None
