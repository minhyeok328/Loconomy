import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "notebooks"))

from task_009_track_a_avm import Trade, build_pairs, evaluate, key_for  # noqa: E402


def test_same_quarter_expensive_trade_does_not_change_other_targets_comparable():
    start = 2022 * 4
    earlier = [Trade((2022, i), start, "d", 8_000_000, 80, 12, 4) for i in range(5)]
    base = Trade((2022, 9), start + 2, "d", 20_000_000, 80, 12, 4)
    with_target = Trade((2022, 11), start + 2, "d", 9_000_000_000, 80, 12, 4)
    coffee = {("d", start): 150}
    pairs, _ = build_pairs(earlier + [base, with_target], coffee)
    assert len(pairs) == 2
    assert all(p.comparable == 8_000_000 for p in pairs)
    assert all(p.sale.q > max(p.comparison_quarters) for p in pairs)


def test_missing_coffee_is_not_a_real_zero_and_disqualifies_both_arms():
    start = 2022 * 4
    earlier = [Trade((2022, i), start, "d", 8_000_000, 80, 12, 4) for i in range(5)]
    base = Trade((2022, 9), start + 2, "d", 20_000_000, 80, 12, 4)
    assert not build_pairs(earlier + [base], {})[0]
    pairs, _ = build_pairs(earlier + [base], {("d", start): 0})
    assert len(pairs) == 1 and pairs[0].features[-1] == 0


def test_error_is_in_krw_not_per_square_meter():
    assert key_for(Trade((2022, 1), 2022 * 4, "d", 1, 83, 9, 0)) == ("d", 1, 0)
    assert evaluate([100, 300], [80, 330])["mae_krw"] == 25
