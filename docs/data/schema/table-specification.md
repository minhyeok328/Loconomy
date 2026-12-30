# 테이블 명세

[설계 목차](README.md) · [ERD](physical-erd.md) · [인덱스](indexing-strategy.md) · [DB 불변조건](validation-strategy.md)

## 표기와 공통 제약

- A = 첫 적재 필수, B = M01 내 후속, C = 이후 확장. 조건부는 해당 기능의 근거 확보 후에만 도입한다. `?`만 NULL 허용이며 나머지는 NOT NULL이다. 각 표의 PK는 별도 표기가 없으면 `BIGINT GENERATED ALWAYS AS IDENTITY`다. 모든 물리 테이블에는 `created_at TIMESTAMPTZ`가 있다. View에는 별도 PK를 만들지 않는다.
- `→`는 FK다. PK와 같은 타입을 쓴다. `V`는 `dataset_version_id BIGINT → metadata.dataset_version`, `Q`는 `period_id BIGINT → core.period`다. Q는 분기만 허용한다(적재 검증). `U(...)`는 UNIQUE, `XOR`는 정확히 한 쪽만 존재하는 CHECK다. 참조 삭제는 RESTRICT가 기본이다. 키·내용 정정은 새 버전으로 만들며, 실행 상태와 게시 효력 종료 기록은 이력 보존을 전제로 갱신한다.
- 식별 코드·분류·URI·해시는 TEXT로 보존한다. 코드의 선행 0은 유지하고 필수 키의 빈 문자열은 거부한다. 고정 분류는 TEXT + CHECK다. 타입을 생략한 이름·버전·상태·참조 문자열·사유·범위 키는 TEXT다. 해시는 SHA-256이 기본이다. `T`는 UTC 기준 TIMESTAMPTZ, `D`는 한국 영업일 DATE, `N`은 유한한 NUMERIC, `I`는 INTEGER다. 원천 KST 시각은 시간대를 보존해 변환하고 날짜만 있는 증거에 임의 시각을 붙이지 않는다.
- 원화는 BIGINT(만원은 정확히 ×10,000), 면적 ㎡·거리 m·단가 KRW/㎡·비율은 N이다. 실제 건수는 0 이상 정수다. 합계는 범위를 확인하고 필요 시 정확한 N을 쓴다. 비율 0.05는 5%, %p는 별도 `_change_pp`다. 음수 층·증감률을 허용한다. 고정 소수 자릿수는 [S01](../contracts/decision-register.md) 실측 전 강제하지 않는다. BIGINT·NUMERIC 외부 표현은 [계약 03](../contracts/contracts-01-06.md#03-data-type--unit)의 문자열 기준을 유지한다.

## A · 출처와 재현

| 테이블 / PK | 한 행과 주요 컬럼 | 업무 키·제약 |
| --- | --- | --- |
| `metadata.data_source` / `data_source_id` | 제공 자료 하나. `source_code, source_name, provider_name` | U(source_code). 같은 기관이어도 공간 단위·제공 자료가 다르면 코드를 분리한다. |
| `metadata.source_snapshot` / `source_snapshot_id` | 한 원천의 수집 범위별 확보본. `data_source_id → data_source, scope_key, source_version?, artifact_uri, content_hash, completeness, published_date D?, published_at T?, collected_at T, available_at T?, availability_basis, availability_evidence_type, availability_evidence_ref?, revision_order BIGINT?` | U(data_source_id, scope_key, content_hash, collected_at). completeness는 PENDING/PARTIAL/COMPLETE/UNKNOWN. 같은 내용의 재확보는 이력이지 추가 관측이 아니다. |
| `metadata.etl_run` / `etl_run_id UUID` | 파이프라인 시도 하나. `pipeline_code, pipeline_version, run_status, started_at T?, finished_at T?, manifest_uri, error_summary?` | PENDING/RUNNING/SUCCEEDED/FAILED/CANCELLED. 시작·종료가 모두 있으면 종료 ≥ 시작. 상세 입력·설정·실패 위치는 Manifest에 둔다. |
| `metadata.dataset_version` / `dataset_version_id` | 논리 산출본 하나. `dataset_code, version, layer, schema_version, transform_version, manifest_uri, manifest_hash, row_count BIGINT, etl_run_id → etl_run` | U(dataset_code, version). layer는 CORE/ANALYTICS/FEATURE/PREDICTION. row_count ≥ 0. version은 입력 집합·정의·설정·변환에 대한 불변 식별자다. |
| `metadata.dataset_lineage` / `lineage_id` | 산출본에서 직접 입력 하나로 가는 간선. `output_dataset_version_id → dataset_version, input_dataset_version_id? → dataset_version, input_source_snapshot_id? → source_snapshot, dependency_role` | 두 입력 FK는 XOR. 자기 참조 금지. 각 입력 종류별로 값이 있는 행에 U(output_dataset_version_id, dependency_role, 해당 입력 FK). 다단 순환은 적재 검증으로 차단한다. |
| `metadata.quality_report` / `quality_report_id` | 실행·검사 대상별 판정. `etl_run_id → etl_run, V?, quality_rule_version, gate_status, report_uri, checked_at T` | PASS/FAIL/PENDING. 버전 생성 전 실패는 실행에만 연결한다. PASS에는 V 필수. 실행 성공만으로 품질 통과를 대신하지 않는다. |

### 버전 선택과 시간

1. `scope_key`는 수집 계약의 **공간 단위·영역, 관측 기간 [시작, 끝), 유형/업종·추가 필터, 추출 방식과 범위 정의 버전**을 정규화한 불변 키다. 원천과 함께 비교한다. 페이지 번호·재시도·수집 시각·파일명은 범위가 아니다. 요청 범위와 실제 수신 범위, 누락 페이지, 원본 행 위치는 Manifest에 기록한다. 축소 범위 백필을 전체 범위와 섞지 않는다.
2. 버전별 공식 공개 → 검증한 당시 아카이브 → 실제 수집 완료 순으로 확인한다. 원천 해시가 다르면 가용성도 별도로 검증한다. `availability_basis`의 VERIFIED는 OFFICIAL_PUBLICATION/VERIFIED_ARCHIVE/COLLECTION_SNAPSHOT 중 하나와 시각·증거 참조가 필요하다. UNKNOWN은 가용 시각 NULL로 제외한다. ASSUMED/ASSUMED_LAG는 가정과 `assumed_available_at`을 연구 Manifest에 남기며 Track A에만 허용한다. Track B는 해당 원본과 당시 존재 근거가 있는 VERIFIED만 쓴다. 후일 정정본에 초기 공개 시각을 복사하지 않는다.
3. 각 `(data_source_id, scope_key, as_of_at, track)`에서 **적격 완전본 하나**를 선택한다. 관측 범위·코드·경계·품질을 검사하고 `available_at <= as_of_at`인 COMPLETE만 남긴다(Track A의 명시적 가정은 별도 연구 시각). 검증된 발행 순서 `revision_order`가 있으면 그 순서, 아니면 증빙된 버전 가용 시각으로 최신 적격본을 판별한다. 동일 내용은 한 번만 쓴다. 상충하는 동순위·발행 순서 불명·서로 겹치는 수집 범위는 보류한다. 파일명·PK·마지막 적재 시각으로 승자를 만들지 않는다.
4. 같은 범위의 새 부분본이 있어도 이전 적격 완전본을 쓴다. 하나도 없으면 미관측으로 기록한다. 선택한 스냅샷에 대응하는 **정제 버전 하나**를 변환·스키마 계약에 맞춰 고정한다. 적재·집계 Manifest에 범위별 선택본과 제외 사유, 기준 시점, 트랙, 코드·경계·지표 버전을 남기고 lineage로 연결한다. 과거 재현은 이 조합으로만 한다. 학습 시 여러 기준일을 한 파일에 넣으면 선택 기록도 기준일별로 나눈다. 서로 다른 버전을 한 집계에 누적하지 않는다.

## A · 공통 차원과 거래

| 테이블 / PK | 한 행과 주요 컬럼 | 업무 키·제약 |
| --- | --- | --- |
| `core.region` / `region_id` | 행정 개체 하나. `region_type, region_name` | CITY/DISTRICT/ADMIN_DONG/LEGAL_DONG. 이름·변경 가능한 코드는 PK나 단독 업무 키가 아니다. |
| `core.commercial_district` / `commercial_district_id` | 개별 상권 하나. `district_name` | 행정동과 별개다. 원천 키는 시점별 매핑에서 검증한다. |
| `core.industry` / `industry_id` | 표준 업종 하나. `industry_code, industry_name` | U(industry_code). M01 핵심 3개로 코드 사전 자체를 제한하지 않는다. |
| `core.property_type` / `property_type_id` | 부동산 유형 하나. `property_type_code, property_type_name` | U(property_type_code). A는 APARTMENT, C는 OFFICETEL·ROW_MULTIFAMILY 추가. 계약 유형과 구별한다. |
| `core.period` / `period_id` | 관측 구간 하나. `period_type, start_date D, end_date_exclusive D` | U(period_type, start_date, end_date_exclusive). 시작 < 종료, [시작, 종료). DAY/MONTH/QUARTER/HALF_YEAR/YEAR/CUSTOM. 달력 마감과 원천 완전성은 다르다. |
| `core.sale_transaction` / `sale_transaction_id` | 버전 내 매매 관측 한 건. `V, source_record_key, property_type_id → property_type, legal_region_id? → region, raw_region_code?, raw_address?, raw_property_name?, contract_date D, sale_price_krw BIGINT, exclusive_area_m2 N, floor SMALLINT?, construction_year SMALLINT?, transaction_status, cancellation_date D?, cancellation_evidence_ref?` | U(V, source_record_key). 가격·면적 > 0. 법정동만 legal_region_id에 둔다. ACTIVE/CANCELLED/UNKNOWN. CANCELLED는 명시적 해제 근거가 필수다. 해제일이 있으면 CANCELLED이며 계약일 이후 또는 당일이다. |

`source_record_key`는 한 V 안의 원본 관측 위치로 되짚을 수 있는 키다. 행 번호, 가격·날짜·주소의 조합으로 버전 간 동일 계약을 추정하지 않는다. **집계는 선택한 V의 유효 ACTIVE 관측 ID별 한 번**이다. 정정 전 V는 남기고 새 완전본의 행 부재는 취소 이력으로 바꾸지 않는다. 이전 버전 교체와 거래 해제는 다른 사건이다. 취소 시점과 식별이 불확실하면 UNKNOWN으로 분리한다. 거래 ID별 출현 횟수·합계와 매핑 제외 내역을 함께 대조한다. `SUM(DISTINCT sale_price_krw)`는 같은 금액의 두 거래를 잃으므로 금지한다.

## A · 행정동·개별 상권 원천 Fact

네 테이블에는 `V, source_record_key, Q, raw_industry_code, industry_id? → industry, extra_dimension_key, metric_status JSONB`와 아래 공간 키·수치가 있다. 행정동 키는 `raw_region_code, region_id? → region(ADMIN_DONG)`, 상권 키는 `raw_district_code, commercial_district_id? → commercial_district`다. 미확인 내부 FK는 NULL이고 원천 코드는 남긴다.

| 테이블 / PK | 원천 Grain | 추가 수치 |
| --- | --- | --- |
| `core.admin_sales_fact` / `admin_sales_id` | V × 행정동 × 분기 × 업종 × 추가 차원 | 매출 |
| `core.admin_store_fact` / `admin_store_id` | V × 행정동 × 분기 × 업종 × 추가 차원 | 점포 |
| `core.district_sales_fact` / `district_sales_id` | V × 상권 × 분기 × 업종 × 추가 차원 | 매출 |
| `core.district_store_fact` / `district_store_id` | V × 상권 × 분기 × 업종 × 추가 차원 | 점포 |

- **매출**: `estimated_sales_krw BIGINT?, estimated_sales_count N?`. 확인한 원천 기준 0 이상이다. 음수 정정 예외는 삭제·절댓값 변환하지 않고 격리해 확인한다.
- **점포**: `store_count I?, similar_store_count I?, franchise_store_count I?, opening_store_count I?, closing_store_count I?, reported_opening_rate N?, reported_closing_rate N?`. 각각 일반·전체·프랜차이즈·개업·폐업 수와 원천 제공률이다. `SIMILR_INDUTY_STOR_CO`가 **전체**다. 원천 백분율은 소수 비율로 정규화한다. 재계산 개폐업률은 같은 모집단의 개업·폐업 수를 전체 점포 수로 나눈다. 분모가 0이거나 호환되지 않으면 NULL이며 제공률을 덮어쓰지 않는다.
- 각 테이블별 **두 UNIQUE**: U(V, source_record_key)와 U(V, 원천 공간 코드, Q, raw_industry_code, extra_dimension_key). 추가 차원은 코드북상 행을 구분하는 차원의 이름과 값을 정렬·길이 구분해 직렬화한다. 추가 차원이 없음이 확인될 때만 명시적 빈 조합을 쓴다. 미확인 차원·누락 키는 격리한다. 시간대별 매출처럼 열로 제공된 세부 값은 원본에 남기고 총액에 더하지 않는다.
- 매출과 점포는 **각자 선택한 V에서** 원천 키를 각각 검사한다. 동일 공간 단위·기간·업종·추가 차원 정의인지 확인하고, 매핑 후에도 두 입력에서 각각 `(공간 ID, Q, 업종 ID, 호환 추가 차원)`이 유일해야 한다. 원천이 다르므로 두 V의 ID 자체를 같게 조인하지 않는다. 중복이면 FAIL, 임의 선택·합산하지 않는다. 유일한 키의 합집합을 기준으로 각 Fact를 최대 한 번 연결한다. 한쪽에만 있는 키는 유지하고 반대쪽은 NULL/사유로 둔다. 검증된 비중복 차원 축약 없이 분기 Mart로 강제 통합하지 않는다.

## A · 시점별 매핑과 공간 경계

기간 열은 `valid_from D?, valid_to D?`다. 두 값이 있으면 시작 < 종료, 구간은 [시작, 종료)다. 시작일 미상은 과거 전체에 유효하지 않다. 종료일 NULL을 열린 구간으로 쓰려면 지속 중인 근거가 필요하다. 미확인 유효기간은 역사적 PIT에서 제외한다.

| 테이블 / PK | 한 행과 주요 컬럼 | 업무 키·제약 |
| --- | --- | --- |
| `core.region_boundary` / `boundary_id` | 한 행정 개체의 경계 버전. `V, region_id → region` + 기간·경계 공통 열 | U(V, region_id). 한 V는 같은 개체의 한 경계 시점을 나타낸다. |
| `core.commercial_district_boundary` / `boundary_id` | 한 개별 상권의 경계 버전. `V, commercial_district_id → commercial_district` + 기간·경계 공통 열 | U(V, commercial_district_id). 상권 간 중첩은 일괄 오류가 아니다. |
| `core.region_hierarchy` / `hierarchy_id` | 한 시점의 행정 상하 관계. `V, child_region_id → region, parent_region_id → region, relation_type` + 기간 | 자식 ≠ 부모. 확정 동일 계층에서 자식별 유효 부모 하나. 순환은 적재 차단. 행정동과 법정동 간 관계를 상하 1:1로 해석하지 않는다. |
| `core.region_code_mapping` / `mapping_id` | `raw_region_code, canonical_region_id? → region, boundary_id? → region_boundary` + 코드 공통 열 | 지역 코드·유효기간별 후보 또는 확정 대상 하나 |
| `core.district_code_mapping` / `mapping_id` | `raw_district_code, commercial_district_id? → commercial_district, boundary_id? → commercial_district_boundary` + 코드 공통 열 | 상권 코드·유효기간별 후보 또는 확정 대상 하나 |
| `core.industry_code_mapping` / `mapping_id` | `raw_industry_code, industry_id? → industry` + 코드 공통 열 | 업종 코드·분류 유효기간별 후보 또는 확정 대상 하나 |
| `core.transaction_region_mapping` / `mapping_id` | 거래 관측별 행정동 후보·판정. `V, sale_transaction_id → sale_transaction, region_id? → region, boundary_id? → region_boundary, mapping_method, mapping_status, mapping_basis` | V는 **매핑** 버전이다. U(V, sale_transaction_id, region_id, mapping_method)로 대상 후보 중복 방지. VERIFIED 행은 U(V, sale_transaction_id)로 최대 한 건. 대상 없는 미매칭 판정은 V·거래별 한 건만 허용한다. |
| `core.district_region_bridge` / `bridge_id` · **B 조건부** | 경계 쌍의 공간 관계. `V, commercial_district_id → commercial_district, region_id → region, district_boundary_id → commercial_district_boundary, region_boundary_id → region_boundary, mapping_method, intersection_area_m2 N?, allocation_weight N?, mapping_status, mapping_basis` | U(V, district_boundary_id, region_boundary_id, mapping_method). 교차 면적 ≥ 0. 검증되지 않은 가중치는 NULL이다. |

- 경계 공통 열은 `geom geometry(MultiPolygon,4326)?, source_crs?, geometry_status, validation_ref?`다. VALID/REPAIRED는 비어 있지 않은 유효 도형과 검증 근거가 필요하다. INVALID/REPAIR_FAILED/MISSING/PENDING이면 표준 geom은 NULL이다. 원본과 원 CRS를 보존하고 ST_IsValid 사유, ST_MakeValid 전후 타입·위상·면적을 확인한다. 저장은 경도·위도, 거리와 면적은 EPSG:5179 또는 검증한 Geography를 쓴다. 지도 표시용 단순화 본을 분석에 쓰지 않는다.
- 코드 공통 열은 `data_source_id → metadata.data_source, code_namespace, V, raw_name?, mapping_type, mapping_status, mapping_basis, allocation_weight N?` 및 기간이다. 동일 대상·방법·기간 후보의 재중복은 적재 검증에서 차단한다. mapping_status는 VERIFIED/CANDIDATE/AMBIGUOUS/UNMATCHED/CONFLICT/PENDING이다. VERIFIED는 대상과 근거가 필요하고, UNMATCHED는 대상이 없다. 경계 FK가 있으면 대상 필수, 경계의 소유 개체와 매핑 대상의 일치는 `(boundary_id, 개체 ID)` 복합 후보 키와 FK로 보장한다. Bridge의 양쪽도 같다.
- EXACT 확정 매핑은 `(data_source_id, code_namespace, V, 원천 코드)`가 같고 시작일이 확인된 행의 `daterange(valid_from, valid_to, '[)')` 중첩을 금지한다. [배제 제약](indexing-strategy.md)을 적용한다. MERGE/SPLIT은 이 규칙으로 일괄 금지하지 않는다. 확정 EXACT와 분할의 동시 충돌·모호한 경계점은 적재 시 격리한다. 검증한 배분만 0~1 가중치를 허용하고 완전 분할일 때만 동일 모집단·방법에서 합 1을 요구한다. 독립 공간 중첩은 합 1이 아니다.
- 집계는 기준 시점에 유효한 매핑 버전 한 개와 VERIFIED 관계만 쓴다. HISTORICAL과 HARMONIZED는 다른 V다. 후보 N개를 원거래에 펼치지 않는다. 매핑이 안 된 거래는 원천에 남기고 미배정 건수·금액을 별도 보고한다. 공간 실패로 정상 매출·점포·거래까지 지우지 않는다.

## B · 집계와 읽기

물리 Mart의 각 U가 한 행의 Grain이다. `V`는 입력 원천이 아니라 **결과** 버전이다. 지역·상권·유형·업종 FK는 각각 region(ADMIN_DONG)·commercial_district·property_type·industry를 참조한다. 모든 Mart에 `Q, metric_status JSONB`를 둔다.

| 테이블 / PK | 업무 키 | 지표 |
| --- | --- | --- |
| `analytics.residential_quarterly` / `residential_quarterly_id` | U(V, region_id, property_type_id, Q) | `transaction_count BIGINT?, total_sale_price_krw N?, sample_count BIGINT, median_price_krw N?, mean_price_krw N?, median_price_per_m2_krw N?, mean_price_per_m2_krw N?, price_qoq N?, price_yoy N?, count_qoq N?, count_yoy N?` |
| `analytics.admin_commercial_quarterly` / `admin_commercial_quarterly_id` | U(V, region_id, industry_id, Q) | 상업 공통 지표 |
| `analytics.district_commercial_quarterly` / `district_commercial_quarterly_id` | U(V, commercial_district_id, industry_id, Q) | 상업 공통 지표 |

- 주거는 거래별 `sale_price_krw / exclusive_area_m2`를 소수로 계산한 뒤 중위값을 구한다. `median_price_per_m2_krw`는 계약의 `median_price_per_sqm_krw`와 같다. price 계열 변화의 기준은 이 단가다. 유효 표본 수는 0 이상이며 거래 수가 있으면 이를 넘지 않는다. 표본 0이면 가격은 NULL, 거래량 0은 수집 완전성과 부재가 확인될 때만 허용한다. 저표본은 N과 경고를 표시한다. 4분기 보조 통계는 원거래를 풀링하며 본 분기 지도와 섞지 않는다.
- 상업은 Core의 매출 2개와 점포 7개 수치를 같은 이름·단위로 보존하되 점포 건수는 BIGINT로 넓힌다. 추가로 `opening_rate N?, closing_rate N?, sales_qoq N?, sales_yoy N?, store_qoq N?, store_yoy N?`를 둔다. store 계열은 [집계 계약](../contracts/aggregation.md)에 따라 비교 양쪽의 동일한 원천 점포 정의를 쓰고 지표 버전에 모집단을 명시한다. 개폐업률 분모와 혼동하지 않는다. 점포 수는 기간 합산하지 않는다. M01은 복수 업종 합계·점포당 매출을 만들지 않는다.
- QoQ·YoY는 같은 범위의 완료 분기에서 달력상 직전·전년 동기 대비 `(당기-기준)/기준`이다. 기준 0·결측·정의 불일치는 NULL이다. `metric_status`에는 허용된 지표 키별 `status`와 `reason`만 둔다. OBSERVED/DERIVED면 값이 있고 사유 없음, MISSING이면 값 NULL과 [계약 08](../contracts/contracts-08-12.md#08-missing-data) 사유, NOT_APPLICABLE이면 값 NULL이다. DB에서 객체·필수 키·수치와 상태의 일치를 검사하고 적재 단계에서 전체 키·사유·정의 버전을 검사한다. 키 누락을 허용하는 NULL CHECK에 의존하지 않는다.
- `analytics.map_region_metrics`와 `analytics.map_district_metrics`는 일반 View다. 게시 ID·지표 코드·공간 ID·분기·유형 또는 업종별로 값·단위·상태·경계 버전을 반환한다. `analytics.cross_market_quarterly`는 선택한 주거 유형 하나와 업종 하나의 독립 집계를 각각 행정동×분기에서 유일하게 만든 뒤 연결하는 조회 정의다. 조합 결과를 다시 합산하지 않는다. 대형 통합 Fact는 없다.

## B · 모델 입력과 실행

| 테이블 / PK | 한 행과 주요 컬럼 | 업무 키·제약 |
| --- | --- | --- |
| `metadata.feature_version` / `feature_version_id` | 과제별 입력 Snapshot. `task_code, V, definition_version, evaluation_track, as_of_at T?, manifest_uri` | U(task_code, V, definition_version, evaluation_track). V는 기준일별 입력 집합까지 식별한다. A/B/SERVING 구분. 여러 기준일은 Parquet 행별 as_of_at 필수. |
| `metadata.label_version` / `label_version_id` | 과제별 타깃 정의. `task_code, definition_version, definition_uri, definition_hash` | U(task_code, definition_version). 임계값·적격성 변경은 새 버전이다. |
| `metadata.model_version` / `model_version_id` | 불변 모델 Artifact 하나. `task_code, model_name, model_version, mlflow_run_id, artifact_uri, artifact_hash, training_feature_version_id → feature_version, label_version_id → label_version, evaluation_track` | U(task_code, model_name, model_version). 학습 입력·라벨의 과제가 같아야 한다. 실험·분할·Seed·평가는 MLflow, 서비스는 버전·해시를 참조한다. |
| `core.industry_scope` / `industry_scope_id` | 승인 가능한 업종 범위 하나. `scope_code, scope_type, industry_id? → industry` | U(scope_code). SINGLE은 업종 필수·업종당 하나, ALL은 업종 NULL·전체 범위 하나. 종류별 부분 UNIQUE로 보호한다. ALL은 독립 검증 대상이지 개별 업종 승인 와일드카드가 아니다. |
| `metadata.prediction_run` / `prediction_run_id UUID` | 배치 한 번, 모델·범위·기준 분기·Horizon 하나. `model_version_id → model_version, feature_version_id → feature_version, task_code, property_type_id? → core.property_type, industry_scope_id? → core.industry_scope, origin_period_id → core.period, target_period_id → core.period, horizon SMALLINT, as_of_at T, run_status, started_at T, finished_at T?, manifest_uri` | ML-02/03만. 실행 상태는 etl_run과 같다. 모델과 서빙 Feature 과제 일치, 학습·추론 입력 정의 호환, 종료 ≥ 시작. 재시도는 새 실행 ID다. |
| `predictions.ml02_price_forecast` / `prediction_id` | `region_id → core.region, property_type_id → core.property_type, predicted_change_rate N?, lower_bound N?, upper_bound N?` + 결과 공통 열 | U(prediction_run_id, region_id, property_type_id, origin_period_id, horizon). 행정동별 기준 분기 대비 목표 분기 단가 누적 변동률이다. 상·하한은 모두 NULL 또는 모두 존재하고 하한 ≤ 상한이다. |
| `predictions.ml03_decline_forecast` / `prediction_id` | `commercial_district_id → core.commercial_district, industry_scope_id → core.industry_scope, decline_probability N?` + 결과 공통 열 | U(prediction_run_id, commercial_district_id, industry_scope_id, origin_period_id, horizon). 특정 목표 분기의 쇠퇴 확률 0~1이다. 누적·폐업 확률이 아니다. |

결과 공통 열은 `prediction_run_id UUID → metadata.prediction_run, model_version_id → metadata.model_version, feature_version_id → metadata.feature_version, origin_period_id → core.period, target_period_id → core.period, horizon SMALLINT, predicted_at T, generation_status, explanation_ref?`다. GENERATED만 예측값 필수, FAILED/NOT_ELIGIBLE은 값·구간·설명 NULL이다. Horizon은 1~4다. 실행의 `(prediction_run_id, model_version_id, feature_version_id, origin_period_id, target_period_id, horizon, 해당 유형 또는 업종 범위 FK)`를 과제별 UNIQUE 대상으로 두고 각 결과에서 **모두 NOT NULL인 해당 키**로 복합 FK를 건다. 적재 때 양쪽 기간이 분기이고 실제 달력 차이가 Horizon과 일치하며 목표가 예측 시점에 미래인지 확인한다. 대리 키 차를 쓰지 않는다.

ML-01은 실시간 요청별 매매 추정가(KRW)다. 승인한 모델·입력 정의·기준 시점과 요청별 추론 식별자를 연결하되 요청과 응답을 일괄 영구 저장하지 않는다. 필요할 때만 `features.ml01_serving_context`를 도입한다. PK `context_id`, U(`feature_version_id → metadata.feature_version, region_id → core.region, property_type_id → core.property_type, as_of_at T`), `context_ref`로 버전 고정 입력을 참조한다. ML-02·03은 우선 파일 기반 배치다.

학습 Snapshot에는 원천·매핑·지표·라벨 버전, 표본별 PIT와 학습 적격성, 타깃 관측 버전·공개 시점, Fold를 남긴다. 결측을 대체한 값을 원천이나 관측 통계로 되돌려 쓰지 않는다. ML-03은 세 신호 모두 평가 가능할 때만 기본 지도학습에 쓰고 일부만 관측한 표본은 별도 민감도 실험에 둔다. 판정 가능 여부와 학습 적격성은 별개다.

## B · 승인과 게시

| 테이블 / PK | 한 행과 주요 컬럼 | 업무 키·제약 |
| --- | --- | --- |
| `metadata.model_approval` / `model_approval_id` | 한 모델·승인 범위의 결정 사건. `model_version_id → model_version, task_code, property_type_id? → core.property_type, industry_scope_id? → core.industry_scope, horizon SMALLINT?, decision_seq BIGINT, approval_status, evaluation_report_uri?, approval_policy_version, decision_reason, decided_by, decided_at T` | PENDING/APPROVED/REJECTED/REVOKED. 결정 순번은 양수이며 U(model_version_id, decision_seq). APPROVED에는 Track B 평가 근거와 명시적 결정 필수. 철회는 기존 승인 행을 삭제하지 않고 같은 범위에 사건을 추가한다. |
| `metadata.publication` / `publication_id` | 한 범위의 게시 시도·효력 이력. `publication_scope_code, publication_kind, V?, prediction_run_id UUID? → prediction_run, model_approval_id? → model_approval, publication_status, publication_policy_version, effective_at T?, ended_at T?, decision_reason` | PUBLISHED/WITHHELD/WITHDRAWN. PUBLISHED는 효력 시작 필수·종료 NULL, WITHHELD는 둘 다 NULL, WITHDRAWN은 시작·종료 모두 있고 종료 ≥ 시작. 활성 범위 부분 UNIQUE는 [인덱스 전략](indexing-strategy.md)을 따른다. |

**조건부 참조는 NULL을 와일드카드로 해석하지 않는다.** model_approval과 prediction_run의 모델·과제는 model_version의 U(model_version_id, task_code)에 대한 복합 FK다. 과제별 CHECK는 다음과 같다. 조건부 비교에 `IS NOT NULL`을 명시해 SQL의 UNKNOWN 통과를 막는다.

| 과제 | property_type_id | industry_scope_id | horizon | 승인 단위 |
| --- | --- | --- | --- | --- |
| ML-01 | 필수 | NULL | NULL | 유형별 실시간 추정, 배치 실행 없음 |
| ML-02 | 필수 | NULL | 필수 1~4 | 유형 × Horizon |
| ML-03 | NULL | 필수 | 필수 1~4 | 전체 또는 단일 업종 범위 × Horizon |

| publication_kind | V | prediction_run_id | model_approval_id | 게시 대상 |
| --- | --- | --- | --- | --- |
| OBSERVED | 필수 | NULL | NULL | 검증한 Mart 버전 |
| REALTIME | NULL | NULL | 필수 | ML-01 승인과 해당 모델의 서빙 계약 |
| FORECAST | NULL | 필수 | 필수 | ML-02 또는 ML-03 실행과 해당 승인 |

1. DB는 위 FK 존재·조합·활성 유일성을 보장한다. `publication_scope_code`는 종류·지표 또는 과제·대상 공간 수준/영역·유형 또는 업종 범위·해당 Horizon·서비스 채널로 구성한 정규 키다. 같은 공개 슬롯을 바꿀 때 모델·버전·실행 ID나 갱신 시각으로 새 범위를 만들지 않는다. 관측 이력 묶음은 하나의 게시 버전으로 선택한다. 특정 기준 분기를 독립 제공하는 슬롯만 그 분기를 키에 포함한다.
2. 게시 트랜잭션은 범위와 관련 모델의 결정 기록을 직렬화하고 기준 게시본이 바뀌지 않았는지 재확인한다. 단일 FK로 증명할 수 없는 **실행 ↔ 승인 ↔ 게시 범위**를 검증한다. FORECAST는 성공한 실행과 참조 승인에서 모델 버전·과제·해당 유형 또는 업종 범위·Horizon 전부가 일치해야 한다. ML-01도 요청 유형과 실제 서빙 모델 버전이 승인과 일치해야 한다. 해당 모델·정확한 범위의 최신 결정 순번을 확인하고 지정한 승인 자체가 현재 APPROVED여야 한다. 과거 APPROVED 행이 존재한다는 검사만으로는 부족하다.
3. 관측은 지표별 품질과 이용 조건을 확인한다. 예측은 추가로 Track B 평가·입력 호환·서빙 품질 및 결과의 GENERATED 상태가 필요하다. 기존 게시본 종료와 신규 활성화를 한 트랜잭션으로 전환한다. 실패 시 롤백하고 실패 사유는 별도 기록한다. 기존본도 현재 유효할 때만 유지한다.
4. 철회는 동일 잠금 순서로 REVOKED 기록과 영향 게시본 종료를 함께 반영한다. 게시용 읽기 경로는 요청마다 현재 승인·게시 상태를 확인한다. 캐시 적중도 예외가 아니다. 전환·철회 전 읽던 요청은 응답 직전 버전을 재검사해 바뀌면 폐기한다. 확인할 수 없으면 수치·설명을 제공하지 않는다. 캐시를 쓰게 되면 게시·승인 ID로 키를 분리하고 철회 범위를 즉시 무효화한다. 재검증 불가능한 공유 캐시·TTL 단독 통제는 허용하지 않는다. 재승인도 새 게시 결정 없이 이전 값을 되살리지 않는다.

## 조건부 대상과 확장 경계

- B 조건부 `core.commercial_change_fact`: PK `commercial_change_id`, `V, source_record_key, raw_district_code, commercial_district_id? → commercial_district, Q, change_indicator_code?`. U(V, source_record_key)와 U(V, raw_district_code, Q). 개별 상권 기준 자료만 담고 업종별 복제는 금지한다. 다른 공간 자료는 별도 Grain이다.
- B 조건부 인구·거시 입력은 각각 원천 지역×월×세부 차원, 통계 계열×원천 관측 기간을 보존한 파일과 버전 참조로 시작한다. 월별 주민등록 저량은 분기 내 합산하지 않는다. 좌표는 위치 수준·방법·이용 근거가 확인된 개체만 `geometry(Point,4326)`로 관리한다. 직선거리 m와 이동 시간을 구별한다.
- 식별 검증 뒤에만 `core.transaction_identity`, `core.parcel`, `core.property_complex`, `core.building`을 독립 PK로 도입한다. 이때 sale_transaction에 각각 `transaction_identity_id, parcel_id, property_complex_id, building_id` 선택 FK를 추가할 수 있다. 원천별 충돌·다중 후보는 별도 버전별 후보 기록으로 유지하고 확정 FK에 넣지 않는다. C의 `core.property_unit`은 건축물과 별개다.
- C의 `core.lease_transaction`은 매매와 다른 계약 관측으로 보증금 KRW와 월세 KRW/month를 분리한다. `core.commercial_rent_fact`·`core.commercial_vacancy_fact`는 공식 조사 권역×유형×기간이다. 개별 상권 실측값으로 복제하지 않는다. 시설과 AN-01 분류·시장 상관 분석은 원천·실행 버전과 Grain을 검증할 때 상세화한다.
