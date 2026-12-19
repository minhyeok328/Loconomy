INSERT INTO metadata.data_source(source_code,source_name,provider_name)
VALUES ('FIXTURE-BOUNDARY','fixture bounds','fixture'),('FIXTURE-OBS','fixture observations','fixture');
INSERT INTO metadata.source_snapshot(data_source_id,scope_key,artifact_uri,content_hash,
    completeness,collected_at,available_at,availability_basis,availability_evidence_type,availability_evidence_ref)
SELECT id,'fixture','fixture:uri',repeat('a',64),'COMPLETE','2024-01-01','2024-01-01',
       'VERIFIED','COLLECTION_SNAPSHOT','fixture:verified' FROM generate_series(1,2) id;
INSERT INTO metadata.etl_run (etl_run_id,pipeline_code,pipeline_version,run_status,manifest_uri)
VALUES ('00000000-0000-0000-0000-000000000001','fixture','v1','SUCCEEDED','fixture:run');
INSERT INTO metadata.dataset_version(dataset_code,version,layer,schema_version,transform_version,
    manifest_uri,manifest_hash,row_count,etl_run_id)
SELECT code,v,layer,'schema-v1','t','fixture:manifest',repeat('b',64),n,
       '00000000-0000-0000-0000-000000000001'::uuid
FROM (VALUES ('region_boundary','fixture-b1','CORE',3),('region_search','fixture-search','ANALYTICS',3),
     ('sale_transaction','fixture-core','CORE',0),('residential_quarterly','fixture-home','ANALYTICS',2),
     ('commercial_district_boundary','fixture-c1','CORE',1),('district_commercial_quarterly','fixture-trade','ANALYTICS',1))
     d(code,v,layer,n);
INSERT INTO metadata.dataset_lineage(output_dataset_version_id,input_source_snapshot_id,dependency_role)
VALUES (1,1,'SOURCE'),(3,2,'SOURCE'),(5,1,'SOURCE'),(6,2,'SOURCE');
INSERT INTO metadata.dataset_lineage(output_dataset_version_id,input_dataset_version_id,dependency_role)
VALUES (2,1,'REGION_BOUNDARY'),(4,1,'DISPLAY_BOUNDARY'),(4,3,'INPUT_CORE'),(6,5,'DISPLAY_BOUNDARY');
INSERT INTO metadata.quality_report(etl_run_id,dataset_version_id,quality_rule_version,gate_status,report_uri,checked_at)
SELECT etl_run_id,dataset_version_id,'fixture-v1','PASS','fixture:checks','2024-01-03' FROM metadata.dataset_version;
INSERT INTO core.region(region_type,region_name)
VALUES ('DISTRICT','가상구'),('ADMIN_DONG','모형가동'),('ADMIN_DONG','모형나동');
INSERT INTO core.property_type(property_type_code,property_type_name) VALUES ('APARTMENT','fixture');
INSERT INTO core.industry(industry_code,industry_name) VALUES ('CS100001','fixture'),('CS200028','fixture2');
INSERT INTO core.period(period_type,start_date,end_date_exclusive)
VALUES ('QUARTER','2023-04-01','2023-07-01'),('QUARTER','2023-01-01','2023-04-01');
INSERT INTO core.region_boundary(dataset_version_id,region_id,valid_from,valid_to,
    geom,source_crs,geometry_status,validation_ref)
SELECT 1,region_id,'2023-04-01','2023-07-01',
       ST_Multi(ST_MakeEnvelope(126,37,127,38,4326)),'EPSG:4326','VALID','fixture:quality' FROM core.region;
INSERT INTO analytics.region_search_entry(dataset_version_id,period_id,boundary_id,display_name)
SELECT 2,1,boundary_id,region_name FROM core.region_boundary JOIN core.region USING(region_id);
INSERT INTO core.commercial_district(district_name) VALUES ('fixture raw identity');
INSERT INTO core.commercial_district_boundary(dataset_version_id,commercial_district_id,valid_from,valid_to,
    geom,source_crs,geometry_status,validation_ref)
VALUES (5,1,'2023-04-01','2023-07-01',ST_Multi(ST_MakeEnvelope(126,37,127,38,4326)),
        'EPSG:4326','VALID','fixture:quality');
INSERT INTO analytics.district_display_feature(dataset_version_id,commercial_district_id,display_name,feature_id)
VALUES (5,1,'모형상권','fixture-shop-1');
INSERT INTO analytics.region_display_asset(dataset_version_id,region_type,href,validation_ref)
VALUES (1,'ADMIN_DONG','/boundaries/fixture-b1/admin-dong.geojson','fixture:asset');
INSERT INTO analytics.region_display_feature(dataset_version_id,region_id,feature_id)
VALUES (1,2,'fixture-dong-2'),(1,3,'fixture-dong-3');
INSERT INTO analytics.observed_spatial_context(dataset_version_id,period_id,boundary_version_id,metric_version,as_of_at,period_status)
VALUES (4,1,1,'metric-fixture-v1','2024-01-02','COMPLETE'),(6,1,5,'metric-fixture-v1','2024-01-02','COMPLETE');
INSERT INTO analytics.residential_quarterly(dataset_version_id,period_id,region_id,property_type_id,
    transaction_count,sample_count,metric_status)
VALUES (4,1,2,1,0,0,'{"transaction_count":{"status":"DERIVED","reason":null}}'),
       (4,1,3,1,NULL,0,'{"transaction_count":{"status":"MISSING","reason":"COLLECTION_FAILED"}}');
INSERT INTO analytics.district_commercial_quarterly(dataset_version_id,period_id,commercial_district_id,
    industry_id,estimated_sales_krw,metric_status)
VALUES (6,1,1,1,9007199254740993,'{"estimated_sales_krw":{"status":"OBSERVED","reason":null}}');
INSERT INTO metadata.publication(publication_scope_code,publication_kind,dataset_version_id,publication_status,
    publication_policy_version,effective_at,decision_reason)
SELECT scope,'OBSERVED',v,'PUBLISHED','fixture-only','2024-01-04','fixture' FROM (VALUES
    ('OBSERVED:REGION_SEARCH:SEOUL:API',2),('OBSERVED:TRANSACTION_COUNT:ADMIN_DONG:SEOUL:APARTMENT:API',4),
    ('OBSERVED:ESTIMATED_SALES_KRW:COMMERCIAL_DISTRICT:SEOUL:CS100001:API',6),
    ('OBSERVED:MAP_OBJECTS:COMMERCIAL_DISTRICT:SEOUL:API',6)
) p(scope,v);
