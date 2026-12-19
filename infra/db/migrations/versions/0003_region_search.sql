-- No data, release decisions, role changes or model-serving slots are seeded here.
CREATE TABLE core.region_boundary (
    boundary_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    region_id bigint NOT NULL REFERENCES core.region ON DELETE RESTRICT,
    valid_from date, valid_to date, geom geometry(MultiPolygon,4326), source_crs text,
    geometry_status text NOT NULL, validation_ref text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(dataset_version_id,region_id),
    CHECK (valid_from IS NULL OR valid_to IS NULL OR valid_from < valid_to),
    CHECK ((geometry_status IN ('VALID','REPAIRED') AND geom IS NOT NULL AND
           nullif(btrim(validation_ref),'') IS NOT NULL AND nullif(btrim(source_crs),'') IS NOT NULL
           AND NOT ST_IsEmpty(geom) AND ST_IsValid(geom)
           AND ST_CoveredBy(geom,ST_MakeEnvelope(-180,-90,180,90,4326))) OR
           (geometry_status IN ('INVALID','REPAIR_FAILED','MISSING','PENDING') AND geom IS NULL))
);
CREATE TABLE metadata.quality_report (
    quality_report_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    etl_run_id uuid NOT NULL REFERENCES metadata.etl_run ON DELETE RESTRICT,
    dataset_version_id bigint REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    quality_rule_version text NOT NULL CHECK(btrim(quality_rule_version)<>''),
    gate_status text NOT NULL CHECK(gate_status IN ('PASS','FAIL','PENDING')),
    report_uri text NOT NULL CHECK(btrim(report_uri)<>''), checked_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK(gate_status <> 'PASS' OR dataset_version_id IS NOT NULL)
);
-- Only the OBSERVED shape exists in this slice; no prediction tables/FKs yet.
CREATE TABLE metadata.publication (
    publication_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    publication_scope_code text NOT NULL CHECK(btrim(publication_scope_code)<>''),
    publication_kind text NOT NULL CHECK(publication_kind='OBSERVED'),
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    publication_status text NOT NULL, publication_policy_version text NOT NULL
        CHECK(btrim(publication_policy_version)<>''),
    effective_at timestamptz, ended_at timestamptz,
    decision_reason text NOT NULL CHECK(btrim(decision_reason)<>''), created_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((publication_status='PUBLISHED' AND effective_at IS NOT NULL AND ended_at IS NULL) OR
           (publication_status='WITHHELD' AND effective_at IS NULL AND ended_at IS NULL) OR
           (publication_status='WITHDRAWN' AND effective_at IS NOT NULL AND ended_at IS NOT NULL
            AND ended_at>=effective_at))
);
CREATE UNIQUE INDEX uq_publication_active_scope ON metadata.publication(publication_scope_code)
    WHERE publication_status='PUBLISHED' AND ended_at IS NULL;

-- A versioned Mart membership list, not the entire mutable core.region table.
-- Names are frozen at materialization. No parent/asset identifier is guessed.
CREATE TABLE analytics.region_search_entry (
    region_search_entry_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    period_id bigint NOT NULL REFERENCES core.period ON DELETE RESTRICT,
    boundary_id bigint NOT NULL REFERENCES core.region_boundary ON DELETE RESTRICT,
    display_name text NOT NULL CHECK (btrim(display_name)<>''),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(dataset_version_id,period_id,boundary_id)
);

