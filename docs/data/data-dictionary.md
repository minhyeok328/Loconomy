# TASK-002 원천 데이터 사전

## K-apt 15058453 기본정보 관측 필드

| 필드 | 관측 표현 | 의미와 계약 검토 시 고려 사항 |
| --- | --- | --- |
| `kaptCode` · `kaptName` | 문자열 | K-apt 단지 코드·명칭. 응답 코드가 요청 및 기존 목록과 일치. 명칭은 보조 근거 |
| `bjdCode` · `kaptAddr` · `doroJuso` · `zipcode` | 문자열 | 법정동 코드, 단지 지번 주소, 도로명주소, 우편번호. 법정동과 행정동을 구분. 지번 주소에 단지명이 붙는 표현과 건축HUB의 `번지` 접미어를 원문 보존 |
| `kaptDongCnt` · `hoCnt` · `kaptdaCnt` | 문자열 `"30"` · 정수 `2529` · 소수 `0.0` | 단지 동수 및 호수·세대 관련 원천 필드. 수치 변환 시 원천 타입과 값 보존. `hoCnt`와 `kaptdaCnt`를 같은 값으로 치환하지 않으며 0의 의미와 집계 범위 확인 필요 |
| `kaptTarea` · `kaptMarea` · `privArea` | 소수 · 소수 · 문자열 | 단지 연면적, 관리비 부과 면적, 전용면적 합 계열. 단지 수준에서 의미·단위와 집계 범위를 확인한 뒤 수치 표준화 |
| `kaptUsedate` | 8자리 문자열 `20161129` | 단지 사용승인일 후보. YYYYMMDD로 파싱. 공개일·수집일과 별도 |
| `kaptTopFloor` · `ktownFlrNo` · `kaptBaseFloor` · `kaptdEcntp` | 정수 | 응답의 층·승강기 관련 속성. 단지 수준의 응답이며 동별/세대별 속성은 확인되지 않음 |

