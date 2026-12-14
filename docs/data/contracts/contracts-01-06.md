# Data Contracts 01~06 — 확정된 논리 규칙

> 상태: 01~06 **ACCEPTED** · 2026-12-14 · 물리 DB 스키마와 정량 허용치 미확정. 개별 정책의 목적·예외·검증 책임을 기록한 문서이며 현재 구현 완료 보고서가 아니다.

## 01 Entity Identity

**식별 대상:** Region(행정동/자치구 등), Commercial District, Parcel, Complex, Building, Unit, Transaction, Property Type, Industry, Period, Data Source, Dataset Version, Model Version. 필지·단지·건축물·세대·거래를 같은 개체로 합치지 않는다. 세대 식별은 개념적으로 정의하되 M01 물리 테이블 필수는 아니다.

- 내부 도메인 PK 후보: `BIGINT`, ETL/Snapshot/Training/Prediction 실행 ID: `UUID`, 원천 코드: 0 접두어가 있는 `VARCHAR/TEXT` 원문 보존. JS 정밀도 손실을 피하기 위해 BIGINT·NUMERIC은 API에서 문자열로 직렬화한다.
- 원천 ID ↔ canonical ID는 검증된 Source Mapping으로 연결한다. 명칭·동명이인·주소 유사도는 후보 탐색에만 사용한다. 임의의 내부 ID를 외부 거래/건축물 확정 키로 취급하지 않는다.
- 관계 상태는 `VERIFIED / CANDIDATE / AMBIGUOUS / UNMATCHED / CONFLICT / PENDING`. 후보·복수 매칭·충돌은 확정 관계에서 격리, 소스 값을 보존한다.
- 정정·취소·동일 계약 판단은 **확인된 개체 식별과 버전 관계**가 필요하다. 원천의 `NO`나 거래금액·날짜 복합키만으로 영구 고유성을 주장하지 않는다.
- **Source Conflict:** K-apt 단지 정보와 건축HUB 표제부가 다른 동수/면적을 제공할 수 있다. 두 값을 출처별로 보존하고 의미·기준일·집계 대상 확인 후 **속성별** 선택 기준을 문서화한다. 임의 평균·덮어쓰기 금지.
- K-apt 기본정보는 센트라스 단지 코드/주소 등 **단지 수준 식별**만 검증되었다. 개별 건축물 ID·좌표·거래 연결은 불충분하다.

## 02 Grain

**Grain = 한 행이 의미하는 유일한 관측 단위.** 데이터 레이어는 Raw(원문) → Core/Processed(원천 단위 정규화) → Analytics(목적별 집계) → Feature(예측 기준 시점 스냅샷) → Prediction(모델/기간별 출력)의 논리 구분이며 1:1 물리 테이블을 강제하지 않는다.

| 계층/대상 | 논리 Grain |
| --- | --- |
| 거래 | 원천별 매매 또는 임대차 **개별 계약 관측** 및 검증된 버전 |
| 필지/단지/건축물 | 각각 독립 개체·소스/버전; 확정 관계 없으면 후보 참조 |
| 행정동 상권 매출 / 점포 | 각각 행정동×분기×업종(+원천 추가 차원) |
| 개별 상권 매출 / 점포 | 각각 상권×분기×업종(+원천 추가 차원) |
| 공식 상권변화지표 | 제공 공간 단위×분기. **업종 컬럼 없음** |
| 공간 경계 | 공간 개체×경계 버전/유효기간 |
| 주민등록 인구 | 원천 지역×월 또는 실제 제공 기간, 필요한 세부 차원 보존 |
| 거시경제 | 원천 통계 계열×관측 기간 |
| 조사 임대료·공실률 | 공식 조사 권역×조사 유형×관측 기간 |
| 주거 Analytics | 행정동×분기×부동산 유형; 단지/임대차 별도 Mart 후보 |
| 상업 Analytics | 행정동×분기×업종 **또는** 상권×분기×업종(독립) |
| 교차 Analytics | 독립 주거/상업 집계 후 검증된 행정동×분기, 범위 명시 |
| ML-01 Feature | 유효한 개별 매매 계약(추론은 입력 요청 단위) |
| ML-02 Feature / Prediction | 행정동×유형×기준 분기 (예측은 ×1~4분기 Horizon) |
| ML-03 Feature / Prediction | 상권×업종 범위×기준 분기 (예측은 ×1~4분기 Horizon) |
| AN-01 | 행정동×기준 분기×분류 기준 버전 |

