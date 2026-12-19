"""Real regional dictionary search; all writes are confined to a new, dedicated fixture DB."""

import os
from collections.abc import Iterator
from typing import LiteralString

import psycopg
import pytest
from fastapi.testclient import TestClient
from loconomy_api.app import create_app
from loconomy_api.settings import Settings

DSN = os.environ.get("LOCONOMY_REGION_FIXTURE_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="requires a disposable region fixture DB")
URL = "/api/v1/regions/search"
Q = {"q": "모형", "period": "2023Q2"}


def load(conn: psycopg.Connection, sql: LiteralString) -> None:
    conn.execute(sql)
    conn.commit()


@pytest.fixture
def database() -> Iterator[psycopg.Connection]:
    assert DSN
    with psycopg.connect(DSN) as conn:
        assert conn.info.dbname == "loconomy_region_fixture"
        # A dedicated name alone does not prove it is a fresh test database.
        assert conn.execute("""
            SELECT NOT EXISTS (SELECT FROM core.region UNION ALL SELECT FROM core.period
                UNION ALL SELECT FROM metadata.data_source UNION ALL SELECT FROM metadata.etl_run
                UNION ALL SELECT FROM metadata.publication)
        """).fetchone() == (True,)
        load(
            conn,
            """
          INSERT INTO metadata.data_source(source_code,source_name,provider_name)
          VALUES ('fixture','fixture','fixture');
          INSERT INTO metadata.source_snapshot(data_source_id,scope_key,artifact_uri,content_hash,
                completeness,collected_at,available_at,availability_basis,
                availability_evidence_type,availability_evidence_ref)
          VALUES (1,'fixture','fixture:file',repeat('a',64),'COMPLETE',now(),now(),
                  'VERIFIED','COLLECTION_SNAPSHOT','fixture:record');
          INSERT INTO metadata.etl_run(etl_run_id,pipeline_code,pipeline_version,run_status,manifest_uri)
          VALUES ('00000000-0000-0000-0000-000000000001','fixture','v1','SUCCEEDED','fixture:run');
          INSERT INTO metadata.dataset_version(dataset_code,version,layer,schema_version,
               transform_version,manifest_uri,manifest_hash,row_count,etl_run_id)
          SELECT code,v,layer,'s','t','fixture:version',repeat('a',64),n,
                 '00000000-0000-0000-0000-000000000001'::uuid
          FROM (VALUES ('region_boundary','bounds-1','CORE',2),('region_search','search-1',
                'ANALYTICS',3),('region_boundary','bounds-0','CORE',1)) d(code,v,layer,n);
          INSERT INTO metadata.dataset_lineage(output_dataset_version_id,input_source_snapshot_id,dependency_role)
          VALUES (1,1,'SOURCE'), (3,1,'SOURCE');
          INSERT INTO metadata.dataset_lineage(output_dataset_version_id,input_dataset_version_id,dependency_role)
          VALUES (2,1,'REGION_BOUNDARY'), (2,3,'REGION_BOUNDARY');
          INSERT INTO core.region(region_type,region_name)
          VALUES ('DISTRICT','모형구'),('ADMIN_DONG','모형동'),('LEGAL_DONG','공개하면 안 됨');
          INSERT INTO core.period(period_type,start_date,end_date_exclusive)
          VALUES ('QUARTER','2023-04-01','2023-07-01'),('QUARTER','2022-04-01','2022-07-01');
        """,
        )
        yield conn


def test_region_search_publication_lifecycle(database: psycopg.Connection) -> None:
    """HTTP through real web role: no fixture reader, mock geometry or schema grants."""
    c = database
    settings = Settings()
    assert settings.db_user == "loconomy_web" and settings.db_name == c.info.dbname
    with TestClient(create_app(settings)) as client:

        def request(**params: str):
            return client.get(URL, params={**Q, **params})

        def blocked() -> None:
            result = request()
            assert result.status_code == 503, result.text
            assert result.json()["code"] == "SERVICE_UNAVAILABLE"
            assert "items" not in result.json()

        blocked()
        load(
            c,
            """
          INSERT INTO core.region_boundary(dataset_version_id,region_id,valid_from,valid_to,
                  geom,source_crs,geometry_status,validation_ref) VALUES
          (1,1,'2023-04-01','2023-07-01',ST_Multi(ST_GeomFromText(
          'POLYGON((126 37,127 37,127 38,126 38,126 37))',4326)),'EPSG:4326','VALID','fixture:ok'),
          (1,2,'2023-04-01','2023-07-01',NULL,NULL,'MISSING',NULL),
          (3,1,'2022-04-01','2022-07-01',NULL,NULL,'MISSING',NULL);
          INSERT INTO analytics.region_search_entry(dataset_version_id,period_id,boundary_id,display_name)
          VALUES (2,1,1,'모형구'),(2,1,2,'모형동'),(2,2,3,'지난모형구');
          INSERT INTO metadata.quality_report(etl_run_id,dataset_version_id,quality_rule_version,
              gate_status,report_uri,checked_at)
          SELECT etl_run_id,dataset_version_id,'fixture-v1','PASS','fixture:checks',now()
          FROM metadata.dataset_version;
        """,
        )
        blocked()  # verified inputs alone are not permission to publish
        load(
            c,
            """
          INSERT INTO metadata.publication(publication_scope_code,publication_kind,dataset_version_id,
               publication_status,publication_policy_version,effective_at,decision_reason)
          VALUES ('OBSERVED:REGION_SEARCH:SEOUL:API','OBSERVED',2,'PUBLISHED','fixture',now(),'fixture');
        """,
        )
        result = request()
        assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
        assert result.json() == {
            "boundary_version": "bounds-1",
            "next_cursor": None,
            "items": [
                {
                    "kind": "DISTRICT",
                    "subject_id": "1",
                    "name": "모형구",
                    "district_name": None,
                    "position": [126.5, 37.5],
                    "feature_id": None,
                },
                {
                    "kind": "ADMIN_DONG",
                    "subject_id": "2",
                    "name": "모형동",
                    "district_name": None,
                    "position": None,
                    "feature_id": None,
                },
            ],
        }
        assert request(period="2022Q2").json()["items"][0]["name"] == "지난모형구"
        assert request(q="없는이름").json()["items"] == []
        assert request(period="2023Q3").status_code == 503
        assert request(boundary_version="bounds-0").status_code == 409
        assert request(boundary_version="unknown").status_code == 404
        cursor = request(limit="1").json()["next_cursor"]
        load(c, "UPDATE metadata.publication SET publication_status='WITHDRAWN',ended_at=now();")
        blocked()
        load(
            c,
            """
          INSERT INTO metadata.publication(publication_scope_code,publication_kind,dataset_version_id,
             publication_status,publication_policy_version,effective_at,decision_reason)
          VALUES ('OBSERVED:REGION_SEARCH:SEOUL:API','OBSERVED',2,'PUBLISHED','fixture',now(),'again');
        """,
        )
        assert request(cursor=cursor, limit="1").json()["code"] == "CONTEXT_STALE"
        checks: tuple[tuple[LiteralString, LiteralString], ...] = (
            (
                "UPDATE metadata.source_snapshot SET content_hash=' '",
                "UPDATE metadata.source_snapshot SET content_hash=repeat('a',64)",
            ),
            (
                "UPDATE metadata.dataset_version SET manifest_uri='' WHERE dataset_version_id=2",
                "UPDATE metadata.dataset_version SET manifest_uri='fixture:version' WHERE dataset_version_id=2",
            ),
            (
                "UPDATE metadata.source_snapshot SET completeness='PARTIAL'",
                "UPDATE metadata.source_snapshot SET completeness='COMPLETE'",
            ),
            (
                "UPDATE metadata.source_snapshot SET availability_evidence_ref=NULL",
                "UPDATE metadata.source_snapshot SET availability_evidence_ref='fixture:record'",
            ),
            (
                "UPDATE metadata.publication SET publication_scope_code='unrelated' WHERE ended_at IS NULL",
                "UPDATE metadata.publication SET publication_scope_code='OBSERVED:REGION_SEARCH:SEOUL:API' WHERE ended_at IS NULL",
            ),
            (
                "UPDATE metadata.source_snapshot SET availability_basis='ASSUMED'",
                "UPDATE metadata.source_snapshot SET availability_basis='VERIFIED'",
            ),
            (
                "UPDATE metadata.quality_report SET gate_status='PENDING' WHERE dataset_version_id=1",
                "UPDATE metadata.quality_report SET gate_status='PASS' WHERE dataset_version_id=1",
            ),
            (
                "UPDATE core.region_boundary SET valid_to='2023-06-30' WHERE boundary_id=1",
                "UPDATE core.region_boundary SET valid_to='2023-07-01' WHERE boundary_id=1",
            ),
            (
                "UPDATE core.region_boundary SET valid_from=NULL WHERE boundary_id=2",
                "UPDATE core.region_boundary SET valid_from='2023-04-01' WHERE boundary_id=2",
            ),
            (
                "UPDATE metadata.dataset_version SET row_count=4 WHERE dataset_version_id=2",
                "UPDATE metadata.dataset_version SET row_count=3 WHERE dataset_version_id=2",
            ),
            (
                "UPDATE metadata.publication SET effective_at=now()+interval '1 year' WHERE ended_at IS NULL",
                "UPDATE metadata.publication SET effective_at=now() WHERE ended_at IS NULL",
            ),
            (
                "UPDATE analytics.region_search_entry SET boundary_id=3 WHERE period_id=1 AND boundary_id=1",
                "UPDATE analytics.region_search_entry SET boundary_id=1 WHERE period_id=1 AND boundary_id=3",
            ),
        )
        for change, restore in checks:
            load(c, change)
            blocked()
            load(c, restore)
            assert request().status_code == 200
        assert c.execute("""
          SELECT has_table_privilege('loconomy_web','public.published_region_search','SELECT'),
          has_table_privilege('loconomy_web','public.published_region_search','INSERT'),
          has_table_privilege('loconomy_web','metadata.source_snapshot','SELECT'),
          has_table_privilege('loconomy_web','core.region_boundary','SELECT')
        """).fetchone() == (True, False, False, False)

        load(
            c,
            """UPDATE core.region_boundary SET geom=ST_Multi(ST_GeomFromText(
             'POLYGON((0 0,4 0,4 1,1 1,1 4,0 4,0 0))',4326)) WHERE boundary_id=1""",
        )
        lon, lat = request().json()["items"][0]["position"]
        assert c.execute(
            "SELECT ST_Covers(geom,ST_SetSRID(ST_Point(%s,%s),4326)), "
            "ST_Covers(geom,ST_Centroid(geom)) FROM core.region_boundary WHERE boundary_id=1",
            (lon, lat),
        ).fetchone() == (True, False)
        with pytest.raises(psycopg.errors.CheckViolation), c.transaction():
            c.execute("UPDATE core.region_boundary SET validation_ref=NULL WHERE boundary_id=1")
