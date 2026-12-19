"""Opt-in PostgreSQL/PostGIS test. Never run on the ordinary development database."""

import os
from collections.abc import Iterator
from pathlib import Path
from typing import LiteralString, cast

import psycopg
import pytest
from fastapi.testclient import TestClient
from loconomy_api.app import create_app
from loconomy_api.settings import Settings
from psycopg.sql import SQL

DSN = os.environ.get("LOCONOMY_OBSERVATION_FIXTURE_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="requires a disposable observation fixture DB")
FIXTURE = Path(__file__).with_name("observation-fixture.sql")
MAP = "/api/v1/map/metrics"
DETAIL = "/api/v1/subjects/ADMIN_DONG/2"
PARAMS = {
    "period": "2023Q2",
    "level": "ADMIN_DONG",
    "metric": "transaction_count",
    "property_type": "APARTMENT",
}


@pytest.fixture
def db() -> Iterator[psycopg.Connection]:
    assert DSN
    with psycopg.connect(DSN) as conn:
        assert conn.info.dbname == "loconomy_observation_fixture"
        assert conn.execute("SELECT count(*) FROM metadata.dataset_version").fetchone() == (0,)
        # A fixed, repository-owned synthetic fixture, never caller-supplied SQL.
        conn.execute(SQL(cast(LiteralString, FIXTURE.read_text(encoding="utf-8"))))
        conn.commit()
        yield conn


def test_active_mart_version_and_public_visibility(db: psycopg.Connection) -> None:
    settings = Settings()
    assert settings.db_user == "loconomy_web" and settings.db_name == db.info.dbname
    with TestClient(create_app(settings)) as client:
        reply = client.get(MAP, params=PARAMS)
        assert reply.status_code == 200, reply.text
        assert reply.headers["cache-control"] == "no-store"
        body = reply.json()
        assert body["boundary_version"] == "fixture-b1"
        assert [
            (e["subject_id"], e["feature_id"], e["metric"]["value"], e["metric"]["value_status"])
            for e in body["entries"]
        ] == [
            ("2", "fixture-dong-2", "0", "DERIVED"),
            ("3", "fixture-dong-3", None, "MISSING"),
        ]
        assert body["entries"][1]["metric"]["missing_reason"] == "COLLECTION_FAILED"
        ctx = body["context"]
        detail = client.get(DETAIL, params={"period": "2023Q2", "view": "summary", "context": ctx})
        assert detail.status_code == 200, detail.text
        assert detail.json()["series"] == []
        assert detail.json()["metrics"] == [body["entries"][0]["metric"]]
        history = client.get(DETAIL, params={"period": "2023Q2", "from_period": "2023Q1"}).json()
        assert [(x["period"], x["value"], x["value_status"]) for x in history["series"]] == [
            ("2023Q1", None, "MISSING"),
            ("2023Q2", "0", "DERIVED"),
        ]
        assert (
            client.get(DETAIL.replace("/2", "/920"), params={"period": "2023Q2"}).status_code == 404
        )
        assert client.get(MAP, params=PARAMS | {"boundary_version": "future"}).status_code == 404
        assert (
            client.get(MAP, params=PARAMS | {"boundary_version": "fixture-c1"}).status_code == 409
        )
        assert client.get(MAP, params=PARAMS | {"spatial_basis": "HARMONIZED"}).status_code == 409
        assert client.get(MAP, params=PARAMS | {"period": "2023Q3"}).status_code == 503
        assets = client.get("/api/v1/map/boundary-assets", params={"period": "2023Q2"}).json()
        assert assets["items"] == [
            {
                "boundary_version": "fixture-b1",
                "spatial_basis": "HISTORICAL",
                "level": "ADMIN_DONG",
                "href": "/boundaries/fixture-b1/admin-dong.geojson",
            }
        ]

        commerce = {
            "period": "2023Q2",
            "level": "COMMERCIAL_DISTRICT",
            "metric": "estimated_sales_krw",
            "industry_code": "CS100001",
        }
        commercial = client.get(MAP, params=commerce)
        assert commercial.status_code == 200, commercial.text
        assert commercial.json()["entries"][0]["metric"]["value"] == "9007199254740993"
        assert "property_type" not in commercial.json()["entries"][0]["metric"]
        assert client.get(MAP, params=commerce | {"industry_code": "CS200028"}).status_code == 503
        shp = "/api/v1/map/objects"
        view = {
            "bbox": "126,37,127,38",
            "zoom": 10,
            "layer": "COMMERCIAL_DISTRICT",
            "boundary_version": "fixture-c1",
        }
        points = client.get(shp, params=view)
        assert points.status_code == 200, points.text
        feature = points.json()["features"][0]
        assert feature["id"] == feature["properties"]["feature_id"] == "fixture-shop-1"
        assert feature["geometry"]["coordinates"] == [126.5, 37.5]
        assert client.get(shp, params=view | {"bbox": "-20,0,-10,10"}).json()["features"] == []
        assert client.get(shp, params=view | {"bbox": "127,37,126,38"}).status_code == 422
        assert client.get(shp, params=view | {"bbox": "NaN,37,126,38"}).status_code == 422

        withheld = client.get(
            "/api/v1/commercial-districts/1/decline-forecasts",
            params={"period": "2023Q2", "industry_scope": "ALL", "horizon": 2},
        )
        assert withheld.status_code == 200
        assert withheld.json()["items"] == [
            {
                "origin_period": "2023Q2",
                "target_period": "2023Q4",
                "horizon": 2,
                "task": "ML-03",
                "industry_scope": "ALL",
                "publication_status": "WITHHELD",
                "reason": "MODEL_NOT_APPROVED",
            }
        ]
        sale = client.get(DETAIL + "/sales", params={"period": "2023Q2"}).json()
        assert (sale["availability"], sale["items"]) == ("WITHHELD", [])

        # An asset losing eligibility must stop coloring the map, not suppress verified detail values.
        db.execute("DELETE FROM analytics.region_display_asset WHERE dataset_version_id=1")
        db.commit()
        assert client.get(MAP, params=PARAMS).status_code == 503
        independent_detail = client.get(DETAIL, params={"period": "2023Q2"})
        assert independent_detail.json()["metrics"][0]["value"] == "0"
        db.execute(
            "INSERT INTO analytics.region_display_asset(dataset_version_id,region_type,href,validation_ref) "
            "VALUES (1,'ADMIN_DONG','/boundaries/fixture-b1/admin-dong.geojson','fixture:asset')"
        )
        db.commit()
        assert client.get(MAP, params=PARAMS).status_code == 200
        # The marker's own release authorizes its display, never the active metrics release alone.
        db.execute(
            "UPDATE metadata.publication SET publication_status='WITHDRAWN',ended_at=now() "
            "WHERE publication_scope_code='OBSERVED:MAP_OBJECTS:COMMERCIAL_DISTRICT:SEOUL:API'"
        )
        db.commit()
        assert client.get(shp, params=view).status_code == 503

        db.execute(
            "UPDATE metadata.source_snapshot SET availability_basis='ASSUMED' WHERE source_snapshot_id=2"
        )
        db.commit()
        assert client.get(MAP, params=PARAMS).status_code == 503
        assert client.get(DETAIL, params={"period": "2023Q2", "context": ctx}).status_code == 409
        db.execute(
            "UPDATE metadata.source_snapshot SET availability_basis='VERIFIED' WHERE source_snapshot_id=2"
        )
        db.commit()
        assert client.get(MAP, params=PARAMS).status_code == 200
        db.execute(
            "UPDATE analytics.observed_spatial_context SET period_status='PARTIAL' WHERE dataset_version_id=4"
        )
        db.commit()
        assert client.get(MAP, params=PARAMS).status_code == 503
        db.execute(
            "UPDATE analytics.observed_spatial_context SET period_status='COMPLETE' WHERE dataset_version_id=4"
        )
        db.commit()
        assert client.get(MAP, params=PARAMS).status_code == 200
        db.execute(
            "UPDATE metadata.publication SET publication_status='WITHDRAWN',ended_at=now() "
            "WHERE publication_scope_code LIKE 'OBSERVED:TRANSACTION_COUNT:%'"
        )
        db.commit()
        assert client.get(MAP, params=PARAMS).status_code == 503

    assert db.execute("""
      SELECT has_table_privilege('loconomy_web','public.published_observation_metrics','SELECT'),
             has_table_privilege('loconomy_web','public.published_observation_metrics','INSERT'),
             has_table_privilege('loconomy_web','analytics.residential_quarterly','SELECT'),
             has_table_privilege('loconomy_web','core.sale_transaction','SELECT')
    """).fetchone() == (True, False, False, False)
