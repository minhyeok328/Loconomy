# TASK-002 Source-to-Target Mapping 초안

## TASK-002-R1 보완

다음 후보는 기존 DEC-11·13·14에 따라 검토합니다. 외부 서비스 코드·관측 시점·스냅샷 버전을 함께 보존합니다. [R1 타당성 검증](data-feasibility-report.md#task-002-r1-core-data-feasibility)

| 입력 | Proposed 계약 보완 | 실측 근거와 제한 |
| --- | --- | --- |
| C-STORES-DONG/AREA와 C-SALES-DONG/AREA | 두 Fact는 각자 원천 키로 보존. 분석 결과에 `sales_observation_state`를 두고 `OBSERVED_VALUE`, `OBSERVED_ZERO`, `SOURCE_NULL`, `SOURCE_KEY_ABSENT`, `TRANSFORM_ERROR`를 구분. 공급자가 행을 제공하지 않은 이유에는 `UNKNOWN` 사용 | 연간 파일의 순방향 키 유일성을 확인. 점포 기준 LEFT JOIN은 모집단·결측 진단용 후보. 소비자 표시에서 수치 0과 미제공을 별도 처리 |
| C-CHANGE-DONG/AREA | `source_space_kind + source_region_code + reference_quarter + snapshot_id` 후보. 코드·영업기간·공식 용어 보존 | 업종 차원 없음. 서비스의 공식 변화지표를 여러 업종에 붙일 때 반복·합산을 통제 |
| 건축HUB 및 K-apt | 필지 후보 키, 공급자의 대장 식별자, K-apt 단지 코드, 실거래 행 식별자를 각각 보존. `match_status`, `candidate_count`, `evidence_source`, `as_of` 연결 후보 | 필지 대장 조인에서 실제 Fan-out 발생. 단지·건축물·세대·거래는 별도 Entity로 유지. 동 미기재 또는 다중 후보 행을 한 건물에 귀속하지 않음 |
| 경계·지역 코드 | `source_boundary_version`, 원천 CRS, 기하 유효성 상태, 변환 검사 결과 저장 후보. 용도별 경계와 변경 관계·유효 시작일 보존 | EPSG:5181 → 4326 변환은 탐색 검증. 무효 상권과 공식 코드 불일치는 배포·공간 집계에서 격리 후보. 재집계는 시점별 원천과 경계 근거 필요 |
| ECOS | 통계표·전체 항목 코드·월·버전 키 후보, 원천 단위와 Decimal 값 보존. 완결 분기 집계와 부분 분기에 서로 다른 상태 부여 | 전국 월 단위. 날짜 파싱과 달력 분기 연결 검증. 분기 집계 방법은 지표와 활용 목적별로 검토 |
| 쇠퇴 후보 | 기준분기·향후 1~4분기·전년 동분기·룰 버전에 관측 상태 연결. 하나라도 필요한 근거가 없으면 `UNKNOWN` | CPI와 전체 점포 대용변수를 사용한 탐색 결과. 최종 대상·임계값과 실제 영업 점포의 원천 정의는 승인 대기 |

상태는 **Proposed**입니다. 분기·코드·금액 이름은 이후 계약 검토에서 사용할 논리 후보입니다. DEC-14의 원천 Grain과 목적별 Mart 구분을 적용합니다. 내부 도메인 ID는 BIGINT, 독립 실행 ID는 UUID, 원천 식별자는 문자열, API 식별자도 문자열로 전달하는 기존 결정을 따릅니다. [데이터 설계](../design/data-design.md#grain-contract와-목적별-mart) · [결정 기록](../architecture/decision-log.md)

| Source ID | 원천 컬럼 | 내부 컬럼 후보·타입 | 변환·단위 | 결합·검증 상태 |
| --- | --- | --- | --- | --- |
| R-APT | `계약년월`, `계약일` | `contract_date` date, `reference_quarter` 년분기 | 월과 01~31 일자를 조합해 달력 날짜 검증. 날짜에서 분기 파생 | 계약 기준. 관측 시점 확인. 신고·공개 시점 별도 |
| R-APT | `거래금액(만원)` | `price_krw` 정수 금액 | 쉼표 제거 → 정수 검증 → ×10,000 | CSV 헤더와 토큰 검증. 건축물·시설 조인 미적용 |
| R-APT | `전용면적(㎡)`, `층`, `건축년도` | `exclusive_area_m2` decimal, `floor` 정수, `build_year` 정수 | 원본 면적 정밀도 보존. 분석용 ㎡당 가격은 면적 양수에서만 산출. 음수층은 원천 보존 | 실측. 건축년도 의미를 준공일로 확대하지 않음 |
| R-APT | `번지`, `본번`, `부번`, `시군구`, `도로명`, `동`, `단지명` | `raw_address_text`, `raw_lot_main`, `raw_lot_sub`, `raw_complex_name`, `raw_building_dong` 등 문자열 | 주소 원문 보존. 지번 본·부번 숫자 비교용 선행 0만 통일. 번지에서 산 여부를 확인 | J01 행정동 1후보만 활용. 분류명·단지명·동을 건물 식별자로 확정할 근거 부족 |
| R-APT | `NO` | `source_row_number` 문자열 | 버전/파일 안의 출처 위치 증거로 보존. 파일 해시와 행 위치 묶음 검토 | 파일을 넘어서는 거래 계약 ID 미입증. 속성 동일 행 보존 |
| R-APT | `해제사유발생일`, `등기일자` | `cancellation_event_date`, `registration_date` nullable date | 날짜 토큰 확인 뒤 파싱. 빈 값·하이픈은 미기재 상태 | 공개 반영일과 분리. Notebook의 해제 제외는 현재 스냅샷 집계 조건 |
| S-ADDR/S-LOTS | 순번 1 주소ID, 2 법정동코드, 4~9 지번 구성 | `raw_address_id`, `raw_legal_region_code`, `lot_parts` 문자열 | 코드 길이와 선행 0 검증·보존. 관련지번에서 주소ID와 구를 거쳐 본문 탐색 | 주소ID와 건축물대장 ID는 독립. 지번 다중 후보 유지 |
| S-ADDR | 순번 15 행정동코드, 19 효력발생일 | `raw_admin_region_code`, `address_effective_date` | 관측 10자리 원문 보존. 결합 실험에서는 `8자리 + 00` 조건을 만족한 코드만 앞 8자리를 비교 | J01 실험 규칙. DEC-11의 유효 기간·변경 이력·경계 버전 충족이 필요한 매핑 |
| C-SALES-DONG/AREA | `기준_년분기_코드`, `행정동_코드` 또는 `상권_코드`, `서비스_업종_코드` | `reference_quarter`, `raw_admin_region_code` 또는 `raw_commercial_area_code`, `raw_industry_code` 문자열 | YYYYQ 형식과 Q=1~4 검사. 공간 단위·업종과 버전 보존 | 행정동과 개별 상권 별도. 코드북·경계의 적용 시점 우선 |
| C-SALES-DONG/AREA | `당월_매출_금액`, `당월_매출_건수`, 기타 시간대·요일·성별·연령대 | `estimated_sales_krw`, `estimated_sales_count`, `sales_breakdown` | 금액 원 단위 유지. 원천 관측 키인 년분기 보존. 세부분류 차원별 합산 의미 검토 | 컬럼명이 암시하는 월 데이터를 새로 생성할 근거 없음. 각 분류 축을 한 총액으로 중복 합산하지 않음 |
| C-STORES-DONG/AREA | `점포_수`, `유사_업종_점포_수`, `개업_점포_수`, `폐업_점포_수`, `프랜차이즈_점포_수`, `개업_율`, `폐업_률` | `reported_store_count`, `reported_similar_industry_store_count`, `reported_openings`, `reported_closures`, `reported_franchise_count`, `reported_open_rate`, `reported_close_rate` | 수는 정수 후보. 원천 율도 토큰 보존. 분모·반올림·증감 정의 확인 뒤 표준율 적용 | 결측·미관측을 0으로 채우지 않음. 점포 관측합은 반복 관측 포함 |
| C-CHANGE-DONG/AREA | 공식 년분기·공간 코드, 상권변화지표 | `reference_quarter`, `raw_region_code`, `raw_commercial_change_code` 문자열 | HH/LH/HL/LL 공식 코드와 원천 명칭 보존 | 지역×분기 차원 지표. 업종이 있는 표에는 m:1 연결 후보. 자체 쇠퇴 Label 별도 |
| S-AREA/공식 경계 | 원천 코드, Geometry, .prj | `raw_region_code`, `native_geometry`, `source_crs`, `boundary_version` | 원천 좌표계 근거 기록 후 표시 대상 좌표계 변환을 검증. 유효성·다중 폴리곤·경계 일치 점검 | 소스별 CRS·코드 체계별 비교. 변경 기준 시점 확인 전 교차 시장 가중치 미확정 |
| P-RESIDENT | 행정구역, 관측월 총인구·세대·성별 | `raw_admin_region_code`, `reference_month`, `registered_population`, `households`, `population_by_sex` | 행정구역 표기의 코드 분리. 정수 파싱. 상위 합계와 행정동 분리. 분기말 관측 후보 | 주민등록인구 정의 유지. 다른 인구 지표와 직접 합산 금지 |
| ECOS | `STAT_CODE`, `ITEM_CODE1`, `TIME`, `DATA_VALUE`, `UNIT_NAME` | `series_code`, `item_code`, `reference_month`, `value`, `unit` | 출처가 반환한 월·단위 보존. 월평균·분기말 값 선택은 지표마다 명시 | 단순 분기 변환과 가용 시점 판정 별도. 기준일 뒤 공개된 월을 입력에서 제외 |
| R-APT-RENT/R-OFF-RENT/R-VILLA-RENT | `전월세구분`, `보증금(만원)`, `월세금(만원)` | `lease_type`, `deposit_krw`, `monthly_rent_krw` | 성동구 실제 CSV의 전세·월세 분류와 원천 값을 보존. 만원 → 원 ×10,000. 월세는 월 금액 | 대표 주간 샘플 확인. 유형별 계약 연결과 정정 이력은 검증 대기 |
| S-BUILDING | `BDRG_SN`, `SGG_CD_NM`, `STDG_CD_NM`, `PLOT_SE_CD_NM`, `MN_LOTNO`, `SUB_LOTNO` | `raw_building_register_ref`, `lot_parts` 문자열 | 서울 표제부 응답의 건물 후보와 지번 구성 보존. 지번 조인용 앞 0은 별도 값으로 처리 | J09 지번 후보. BDRG_SN의 전수 유일성, 국토부 PK 대응 및 역사적 유효성 미확인 |
| R-ONE | 전환율·상업 임대동향 원천 파일 응답 미확보 | 공식 전환율·임대료·공실률과 조사구역 | 전세·월세와 시장 전환율의 자산·공간·시점 범위를 검증한 다음 환산식 검토 | 조인 키와 변환은 보류. 공식 조사권역 수준 표시 |

## 미확인 데이터 처리

원본의 파일 해시, 제공기관, 취득 시각, 기간 및 메타데이터를 버전으로 연결합니다. 후보 키가 충돌하면 원본 행을 보존하고 데이터셋별 충돌 그룹·커버리지를 확인합니다. 특히 동일 가격·일자·면적의 매매 기록을 속성만으로 통합하지 않습니다.

다중 행정동 후보나 미확인 코드·경계는 해당 근거와 함께 통합 집계 및 모델 학습에서 격리합니다. 지역 정보는 `valid_from`과 `valid_to`, 코드 변경 근거, 당시 이용 가능했던 버전을 대조해 결합합니다. 상권과 행정동이 겹칠 때 쓸 가중치와 분할 배분은 별도 표본으로 검증합니다. 원천 보고값, 파싱 실패, 결측, 실제 0, 적용 불가를 증거에서 구분합니다. [결합 결과](data-feasibility-report.md)
