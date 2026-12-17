CREATE SCHEMA metadata;
CREATE SCHEMA core;
CREATE SCHEMA analytics;
CREATE TABLE metadata.data_source (
    data_source_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_code text UNIQUE NOT NULL, source_name text NOT NULL, provider_name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE metadata.source_snapshot (
    source_snapshot_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    data_source_id bigint NOT NULL REFERENCES metadata.data_source ON DELETE RESTRICT,
    scope_key text NOT NULL, artifact_uri text NOT NULL, content_hash text NOT NULL,
    completeness text NOT NULL CHECK (completeness IN ('COMPLETE','PARTIAL','PENDING','UNKNOWN')),
    collected_at timestamptz NOT NULL, available_at timestamptz,
    availability_basis text NOT NULL CHECK (availability_basis IN ('VERIFIED','ASSUMED','UNKNOWN')),
    availability_evidence_type text NOT NULL, availability_evidence_ref text,
    revision_order bigint, created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(data_source_id,scope_key,content_hash,collected_at)
);
CREATE TABLE metadata.etl_run (
    etl_run_id uuid PRIMARY KEY, pipeline_code text NOT NULL, pipeline_version text NOT NULL,
    run_status text NOT NULL CHECK (run_status IN ('PENDING','RUNNING','SUCCEEDED','FAILED','CANCELLED')),
    started_at timestamptz, finished_at timestamptz, manifest_uri text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE metadata.dataset_version (
    dataset_version_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_code text NOT NULL, version text NOT NULL,
    layer text NOT NULL CHECK (layer IN ('CORE','ANALYTICS','FEATURE','PREDICTION')),
    schema_version text NOT NULL, transform_version text NOT NULL,
    manifest_uri text NOT NULL, manifest_hash text NOT NULL,
    row_count bigint NOT NULL CHECK(row_count>=0),
    etl_run_id uuid NOT NULL REFERENCES metadata.etl_run ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(dataset_code, version)
);
CREATE TABLE metadata.dataset_lineage (
    lineage_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    output_dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    input_dataset_version_id bigint REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    input_source_snapshot_id bigint REFERENCES metadata.source_snapshot ON DELETE RESTRICT,
    dependency_role text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    CHECK(num_nonnulls(input_dataset_version_id,input_source_snapshot_id)=1),
    CHECK(input_dataset_version_id IS DISTINCT FROM output_dataset_version_id),
    UNIQUE(output_dataset_version_id,dependency_role,input_dataset_version_id),
    UNIQUE(output_dataset_version_id,dependency_role,input_source_snapshot_id)
);
CREATE TABLE core.period (
    period_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, period_type text NOT NULL,
    start_date date NOT NULL, end_date_exclusive date NOT NULL CHECK(start_date < end_date_exclusive),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(period_type,start_date,end_date_exclusive)
);
CREATE TABLE core.region (
    region_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    region_type text NOT NULL CHECK(region_type IN ('CITY','DISTRICT','ADMIN_DONG','LEGAL_DONG')),
    region_name text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE core.commercial_district (
    commercial_district_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    district_name text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE core.industry (
    industry_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, industry_code text UNIQUE NOT NULL,
    industry_name text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE core.property_type (
    property_type_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    property_type_code text UNIQUE NOT NULL, property_type_name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE core.sale_transaction (
    sale_transaction_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    source_record_key text NOT NULL, property_type_id bigint NOT NULL REFERENCES core.property_type ON DELETE RESTRICT,
    legal_region_id bigint REFERENCES core.region ON DELETE RESTRICT,
    raw_region_code text, raw_address text, raw_property_name text,
    contract_date date NOT NULL, sale_price_krw bigint NOT NULL CHECK(sale_price_krw>0),
    exclusive_area_m2 numeric NOT NULL CHECK(exclusive_area_m2>0 AND exclusive_area_m2<'Infinity'::numeric),
    floor smallint, construction_year smallint, transaction_status text NOT NULL
        CHECK(transaction_status IN ('ACTIVE','CANCELLED','UNKNOWN')),
    cancellation_date date, cancellation_evidence_ref text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (transaction_status <> 'CANCELLED' OR nullif(cancellation_evidence_ref,'') IS NOT NULL),
    CHECK (cancellation_date IS NULL OR (transaction_status='CANCELLED' AND cancellation_date>=contract_date)),
    UNIQUE(dataset_version_id,source_record_key)
);
CREATE TABLE core.admin_sales_fact (
    admin_sales_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    source_record_key text NOT NULL, period_id bigint NOT NULL REFERENCES core.period ON DELETE RESTRICT,
    raw_region_code text NOT NULL, region_id bigint REFERENCES core.region ON DELETE RESTRICT,
    raw_industry_code text NOT NULL, industry_id bigint REFERENCES core.industry ON DELETE RESTRICT,
    extra_dimension_key text NOT NULL,
    estimated_sales_krw bigint CHECK (estimated_sales_krw>=0),
    estimated_sales_count numeric CHECK (estimated_sales_count>=0 AND estimated_sales_count<'Infinity'::numeric),
    metric_status jsonb NOT NULL CHECK (jsonb_typeof(metric_status)='object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(dataset_version_id,source_record_key),
    UNIQUE(dataset_version_id,raw_region_code,period_id,raw_industry_code,extra_dimension_key)
);
CREATE TABLE core.admin_store_fact (
    admin_store_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    source_record_key text NOT NULL, period_id bigint NOT NULL REFERENCES core.period ON DELETE RESTRICT,
    raw_region_code text NOT NULL, region_id bigint REFERENCES core.region ON DELETE RESTRICT,
    raw_industry_code text NOT NULL, industry_id bigint REFERENCES core.industry ON DELETE RESTRICT,
    extra_dimension_key text NOT NULL,
    store_count integer CHECK (store_count>=0),
    similar_store_count integer CHECK (similar_store_count>=0),
    franchise_store_count integer CHECK (franchise_store_count>=0),
    opening_store_count integer CHECK (opening_store_count>=0),
    closing_store_count integer CHECK (closing_store_count>=0),
    reported_opening_rate numeric CHECK (reported_opening_rate>=0 AND reported_opening_rate<'Infinity'::numeric),
    reported_closing_rate numeric CHECK (reported_closing_rate>=0 AND reported_closing_rate<'Infinity'::numeric),
    metric_status jsonb NOT NULL CHECK (jsonb_typeof(metric_status)='object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(dataset_version_id,source_record_key),
    UNIQUE(dataset_version_id,raw_region_code,period_id,raw_industry_code,extra_dimension_key)
);
CREATE TABLE analytics.admin_commercial_quarterly (
    admin_commercial_quarterly_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    period_id bigint NOT NULL REFERENCES core.period ON DELETE RESTRICT,
    region_id bigint NOT NULL REFERENCES core.region ON DELETE RESTRICT,
    industry_id bigint NOT NULL REFERENCES core.industry ON DELETE RESTRICT,
    estimated_sales_krw bigint CHECK (estimated_sales_krw>=0),
    estimated_sales_count numeric CHECK (estimated_sales_count>=0 AND estimated_sales_count<'Infinity'::numeric),
    store_count bigint CHECK (store_count>=0),
    similar_store_count bigint CHECK (similar_store_count>=0),
    franchise_store_count bigint CHECK (franchise_store_count>=0),
    opening_store_count bigint CHECK (opening_store_count>=0),
    closing_store_count bigint CHECK (closing_store_count>=0),
    reported_opening_rate numeric CHECK (reported_opening_rate>=0 AND reported_opening_rate<'Infinity'::numeric),
    reported_closing_rate numeric CHECK (reported_closing_rate>=0 AND reported_closing_rate<'Infinity'::numeric),
    opening_rate numeric CHECK (opening_rate>=0 AND opening_rate<'Infinity'::numeric),
    closing_rate numeric CHECK (closing_rate>=0 AND closing_rate<'Infinity'::numeric),
    sales_qoq numeric, sales_yoy numeric, store_qoq numeric, store_yoy numeric,
    metric_status jsonb NOT NULL CHECK (jsonb_typeof(metric_status)='object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(dataset_version_id,region_id,period_id,industry_id)
);
CREATE TABLE core.district_sales_fact (
    district_sales_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    source_record_key text NOT NULL, period_id bigint NOT NULL REFERENCES core.period ON DELETE RESTRICT,
    raw_district_code text NOT NULL, commercial_district_id bigint REFERENCES core.commercial_district ON DELETE RESTRICT,
    raw_industry_code text NOT NULL, industry_id bigint REFERENCES core.industry ON DELETE RESTRICT,
    extra_dimension_key text NOT NULL,
    estimated_sales_krw bigint CHECK (estimated_sales_krw>=0),
    estimated_sales_count numeric CHECK (estimated_sales_count>=0 AND estimated_sales_count<'Infinity'::numeric),
    metric_status jsonb NOT NULL CHECK (jsonb_typeof(metric_status)='object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(dataset_version_id,source_record_key),
    UNIQUE(dataset_version_id,raw_district_code,period_id,raw_industry_code,extra_dimension_key)
);
CREATE TABLE core.district_store_fact (
    district_store_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    source_record_key text NOT NULL, period_id bigint NOT NULL REFERENCES core.period ON DELETE RESTRICT,
    raw_district_code text NOT NULL, commercial_district_id bigint REFERENCES core.commercial_district ON DELETE RESTRICT,
    raw_industry_code text NOT NULL, industry_id bigint REFERENCES core.industry ON DELETE RESTRICT,
    extra_dimension_key text NOT NULL,
    store_count integer CHECK (store_count>=0),
    similar_store_count integer CHECK (similar_store_count>=0),
    franchise_store_count integer CHECK (franchise_store_count>=0),
    opening_store_count integer CHECK (opening_store_count>=0),
    closing_store_count integer CHECK (closing_store_count>=0),
    reported_opening_rate numeric CHECK (reported_opening_rate>=0 AND reported_opening_rate<'Infinity'::numeric),
    reported_closing_rate numeric CHECK (reported_closing_rate>=0 AND reported_closing_rate<'Infinity'::numeric),
    metric_status jsonb NOT NULL CHECK (jsonb_typeof(metric_status)='object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(dataset_version_id,source_record_key),
    UNIQUE(dataset_version_id,raw_district_code,period_id,raw_industry_code,extra_dimension_key)
);
CREATE TABLE analytics.district_commercial_quarterly (
    district_commercial_quarterly_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    period_id bigint NOT NULL REFERENCES core.period ON DELETE RESTRICT,
    commercial_district_id bigint NOT NULL REFERENCES core.commercial_district ON DELETE RESTRICT,
    industry_id bigint NOT NULL REFERENCES core.industry ON DELETE RESTRICT,
    estimated_sales_krw bigint CHECK (estimated_sales_krw>=0),
    estimated_sales_count numeric CHECK (estimated_sales_count>=0 AND estimated_sales_count<'Infinity'::numeric),
    store_count bigint CHECK (store_count>=0),
    similar_store_count bigint CHECK (similar_store_count>=0),
    franchise_store_count bigint CHECK (franchise_store_count>=0),
    opening_store_count bigint CHECK (opening_store_count>=0),
    closing_store_count bigint CHECK (closing_store_count>=0),
    reported_opening_rate numeric CHECK (reported_opening_rate>=0 AND reported_opening_rate<'Infinity'::numeric),
    reported_closing_rate numeric CHECK (reported_closing_rate>=0 AND reported_closing_rate<'Infinity'::numeric),
    opening_rate numeric CHECK (opening_rate>=0 AND opening_rate<'Infinity'::numeric),
    closing_rate numeric CHECK (closing_rate>=0 AND closing_rate<'Infinity'::numeric),
    sales_qoq numeric, sales_yoy numeric, store_qoq numeric, store_yoy numeric,
    metric_status jsonb NOT NULL CHECK (jsonb_typeof(metric_status)='object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(dataset_version_id,commercial_district_id,period_id,industry_id)
);
CREATE TABLE analytics.residential_quarterly (
    residential_quarterly_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version_id bigint NOT NULL REFERENCES metadata.dataset_version ON DELETE RESTRICT,
    period_id bigint NOT NULL REFERENCES core.period ON DELETE RESTRICT,
    region_id bigint NOT NULL REFERENCES core.region ON DELETE RESTRICT,
    property_type_id bigint NOT NULL REFERENCES core.property_type ON DELETE RESTRICT,
    transaction_count bigint CHECK(transaction_count>=0), sample_count bigint NOT NULL CHECK(sample_count>=0),
    total_sale_price_krw numeric CHECK(total_sale_price_krw>=0),
    median_price_krw numeric, mean_price_krw numeric,
    median_price_per_m2_krw numeric, mean_price_per_m2_krw numeric,
    price_qoq numeric, price_yoy numeric, count_qoq numeric, count_yoy numeric,
    metric_status jsonb NOT NULL CHECK (jsonb_typeof(metric_status)='object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK(transaction_count IS NULL OR sample_count<=transaction_count),
    UNIQUE(dataset_version_id,region_id,property_type_id,period_id)
);
