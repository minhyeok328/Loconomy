# 물리 ERD · Loconomy

[목차](README.md) · [컬럼과 제약](table-specification.md) · [DB 불변조건](validation-strategy.md)

PostgreSQL 한 DB에서 PostGIS를 사용하고 책임별로 다섯 스키마를 둔다. 아래 그림은 같은 테이블을 대문자로 표시한다. 왼쪽 `||`는 자식당 부모 하나, `o|`는 부모가 없거나 하나, 오른쪽 `o{`는 부모당 자식 0개 이상, `o|`는 최대 하나다. 주요 FK를 표시하며, 반복되는 버전·기간 FK와 과제별 조건은 표 명세를 따른다. **관계선은 합계가 보존되는 JOIN을 보증하지 않는다.**

| 위치 | 책임 | 접근 경계 |
| --- | --- | --- |
| 파일·Manifest | Raw 원본, Processed Parquet, GeoParquet, 학습 Snapshot과 상세 처리 이력 | 허용된 보존 범위에서 해시로 재현한다. 비밀키와 원본은 저장소에 넣지 않는다. |
| `core` | 원천 Grain을 보존한 Fact·차원·경계·매핑 | ETL이 적재한다. 모델은 검증 범위에서 읽고 서비스는 원본 후보를 노출하지 않는다. |
| `analytics` | 분기별 집계와 읽기 View | ETL이 집계한다. 서비스는 게시한 지표와 경계 버전만 읽는다. |
| `features` | 필요한 서빙 입력만 참조 | 학습 파일의 복제본이나 별도 Feature Store를 만들지 않는다. |
| `predictions` | ML-02·03 배치 결과 | 배치 실행이 쓴다. 일반 사용자 조회 역할에 내부 결과 테이블 직접 읽기 권한을 주지 않는다. |
| `metadata` | 출처·버전·실행·품질·승인·게시 | 파이프라인은 담당 실행을 기록하고 게시 주체가 승인·게시를 관리한다. API는 제한된 읽기 경로만 쓴다. |
| MLflow | 실험·평가·Artifact·Registry | 모델 등록과 서비스 승인은 별개다. |

## 1. 출처와 계보

```mermaid
erDiagram
    DATA_SOURCE ||--o{ SOURCE_SNAPSHOT : supplies
    ETL_RUN ||--o{ DATASET_VERSION : creates
    ETL_RUN ||--o{ QUALITY_REPORT : checks
    DATASET_VERSION o|--o{ QUALITY_REPORT : assessed
    DATASET_VERSION ||--o{ DATASET_LINEAGE : output
    DATASET_VERSION o|--o{ DATASET_LINEAGE : input
    SOURCE_SNAPSHOT o|--o{ DATASET_LINEAGE : raw_input
```

계보의 두 입력 중 하나만 연결한다. 결과 버전을 거슬러 올라가면 선택한 완전본과 수집 범위, 당시 가용 시각의 근거가 나와야 한다. 같은 원천의 여러 버전을 보관해도 기준 시점별 같은 범위에서는 하나만 집계한다.

## 2. 주거와 행정구역

```mermaid
erDiagram
    PROPERTY_TYPE ||--o{ SALE_TRANSACTION : type
    DATASET_VERSION ||--o{ SALE_TRANSACTION : observation
    REGION o|--o{ SALE_TRANSACTION : legal_dong
    REGION ||--o{ REGION_HIERARCHY : parent
    REGION ||--o{ REGION_HIERARCHY : child
    REGION ||--o{ REGION_BOUNDARY : shape
    REGION o|--o{ REGION_CODE_MAPPING : target
    REGION_BOUNDARY o|--o{ REGION_CODE_MAPPING : boundary
    DATA_SOURCE ||--o{ REGION_CODE_MAPPING : namespace
    SALE_TRANSACTION ||--o{ TRANSACTION_REGION_MAPPING : candidate
    REGION o|--o{ TRANSACTION_REGION_MAPPING : admin_dong
    REGION_BOUNDARY o|--o{ TRANSACTION_REGION_MAPPING : mapped_with
    DATASET_VERSION ||--o{ TRANSACTION_REGION_MAPPING : mapping_version
```

법정동은 행정동이 아니다. 거래 관측 하나에 여러 후보가 있어도 선택한 매핑 버전의 VERIFIED 행은 최대 하나다. 건축물 후보나 단지 대표점으로 개별 건축물을 확정하지 않는다.

## 3. 상업과 공간 연결