31필드의 순서·관측 타입은 [원천 스키마](source-schema.md#k-apt-15058453-기본정보-재검증)를 참조합니다. 공식 문서는 단지 기본정보 제공 항목을 설명하며, 단건 관측으로 집계 기준까지 확정하지 않습니다. [공식 기본정보 상세](https://www.data.go.kr/data/15058453/openapi.do)

## TASK-002-R1 관측 및 제안 필드

| 범위 | 필드 | 관측 및 역할 | 품질·사용 제한 |
| --- | --- | --- | --- |
| 건축HUB | `mgmBldrgstPk` 등 대장 원천 관리 ID | 관리 레코드의 식별자 후보. 원문 문자열 보존 | 표제부와 총괄표제부의 Grain을 구분. K-apt 단지 코드와 직접 연결할 근거 미확인. [프로파일](../../data/profiling/task-002-r1-building.json) |
| K-apt | `kaptCode` | 가입 단지 식별자 후보. 도로명주소와 명칭 등의 입력이 가능한 목록 서비스 | 동일 명칭 후보와 주소의 일치는 검증 범위별로 기록. 건축물·세대·거래 ID 아님. [프로파일](../../data/profiling/task-002-r1-building.json) |
| ECOS | `STAT_CODE`, `ITEM_CODE1~4`, `TIME`, `DATA_VALUE`, `UNIT_NAME` | 표·항목·월·수치·원천 단위. 월은 YYYYMM, 수치는 Decimal 해석 가능 | 한국은행의 월별 전국 계열. CCSI 단위 필드 null은 원천 보존. [프로파일](../../data/profiling/task-002-r1-analysis.json) |
| 상권 파생 | `sales_key_present`, `sales_observed`, `sales_zero`, `sales_source_null` | 각각 원천 키, 원천 수치, 원천값 0, 원천 행의 값 결측 여부. Notebook 내부 실측 boolean | 키 미관측의 원인은 `UNKNOWN`. 변환 오류는 별도 검사 상태. [매핑 제안](source-to-target-mapping.md#task-002-r1-보완) |
| 상권 라벨 실험 | `all_stores`, `open_rate`, `close_rate`, `rule_2of3`, `rule_3of3` | 공급자의 전체 점포 수·율과 탐색용 쇠퇴 후보 | 전체 점포 수에는 당기 폐업이 포함될 수 있어 영업점 수 대용. 원천 미관측 시 후보 값 미생성. [라벨 집계](../../data/profiling/task-002-r1-label-candidates.csv) |

[전체 컬럼 프로파일 CSV](../../data/profiling/column-profile.csv)는 기존 파일 18개의 모든 컬럼을 원래 순서대로 기록합니다. [신규 샘플 컬럼 JSON](../../data/profiling/additional-sample-columns.json)은 ZIP, 제한 API 응답과 인구 CSV의 실제 필드명 및 누락·유일값 수를 기록합니다. SHP 속성명과 고정폭 코드 레이아웃 및 ECOS 공식 항목은 [상업](commercial-evidence.md), [공간·인구](spatial-population-evidence.md), [주거·시설·거시](residential-facilities-macro-evidence.md)에서 확인할 수 있습니다.

CSV와 TXT의 물리 필드는 문자 토큰입니다. Notebook의 `string`은 최초 로딩 타입입니다. `integer-token`, `decimal-token`, `text-or-mixed-token`, `empty`는 로컬 스냅샷에서 추론한 타입입니다. 공식 명세에 타입·단위가 공개되지 않은 경우에는 미확인으로 기록합니다. `null_count`는 공백·빈 값·단독 하이픈을 세고, 원천의 Null 허용 규약은 별도 확인합니다. SQL 타입 후보는 [매핑 초안](source-to-target-mapping.md)에 있습니다.

## 아파트 매매 CSV

| 원천 컬럼 | 해석 및 역할 | 관측형·단위 | 근거와 제한 |
| --- | --- | --- | --- |
| NO | 내보내기 내 행 순서 · Metadata | 정수 토큰 | 파일 내 번호로 관측. 계약 ID 근거 없음 |
| 시군구 | 시도·구·법정동 표기 · Spatial | 문자 | 실제 공백 분리. 주소 키 재료 |
| 번지 · 본번 · 부번 | 지번 구성 · Spatial | 문자/정수 토큰 | 산 표기와 지번 번호 보존 |
| 단지명 | 제공 단지명 · Dimension | 문자 | 동명 단지나 개칭 가능성을 배제할 수 없음 |
| 전용면적(㎡) | 전용면적 · Measure | 숫자 · ㎡ | 헤더에 단위 표기 |
| 계약년월 · 계약일 | 계약 날짜 파트 · Temporal | YYYYMM 및 DD 정수 토큰 | 날짜로 파싱. 표기 정밀도와 실제 공개 시점 분리 |
| 거래금액(만원) | 거래금액 · Measure/Label Candidate | 쉼표 포함 정수 토큰 · 만원 | 헤더에 단위 표기 |
| 동 · 층 | 건물 동 표기 및 층 · Dimension | 문자/정수 토큰 및 미기재 가능 | 건물 동명과 행정동은 의미가 다름. 호수 원천 필드 없음 |
| 매수자 · 매도자 | 상대방 분류 표기 · Dimension | 문자 및 미기재 가능 | 개인 수준 식별을 위한 컬럼으로 사용하지 않음 |
| 건축년도 | 건축연도 · Temporal/Feature Candidate | 연도 토큰 | 건축물대장 기준 날짜와 대조 전 상세 정의 미확인 |
| 도로명 | 도로명주소 계열 표기 · Spatial | 문자 | 건물관리번호·도로명주소 식별자와 별도 |
| 해제사유발생일 | 해제 발생일 표기 · Temporal/Metadata | YYYYMMDD 계열·미기재 | 해제 신고 또는 공개일의 대용값으로 사용하지 않음 |
| 거래유형 · 중개사소재지 | 거래 분류 및 중개 위치 표기 · Dimension | 문자/미기재 | 상세 코드북 미확인 |
| 등기일자 | 등기일 표기 · Temporal | 날짜/미기재 | 신고일이나 최초 공개일을 대체할 수 없음 |

근거는 CSV 헤더와 [실거래가 원천 파일 제공 안내](https://rt.molit.go.kr/pt/xls/xls.do)입니다. API 필드가 별도로 제공되더라도 CSV에서 관측한 컬럼과 구분합니다. [아파트 상세 API](https://www.data.go.kr/en/data/15126468/openapi.do)

## 행정동·개별 상권 통계

| Source ID | 원천 컬럼 · 범위 | 해석 및 역할 | 관측형·단위 | 근거와 제한 |
| --- | --- | --- | --- | --- |
| C-SALES-DONG/C-STORES-DONG | 기준_년분기_코드 · 행정동_코드 · 서비스_업종_코드 | 관측 기간·공간·업종 · Temporal/Spatial/Identifier | YYYYQ, 숫자 코드, CS 계열 문자 코드 | 세 컬럼을 합친 키의 파일별 유일성 검증 |
| C-SALES-DONG/C-STORES-DONG | 행정동_코드_명 · 서비스_업종_코드_명 | 공급자 표시명 · Dimension | 문자 | 명칭으로 조인하지 않음. [실측 업종 코드북](../../data/profiling/industry-codebook.csv) |
| C-SALES-DONG/C-SALES-AREA | 당월_매출_금액 · 당월_매출_건수 | 분기 레코드에 포함된 추정매출 금액과 건수 · Measure | 숫자 · 원/건 | 컬럼명은 원문 보존. 월 패널로 분해할 근거 없음 |
| C-SALES-DONG/C-SALES-AREA | 주중·주말·요일·시간대·성별·연령대별 금액/건수 46종 | 해당 구분 내 금액 또는 건수 · Measure/Dimension | 정수 토큰 · 원/건 | 정확한 컬럼명과 순서는 CSV/JSON 참조. 다른 분류 축의 값은 중복 가능 |
| C-STORES-DONG/C-STORES-AREA | 점포_수 · 유사_업종_점포_수 · 개업_점포_수 · 폐업_점포_수 · 프랜차이즈_점포_수 | 제공 집계 수치 · Measure/Label Candidate | 정수 토큰 · 개 | 전체·영업·유사 점포 모집단과 중복 범위는 [상업 원천 증거](commercial-evidence.md) |
| C-STORES-DONG/C-STORES-AREA | 개업_율 · 폐업_률 | 원천 보고율 · Measure | 숫자 토큰, 공식 단위·분모는 개별 정의 확인 | 단순 나눗셈으로 원천값을 덮어쓰지 않음 |
| C-SALES-AREA/C-STORES-AREA | 상권 코드·상권 구분 코드·구분명·상권명 | 개별 상권과 분류 · Spatial/Dimension | 코드·문자 | 파일별 한글/영문 헤더 차이는 JSON 확인 |
| C-CHANGE-DONG/C-CHANGE-AREA | 년분기, 공간 코드, 변화지표·평균 영업기간 계열 | 공급처의 영업기간 기반 변화지표 · Measure/Dimension | 제한 XML의 문자열 코드·수치 표현 | 공식 지표를 업종별 자체 쇠퇴 Label로 재사용하지 않음 |

[행정동 추정매출](https://data.seoul.go.kr/dataList/OA-22175/S/1/datasetView.do?tab=A) · [행정동 점포](https://data.seoul.go.kr/dataList/OA-22172/S/1/datasetView.do) · [개별 상권 추정매출](https://data.seoul.go.kr/dataList/OA-15572/S/1/datasetView.do) · [개별 상권 변화지표](https://data.seoul.go.kr/dataList/OA-15576/S/1/datasetView.do)

## 주소·공간·인구·거시

| Source ID | 파일에서 확인한 필드 | 공식 의미·역할 | 관측과 제한 |
| --- | --- | --- | --- |
| S-ADDR/S-LOTS | 위치 1, 2, 3~5, 7~10 | 주소ID, 법정동코드, 시도·시군구·법정동, 산 여부·본번·부번·도로명코드 · Identifier/Spatial | 1부터 시작한 TXT 순번. `주소ID`는 기존 실험의 표기. 코드를 문자열로 유지. [주소정보](https://business.juso.go.kr/jst/jstAddressDownload) |
| S-ADDR | 위치 15, 19 | 행정동코드, 효력발생일 · Spatial/Temporal | 행정동코드는 선행 0 보존, 날짜는 YYYYMMDD 토큰. 배포·가용 시점은 별도 |
| S-ADDR/S-LOTS | 그 밖의 위치 | 순번만 부여 · Metadata 후보 | `position_NN`은 프로파일러의 임시 라벨. 헤더 없는 원천에 이름을 소급 적용하지 않음. 마지막 빈 필드는 말단 구분자 |
| S-ADMIN-HIST | KIKcd_H, KIKcd_B, KIKmix 고정폭 코드 | 행정기관·법정동과 관할 관계 · Spatial | 바이트 오프셋으로 파싱. [공식 포맷 및 관측](spatial-population-evidence.md) |
| S-DONG/S-GU/S-SEOUL/S-AREA | SHP/DBF/PRJ | 경계와 속성, CRS · Spatial | 상세 CRS, Geometry 및 코드의 위치는 [상업 원천 증거](commercial-evidence.md) |
| P-RESIDENT | 행정구역, `YYYY년MM월_총인구수`·`세대수`·`세대당 인구`·남녀 인구 계열 | 주민등록 지역·월 인구 및 세대 · Spatial/Temporal/Measure | 관측월이 컬럼명에 포함. 상위 합계는 제외한 후 하위 Grain 집계. [실측 증거](spatial-population-evidence.md) |
| ECOS | STAT_CODE, ITEM_CODE1~4, TIME, DATA_VALUE, UNIT_NAME, 계열명 | 통계표·항목 식별, 관측 시각, 수치, 단위 · Identifier/Temporal/Measure | 월 응답 `YYYYMM`과 문자열 수치. 통계표마다 항목 차원·단위 다름. [응답·코드북 증거](residential-facilities-macro-evidence.md) |

API 메타나 상세 페이지만 확인한 건축물대장, 시설, 전월세 자료는 [공식 명세 수준의 후보](source-catalog.md)에 남겼습니다. 이 소스의 파일 컬럼, 관측 타입, 결측 규약을 적용하려면 실제 응답이나 배포 파일의 확인이 필요합니다.