- 데이터 버전/모델 버전/실행 ID의 유일성 키 구성은 TASK-004에서 설계한다. 서로 다른 Grain의 Fact를 먼저 직접 JOIN한 후 총량을 합산하지 않는다.
- 매출과 점포는 **독립 Fact**. 서울시 2025년 점포→매출 매칭률은 행정동 47.52%, 상권 28.13%로 보고되었다. 점포만 존재하는 행의 매출은 NULL/UNKNOWN이지 0이 아니다.
- 교차 Mart에서 부동산 유형×업종의 조합으로 거래 수 또는 매출이 증폭되지 않도록 각 시장을 먼저 목적별 집계한다.

## 03 Data Type & Unit

| 범위 | 확정 정책 |
| --- | --- |
| 금액 | KRW 단위 정수는 `BIGINT`, 소수 정밀도 필요시 `NUMERIC`; 원천 `만원`은 ETL에서 정확히 KRW로 환산. 월세 `KRW/month` 유지 |
| 면적/거리/시간 | ㎡, m, 초. 원천 좌표계·단위와 환산 근거 보존 |
| 비율·증감률·확률 | DB/API의 소수 비율(예: -0.2 = -20%, 0.8 = 80%). 절대 퍼센트포인트 변화는 `_change_pp`와 별도 단위 |
| 개수/추정치 | 실제 개수는 정수. 추정/가중/할당 개수와 평균은 필요시 소수 및 다른 의미의 필드명 |
| API / Frontend | BIGINT·NUMERIC은 값 크기와 무관하게 문자열. 다른 안전 숫자는 JSON number, UUID/DATE/TIMESTAMPTZ는 문자열, null은 JSON null. Zod 검증 → Adapter → View Model; 금액 정확 연산은 Decimal/문자열 |
| 값 검증 | 거래가격>0, 물리 면적>0, 확률 0~1 등 **지표별** Hard Constraint. 정당한 음수(증감률·잔차·층 등) 허용. 불가능한 값 격리, Soft Warning·통계적 극단값은 원천 보존 |
| 시간 | 시스템 시각 UTC/TIMESTAMPTZ; 한국의 계약·관측 영업일은 KST DATE. DATE-only에 임의의 시각을 생성하지 않음 |

SQL 구체 NUMERIC precision/scale 및 원천별 예외는 TASK-004/Phase 06 대상이다.

## 04 Temporal

