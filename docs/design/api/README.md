# TASK-005 · REST API와 데이터 응답 계약

[Issue #6](https://github.com/minhyeok328/Loconomy/issues/6) · [OpenAPI 3.1 계약](openapi.json) · [검토 기록](validation.md)

지도에서 본 값과 상세가 같은 관측·게시 기준을 써야 한다. 자료가 없는 것과 값이 0인 것을 구별하고, 승인되지 않은 예측은 브라우저까지 보내지 않는다. 이 문서는 구현 기준이다. FastAPI·UI·ETL·마이그레이션 구현, 모델 승인, 공개 배포가 아니다.

## 호출과 구현 범위

| HTTP · 경로 (/api/v1) | 소비 화면과 역할 | 최초 범위 |
| --- | --- | --- |
| GET /map/boundary-assets | 서울시·자치구·행정동의 호환 정적 에셋과 버전 발견 | M01 |
| GET /map/metrics | 공간 Grain×분기×단일 지표의 지도 색상·범례용 응답 | M01 |
| GET /map/objects | Viewport에 해당하는 검증된 상권/부동산 표시 객체 | M01, 객체별 검증 조건부 |
| GET /regions/search | 자치구·행정동 이름, 지도 이동 기준점(가용 시) | M01 |
| GET /subjects/{kind}/{id} | 선택 패널의 요약 및 독립 상세의 시계열 | M01, 대상별 검증 조건부 |
| GET /subjects/{kind}/{id}/sales | 유효 매매 목록, 분기·유형·페이지 | M01, 개별 물건은 검증 조건부 |
| POST /estimates/sale-price | ML-01 개별 추정, 명시적 사용자 요청만 실행 | M01 첫 수직 기능 |
| GET /commercial-districts/{id}/decline-forecasts | ML-03 개별 상권·업종 범위별 게시 배치 | M01 첫 수직 기능 |
| GET /regions/{id}/price-forecasts | ML-02 행정동·유형별 게시 배치 | M01 내 후속 최소 구현 |
| GET /comparisons | 동일 유형 2~3개를 한 기준으로 조회. 비교함에 한 개를 담는 것은 클라이언트 상태 | M03 |

- **M01:** 서울 아파트 매매, 행정동 및 개별 상권 지도·요약·상세, 한식음식점·미용실·커피-음료 **각각**, 기초 상관·Ablation. 데이터 목표 기간은 2021~2025년과 최신 가용 자료이며 실제 제공 커버리지는 별도다. 부동산 마커/상세/거래 연결은 확인 가능한 식별·좌표에 한한다. 단지 코드를 개별 건축물 근거로 쓰지 않는다.
- **M02:** 오피스텔·연립/다세대·전월세, 추가 업종·인구·시설·거시, 공식 조사 지역의 임대료/공실률, AN-01과 시차 분석. 확인된 데이터에 타입을 추가하며 없는 값을 M01 예시로 선구현하지 않는다.
- **M03:** 비교·목적별 우선순위와 33개 기능, 필수 모델 승인 및 v1.0 검수. 상세·비교의 목적 선택은 UI의 지표 우선순위이며 관측 수치의 정의를 바꾸지 않는다. 일부 게시로 필수 커버리지나 합격 기준을 줄이지 않는다.
- URL의 v1은 응답 호환성 버전일 뿐 서비스 v1.0 출시를 뜻하지 않는다. 새 응답 필드/enum 등을 추가할 때는 strict schema 소비자와 동시 갱신을 확인한다. 호환 불가 변경은 새 계약 버전으로 다룬다. 실제 호스팅·외부 지도 공급자·배포는 여기서 정하지 않는다.

[마일스톤](../../planning/mvp-scope.md#개발-마일스톤) · [기능 요구사항](../../planning/functional-requirements.md) · [UI 동선](../ui-ux-design.md)

## 요청 검증과 목록

| 조건 | 서버 계약 |
| --- | --- |
| period | 필수 KST YYYYQ1~Q4. 달력 마감과 원천 완전성 분리. 상세 from_period~period는 최대 24개 달력 분기(초기 한도). 시작이 끝보다 늦으면 422. |
| 주거 지도 | M01 ADMIN_DONG + APARTMENT. transaction_count, median_price_per_sqm_krw 및 분기별 확보 지표. 자치구 지표는 그 단위에서 별도로 검증·게시된 경우만 제공. 행정동 중위값들을 평균 내서 자치구 가격을 만들지 않는다. |
| 상업 지도 | ADMIN_DONG 또는 COMMERCIAL_DISTRICT + 단일 industry_code. estimated_sales_krw, store_count, opening_store_count, closing_store_count 및 근거 있는 변화율. 개별 상권과 공식 행정동 결과를 서로 대신하지 않는다. M01 복수 업종 합계·점포당 매출 금지. |
| 예측 지도 | price_change_forecast는 ADMIN_DONG + property_type, decline_forecast는 COMMERCIAL_DISTRICT + industry_code. 두 경우 period는 origin_period, horizon은 필수(1~4). ALL 범위가 독립 검증·승인될 경우 상세 조회에서 명시적으로 요청하며 개별 업종 기본값이나 와일드카드로 쓰지 않는다. 관측 레이어에는 horizon을 받지 않는다. |
| 상세·매매 | summary는 기준 분기 metrics + 빈 series, detail은 같은 요약과 필요 이력. 기본 이력은 최대 8개 분기(초기 한도). /sales는 ADMIN_DONG과 검증된 PROPERTY만; 정정·취소 기준이 적용된 게시 관측을 사용한다. 주거 유형은 M01에서 APARTMENT 기본, 개별 대상은 식별된 유형과 일치해야 한다. 상업 상세는 단일 업종 명시 시 해당 업종을 선택하며, 생략하면 가능한 핵심 업종을 각자 구분해 보여준다. |
| 목록 | 검색·Viewport·매매에서 limit 기본 30, 최대 100. 상한은 성능 측정 전 제품 정책이 아닌 초기 구현 기준. 서버가 발행한 불투명 cursor는 정규화한 필터·페이지 크기·정렬·게시/경계 문맥에 묶인다. 마지막 페이지 next_cursor:null. 다른 필터에 사용하면 422, 버전 갱신으로 만료되면 409로 첫 페이지 재요청. |
| 검색/정렬 | q의 앞뒤 공백 정리, 빈 문자열 거부. 이름 일치 품질 우선, 동점은 고정 이름 키·ID. 매매는 계약일 내림차순+ID, Viewport는 ID 오름차순. 순서 키는 서버에서 형식에 맞는 값(수치 ID 등)으로 비교한다. |
| Viewport | bbox=west,south,east,north, zoom 0~24. 경도 [-180,180], 위도 [-90,90], 최소값 < 최대값. 서울과 겹치지 않는 유효 범위는 빈 features; 순서·값 범위 자체가 틀리면 422. 안정적 ID를 쓰고 같은 화면에서 오래된 응답을 버린다. |
| 비교 | 같은 대상을 중복 지정하거나, 4개 이상, 서로 다른 유형·상권 업종 범위를 섞으면 422. 실거래·상업 지표의 유형/업종 및 공간 Grain, 관측 기간, 지표 정의·단위·자료 버전·공간 기준이 **동일 비교 지표별로** 맞아야 한다. 호환 근거가 없으면 409. 서로 다른 출처의 Dataset ID를 강제로 같게 맞추지 않는다. 비교에서는 ML-01을 재실행하지 않는다. |

연결이 가능한 지표별 세부 필터는 [집계 계약](../../data/contracts/aggregation.md)과 [물리 읽기 뷰](../../data/schema/table-specification.md)를 따른다. from_period, q, limit 등의 수치는 자료·성능 검증 단계에서 확인한다. 알 수 없는 쿼리 키, 리스트 형태가 아닌 중복 키, 명시되지 않은 조합은 조용히 무시하지 않는다. 향후 구현 대상(Preview 미제공 기능)과 필터 오류를 UI에서 구별한다.

## 지역 검색의 현재 구현

`GET /api/v1/regions/search?q=이름&period=2023Q2`는 **그 분기에 게시된 지역 사전**에서만 찾는다. DB에 이름이나 도형이 있다는 사실만으로는 검색에 나오지 않는다. 사전은 있는데 이름이 없으면 **200과 빈 목록**, 사전이 없거나 검증·게시가 철회되면 **503**이다. 새 DB에는 사전이나 게시를 자동 생성하지 않는다.

- **분기와 이름:** `analytics.region_search_entry`는 관측 Mart 버전별 분기·경계·당시 표시명을 고정한다. 분기 전체를 덮는 명시적인 양쪽 유효일과 하나의 경계 버전이 필요하다. 중간 개편·미상 기간·혼합 버전은 부분 목록으로 대신하지 않는다. 경계를 바꾸지 않고 다시 게시해도 이전 페이지 커서는 무효다.
- **좌표와 ID:** WGS84 유효 도형에서 PostGIS `ST_PointOnSurface`로 지도 이동 위치를 구한다. 도형이 없거나 검증되지 않았어도 해당 분기의 검증된 사전 이름은 찾을 수 있고 좌표는 `null`이다. 상위 자치구와 지도 Feature ID도 검증한 계층/정적 에셋을 연결하기 전에는 `null`이다.
- **게시 조건:** `0003_region_search`는 [물리 계약](../../data/schema/table-specification.md#b--승인과-게시) 중 관측 게시만 구현한다. 읽기 역할은 공개 View만 조회한다. 이 View는 고정 검색 슬롯 `OBSERVED:REGION_SEARCH:SEOUL:API`에서 현재 유효한 게시, 성공한 실행과 해당 버전의 PASS 보고서, 경계 계보와 직접 연결된 완전·검증 원천 및 건수를 확인한다. 검색 결과를 보내기 직전 게시 상태를 다시 조회한다. 조회 시점에 공개된 역사 사전이며, 예측 기준일에 이미 알려져 있었다는 증명은 아니다.
- **검증 범위:** [실제 PostGIS 통합 테스트](../../../tests/integration/test_region_postgis.py)는 별도 DB에서 만든 가상 지역만 쓴다. 실제 서울 사전 적재·게시, 라이선스/과거 경계의 독립 검증, 운영 규모 성능, 지도·상세 API는 이번 범위에 없다. 현재는 승인된 사전의 직접 원천 계보만 허용하며, 다단 계보나 종료일 없는 경계를 추정해 통과시키지 않는다.

## 관측 지도·상세의 현재 구현

[검증 결과와 미해결 항목](task-010-observation-verification.md)을 참고한다. 검색, 지도와 상세는 버전·기간·출처가 맞는 활성 게시만 조회한다. 관측 API는 아파트 행정동 및 M01 3개 업종의 행정동/상권만 대상으로 한다. 지도에 결합할 수 없는 개체의 정상 관측은 상세에서 조회할 수 있다. 자료 미게시·권한 불일치·경계 버전 충돌을 실제 0으로 바꾸지 않는다.

승인 모델이 없는 동안 ML-01과 ML-02/03은 값·구간·설명을 제공하지 않는다. 계약의 성공 응답 예시는 승인 후 형태이며, 아래 합성 검증을 실제 데이터 제공 범위나 모델 승인으로 해석하지 않는다.

## 수치·결측·출처

- PostgreSQL BIGINT와 NUMERIC은 **항상 문자열**이다. 거래 ID "9007199254740993"과 가격 "12830000.25"를 JS Number로 파싱하지 않는다. BIGINT는 서버에서 64비트 부호 범위 검사, 양의 ID는 1 이상. NUMERIC은 정확한 십진수, 지수/쉼표/NaN 금지. Zod로 검증하고 Adapter가 Decimal 또는 문자열로 금융 표시·비교를 처리한다. 좌표·페이지 크기·Horizon 등 안전한 값은 JSON number. UUID·시간·날짜는 문자열.
- KRW는 원화 금액, KRW/m2는 거래별 전용면적당 가격의 중위값, KRW/month는 월세(향후). 단위는 metric_code에 의해 정해진다. 가격 단가의 논리 API 이름 median_price_per_sqm_krw를 물리 열 median_price_per_m2_krw에 매핑한다. RATIO "-0.05"는 -5%; PP 단위와 섞지 않는다. COUNT는 정수 문자열, 확률 범위는 [0,1]. 금액 자릿수·표본 기준을 이 문서에서 임의 확정하지 않는다.
- Metric은 OBSERVED/DERIVED이면 값 필수, missing_reason:null. MISSING은 value:null과 계약 08의 사유; NOT_APPLICABLE은 지표 자체가 적용되지 않으며 value/missing_reason:null. OUT_OF_COVERAGE, NOT_PUBLISHED, SOURCE_NULL 등은 범위·공개·원천 근거가 다르다. 매출 미관측은 MISSING/UNKNOWN, 근거 없이 SUPPRESSED 또는 0으로 바꾸지 않는다.
- 수집 완전성과 거래 부재 확인 시 거래 건수 "0"이 가능하지만 중위가격은 MISSING/INSUFFICIENT_INPUT. 표본 부족은 표본 N과 LOW_SAMPLE 경고, 부분 분기는 period_status:PARTIAL과 coverage(범위 기준, 관측 수, 알려진 전체 수)를 같이 보낸다. 제공 범위가 불명확하면 전체 집계로 표현하지 않는다. 분모 0·결측, 부분↔완결 분기, 정의·공간 기준 비호환이면 일반 QoQ/YoY는 null. 빠진 중간 분기를 삭제하고 앞선 값을 직전 분기로 쓰지 않는다.
- 지표에 기간, 단위, 품질 상태, 출처 코드와 공개 계보를 보낸다. Lineage는 지표 정의 버전, 결과 Dataset(예측은 해당 실행 입력 Dataset), 현재 publication_id, 적용 경계/공간 모드, as_of_at·published_at을 분리한다. 원천 값이 미확보되면 출처/계보가 없을 수 있다. 계보에는 Raw 경로, 내부 설정/실험 경로, 비밀키, 개인 식별 자료가 없다.
- Y축 단위·시각화 반올림은 표시 규칙이다. 정확한 값과 기준 기간, 표본·분모는 잃지 않는다. 기초 상관·교차 데이터 Ablation은 기존 조건(방법/공통 기간·표본/두 방향/기준선·추가 피처 쌍)에 근거한 공개 요약만 cross_market에 표시한다. 미승인 개별 예측 수치나 설명을 요약 필드로 되돌려 주지 않는다.

[단위와 시점 계약](../../data/contracts/contracts-01-06.md) · [결측·버전·예측·게시](../../data/contracts/contracts-08-12.md) · [물리 검수 기준](../../data/schema/validation-strategy.md)

## 경계·게시 버전과 지도에서 상세로

1. **지도**: GET /api/v1/map/metrics?period=2025Q4&level=ADMIN_DONG&metric=median_price_per_sqm_krw&property_type=APARTMENT. [가상 응답](openapi.json)의 예시에서 boundary_version=boundary-2025q4-v1, feature_id=dong-42, subject_id="42", metric value="12830000.25", sample_count="27", publication_id="85"를 반환한다. 경계 ID로 DB 후보를 조합하지 않는다.
2. **경계**: GET /api/v1/map/boundary-assets?period=2025Q4&boundary_version=boundary-2025q4-v1. Next.js 정적 에셋의 같은 boundary_version와 spatial_basis인지 확인하고 GeoJSON Feature.id / properties.feature_id에 MapLibre promoteId를 맞춘다. 단순화는 표시용이며 분석 원본을 대체하지 않는다. 지도 서버 응답만으로 정적 경계를 재전송하지 않는다.
3. **클릭·상세**: GET /api/v1/subjects/ADMIN_DONG/42?period=2025Q4&property_type=APARTMENT&industry_code=COFFEE_DEMO&context=demo-observation-context. 상세가 같은 주거 지표의 단가·버전을 유지하면서 거래량 "27"과 커피-음료 공식 행정동 매출 MISSING/UNKNOWN을 보여준다. COFFEE_DEMO는 오직 계약 예시 업종 코드다. 직접 상세 URL로 열면 context 없이 현재 유효 조합을 조회하고 새 문맥을 반환한다. 조회가 서로 다른 범위의 지표를 추가할 때 각각 현재 활성·호환 조합을 확인하며 이미 보인 공통 지표를 조용히 갱신하지 않는다.
4. **변경·제외**: 기존 문맥에서 게시본이 바뀌면 CONTEXT_STALE(409), 요청한 경계와 호환 게시가 없으면 BOUNDARY_VERSION_MISMATCH(409). 프런트는 최신 호환 자산·지표를 함께 다시 로드하고 기존 지도 색 상태를 삭제한다. 특정 Geometry가 없거나 실패한 지표는 지도 레이어에서는 제외하되, 상세의 정상 관측 지표는 보존한다. 모든 도형 실패처럼 맵 전체 겹침 불가 시 유효한 텍스트 표를 별도 상세에서 제공한다.

- 각 API는 현재 게시 범위의 활성본을 읽는다. 시계열은 각 기간의 경계 버전 및 호환 여부를 구분한다. 경계가 바뀌면 검증된 HARMONIZED 없이는 하나의 동일 범위 추이·변화율처럼 엮지 않는다. 화면에 노출한 기간과 그 수치의 결과 버전을 기록하고, 서로 다른 버전이 맞지 않으면 새 값/과거 경계를 결합하지 않는다. HISTORICAL(당시 경계)과 근거 있게 재집계된 HARMONIZED(고정 기준)를 명시적으로 구분한다.
- context는 공통 필터, 공간 버전, 화면에 제시된 관측 게시본을 비교하기 위한 불투명 키다. 활성본/위임 권한 또는 과거 as_of 탐색권을 발급하지 않는다. 수집 원천 버전 선택은 ETL 책임이다. 동일 범위에서 기준 시점에 적격인 완전본 하나와 그 정제 버전만 사용하며 부분본으로 자동 대체하거나 수정본을 소급·누적하지 않는다. 서로 다른 출처는 각자 고정된 버전과 시점을 갖는다.
- [GeoJSON RFC 7946](https://www.rfc-editor.org/rfc/rfc7946): application/geo+json, WGS84 경도→위도 좌표(4326), 폐합된 Polygon/MultiPolygon 링, 유효한 Point. 좌표는 숫자, Feature.id와 feature_id는 같은 안정 문자열이며 도메인·경계 버전 범위에서 유일하다. DB ID/원천 코드/지도 Feature ID는 역할을 구분한다. 비표준 crs, 속성의 원천/개인 주소 노출 금지. 상권은 M01 검증 마커부터, 세부 상권 폴리곤 전송 방식과 단순화 허용치는 근거·실측 이후 정한다.
- 경계 정적 에셋의 URL에 버전 고정, 지표/예측 등 동적 응답은 초기 no-store. 지도 필터·기간·버전 변경과 지도 Style/Source 갱신 시 이전 Feature State를 지우고 현재 요청의 버전·ID와 일치할 때만 재적용한다.

## 예측의 기간과 노출

- **ML-01:** 입력은 지역·유형·면적·층·준공연도와 선택적인 검증 물건 ID. 면적 > 0, 준공연도 미래 불가. 승인된 모델 입력 서명과 맞지 않으면 추정하지 않는다. 승인·게시 검사를 통과한 KRW 추정가이며 감정가나 거래 보장이 아니다. 지도 이동·상세 조회·비교에서 반복 실행하지 않는다. 요청별 저장을 강제하지 않는다.
- **ML-02:** origin_period 기준 해당 target_period의 중위 ㎡당 가격 **누적 변동률**. H1/H2를 더하지 않는다. 거래 구성 영향을 받으며 순수 가격지수라고 표기하지 않는다. **ML-03:** 개별 상권×업종 범위의 **해당 target_period** 쇠퇴 사건 확률. 폐업 확률도 누적 확률도 아니다. H1~H4는 각각 독립 슬롯이다. horizon 생략 시 4개 슬롯(승인 여부 포함), 지정하면 하나. target_period=origin_period+H(달력)이고 as_of_at 와 predicted_at은 기준·목표 분기와 별개다. 범위와 결과의 기준일 확인 없이 미래라고 이름 붙이지 않는다.
- PUBLISHED만 값·단위·공개 버전·검증된 불확실성·같은 결과의 설명을 갖는다. 불확실성이 검증되지 않으면 null이며 임의 구간을 만들지 않는다. WITHHELD / MODEL_NOT_APPROVED, WITHHELD / PIT_UNVERIFIED, WITHDRAWN / MODEL_REVOKED는 범위/기간과 제한 사유만 보낸다. **value:null도 보내지 않고 값·구간·설명·내부 결과 ID 필드 자체를 금지**한다. 가상 예시로 한식 H2 승인 시 목표 2026Q2 값 "0.23", H3 미승인 시 목표 2026Q3 사유 MODEL_NOT_APPROVED만 반환한다.
- 지도·상세·비교·추정 모두 과제, 모델 버전, 유형/업종, 해당 Horizon과 현재 APPROVED, 활성 게시 및 결과 적격성이 정확히 맞아야 한다. 검증이 안 되면 제공하지 않는다. Track A·Registry 등록·백테스트 목표를 승인으로 해석하지 않는다. 철회와 게시 전환은 응답 직전 다시 확인한다. 기본 HTTP no-store. UI의 메모리 캐시만으로 이전 예측을 재표시하지 않고 재검증한다. 이미 열려 있는 화면의 즉시 철회 반영 방법(구독/재검증 시점과 보장 범위)은 서빙 검수의 후속 과제이며, 구현 전 즉시 제거를 보장했다고 표기하지 않는다. 향후 캐시에도 저장 시점 TTL만 쓰지 않고 게시·승인 키와 철회 즉시 무효화 검증이 필요하다.

## 오류와 미제공

| HTTP | 코드 예 | 클라이언트 동작 |
| --- | --- | --- |
| 200 | MISSING, WITHHELD, WITHDRAWN 등 항목 상태 또는 빈 검색 | 관측/서비스 상태 표시. null을 0으로 채우거나 값을 재시도 자동 복원하지 않는다. |
| 404 | RESOURCE_NOT_FOUND | 유효한 형식이나 해당 종류의 대상 또는 명시한 경계 버전이 존재하지 않음. 대상은 있고 자료만 비었으면 200과 상태. |
| 409 | CONTEXT_STALE, BOUNDARY_VERSION_MISMATCH, COMPARISON_INCOMPATIBLE | 지도/목록을 새 문맥으로 재조회하거나 비교 기준을 맞춘다. |
| 422 | INVALID_REQUEST, CURSOR_SCOPE_MISMATCH | 필터·기간·입력·비교 조합 수정. 오류는 정보 부족이나 승인 대기 상태와 다르다. |
| 429 / 503 / 500 | RATE_LIMITED / SERVICE_UNAVAILABLE / INTERNAL_ERROR | 일시 실패 별도 표시. 실패했을 때 임의 합계나 이전 예측을 내보내지 않는다. |

오류 본문은 code, message, request_id. DB쿼리·스택·비밀값은 전송하지 않는다. 공개 조회는 가입 없이 사용하는 MVP 계약이며 관리·재학습·게시·원본 다운로드 API를 포함하지 않는다.

## 증거가 더 필요한 결정

원천 Gate는 PARTIALLY_VERIFIED다. 과거 경계/시점별 정합, 개별 부동산 식별, 좌표와 용도별 이용 조건, 수치 precision과 저표본 기준, 모델·필수 승인 범위, 경계 전송·공간 조회 성능은 [물리 설계 미결정 등록부](../../data/schema/decision-register.md), [논리 계약 미결정 등록부](../../data/contracts/decision-register.md)에 따른다. 실측 항목을 전역 기본값으로 확정하지 않는다. 이 문서에는 새 데이터 해석·모델 승인 정책·MVP 범위 변경이 없다.
