"""Opt-in actual PostGIS test with a fixture bundle; never uses project data."""
import json
import os
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import psycopg
import pytest
from loconomy_etl.load import stage
from loconomy_etl.run import build
from loconomy_etl.typed import load_typed

pytestmark = pytest.mark.skipif(
    "LOCONOMY_ETL_STAGING_DSN" not in os.environ, reason="requires the dedicated PostGIS fixture DB"
)


def test_load_same_bundle_twice_and_keep_exact_values(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    src = raw / "sales.csv"
    src.write_text(
        "STDR_YYQU_CD,TRDAR_CD,SVC_INDUTY_CD,THSMON_SELNG_AMT,THSMON_SELNG_CO\n"
        "20254,3110008,CS100010,9007199254740993,2\n", encoding="utf-8"
    )
    index = tmp_path / "index.json"
    basis = "2026-03-01T00:00:00+09:00"
    index.write_text(json.dumps({"inputs": [{
        "source": "C-SALES-AREA", "area": "SEOUL", "start": "2025-10-01",
        "end_exclusive": "2026-01-01", "sha256": sha256(src.read_bytes()).hexdigest(),
        "encoding": "utf-8", "expected_rows": 1, "path": src.name,
        "completeness": "COMPLETE", "availability_basis": "VERIFIED",
        "evidence_type": "COLLECTION_SNAPSHOT", "evidence_ref": "synthetic fixture",
        "collected_at": basis, "available_at": basis,
    }]}), encoding="utf-8")
    result = build(index, raw, tmp_path / "out", as_of=datetime.fromisoformat(basis), track="B")
    manifest = Path(result["manifest"])
    assert stage(manifest)["created"]
    assert not stage(manifest)["created"]
    with closing(psycopg.connect(os.environ["LOCONOMY_ETL_STAGING_DSN"])) as conn:
        stored = conn.execute(
            """SELECT observation->>'estimated_sales_krw'
               FROM staging.m01_validation_observation
               WHERE artifact = 'exploratory-commercial.jsonl' AND version=%s""",
            (result["version"],),
        ).fetchall()
    assert stored == [("9007199254740993",)]

    assert load_typed(manifest)["created"]
    assert not load_typed(manifest)["created"]
    with closing(psycopg.connect(os.environ["LOCONOMY_ETL_DSN"])) as conn:
        physical = conn.execute(
            """SELECT estimated_sales_krw, commercial_district_id FROM core.district_sales_fact
               WHERE dataset_version_id IN
                   (SELECT dataset_version_id FROM metadata.dataset_version
                    WHERE etl_run_id = (SELECT etl_run_id FROM metadata.etl_run
                        WHERE manifest_uri = %s))""",
            (f"manifest:sha256:{sha256(manifest.read_bytes()).hexdigest()}",),
        ).fetchall()
        assert physical == [(9007199254740993, None)]
        assert conn.execute("SELECT count(*) FROM analytics.district_commercial_quarterly").fetchone() == (0,)
        with conn.transaction():
            rid_record = conn.execute(
                "INSERT INTO core.commercial_district(district_name) VALUES ('fixture') "
                "RETURNING commercial_district_id"
            ).fetchone()
            assert rid_record is not None
            district_id = rid_record[0]
        conn.commit()
    evidence = tmp_path / "mapping.json"
    evidence.write_text(json.dumps({"mapping_version": "fixture-v1", "entries": [{
        "kind": "AREA", "source_code": "3110008", "verified_code": "FIXTURE-61",
        "status": "VERIFIED", "boundary_version": "B-V1", "evidence_ref": "approved fixture",
        "valid_from": "2025-10-01", "valid_to": "2026-01-01", "available_at": basis,
    }]}), encoding="utf-8")
    admitted = build(index, raw, tmp_path / "out", as_of=datetime.fromisoformat(basis),
                     track="B", mapping=evidence)
    admitted_path = Path(admitted["manifest"])
    with pytest.raises(ValueError, match="registered dimension"):
        load_typed(admitted_path)
    identities = tmp_path / "registered.json"
    identities.write_text(json.dumps({"mapping_sha256": sha256(evidence.read_bytes()).hexdigest(),
                                     "district": {"FIXTURE-61": district_id}}), encoding="utf-8")
    assert load_typed(admitted_path, identities)["rows"]["district_commercial_quarterly"] == 1
    assert not load_typed(admitted_path, identities)["created"]
    with closing(psycopg.connect(os.environ["LOCONOMY_ETL_DSN"])) as conn:
        assert conn.execute(
            """SELECT estimated_sales_krw, commercial_district_id
               FROM analytics.district_commercial_quarterly
               WHERE dataset_version_id IN (SELECT dataset_version_id FROM metadata.dataset_version
               WHERE version=%s AND dataset_code='district_commercial_quarterly')""",
            (admitted["version"],),
        ).fetchall() == [(9007199254740993, district_id)]