- 구별할 개념: `event_date / contract_date / reference_period / published_at / collected_at / assumed_available_at / available_at / as_of_at / valid_from / valid_to / origin_period / target_period / predicted_at`. 모든 테이블에 전부 저장할 필요 없음.
- **가용 시점은 버전 단위**로 해석. 우선순위: 확인된 공식 최초 공개 → 검증된 당시 아카이브 → 해당 버전을 실제 확보한 수집 완료 시각 → 명시적 지연 가정 → UNKNOWN(NULL). 최초 공개/아카이브/수집의 증거를 명시한다. 수정된 최신값에 과거 최초 공개일을 그대로 붙이지 않는다.
- `availability_basis`: `VERIFIED / ASSUMED / UNKNOWN`, 증거 유형: `OFFICIAL_PUBLICATION / VERIFIED_ARCHIVE / COLLECTION_SNAPSHOT / ASSUMED_LAG / UNKNOWN`. 실제 사용 시각과 실제 처리 완료(예: `feature_ready_at`)는 별개.
- **Track A**: 소스별 공개 지연 가정(60/90/141/180일은 예시)에 따른 탐색/민감도 분석. 과거 원본을 완전 복원했다거나 승인 근거라고 주장하지 않는다. **Track B**: 해당 시점의 이용 가능성과 당시 원본 버전을 증빙할 수 있는 표본만 승인 평가에 사용. 현재 데이터의 과거 파일 수정일은 과거 첫 공개일 증거가 아니다.
- PIT Feature는 **버전의 `available_at <= as_of_at` + 실제 관측 범위 + 이용가능한 경계/코드 + 트랙 적격성**을 모두 충족해야 한다. 다른 최신 버전, 나중에 정정/취소한 거래를 과거에 소급해 입력 금지.
- 거래의 `ACTIVE/CANCELLED/UNKNOWN` 상태와 레코드 버전의 `SUPERSEDED`를 구별한다. 실제 거래 유효기간(Valid Time), 시스템이 알게 된 기간(System Time)을 필요한 테이블에만 적용한다. 근거 없는 레코드를 동일 계약의 수정본으로 자동 병합하지 않는다.
- Period는 `DAY/MONTH/QUARTER/HALF_YEAR/YEAR/CUSTOM`. `start_date` 포함, `end_date_exclusive` 제외. 관측 유형: EVENT, POINT_IN_TIME, PERIOD_FLOW, PERIOD_AVERAGE, PERIOD_SURVEY. 조사의 구체 집계 규칙은 소스 정의 우선. 수집 날짜를 조사 기준 날짜로 대체 금지.
- 달력 개방 상태 OPEN/CLOSED와 데이터 완전성 PENDING/PARTIAL/COMPLETE/UNKNOWN을 구별하고, 정정으로 완료 데이터가 수정될 수 있음을 보존.
- ML-02: 기준 분기의 중위 ㎡당 가격 대비 특정 미래 분기까지의 **누적 변동률**을 Horizon별 직접 예측. ML-03: **특정 미래 분기**의 쇠퇴 발생 확률, 누적 확률로 해석하지 않음. 기준 분기와 실제 발행/예측 시각을 분리한다. NOWCAST 도입·일자만 있는 소스의 보수적 가용 경계 등은 미결.
- 최종 Holdout 전에 레이블 관측 완료와 공개 지연, Horizon 간 겹치는 Label을 검증한다.

## 05 Spatial

- Raw는 EPSG:5181 등 원천 CRS 보존; 표준 공간 저장·GeoJSON/API는 EPSG:4326(경도, 위도), 거리/면적은 EPSG:5179 또는 검증된 Geography, MapLibre 렌더링은 EPSG:3857.
- 개별 공간 식별과 정확도 분리: `UNIT / BUILDING / COMPLEX / PARCEL / COMMERCIAL_DISTRICT / ADMIN_DONG / LEGAL_DONG / DISTRICT / UNKNOWN`. 산출 방법: 원천 좌표/공식 지오메트리/주소 지오코딩/검증된 Entity/기하 중심/대표점/공간 배분 등. 단지 대표점을 정확한 건축물 위치로 설명하지 않는다.
- 행정동과 법정동은 1:1이 아님. 공식 행정동 상업 지표를 교차시장 기준으로 사용하고, 당시 코드·경계/주소에 근거한 검증된 매핑만 적용. 역사적 경계 HISTORICAL과 기준 경계로 정규화한 HARMONIZED 결과를 분리한다. 분할·통합·경계 변경은 근거 없는 균등 배분 금지.
- Geometry 상태: `VALID / REPAIRED / INVALID / REPAIR_FAILED / MISSING / PENDING`. 원본 보존, ST_IsValid·원인 기록, ST_MakeValid 후 면적·타입·위상 검증. 실패 시 **Geometry 의존 연산만 제한**하고 상권의 정상 매출/점포 Fact는 보존한다. 전체 및 지역별 공간 커버리지/배제 사유 추적 → Contract 08·12에서 연결.
- 상권 사이 중첩은 무조건 오류가 아님. 행정동 소속 경계 위 점이나 복수 공간 후보는 자동 첫 행 선택 금지. 개별 상권의 주거 Feature는 거래 Point-in-Polygon, 면적·인구·건물·반경 방식 등 실제 확보 범위에서 비교한다. 동일 거래의 복수 상권 Feature 포함과 총량 합산은 다른 문제.
- MVP 거리 Feature는 `STRAIGHT_LINE`(직선거리). **출발·도착 기준점 유형**, 위치 정확도, CRS, 계산 버전을 함께 정의한다. 대표점·폴리곤 경계·역 출입구는 서로 다른 지표다. 확인된 위치 수준에 맞는 지점만 사용하고 학습/서빙 정의를 일치시킨다. 직선거리=도보시간으로 표기 금지.
- 분석용 원본 Geometry(PostGIS)와 지도 표시용 정적·단순화 Geometry(GeoJSON)는 별도 관리. Feature ID/경계 버전·공유 위상 보존. 지오코딩 공급자·정밀 좌표·복구 오차는 미결.

