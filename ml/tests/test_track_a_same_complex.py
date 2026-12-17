import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "notebooks"))

from task_009_track_a_avm import Trade  # noqa: E402
from task_009_track_a_same_complex import (  # noqa: E402
    CandidateSale,
    candidate_address,
    match_prices,
)

Q = 2022 * 4


def candidate(i, q, parcel="100-1", name="  Test  단지 ", *, year=2000, area=80, amount=80):
    year_of_sale = q // 4
    row = {
        "raw_address": "서울특별시 가구 나동",
        "raw_parcel": parcel,
        "raw_property_name": name,
    }
    main, _, sub = parcel.replace("산", "").partition("-")
    key, reason = candidate_address(row, {"본번": main, "부번": sub or "0"})
    return CandidateSale(
        Trade((year_of_sale, i), q, "d", amount, area, year_of_sale - year, 4), key, reason
    )


def test_key_is_parcel_exact_and_rejects_uncorroborated_or_missing_fields():
    a = candidate(1, Q).address
    assert a == candidate(2, Q, "0100-01", "test 단지").address
    assert a != candidate(3, Q, "100-2").address
    assert a != candidate(4, Q, "산100-1").address
    assert a != candidate(5, Q, name="test-단지").address
    assert candidate(6, Q, name="-").identity_issue == "missing_candidate_name"
    row = {"raw_address": "서울특별시 가구 나동", "raw_parcel": "1-2", "raw_property_name": "A"}
    assert candidate_address(row, {"본번": "0001", "부번": "0003"}) == (
        None,
        "candidate_parcel_disagrees",
    )


def test_same_name_on_another_lot_and_sale_from_unmatured_quarter_are_not_comparables():
    earlier = [candidate(i, Q) for i in range(5)]
    cross_lot = [candidate(i + 5, Q, "101-1", amount=160) for i in range(8)]
    # Newer-quarter price and conflicting construction year are both unavailable at the origin.
    recent = [candidate(40, Q + 1, amount=8_000, year=2001)]
    target = candidate(50, Q + 2, amount=10_000)
    result = {m.sale.k: m for m in match_prices(earlier + cross_lot + recent + [target])}
    chosen = result[target.trade.k]
    assert chosen.regional == 160
    assert chosen.local == 80 and chosen.local_n == 5
    assert Q in chosen.prior and Q + 1 not in chosen.prior


def test_available_disagreeing_construction_year_excludes_candidate_but_not_region():
    base = [candidate(i, Q) for i in range(5)]
    # Outside the target area band; still valid identity-conflict evidence.
    conflict = candidate(20, Q, year=2001, area=145)
    target = candidate(50, Q + 2)
    result = {m.sale.k: m for m in match_prices(base + [conflict, target])}
    assert result[target.trade.k].reason == "candidate_year_conflict"
    assert result[target.trade.k].local is None
    assert result[target.trade.k].regional == 80


def test_five_prior_matches_and_same_area_age_filters_required():
    starter = [candidate(i, Q) for i in range(4)]
    starter.append(candidate(20, Q, area=97))
    starter.extend([candidate(i + 30, Q, "101", amount=160) for i in range(5)])
    target = candidate(50, Q + 2)
    result = {m.sale.k: m for m in match_prices(starter + [target])}
    assert result[target.trade.k].reason == "candidate_comparables_below_five"
    assert result[target.trade.k].local_n == 4
    assert result[target.trade.k].regional is not None