```mermaid
erDiagram
    REGION o|--o{ ADMIN_SALES_FACT : area
    REGION o|--o{ ADMIN_STORE_FACT : area
    COMMERCIAL_DISTRICT o|--o{ DISTRICT_SALES_FACT : area
    COMMERCIAL_DISTRICT o|--o{ DISTRICT_STORE_FACT : area
    INDUSTRY o|--o{ ADMIN_SALES_FACT : category
    INDUSTRY o|--o{ ADMIN_STORE_FACT : category
    INDUSTRY o|--o{ DISTRICT_SALES_FACT : category
    INDUSTRY o|--o{ DISTRICT_STORE_FACT : category
    COMMERCIAL_DISTRICT o|--o{ COMMERCIAL_CHANGE_FACT : official
    COMMERCIAL_DISTRICT o|--o{ DISTRICT_CODE_MAPPING : target
    INDUSTRY o|--o{ INDUSTRY_CODE_MAPPING : target
    COMMERCIAL_DISTRICT ||--o{ COMMERCIAL_DISTRICT_BOUNDARY : shape
    COMMERCIAL_DISTRICT_BOUNDARY o|--o{ DISTRICT_CODE_MAPPING : boundary
    COMMERCIAL_DISTRICT_BOUNDARY ||--o{ DISTRICT_REGION_BRIDGE : district_shape
    REGION_BOUNDARY ||--o{ DISTRICT_REGION_BRIDGE : region_shape
    COMMERCIAL_DISTRICT ||--o{ DISTRICT_REGION_BRIDGE : district
    REGION ||--o{ DISTRICT_REGION_BRIDGE : region
```

네 Fact는 각자 데이터 버전과 분기를 필수 참조한다. 원천 키가 있어도 내부 지역·업종은 미확인일 수 있다. 매출과 점포 사이에 필수 FK를 걸지 않는다. 양쪽의 공간 단위·관측 키가 각각 유일해야 0 또는 1개씩 연결한다. 공식 상권변화지표는 업종 차원이 없다. Bridge와 공식 변화지표는 조건부다.

## 4. 분기별 집계

```mermaid
erDiagram
    DATASET_VERSION ||--o{ RESIDENTIAL_QUARTERLY : versions
    DATASET_VERSION ||--o{ ADMIN_COMMERCIAL_QUARTERLY : versions
    DATASET_VERSION ||--o{ DISTRICT_COMMERCIAL_QUARTERLY : versions
    PERIOD ||--o{ RESIDENTIAL_QUARTERLY : quarter
    PERIOD ||--o{ ADMIN_COMMERCIAL_QUARTERLY : quarter
    PERIOD ||--o{ DISTRICT_COMMERCIAL_QUARTERLY : quarter
    REGION ||--o{ RESIDENTIAL_QUARTERLY : area
    PROPERTY_TYPE ||--o{ RESIDENTIAL_QUARTERLY : type
    REGION ||--o{ ADMIN_COMMERCIAL_QUARTERLY : area
    COMMERCIAL_DISTRICT ||--o{ DISTRICT_COMMERCIAL_QUARTERLY : area
    INDUSTRY ||--o{ ADMIN_COMMERCIAL_QUARTERLY : category
    INDUSTRY ||--o{ DISTRICT_COMMERCIAL_QUARTERLY : category
```

주거·상업은 독립 집계 후 유형과 업종을 고정하고 행정동×분기로 결합한다. 상권을 행정동으로 복제하지 않는다. 지도 View는 집계와 호환되는 경계 버전을 사용하고 표시용 Geometry는 분석 도형과 분리한다.

## 5. 학습·예측·승인·게시

```mermaid
erDiagram
    DATASET_VERSION ||--o{ FEATURE_VERSION : inputs
    FEATURE_VERSION ||--o{ ML01_SERVING_CONTEXT : optional_context
    FEATURE_VERSION ||--o{ MODEL_VERSION : training
    LABEL_VERSION ||--o{ MODEL_VERSION : target
    INDUSTRY o|--o| INDUSTRY_SCOPE : single
    MODEL_VERSION ||--o{ PREDICTION_RUN : executes
    FEATURE_VERSION ||--o{ PREDICTION_RUN : inference
    PROPERTY_TYPE o|--o{ PREDICTION_RUN : residential
    INDUSTRY_SCOPE o|--o{ PREDICTION_RUN : commercial
    PREDICTION_RUN ||--o{ ML02_PRICE_FORECAST : forecasts
    PREDICTION_RUN ||--o{ ML03_DECLINE_FORECAST : forecasts
    REGION ||--o{ ML02_PRICE_FORECAST : area
    COMMERCIAL_DISTRICT ||--o{ ML03_DECLINE_FORECAST : area
    PROPERTY_TYPE ||--o{ ML02_PRICE_FORECAST : type
    INDUSTRY_SCOPE ||--o{ ML03_DECLINE_FORECAST : scope
    MODEL_VERSION ||--o{ MODEL_APPROVAL : decision
    PROPERTY_TYPE o|--o{ MODEL_APPROVAL : residential
    INDUSTRY_SCOPE o|--o{ MODEL_APPROVAL : commercial
    MODEL_APPROVAL o|--o{ PUBLICATION : authorizes
    PREDICTION_RUN o|--o{ PUBLICATION : batch
    DATASET_VERSION o|--o{ PUBLICATION : observed
```

ML-01은 실시간 승인 모델로 추론하고 모든 요청을 영속화하지 않는다. 배치 한 번은 ML-02 또는 ML-03 한 과제·범위·Horizon에만 속한다. 게시 행의 세 선택 FK는 임의 조합이 아니다. 관측은 결과 버전, 실시간은 승인, 배치는 실행과 일치하는 승인이 필요하다. 게시 범위당 활성본은 최대 한 개다. 승인 철회 뒤에는 게시 이력이나 캐시가 남아도 제공하지 않는다.
