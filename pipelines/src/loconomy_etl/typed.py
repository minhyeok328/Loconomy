"""Persist the M01 subset without publishing or resolving unidentified spaces."""

import json
import os
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from .contracts import INDUSTRIES
from .load import rows
from .normalize import SALE_COLUMNS, STORE_COLUMNS, flag
from .run import dump
from .source_index import hash_file, quarter_bounds

SOURCE_FACT = {
    "R-APT": "sale_transaction",
    "C-SALES-DONG": "admin_sales_fact",
    "C-STORES-DONG": "admin_store_fact",
    "C-SALES-AREA": "district_sales_fact",
    "C-STORES-AREA": "district_store_fact",
}


def copy_rows(cur, schema, table, columns, batch) -> None:
    stmt = sql.SQL("COPY {}.{} ({}) FROM STDIN").format(
        sql.Identifier(schema), sql.Identifier(table), sql.SQL(",").join(map(sql.Identifier, columns))
    )
    with cur.copy(stmt) as writer:
        for row in batch:
            writer.write_row(row)


def load_typed(manifest_path: Path, identities_path: Path | None = None) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("quality_status") != "VALIDATED_SELECTED_INPUTS_ONLY" or manifest["track"] != "B":
        raise ValueError("typed load requires a verified Track B selection; research only is excluded")
    digest = hash_file(manifest_path)
    run_uri = f"manifest:sha256:{digest}"
    version = manifest["dataset_version"]
    batch_id = uuid5(NAMESPACE_URL, "loconomy:m01:" + version)
    if identities_path is not None:
        identities = json.loads(identities_path.read_text(encoding="utf-8"))
        if not manifest["mapping_sha256"] or identities.get("mapping_sha256") != manifest["mapping_sha256"]:
            raise ValueError("registered dimensions do not match the sealed mapping")
    else:
        identities = {}
    home = manifest_path.parent
    files = manifest["outputs"]
    residential = list(rows(home / "residential-quarterly.jsonl", files["residential-quarterly.jsonl"]))
    commercial = list(rows(home / "commercial-quarterly.jsonl", files["commercial-quarterly.jsonl"]))
    if (residential or commercial) and not identities:
        raise ValueError("matched Mart rows require explicit registered dimension IDs")
    sources = {(s["source"], s["sha256"]): s for s in manifest["sources"]}
    obs = {key: [] for key in sources}
    for row in rows(home / "source-observations.jsonl", files["source-observations.jsonl"]):
        obs[row["source"], row["source_sha256"]].append(row)

    with closing(psycopg.connect(os.environ["LOCONOMY_ETL_DSN"], connect_timeout=5)) as conn:
        with conn.transaction(), conn.cursor() as cur:
            db = cur.execute("SELECT current_database()").fetchone()
            if db is None or db[0] not in {"loconomy", "loconomy_etl_validation"}:
                raise ValueError("use the designated service or test database")
            cur.execute("SELECT pg_advisory_xact_lock(hashtext('loconomy.m01.typed'))")
            cur.execute("SELECT PostGIS_Version()")
            cur.execute(
                """INSERT INTO metadata.etl_run
                (etl_run_id,pipeline_code,pipeline_version,run_status,started_at,finished_at,
                 manifest_uri) VALUES (%s,'M01_ETL',%s,'SUCCEEDED',clock_timestamp(),
                 clock_timestamp(),%s) ON CONFLICT (etl_run_id) DO NOTHING""",
                (batch_id, manifest["transform_sha256"], run_uri),
            )
            created = cur.rowcount == 1
            prior = cur.execute(
                "SELECT manifest_uri FROM metadata.etl_run WHERE etl_run_id=%s", (batch_id,)
            ).fetchone()
            if prior is None or prior[0] != run_uri:
                raise ValueError("existing immutable run has a different manifest")

            def single(stmt, args):
                found = cur.execute(stmt, args).fetchone()
                if found is None:
                    raise ValueError("required reference was not found")
                return found[0]

            def period(code):
                lo, hi = quarter_bounds(code)
                cur.execute("""INSERT INTO core.period(period_type,start_date,end_date_exclusive)
                    VALUES ('QUARTER',%s,%s) ON CONFLICT DO NOTHING""", (lo, hi))
                return single("""SELECT period_id FROM core.period WHERE period_type='QUARTER'
                    AND start_date=%s AND end_date_exclusive=%s""", (lo, hi))

            def dataset(kind, version_key, layer, n):
                cur.execute("""INSERT INTO metadata.dataset_version
                  (dataset_code,version,layer,schema_version,transform_version,manifest_uri,
                  manifest_hash,row_count,etl_run_id) VALUES (%s,%s,%s,'m01-typed-v1',%s,%s,%s,%s,%s)
                  ON CONFLICT (dataset_code,version) DO NOTHING""",
                  (kind, version_key, layer, manifest["transform_sha256"], run_uri, digest, n, batch_id))
                record = cur.execute("""SELECT dataset_version_id,manifest_hash,row_count
                    FROM metadata.dataset_version WHERE dataset_code=%s AND version=%s""",
                    (kind, version_key)).fetchone()
                if record is None or record[1:] != (digest,n):
                    raise ValueError("typed dataset metadata differs")
                return record[0]

            registered_ids: dict[tuple[str, str], int] = {}

            def registered(kind, code):
                if (kind, code) in registered_ids:
                    return registered_ids[kind, code]
                if kind == "AREA":
                    k = identities.get("district", {}).get(code)
                    stmt = "SELECT commercial_district_id FROM core.commercial_district WHERE commercial_district_id=%s"
                else:
                    k = identities.get("region", {}).get(code)
                    stmt = "SELECT region_id FROM core.region WHERE region_id=%s AND region_type='ADMIN_DONG'"
                registered_ids[kind, code] = single(stmt, (k,))
                return registered_ids[kind, code]

            def check_count(schema, table, ident, expected):
                stmt = sql.SQL("SELECT count(*) FROM {}.{} WHERE dataset_version_id=%s").format(
                    sql.Identifier(schema), sql.Identifier(table))
                count = single(stmt, (ident,))
                if count != expected:
                    raise ValueError("typed database count differs from the sealed bundle")

            for k,v in INDUSTRIES.items():
                cur.execute("""INSERT INTO core.industry(industry_code,industry_name)
                    VALUES (%s,%s) ON CONFLICT DO NOTHING""", (k,v))
            industries = dict(cur.execute("SELECT industry_code,industry_id FROM core.industry").fetchall())
            cur.execute("""INSERT INTO core.property_type(property_type_code,property_type_name)
                VALUES ('APARTMENT','아파트') ON CONFLICT DO NOTHING""")
            apt = single("SELECT property_type_id FROM core.property_type WHERE property_type_code='APARTMENT'", ())
            periods = {q: period(q) for q in sorted(
                {r["quarter"] for vals in obs.values() for r in vals if "spatial_grain" in r}
                | {r["quarter"] for r in residential + commercial}
            )}
            for r in commercial:
                registered(r["spatial_grain"], r["space_code"])
            for r in residential:
                registered("DONG", r["region_code"])
            for vals in obs.values():
                for r in vals:
                    if r.get("spatial_grain") and r["verified_space_code"] is not None:
                        registered(r["spatial_grain"], r["verified_space_code"])
            versions = []
            counts = {}
            for (source, digest_src), s in sources.items():
                cur.execute("""INSERT INTO metadata.data_source(source_code,source_name,provider_name)
                    VALUES (%s,%s,%s) ON CONFLICT DO NOTHING""",
                    (source,source,"MOLIT" if source=="R-APT" else "Seoul Open Data"))
                sid = single("SELECT data_source_id FROM metadata.data_source WHERE source_code=%s", (source,))
                scope = dump(s["scope"])
                cur.execute("""INSERT INTO metadata.source_snapshot
                    (data_source_id,scope_key,artifact_uri,content_hash,completeness,
                     collected_at,available_at,availability_basis,availability_evidence_type,
                     availability_evidence_ref,revision_order) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                     ON CONFLICT (data_source_id,scope_key,content_hash,collected_at) DO NOTHING""",
                    (sid,scope,f"source:sha256:{digest_src}",digest_src,s["completeness"],s["collected_at"],
                     s["available_at"],s["availability_basis"],s["evidence_type"],s["evidence_ref"],
                     s["revision_order"]))
                snapshot_id = single("""SELECT source_snapshot_id FROM metadata.source_snapshot
                    WHERE data_source_id=%s AND scope_key=%s AND content_hash=%s AND collected_at=%s""",
                    (sid,scope,digest_src,s["collected_at"]))
                batch = obs[source,digest_src]
                key = sha256(dump((version,source,s["scope"],digest_src)).encode()).hexdigest()
                vid = dataset(source,key,"CORE",len(batch))
                versions.append(vid)
                cur.execute("""INSERT INTO metadata.dataset_lineage
                    (output_dataset_version_id,input_source_snapshot_id,dependency_role)
                    VALUES (%s,%s,'SELECTED_SOURCE') ON CONFLICT DO NOTHING""", (vid,snapshot_id))
                table = SOURCE_FACT[source]
                if created and source=="R-APT":
                    fields = ("source_record_key","raw_region_code","raw_address","raw_property_name",
                              "contract_date","sale_price_krw","exclusive_area_m2","floor","construction_year",
                              "transaction_status","cancellation_date","cancellation_evidence_ref")
                    copy_rows(cur, "core", table, ("dataset_version_id","property_type_id",*fields), (
                        (vid,apt,*(r[f] for f in fields)) for r in batch
                    ))
                elif created:
                    geography = "raw_district_code" if "AREA" in source else "raw_region_code"
                    ref = "commercial_district_id" if "AREA" in source else "region_id"
                    metrics = SALE_COLUMNS if "SALES" in source else STORE_COLUMNS
                    copy_rows(cur, "core", table, (
                        "dataset_version_id","source_record_key","period_id",geography,ref,
                        "raw_industry_code","industry_id","extra_dimension_key",*metrics,"metric_status"), (
                        (vid,r["source_record_key"],periods[r["quarter"]],r["raw_space_code"],
                         registered(r["spatial_grain"],r["verified_space_code"])
                         if r["verified_space_code"] is not None else None,
                         r["industry_code"],industries[r["industry_code"]],r["extra_dimension_key"],
                         *(r[f] for f in metrics),Jsonb(r["metric_status"])) for r in batch
                    ))
                check_count("core",table,vid,len(batch))
                counts[table] = counts.get(table,0) + len(batch)
            for table,batch in {
                "residential_quarterly":residential,
                "admin_commercial_quarterly":[r for r in commercial if r["spatial_grain"]=="DONG"],
                "district_commercial_quarterly":[r for r in commercial if r["spatial_grain"]=="AREA"],
            }.items():
                kind = "AREA" if table.startswith("district") else "DONG"
                column = "commercial_district_id" if kind=="AREA" else "region_id"
                is_res = table=="residential_quarterly"
                if not batch:
                    counts[table] = 0
                    continue
                vid = dataset(table,version,"ANALYTICS",len(batch))
                for origin in versions:
                    cur.execute("""INSERT INTO metadata.dataset_lineage
                        (output_dataset_version_id,input_dataset_version_id,dependency_role)
                        VALUES (%s,%s,'INPUT_CORE') ON CONFLICT DO NOTHING""", (vid,origin))
                fields = (("transaction_count","sample_count","total_sale_price_krw","median_price_krw",
                           "mean_price_krw","median_price_per_m2_krw","mean_price_per_m2_krw")
                          if is_res else (*SALE_COLUMNS,*STORE_COLUMNS,"opening_rate","closing_rate"))
                temporal = (("price_qoq","price_yoy","count_qoq","count_yoy") if is_res
                            else ("sales_qoq","sales_yoy","store_qoq","store_yoy"))
                if created:
                    copy_rows(cur,"analytics",table,("dataset_version_id","period_id",column,
                        "property_type_id" if is_res else "industry_id",*fields,*temporal,"metric_status"), (
                        (vid,periods[r["quarter"]],
                         registered(kind,r["region_code" if is_res else "space_code"]),
                         apt if is_res else industries[r["industry_code"]],*(r[f] for f in fields),
                         *(None for _ in temporal),Jsonb({**r["metric_status"],
                            **{f:flag(None,reason="INSUFFICIENT_INPUT") for f in temporal}})) for r in batch
                    ))
                check_count("analytics",table,vid,len(batch))
                counts[table] = len(batch)
    return {"version":version,"created":created,"rows":counts}
