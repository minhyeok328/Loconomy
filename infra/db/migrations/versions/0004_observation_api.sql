-- Immutable release context metadata, not a second store of metric values.
-- This migration never stages, approves or publishes a dataset or boundary asset.
CREATE TABLE analytics.observed_spatial_context (
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    period_id bigint NOT NULL REFERENCES core.period ON DELETE RESTRICT,
    boundary_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    metric_version text NOT NULL CHECK(metric_version ~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$'),
    as_of_at timestamptz NOT NULL,
    period_status text NOT NULL CHECK(period_status IN ('COMPLETE','PARTIAL','UNKNOWN')),
    PRIMARY KEY(dataset_version_id,period_id),
    created_at timestamptz NOT NULL DEFAULT now()
);
-- Asset and ID registries are filled only after static export validation, including
-- license, period, CRS, geometry and exact Feature.id/subject matches.
CREATE TABLE analytics.region_display_asset (
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    region_type text NOT NULL CHECK(region_type IN ('CITY','DISTRICT','ADMIN_DONG')),
    href text NOT NULL CHECK(href ~ '^/boundaries/[A-Za-z0-9_:-][A-Za-z0-9_.:-]*/[A-Za-z0-9_-]+[.]geojson$'),
    validation_ref text NOT NULL CHECK(btrim(validation_ref)<>''),
    PRIMARY KEY(dataset_version_id,region_type),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE analytics.region_display_feature (
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    region_id bigint NOT NULL REFERENCES core.region ON DELETE RESTRICT,
    feature_id text NOT NULL CHECK(feature_id ~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$'),
    PRIMARY KEY(dataset_version_id,region_id), UNIQUE(dataset_version_id,feature_id),
    FOREIGN KEY(dataset_version_id,region_id)
        REFERENCES core.region_boundary(dataset_version_id,region_id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE core.commercial_district_boundary (
    boundary_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    commercial_district_id bigint NOT NULL REFERENCES core.commercial_district ON DELETE RESTRICT,
    valid_from date, valid_to date, geom geometry(MultiPolygon,4326), source_crs text,
    geometry_status text NOT NULL, validation_ref text,
    UNIQUE(dataset_version_id,commercial_district_id),
    CHECK (valid_from IS NULL OR valid_to IS NULL OR valid_from < valid_to),
    CHECK ((geometry_status IN ('VALID','REPAIRED') AND geom IS NOT NULL AND
           nullif(btrim(validation_ref),'') IS NOT NULL AND nullif(btrim(source_crs),'') IS NOT NULL
           AND NOT ST_IsEmpty(geom) AND ST_IsValid(geom)
           AND ST_CoveredBy(geom,ST_MakeEnvelope(-180,-90,180,90,4326))) OR
           (geometry_status IN ('INVALID','REPAIR_FAILED','MISSING','PENDING') AND geom IS NULL)),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE analytics.district_display_feature (
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    commercial_district_id bigint NOT NULL REFERENCES core.commercial_district ON DELETE RESTRICT,
    display_name text NOT NULL CHECK(btrim(display_name)<>''),
    feature_id text NOT NULL CHECK(feature_id ~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$'),
    PRIMARY KEY(dataset_version_id,commercial_district_id), UNIQUE(dataset_version_id,feature_id),
    FOREIGN KEY(dataset_version_id,commercial_district_id)
        REFERENCES core.commercial_district_boundary(dataset_version_id,commercial_district_id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Read only active OBSERVED slots; the selected metric/type must match the slot,
-- not merely share the same Mart. Source scope is still validated upon publication.
CREATE VIEW analytics.active_observation_context AS
WITH RECURSIVE selected AS (
    SELECT p.publication_id,p.effective_at,p.publication_scope_code,d.dataset_code,d.dataset_version_id,
           c.period_id,q.start_date,q.end_date_exclusive,c.boundary_version_id,
           c.metric_version,c.as_of_at,b.version AS boundary_version,b.dataset_code AS boundary_code
    FROM metadata.publication p JOIN metadata.dataset_version d USING(dataset_version_id)
    JOIN analytics.observed_spatial_context c USING(dataset_version_id)
    JOIN metadata.dataset_version b ON b.dataset_version_id=c.boundary_version_id
    JOIN core.period q USING(period_id)
    WHERE p.publication_kind='OBSERVED' AND p.publication_status='PUBLISHED' AND p.ended_at IS NULL
    AND p.effective_at<=statement_timestamp() AND c.as_of_at<=p.effective_at
    AND c.period_status='COMPLETE'
    AND d.layer='ANALYTICS' AND b.layer='CORE'
    AND ((d.dataset_code IN ('residential_quarterly','admin_commercial_quarterly') AND b.dataset_code='region_boundary')
       OR (d.dataset_code='district_commercial_quarterly' AND b.dataset_code='commercial_district_boundary'))
    AND b.version ~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$'
    AND b.row_count=CASE b.dataset_code
         WHEN 'region_boundary' THEN (SELECT count(*) FROM core.region_boundary x WHERE x.dataset_version_id=b.dataset_version_id)
         ELSE (SELECT count(*) FROM core.commercial_district_boundary x WHERE x.dataset_version_id=b.dataset_version_id)
    END
    AND d.row_count=CASE d.dataset_code
         WHEN 'residential_quarterly' THEN (SELECT count(*) FROM analytics.residential_quarterly x WHERE x.dataset_version_id=d.dataset_version_id)
         WHEN 'admin_commercial_quarterly' THEN (SELECT count(*) FROM analytics.admin_commercial_quarterly x WHERE x.dataset_version_id=d.dataset_version_id)
         ELSE (SELECT count(*) FROM analytics.district_commercial_quarterly x WHERE x.dataset_version_id=d.dataset_version_id)
    END
    AND q.period_type='QUARTER' AND q.start_date=date_trunc('quarter',q.start_date::timestamp)::date
    AND q.end_date_exclusive=(q.start_date+interval '3 months')::date
    AND EXISTS (SELECT FROM metadata.dataset_lineage l
       WHERE l.output_dataset_version_id=d.dataset_version_id AND l.input_dataset_version_id=b.dataset_version_id
       AND l.dependency_role='DISPLAY_BOUNDARY')
), ancestry AS (
    SELECT publication_id,period_id,dataset_version_id FROM selected
    UNION
    SELECT a.publication_id,a.period_id,l.input_dataset_version_id
    FROM ancestry a JOIN metadata.dataset_lineage l ON l.output_dataset_version_id=a.dataset_version_id
    WHERE l.input_dataset_version_id IS NOT NULL
), checked AS (
    SELECT a.publication_id,a.period_id,
      bool_and(e.run_status='SUCCEEDED' AND btrim(d.manifest_uri)<>'' AND btrim(d.manifest_hash)<>'' AND
        EXISTS(SELECT FROM metadata.dataset_lineage l WHERE l.output_dataset_version_id=a.dataset_version_id)
      ) AS inputs_ok
    FROM ancestry a JOIN metadata.dataset_version d USING(dataset_version_id)
    JOIN metadata.etl_run e USING(etl_run_id)
    GROUP BY a.publication_id,a.period_id
), sources AS (
    SELECT a.publication_id,a.period_id,
      array_agg(DISTINCT source.source_code ORDER BY source.source_code) AS source_keys,
      bool_and(s.completeness='COMPLETE' AND s.availability_basis='VERIFIED' AND
        s.available_at IS NOT NULL AND s.available_at<=p.as_of_at AND s.collected_at<=p.as_of_at AND
        s.availability_evidence_type IN ('OFFICIAL_PUBLICATION','VERIFIED_ARCHIVE','COLLECTION_SNAPSHOT') AND
        nullif(btrim(s.availability_evidence_ref),'') IS NOT NULL AND
        btrim(s.content_hash)<>'' AND btrim(s.artifact_uri)<>'' AND
        source.source_code ~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$') AS sources_ok
    FROM ancestry a JOIN selected p USING(publication_id,period_id)
    JOIN metadata.dataset_lineage l ON l.output_dataset_version_id=a.dataset_version_id
    JOIN metadata.source_snapshot s ON s.source_snapshot_id=l.input_source_snapshot_id
    JOIN metadata.data_source source USING(data_source_id)
    GROUP BY a.publication_id,a.period_id
)
SELECT p.*,s.source_keys FROM selected p JOIN checked c USING(publication_id,period_id)
JOIN sources s USING(publication_id,period_id)
WHERE c.inputs_ok AND s.sources_ok
AND NOT EXISTS (
    SELECT FROM metadata.dataset_version d WHERE d.dataset_version_id IN (p.dataset_version_id,p.boundary_version_id)
    AND (NOT EXISTS (SELECT FROM metadata.quality_report q WHERE q.dataset_version_id=d.dataset_version_id
          AND q.etl_run_id=d.etl_run_id AND q.checked_at<=p.effective_at AND q.gate_status='PASS')
        OR EXISTS (SELECT FROM metadata.quality_report q WHERE q.dataset_version_id=d.dataset_version_id
          AND (q.etl_run_id<>d.etl_run_id OR q.gate_status<>'PASS' OR q.checked_at>statement_timestamp())))
)
AND EXISTS (SELECT FROM metadata.dataset_lineage l WHERE l.output_dataset_version_id=p.boundary_version_id
            AND l.input_source_snapshot_id IS NOT NULL)
AND EXISTS (SELECT FROM ancestry a JOIN metadata.dataset_lineage l ON l.output_dataset_version_id=a.dataset_version_id
            WHERE a.publication_id=p.publication_id AND a.period_id=p.period_id
            AND a.dataset_version_id<>p.boundary_version_id AND l.input_source_snapshot_id IS NOT NULL);

CREATE VIEW public.published_region_assets WITH (security_barrier=true) AS
SELECT DISTINCT r.publication_id,r.start_date,r.boundary_version,a.region_type,a.href
FROM public.published_region_search r JOIN metadata.dataset_version d
ON d.dataset_code='region_boundary' AND d.version=r.boundary_version
JOIN analytics.region_display_asset a USING(dataset_version_id)
WHERE starts_with(a.href,'/boundaries/' || d.version || '/');

CREATE VIEW public.published_observed_subjects WITH (security_barrier=true) AS
SELECT r.publication_id,r.start_date,r.boundary_version, r.region_id AS subject_id,
       r.region_type AS kind,r.display_name,b.geometry_status,r.longitude,r.latitude,
       CASE WHEN a.href IS NOT NULL AND b.geom IS NOT NULL THEN f.feature_id END AS feature_id
FROM public.published_region_search r JOIN metadata.dataset_version d
ON d.dataset_code='region_boundary' AND d.version=r.boundary_version
JOIN core.region_boundary b ON b.dataset_version_id=d.dataset_version_id AND b.region_id=r.region_id
LEFT JOIN analytics.region_display_asset a ON a.dataset_version_id=d.dataset_version_id
AND a.region_type=r.region_type AND starts_with(a.href,'/boundaries/' || d.version || '/')
LEFT JOIN analytics.region_display_feature f ON f.dataset_version_id=d.dataset_version_id AND f.region_id=r.region_id
UNION ALL
SELECT p.publication_id,p.start_date,p.boundary_version,b.commercial_district_id,'COMMERCIAL_DISTRICT',
       f.display_name,b.geometry_status,ST_X(pt.position),ST_Y(pt.position),f.feature_id
FROM (
    SELECT min(publication_id) AS publication_id,start_date,end_date_exclusive,
           boundary_version_id,boundary_version
    FROM analytics.active_observation_context p WHERE p.dataset_code='district_commercial_quarterly'
    AND p.publication_scope_code='OBSERVED:MAP_OBJECTS:COMMERCIAL_DISTRICT:SEOUL:API'
    GROUP BY start_date,end_date_exclusive,boundary_version_id,boundary_version
) p
JOIN core.commercial_district_boundary b ON b.dataset_version_id=p.boundary_version_id
JOIN analytics.district_display_feature f
ON f.dataset_version_id=b.dataset_version_id AND f.commercial_district_id=b.commercial_district_id
CROSS JOIN LATERAL (SELECT ST_PointOnSurface(b.geom) AS position) pt
WHERE b.valid_from<=p.start_date AND b.valid_to>=p.end_date_exclusive;

CREATE VIEW public.published_observation_metrics WITH (security_barrier=true) AS
WITH active AS MATERIALIZED (SELECT * FROM analytics.active_observation_context),
-- The planner underestimates published rows and repeatedly scans the spatial
-- view in a nested loop. Build a request-local lookup with the full typed join
-- key. Retain null IDs and duplicate matches; this is not a persisted cache.
visible_by_key AS MATERIALIZED (
    SELECT jsonb_object_agg(k,feature_ids) AS lookup FROM (
        SELECT jsonb_build_array(start_date,boundary_version,kind,subject_id)::text AS k,
               jsonb_agg(feature_id) AS feature_ids
        FROM public.published_observed_subjects GROUP BY 1
    ) grouped
),
core_metrics AS (
    SELECT p.*,r.region_id AS subject_id, 'ADMIN_DONG'::text AS kind,t.property_type_code AS filter_key,
           NULL::text AS industry_code,k.metric_code,k.unit,k.value,r.sample_count,
           r.metric_status->k.status_key AS status
    FROM active p JOIN analytics.residential_quarterly r USING(dataset_version_id,period_id)
    JOIN core.property_type t USING(property_type_id)
    CROSS JOIN LATERAL (VALUES ('transaction_count','transaction_count','COUNT',r.transaction_count::numeric),
        ('median_price_per_sqm_krw','median_price_per_m2_krw','KRW/m2',r.median_price_per_m2_krw))
        k(metric_code,status_key,unit,value)
    WHERE p.dataset_code='residential_quarterly' AND t.property_type_code='APARTMENT'
    UNION ALL
    SELECT p.*,cm.subject_id,cm.kind,i.industry_code,i.industry_code,k.metric_code,k.unit,k.value,
           NULL::bigint,cm.metric_status->k.metric_code
    FROM active p
    JOIN (
       SELECT dataset_version_id,period_id,region_id AS subject_id,'ADMIN_DONG'::text AS kind,industry_id,
           estimated_sales_krw,store_count,opening_store_count,closing_store_count,opening_rate,closing_rate,metric_status
       FROM analytics.admin_commercial_quarterly
       UNION ALL
       SELECT dataset_version_id,period_id,commercial_district_id,'COMMERCIAL_DISTRICT',industry_id,
           estimated_sales_krw,store_count,opening_store_count,closing_store_count,opening_rate,closing_rate,metric_status
       FROM analytics.district_commercial_quarterly
    ) cm USING(dataset_version_id,period_id) JOIN core.industry i USING(industry_id)
    CROSS JOIN LATERAL (VALUES ('estimated_sales_krw','KRW',cm.estimated_sales_krw::numeric),
        ('store_count','COUNT',cm.store_count),('opening_store_count','COUNT',cm.opening_store_count),
        ('closing_store_count','COUNT',cm.closing_store_count),('opening_rate','RATIO',cm.opening_rate),
        ('closing_rate','RATIO',cm.closing_rate)) k(metric_code,unit,value)
    WHERE p.dataset_code=CASE WHEN cm.kind='ADMIN_DONG' THEN 'admin_commercial_quarterly'
                               ELSE 'district_commercial_quarterly' END
      AND i.industry_code IN ('CS100001','CS200028','CS100010')
), admissible AS MATERIALIZED (
SELECT m.* FROM core_metrics m
WHERE m.publication_scope_code='OBSERVED:' || upper(m.metric_code) || ':' || m.kind || ':SEOUL:' || m.filter_key || ':API'
AND ((m.status->>'status' IN ('OBSERVED','DERIVED') AND m.value IS NOT NULL AND
      m.value>='0'::numeric AND m.value<'Infinity'::numeric AND m.status->>'reason' IS NULL
      AND (m.unit<>'COUNT' OR m.value=trunc(m.value)) AND (m.unit<>'RATIO' OR m.value<=1))
 OR (m.status->>'status'='MISSING' AND m.value IS NULL AND m.status->>'reason' IN
     ('UNKNOWN','NOT_PUBLISHED','OUT_OF_COVERAGE','SOURCE_NULL','COLLECTION_FAILED','JOIN_FAILED',
      'INVALID_VALUE','SUPPRESSED','INSUFFICIENT_INPUT')))
)
SELECT m.publication_id,m.effective_at,m.dataset_version_id,m.start_date,m.boundary_version,
       m.metric_version,m.as_of_at,m.source_keys,m.kind,m.subject_id,m.metric_code,m.unit,
       CASE WHEN m.industry_code IS NULL THEN m.filter_key END AS property_type,m.industry_code,
       m.status->>'status' AS value_status,m.status->>'reason' AS missing_reason,m.value,m.sample_count,
       s.feature_id
FROM admissible m CROSS JOIN visible_by_key v
CROSS JOIN LATERAL jsonb_array_elements_text(
    v.lookup->(jsonb_build_array(m.start_date,m.boundary_version,m.kind,m.subject_id)::text)
) s(feature_id);

GRANT SELECT ON public.published_region_assets,public.published_observed_subjects,
                public.published_observation_metrics TO loconomy_web;