## 06 Join

- 모든 주요 JOIN에 **Identity / Grain / Type / Temporal / Spatial / Cardinality Compatibility**를 사전 선언한다. 유형: EXACT_KEY, SOURCE_MAPPING, COMPOSITE_KEY, TEMPORAL, AS_OF, SPATIAL, ALLOCATION, CANDIDATE.
- 기본 내부 Canonical ID → 검증된 원천 ID → 유일한 복합키 → 검증된 당시 주소/공간 순으로 검토한다. 이름·유사도는 후보 탐색. NULL 키는 임의 결합 금지(Pandas NaN끼리 JOIN 주의).
- 예상 최대 매칭 수(1:1, N:1, 1:N, N:M)를 검증한다. 예를 들어 18건의 거래를 필지 기준 건축물 표제부에 결합했을 때 **304행으로 증폭**된 실측 사례가 있다. 개별 거래→건물 관계는 검증되지 않았으므로 후보 테이블로 관리한다.
- 기준 Fact 보존 우선 LEFT JOIN, 미매칭/모호함 구분. 의도된 N:M은 Bridge로 분리하고 배분 가중치의 합·기준 모집단과 중첩의 의미를 검증한다.
- **주거와 상업은 각각 행정동×분기로 먼저 집계**, 업종 및 주거 유형 범위를 맞춘 후 결합한다. 1:1 JOIN이라도 전체 매칭을 보장하지 않는다. 다업종 직접 JOIN·중첩 상권 합계·분자/분모 불일치 금지.
- As-of JOIN은 관측/유효기간과 당시 버전, `available_at<=as_of_at`를 모두 검사. 미래 시점의 nearest 값으로 예측 Feature 채우기 금지.
- JOIN 검증: 입력/출력 행 수, left key별 매치 수, 유일성/카디널리티, 원천 총량 보존, match rate, fanout, 미매칭/모호/차단 수, 매핑/소스 버전. Fanout factor=1만으로 성공 판정하지 않는다.
- Join Definition과 최소 품질 결과는 ETL Manifest 및 검증 보고서를 재사용하고 물리 Bridge/Run/Version 스키마는 TASK-004에서 결정한다.

## 계약 적용·보류

위 논리 규칙은 승인되었지만 **모든 후보 Entity, 버전/공간 Bridge, Metric Definition이 물리 테이블로 구현되었다는 뜻이 아니다**. Milestone 01 아파트 매매 및 3개 업종에 바로 적용할 규칙을 우선 추출한다. 유효 주소 경계/좌표, 첫 공개 시점, 건축물·거래 결합, 모델 수용 임계값은 [미결정 등록부](decision-register.md)와 [Source Dictionary](../data-dictionary.md)에서 증거 상태를 확인한다.
