import json
import os
from collections.abc import Iterable
from contextlib import closing
from hashlib import sha256
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from .source_index import hash_file

# This is an internal validation landing schema, not production core/Marts.
# Do not promote or publish the physically reviewed tables until lineage,
# boundary mappings and approved source definitions have been verified.
DDL = """
CREATE SCHEMA IF NOT EXISTS staging;
CREATE TABLE IF NOT EXISTS staging.m01_validation_run (
    version text PRIMARY KEY CHECK (version ~ '^[0-9a-f]{64}$'),
    manifest_sha256 text NOT NULL CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$'),
    manifest jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS staging.m01_validation_observation (
    version text NOT NULL REFERENCES staging.m01_validation_run (version),
    artifact text NOT NULL CHECK (artifact IN ('source-observations.jsonl',
        'residential-quarterly.jsonl', 'commercial-quarterly.jsonl', 'exploratory-commercial.jsonl')),
    row_key text NOT NULL,
    observation jsonb NOT NULL,
    PRIMARY KEY (version, artifact, row_key)
);
"""


def rows(path: Path, expected: dict) -> Iterable[dict]:
    if hash_file(path) != expected["sha256"]:
        raise ValueError("output differs from the sealed manifest")
    count = 0
    with path.open(encoding="utf-8") as f:
        for line in f:
            count += 1
            yield json.loads(line)
    if count != expected["rows"]:
        raise ValueError("output rows differ from the manifest")


def stage(manifest_path: Path) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["quality_status"] != "VALIDATED_SELECTED_INPUTS_ONLY":
        raise ValueError("stage requires an ETL validation manifest")
    digest = hash_file(manifest_path)
    version = manifest["dataset_version"]
    with closing(psycopg.connect(os.environ["LOCONOMY_ETL_STAGING_DSN"], connect_timeout=5)) as conn:
        with conn.transaction(), conn.cursor() as cur:
            actual_db = cur.execute("SELECT current_database()").fetchone()
            if actual_db is None or actual_db[0] != "loconomy_etl_validation":
                raise ValueError("use the dedicated validation database, never the service database")
            cur.execute("SELECT PostGIS_Version()")
            postgis = cur.fetchone()
            if postgis is None or not postgis[0]:
                raise ValueError("validation database requires PostGIS")
            cur.execute("SELECT pg_advisory_xact_lock(hashtext('staging.m01_validation_run'))")
            cur.execute(DDL)
            cur.execute(
                """INSERT INTO staging.m01_validation_run (version, manifest_sha256, manifest)
                VALUES (%s,%s,%s) ON CONFLICT (version) DO NOTHING RETURNING version""",
                (version, digest, Jsonb(manifest)),
            )
            created = cur.fetchone() is not None
            existing = cur.execute(
                "SELECT manifest_sha256 FROM staging.m01_validation_run WHERE version=%s", (version,)
            ).fetchone()
            if existing is None or existing[0] != digest:
                raise ValueError("immutable dataset version differs from the previously staged manifest")
            counts = {}
            for artifact in (
                "source-observations.jsonl", "residential-quarterly.jsonl",
                "commercial-quarterly.jsonl", "exploratory-commercial.jsonl",
            ):
                expected = manifest["outputs"][artifact]
                actual_rows = rows(manifest_path.parent / artifact, expected)
                if created:
                    with cur.copy(
                        "COPY staging.m01_validation_observation "
                        "(version, artifact, row_key, observation) FROM STDIN"
                    ) as copy:
                        for row in actual_rows:
                            if artifact == "source-observations.jsonl":
                                key = "|".join((row["source"], row["source_record_key"]))
                            else:
                                fields = (("region_code", "quarter", "property_type_code")
                                          if "residential" in artifact else
                                          ("spatial_grain", "space_code", "quarter", "industry_code"))
                                key = json.dumps([row[field] for field in fields], separators=(",", ":"))
                            copy.write_row((version, artifact, sha256(key.encode()).hexdigest(), Jsonb(row)))
                else:
                    for _ in actual_rows:
                        pass
                fetched = cur.execute(
                    """SELECT count(*) FROM staging.m01_validation_observation
                    WHERE version=%s AND artifact=%s""", (version, artifact)
                ).fetchone()
                count = fetched[0] if fetched else 0
                if count != expected["rows"]:
                    raise ValueError("validation database row count differs from manifest")
                counts[artifact] = count
    return {"dataset_version": version, "created": created, "postgis": postgis[0], "rows": counts}
