"""Synthetic fixtures; no data providers or local files required."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from loconomy_etl.contracts import Scope, Snapshot, select_snapshots
from loconomy_etl.eda import label_signals
from loconomy_etl.normalize import commercial, transaction
from loconomy_etl.transform import commercial_mart, residential_mart


def when(month: int) -> datetime:
    return datetime(2026, month, 1, tzinfo=UTC)


def scope(source: str) -> Scope:
    return Scope(source, "SEOUL", date(2025, 1, 1), date(2026, 1, 1))


def snapshot(which, marker, month, complete="COMPLETE", basis="VERIFIED"):
    return Snapshot(
        which, marker * 64, complete, when(month), basis, "VERIFIED_ARCHIVE",
        "fixture archive", when(month) if basis == "VERIFIED" else None,
        None if basis == "VERIFIED" else when(month),
    )


def test_pit_selects_one_complete_version_without_future_leakage():
    sales = scope("C-SALES-AREA")
    v1 = snapshot(sales, "1", 3)
    v2 = snapshot(sales, "2", 5)
    partial = snapshot(sales, "3", 4, "PARTIAL")
    assert select_snapshots([v1, partial, v2], as_of=when(4), track="B")[0] == [v1]
    assert select_snapshots([v1, partial, v2], as_of=when(6), track="B")[0] == [v2]
    assumed = snapshot(sales, "4", 2, basis="ASSUMED")
    assert select_snapshots([assumed], as_of=when(4), track="B")[0] == []
    assert select_snapshots([assumed], as_of=when(4), track="A")[0] == [assumed]
    ambiguous = snapshot(sales, "5", 3)
    assert select_snapshots([v1, ambiguous], as_of=when(4), track="B")[0] == []


def test_sales_join_separates_industry_and_missing_from_zero():
    base = {"STDR_YYQU_CD": "20254", "TRDAR_CD": "3110008"}
    coffee = {**base, "SVC_INDUTY_CD": "CS100010"}
    hair = {**base, "SVC_INDUTY_CD": "CS200028"}
    sale = commercial({**coffee, "THSMON_SELNG_AMT": "0"}, "C-SALES-AREA", 1)
    shop1 = commercial({**coffee, "STOR_CO": "1", "SIMILR_INDUTY_STOR_CO": "4",
                        "OPBIZ_STOR_CO": "1"}, "C-STORES-AREA", 1)
    shop2 = commercial({**hair, "STOR_CO": "3"}, "C-STORES-AREA", 2)
    assert sale is not None and shop1 is not None and shop2 is not None
    rows = commercial_mart([sale, shop1, shop2])
    assert len(rows) == 2
    assert rows[0]["estimated_sales_krw"] == 0
    assert rows[0]["opening_rate"] == Decimal("0.25")
    assert rows[1]["estimated_sales_krw"] is None
    assert rows[1]["metric_status"]["estimated_sales_krw"]["reason"] == "UNKNOWN"
    with pytest.raises(ValueError, match="duplicate"):
        commercial_mart([sale, sale, shop1])


def test_same_price_contracts_preserved_and_history_mapping_not_guessed():
    row = {"계약년월": "202501", "계약일": "1", "거래금액(만원)": "10,000",
           "전용면적(㎡)": "50", "시군구": "서울특별시 성동구 성수동1가",
           "해제사유발생일": ""}
    a = transaction(row, 1)
    b = transaction(row, 2)
    cancelled = transaction({**row, "해제사유발생일": "20250104"}, 3)
    results, report = residential_mart(
        [a, b, cancelled],
        mappings={a["source_record_key"]: "D001", b["source_record_key"]: "D001"},
    )
    assert results[0]["transaction_count"] == 2
    assert results[0]["total_sale_price_krw"] == 200_000_000
    assert results[0]["median_price_per_m2_krw"] == 2_000_000
    assert report["cancelled"] == 1
    assert report["active_krw"] == report["mapped_krw"] == 200_000_000
    assert residential_mart([a, b], mappings={})[1]["unmapped"] == 2


def test_default_label_excludes_partial_observations():
    assert label_signals(None, Decimal("-0.06"), 3, 2) == {
        "signals": [None, True, True],
        "candidate_event": True,
        "default_eligible": False,
        "default_label": None,
    }

def test_reported_rate_is_not_capped_or_substituted():
    row = commercial({"STDR_YYQU_CD": "20254", "TRDAR_CD": "3110008",
                      "SVC_INDUTY_CD": "CS100010", "STOR_CO": "1",
                      "SIMILR_INDUTY_STOR_CO": "4", "CLSBIZ_STOR_CO": "5",
                      "CLSBIZ_RT": "125"}, "C-STORES-AREA", 1)
    assert row is not None
    assert row["reported_closing_rate"] == Decimal("1.25")
    mart = commercial_mart([row])[0]
    assert mart["reported_closing_rate"] == Decimal("1.25")
    assert mart["closing_rate"] is None  # no evidence that the two populations match


def test_run_manifest_is_idempotent_and_hash_checks(tmp_path):
    import json
    from hashlib import sha256

    from loconomy_etl.run import build

    raw = tmp_path / "raw"
    raw.mkdir()
    csv_input = raw / "sales.csv"
    csv_input.write_text(
        "stdr_yyqu_cd,trdar_cd,svc_induty_cd,thsmon_selng_amt,thsmon_selng_co\n"
        "20254,3110008,CS100010,0,0\n",
        encoding="utf-8",
    )
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"inputs": [{
        "source": "C-SALES-AREA", "area": "SEOUL", "start": "2025-10-01",
        "end_exclusive": "2026-01-01", "sha256": sha256(csv_input.read_bytes()).hexdigest(),
        "encoding": "utf-8", "expected_rows": 1, "path": "sales.csv",
        "completeness": "COMPLETE", "availability_basis": "VERIFIED",
        "evidence_type": "COLLECTION_SNAPSHOT", "evidence_ref": "fixture",
        "collected_at": when(3).isoformat(), "available_at": when(3).isoformat(),
    }]}), encoding="utf-8")
    from pathlib import Path
    result = build(index, raw, tmp_path / "processed", as_of=when(3), track="B")
    manifest = Path(result["manifest"])
    before = manifest.read_bytes()
    assert b"\r\n" not in before
    for name in ("source-observations.jsonl", "exploratory-commercial.jsonl", "eda.json"):
        assert b"\r\n" not in manifest.with_name(name).read_bytes()
    assert result == build(index, raw, tmp_path / "processed", as_of=when(3), track="B")
    assert before == manifest.read_bytes()
    assert result["eda"]["historically_mapped_commercial_rows"] == 0
    assert result["eda"]["observational_commercial"][0]["sales_zero"] == 1
    csv_input.write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="hash differs"):
        build(index, raw, tmp_path / "processed", as_of=when(3), track="B")


def test_molit_documented_dash_is_not_a_cancellation():
    row = {"계약년월": "202501", "계약일": "1", "거래금액(만원)": "1",
           "전용면적(㎡)": "20", "시군구": "서울특별시 성동구 성수동1가",
           "해제사유발생일": "-"}
    assert transaction(row, 1)["transaction_status"] == "ACTIVE"


def test_spatial_assignment_requires_one_contemporaneous_boundary(tmp_path):
    import json
    from datetime import timedelta

    from loconomy_etl.mapping import SpatialIndex

    row = {"raw_address": "서울특별시 성동구 성수동1가", "raw_parcel": "685-1",
           "contract_date": "2025-02-01"}
    start = date(2025, 2, 1)
    end = start + timedelta(days=1)
    cutoff = when(3)
    index = tmp_path / "mappings.json"
    match = {"kind": "APT_PARCEL", "address": row["raw_address"], "parcel": "685-1",
             "status": "VERIFIED", "evidence_ref": "fixture-confirmed",
             "boundary_version": "DONG-V1", "valid_from": "2025-01-01",
             "valid_to": "2026-01-01", "available_at": when(2).isoformat(),
             "verified_code": "D001"}
    conflict = {**match, "verified_code": "D002"}
    def check(entries):
        index.write_text(json.dumps({"mapping_version": "V1", "entries": entries}), encoding="utf-8")
        return SpatialIndex(index).assign(row, start, end, cutoff)
    assert check([match]) == ("D001", "VERIFIED")
    assert check([match, conflict]) == (None, "AMBIGUOUS")
    assert check([{**match, "available_at": when(4).isoformat()}]) == (None, "UNVERIFIED")
    assert check([{**match, "valid_from": "2025-12-01"}]) == (None, "UNVERIFIED")
    assert check([{**match, "boundary_version": ""}]) == (None, "UNVERIFIED")