CREATE VIEW public.published_region_search WITH (security_barrier=true) AS
WITH checked AS (
    SELECT d.* FROM metadata.dataset_version d JOIN metadata.etl_run e USING(etl_run_id)
    WHERE e.run_status='SUCCEEDED' AND btrim(d.manifest_uri)<>'' AND btrim(d.manifest_hash)<>''
    AND EXISTS (
        SELECT FROM metadata.quality_report q WHERE q.dataset_version_id=d.dataset_version_id
        AND q.etl_run_id=d.etl_run_id AND q.checked_at<=statement_timestamp() AND q.gate_status='PASS'
    ) AND NOT EXISTS (
        SELECT FROM metadata.quality_report q WHERE q.dataset_version_id=d.dataset_version_id
        AND (q.etl_run_id<>d.etl_run_id OR q.gate_status<>'PASS' OR q.checked_at>statement_timestamp())
    )
), boundaries AS (
    SELECT d.* FROM checked d WHERE d.layer='CORE' AND d.dataset_code='region_boundary'
    AND d.version ~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$'
    AND d.row_count=(SELECT count(*) FROM core.region_boundary b WHERE b.dataset_version_id=d.dataset_version_id)
    AND EXISTS (SELECT FROM metadata.dataset_lineage l WHERE l.output_dataset_version_id=d.dataset_version_id)
    AND NOT EXISTS (
        SELECT FROM metadata.dataset_lineage l LEFT JOIN metadata.source_snapshot s
        ON s.source_snapshot_id=l.input_source_snapshot_id
        WHERE l.output_dataset_version_id=d.dataset_version_id AND (
          s.source_snapshot_id IS NULL OR s.completeness<>'COMPLETE' OR s.availability_basis<>'VERIFIED'
          OR btrim(s.artifact_uri)='' OR btrim(s.content_hash)=''
          OR s.available_at IS NULL OR s.available_at>statement_timestamp() OR s.collected_at>statement_timestamp()
          OR s.availability_evidence_type NOT IN ('OFFICIAL_PUBLICATION','VERIFIED_ARCHIVE','COLLECTION_SNAPSHOT')
          OR nullif(btrim(s.availability_evidence_ref),'') IS NULL))
), released AS (
    SELECT p.publication_id,d.dataset_version_id FROM metadata.publication p JOIN checked d USING(dataset_version_id)
    WHERE d.dataset_code='region_search' AND d.layer='ANALYTICS'
    AND p.publication_kind='OBSERVED' AND p.publication_scope_code='OBSERVED:REGION_SEARCH:SEOUL:API'
    AND p.publication_status='PUBLISHED' AND p.ended_at IS NULL AND p.effective_at<=statement_timestamp()
    AND d.row_count=(SELECT count(*) FROM analytics.region_search_entry a WHERE a.dataset_version_id=d.dataset_version_id)
    AND NOT EXISTS (
        SELECT FROM metadata.dataset_lineage l WHERE l.output_dataset_version_id=d.dataset_version_id
        AND (l.dependency_role<>'REGION_BOUNDARY' OR NOT EXISTS (
            SELECT FROM boundaries ok WHERE ok.dataset_version_id=l.input_dataset_version_id)))
), members AS (
    SELECT p.publication_id,a.period_id,q.start_date,q.end_date_exclusive,b.dataset_version_id,
           b.region_id,r.region_type,a.display_name,b.geom,
           (q.period_type='QUARTER' AND q.start_date=date_trunc('quarter',q.start_date::timestamp)::date
           AND q.end_date_exclusive=(q.start_date+interval '3 months')::date
           AND r.region_type IN ('DISTRICT','ADMIN_DONG')
           AND b.valid_from IS NOT NULL AND b.valid_to IS NOT NULL
           AND b.valid_from<=q.start_date AND b.valid_to>=q.end_date_exclusive
           AND EXISTS (SELECT FROM metadata.dataset_lineage l WHERE l.output_dataset_version_id=p.dataset_version_id
               AND l.input_dataset_version_id=b.dataset_version_id AND l.dependency_role='REGION_BOUNDARY')) AS ok
    FROM released p JOIN analytics.region_search_entry a USING(dataset_version_id)
    JOIN core.region_boundary b USING(boundary_id) JOIN core.region r USING(region_id) JOIN core.period q USING(period_id)
), complete_quarters AS (
    SELECT publication_id,period_id FROM members GROUP BY publication_id,period_id
    HAVING bool_and(ok) AND count(DISTINCT dataset_version_id)=1 AND count(DISTINCT region_id)=count(*)
)
SELECT m.publication_id,m.start_date,d.version AS boundary_version,m.region_id,m.region_type,m.display_name,
       ST_X(pt.position) AS longitude,ST_Y(pt.position) AS latitude
FROM complete_quarters ready JOIN members m USING(publication_id,period_id)
JOIN boundaries d USING(dataset_version_id)
CROSS JOIN LATERAL (SELECT ST_PointOnSurface(m.geom) AS position) pt;
GRANT SELECT ON public.published_region_search TO loconomy_web;
