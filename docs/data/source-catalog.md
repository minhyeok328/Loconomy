# TASK-002 원천 데이터 카탈로그

## TASK-002-R1 확보 범위

| 자료 | 실제 추가 검증 |
| --- | --- |
| 건축HUB S-BUILDING, K-apt S-COMPLEX | 공식 HTTPS로 승인된 일부 조회의 응답 확보. 서비스별 호출 결과와 레코드 단위는 [건축물 검증](residential-facilities-macro-evidence.md) 참조 |
| 개별 상권 매출·점포 및 두 변화지표 | 2022·2023년 매출·점포 ZIP 추가로 2021~2025년 연간 원천 확보. 2026Q2까지 공개 경로에서 관측. 서울 개인 키 인증은 공식 TLS 경로 미확인으로 보류. [상업 검증](commercial-evidence.md) |
| ECOS E-BASE/E-MORT/E-CPI/E-CCSI | 인증 HTTPS에서 전국 월간 JSON 4개 확보. 2021-01~2026-11, 주택담보는 2026-10까지. [ECOS 검증](residential-facilities-macro-evidence.md#task-002-r1-ecos-월별-계열) |
| 서울시 경계와 행정 코드 | 원천은 기존 SHP·관할 코드 재사용. 실제 Geometry 유효성과 변환·겹침·행정 이력을 검증. [공간 검증](spatial-population-evidence.md) |

아래는 TASK-002 당시 확인 범위입니다. 추가 취득·검증과 이용 조건은 [R1 Gate](data-feasibility-report.md#task-002-r1-core-data-feasibility)에서 대조합니다.

조사 기준일은 2026-12-09(KST)입니다. 다운로드·프로파일링의 상세 시각과 바이트 버전은 [수집 Manifest](../../data/manifests)에 기록합니다. 대상은 서울 전체, 2021~2025년과 2026년 최신 가용 데이터입니다. 표의 관측 기간은 확보한 범위입니다. [프로파일링 결과](source-schema.md) · [타당성·공개 시점](data-feasibility-report.md)

## 공통 접근 조건

| 출처 | 인증과 비용 | 갱신·가용 시점 | 이용 조건 |
| --- | --- | --- | --- |
| 국토교통부 실거래가 공개시스템 | 화면에서 무료 파일 다운로드. API는 공공데이터포털 활용신청과 개인 인증키 필요. API별 제한은 상세 페이지에서 확인 | 계약일 Select 및 지연 신고·해제·정정 반영. 계약 후 30일 이내 신고와 승인 뒤 공개 원칙. 파일에는 계약별 최초 공개일·당시 버전 미확보 | 통계 외부 공개 시 신고일 기준 공식통계 사용 안내. 원천 재배포 조건 확인 필요. [파일 페이지](https://rt.molit.go.kr/pt/xls/xls.do) · [공개 방침](https://www.molit.go.kr/USR/policyTarget/dtl.jsp?idx=614) |
| 서울 열린데이터광장 상권 자료 | 공개 ZIP 무료. Sheet는 최대 1,000행 또는 자료별 실제 표시 제한. Open API 사용은 키·호출량 조건 확인 | 서비스 갱신 예정은 분기말 약 2개월 뒤. 개별 데이터 페이지에 연간 등 다른 표기 존재. 2021~2025 ZIP 수정일은 최초 공개일 증거가 아님. 2026-07-03부터 2021년 이후 자료 제공 공지 | OA-22175와 OA-22172 상세 메타는 이용허락범위 제한 없음으로 표시. 개별 출처별 표시와 [상권 서비스 이용안내](https://golmok.seoul.go.kr/introduce.do) 대조 |
| 주소정보누리집 한글 DB | 월별 전체분/변동분 다운로드 화면. 공개 화면 외의 인증·비용과 서비스 이용 조건 미확인 | 지방자치단체 등에서 관리하는 주소의 효력 시점과 주소 DB 수집 시점을 분리. 현재 본문·관련지번은 저장소 기록상 2025-12 | 외부 재배포 조건 확인 필요. [주소정보 제공](https://business.juso.go.kr/jst/jstAddressDownload) |
| 기타 공공데이터포털·통계표 | 공개 상세와 다운로드·API 신청 조건은 자료별로 다름. 직접 확인하지 못한 이용량과 비용은 미확인 | 관측 기준일, 표/파일 수정일, 최초 공개일 분리. 후보의 최초 공개 버전 미확보 | 자료별 표시를 확인한 경우에만 적용. 파일 접근이 이용허가 확인을 대신하지 않음 |

## 실제 자료를 읽은 핵심 출처

| Source ID · 우선순위 | 공식 자료 · 제공기관 | 형식 · 원천 Grain | 로컬 범위·접근 상태 | 관련 기능·과제 |
| --- | --- | --- | --- | --- |
| **R-APT · P0** | [아파트 매매 실거래 자료제공](https://rt.molit.go.kr/pt/xls/xls.do) · 국토교통부 · [API 15126469](https://www.data.go.kr/data/15126469/openapi.do), [상세 API 15126468](https://www.data.go.kr/en/data/15126468/openapi.do) | CP949 CSV / API XML. 개별 계약, 계약일. API와 CSV는 별도 명세 | 서울 25구 2021~2025, 기존 2025 성동구 파일과 신규 2026-11-01~07 성동구 18건. `data/raw/apartment-sales-seoul-*.csv`. API 미호출. `PARTIALLY_VERIFIED` | R-01~07, X-01~06, M-04~07, D-01~04 · ML-01/02/03, AN-01 |
| **S-ADDR · P0** | [도로명주소 한글 DB 본문](https://business.juso.go.kr/jst/jstAddressDownload) · 행정안전부 · 페이지 내 자료명 식별 | CP949 파이프 TXT, 주소 레코드 × 스냅샷 | `data/raw/address-seoul.txt`. 서울 2025-12. `PARTIALLY_VERIFIED` | R-01~08, X-01~06, M-03~07, D-01~04 · ML-01/02/03, AN-01 |
| **S-LOTS · P0** | [도로명주소 한글 DB 관련지번](https://business.juso.go.kr/jst/jstAddressDownload) · 행정안전부 · 페이지 내 자료명 식별 | CP949 파이프 TXT, 주소의 관련 지번 관측 × 스냅샷 | `data/raw/address-seoul-related-lots.txt`. 서울 2025-12. `PARTIALLY_VERIFIED` | R-01~08, X-01~06, M-03~07, D-01~04 · ML-01/02/03, AN-01 |
| **C-SALES-DONG · P0** | [서울시 상권분석서비스(추정매출-행정동) OA-22175](https://data.seoul.go.kr/dataList/OA-22175/S/1/datasetView.do?tab=A) · 서울신용보증재단 | CP949 ZIP/CSV 및 XML, 행정동 × 년분기 × 서비스업종, 원 | `data/raw/estimated-sales-seoul-admin-dong-*.zip`. 서울 2021~2025 및 2026Q2 XML 5행. `PARTIALLY_VERIFIED` | C-01~03/07, X-01~06, M-04~06, D-01~04 · ML-01/02/03, AN-01 |
| **C-STORES-DONG · P0** | [서울시 상권분석서비스(점포-행정동) OA-22172](https://data.seoul.go.kr/dataList/OA-22172/S/1/datasetView.do) · 서울신용보증재단 | CP949 ZIP/CSV 및 XML, 행정동 × 년분기 × 서비스업종, 개·율 | `data/raw/stores-seoul-admin-dong-*.zip`. 서울 2021~2025 및 2026Q2 XML 5행. `PARTIALLY_VERIFIED` | C-01/02/04/07, X-01~06, M-04~06, D-01~04 · ML-01/02/03, AN-01 |
| **C-SALES-AREA · P0** | [서울시 상권분석서비스(추정매출-상권) OA-15572](https://data.seoul.go.kr/dataList/OA-15572/S/1/datasetView.do?tab=A) · 서울신용보증재단 | ZIP/CSV, 상권 × 년분기 × 서비스업종, 원 | `data/raw/task-002/estimated-sales-seoul-commercial-area-2025.zip` 등. 샘플별 범위는 [상업 원천 증거](commercial-evidence.md). `PARTIALLY_VERIFIED` | C-01~03/06/07, M-04~07, D-01~04 · ML-03 |
| **C-STORES-AREA · P0** | [서울시 상권분석서비스(점포-상권) OA-15577](https://data.seoul.go.kr/dataList/OA-15577/S/1/datasetView.do?tab=A) · 서울신용보증재단 | ZIP/CSV, 상권 × 년분기 × 서비스업종, 개·율 | `data/raw/task-002/stores-seoul-commercial-area-2025.zip` 등. `PARTIALLY_VERIFIED` | C-01/02/04/06/07, M-04~07, D-01~04 · ML-03 |
| **S-AREA · P0** | [서울시 상권분석서비스(영역-상권) OA-15560](https://data.seoul.go.kr/dataList/OA-15560/S/1/datasetView.do) · 서울시·서울신용보증재단 | SHP, 상권 × 경계 버전, 원천 EPSG:5181 | `data/raw/task-002/commercial-area-boundary.zip`. 파일 표기일과 경계 효력 기간은 분리. `PARTIALLY_VERIFIED` | C-01/06, M-04~07, D-01/02 · ML-03 |
| **E-BASE · P0** | [ECOS 통계검색](https://ecos.bok.or.kr/#/SearchStat) · 한국은행 · 722Y001 / 0101000 | JSON / 통계표, 전국 × 월 × 시리즈, 연 % | `data/raw/task-002/ecos-base-rate-*.json` 2021/2024/2025/2026 제한 응답. 세부 기간·항목은 [주거·시설·거시 원천 증거](residential-facilities-macro-evidence.md). `PARTIALLY_VERIFIED` | R-05~07, X-04 · ML-01/02 |

## 소스별 상세 목록

이 표와 아래 영역별 자료를 함께 사용합니다. 영역별 자료에 정확한 데이터셋 링크, 접근 방법, 라이선스 확인 상태, 관측 단위, 버전 및 로컬 경로의 상세 근거가 있습니다. 실제 컬럼을 읽지 못한 후보의 Grain은 공개 정의 범위입니다.

| 영역 | 소스 및 공식 목록 | 주요 우선순위 |
| --- | --- | --- |
| 주거 | 오피스텔·연립다세대 매매, 세 가지 유형 전월세, 건축물대장 표제부·기본개요·공동주택 식별·전월세전환율. [주거·시설·거시 원천 증거](residential-facilities-macro-evidence.md) | 건물·단지 P0, 추가 유형과 전월세 P1 |
| 상업 | 행정동·상권 추정매출과 점포, 두 공간 단위 변화지표, 표준단위구역, 배후지, 소비·소득, 집객시설, 아파트, 한국부동산원 임대료와 공실률. [상업 원천 증거](commercial-evidence.md) | 핵심 상권 시계열·경계 P0, 임대료·공실률 P1, 추가 피처 P2 |
| 인구·공간 | 행정동 등록인구·세대·성별·연령, 생활·유동·상주·직장인구, 이동, 행정 및 법정 코드·경계·변경 이력, 주소·좌표. [공간·인구 원천 증거](spatial-population-evidence.md) | 최소 인구, 행정동 코드·경계 P0, 보조 인구 P1 |
| 시설 | 지하철·버스, 학교·학원, 병원·약국, 상업·편의시설. [주거·시설·거시 원천 증거](residential-facilities-macro-evidence.md) | 서비스 입지 P1, 추가 피처 후보 P2 |
| 거시 | 기준금리, 주택담보·기타대출금리, CPI, CCSI, 주택 인허가·착공·준공, 공식 시장 전월세전환율. [주거·시설·거시 원천 증거](residential-facilities-macro-evidence.md) | 최소 기준금리·CPI P0 후보, 나머지 P1 |

## MVP 기능 33개 역추적

Source ID 또는 영역별 상세 목록의 항목명을 기록했습니다. 승인된 모델 출력과 실험 요약은 분석 산출물입니다. 원천 데이터의 조사만으로 해당 기능 승인이나 모델 성능을 판정할 수 없습니다. [기능 요구사항](../planning/functional-requirements.md) · [ML 설계](../design/ml-design.md)

| 기능 | 필요 원천 및 관련 ML/AN |
| --- | --- |
| R-01 | R-APT, 오피스텔·연립다세대 매매, S-ADDR/S-LOTS, 행정구역 코드 |
| R-02 | 세 유형의 매매·전월세와 부동산 유형 분류 |
| R-03 | 세 유형 매매, S-ADDR/S-LOTS, 시점별 지역 코드 · ML-02 평가 타깃 후보 |
| R-04 | 세 유형 매매, S-ADDR/S-LOTS, 시점별 지역 코드 |
| R-05 | R-APT 및 확대 매매 유형, 건축물대장·공동주택·주소, 가용한 시설·인구·금리·행정동 상권 · ML-01 |
| R-06 | 유형별 매매, 시점별 행정구역, 인구·거시·행정동 상권 · ML-02 |
| R-07 | R-05·R-06 피처와 승인된 설명·평가 산출물 · ML-01/02 |
| R-08 | 세 유형 전월세, S-ADDR/S-LOTS, 공식 시장 전월세전환율 |
| C-01 | C-SALES-DONG/C-STORES-DONG, C-SALES-AREA/C-STORES-AREA, S-AREA, 두 상권변화지표 |
| C-02 | 양 공간 단위 매출·점포 속 서비스업종 코드 및 시점별 코드북 |
| C-03 | C-SALES-DONG/C-SALES-AREA |
| C-04 | C-STORES-DONG/C-STORES-AREA, 영업·개업·폐업·프랜차이즈 정의 |
| C-05 | 등록인구·상주인구, 길단위·생활인구의 개별 정의·공간 단위 |
| C-06 | C-SALES-AREA/C-STORES-AREA, S-AREA, 대상 Label 후보 및 가용 인구·거시·공간 매핑된 주거 · ML-03 |
| C-07 | 두 공간 단위 매출·점포·변화지표와 승인된 설명 산출물 · ML-03 |
| C-08 | R-ONE 상업용부동산 임대동향조사 임대료·공실률 및 공식 조사 구역 |
| X-01 | R-APT 등 매매/주소, C-SALES-DONG/C-STORES-DONG, 시점별 행정동 |
| X-02 | X-01과 공통 기간 분기 키 |
| X-03 | X-01, 인구·거시 일부 후보, 변수 정의와 분석 결과 |
| X-04 | X-01과 S-AREA/개별 상권, 최소 인구·거시, 가용 시점 버전 · ML-01/02/03 |
| X-05 | X-01, 필요 인구·거시·행정동 버전, 지역 유형 결과 · AN-01 |
| X-06 | X-01, 최소 인구·거시, 결측·공개 지연과 시차 정의 · AN-01 보조 |
| M-01 | 서울시 경계 및 표시용 지도 데이터 |
| M-02 | 서울시·자치구·행정동 경계, 지역 코드와 경계 시점 |
| M-03 | 자치구·행정동 코드·명칭·경계 |
| M-04 | 선택 유형의 주거·상권 원천 지표, 지역·상권 경계·주소·건물 |
| M-05 | 매매 세 유형, 주소/건물, C-SALES-AREA/C-STORES-AREA/S-AREA |
| M-06 | 시점별 행정동·상권 경계 및 승인 출력 · ML-02/03 |
| M-07 | 주소/건물 좌표와 식별자, S-AREA 및 상권 대표점 |
| D-01 | 선택 유형별 주거·상업·인구·경계 및 행정동 공통 키 |
| D-02 | 선택 유형별 관측 지표와 승인 요약 · ML-01/02/03 |
| D-03 | 해당 유형 원천 특성, 승인 예측·요인·기간·불확실성 · ML-01/02/03 |
| D-04 | 목적별 주거·상권·입지·전월세 및 공식 상업 임대동향조사 자료 |

## 확대·보조 출처별 사용 범위

출처 상세는 앞의 영역별 문서를 기준으로 합니다. 여기서 P1과 P2는 수집·검증 우선순위입니다. 동일 원천 파일이 개업·폐업·프랜차이즈와 업종 코드를 함께 제공하므로 지표마다 별도 데이터셋 ID를 만들지 않았습니다.

| Source ID · 우선순위 | 상세 출처 · 데이터 형식 | 실제 접근 범위 · 적용 기능/과제 |
| --- | --- | --- |
| R-OFF · P1 | 국토교통부 [오피스텔 매매 15126464](https://www.data.go.kr/data/15126464/openapi.do) · CSV/API XML | 2026 성동구 6행 CSV, 키가 필요한 API 응답 미확보 · R-01~07, M-04~07, D-01~04, ML-01/02 |
| R-VILLA · P1 | 국토교통부 [연립다세대 매매 15126467](https://www.data.go.kr/data/15126467/openapi.do) · CSV/API XML | 2026 성동구 6행 CSV · R-01~07, M-04~07, D-01~04, ML-01/02 |
| R-APT-RENT/R-OFF-RENT/R-VILLA-RENT · P1 | 국토교통부 [아파트 15126474](https://www.data.go.kr/data/15126474/openapi.do) · [오피스텔 15126475](https://www.data.go.kr/data/15126475/openapi.do) · [연립다세대 15126473](https://www.data.go.kr/data/15126473/openapi.do) · CSV/API XML | 2026 성동구 141/28/31행 CSV · R-08, M-04, D-01/02/04 |
| S-BUILDING/S-COMPLEX/S-BUILD-GEO · P0 | [서울 표제부 OA-22424](https://data.seoul.go.kr/dataList/OA-22424/S/1/datasetView.do), [건축HUB 15134735](https://www.data.go.kr/data/15134735/openapi.do), [K-apt 단지 15057332](https://www.data.go.kr/data/15057332/openapi.do), [GIS 건물 15123970](https://www.data.go.kr/data/15123970/openapi.do) · CSV/XML/JSON/WFS | 서울 표제부 XML 5행. 인증 필요한 K-apt·GIS 응답 미확보 · R-01/05/07, M-03/04/07, D-01/02, ML-01 |
| C-CHANGE-DONG · P1 / C-CHANGE-AREA · P0 | 서울신용보증재단 [행정동 OA-15575](https://data.seoul.go.kr/dataList/OA-15575/A/1/datasetView.do) · [개별 상권 OA-15576](https://data.seoul.go.kr/dataList/OA-15576/S/1/datasetView.do) · XML | 행정동 또는 상권 × 분기, 제한 API 확인 · C-01/07, D-02/03, ML-03 지역 맥락 후보 |
| C-RENT/C-VACANCY · P1 | 한국부동산원 [상업용부동산 임대동향조사](https://www.reb.or.kr/reb/cm/cntnts/cntntsView.do?cntntsId=1049&mi=10335&statId=S237220284) · [2026Q3 공표](https://www.reb.or.kr/reb/na/ntt/selectNttInfo.do?bbsId=1154&mi=9565&nttSn=118007) · XLS/XLSX/PDF | 분기 × 조사 구역 × 건물 유형. 보고서 공개 확인, 실제 통계표 미확보 · C-08, D-01/02/04 |
| S-DONG/S-GU/S-SEOUL · P0 | 서울신용보증재단 [행정동 OA-22160](https://data.seoul.go.kr/dataList/OA-22160/S/1/datasetView.do) · [자치구 OA-22161](https://data.seoul.go.kr/dataList/OA-22161/S/1/datasetView.do) · [서울 OA-22162](https://data.seoul.go.kr/dataList/OA-22162/S/1/datasetView.do) · SHP | 실제 경계 ZIP 확보 · X-01, M-01~04/06, D-01, ML-02/03, AN-01 |
| S-ADMIN-HIST/S-BEOP-CODE/S-BEOP-GEOM/S-CENSUS · P0 | [행정안전부 코드와 관할 내역](https://www.mois.go.kr/frt/bbs/type001/commonSelectBoardArticle.do?bbsId=BBSMSTR_000000000052&nttId=118603), [법정동코드 15063424](https://www.data.go.kr/data/15063424/fileData.do), [국토교통부 공간 WMS/WFS 15059008](https://www.data.go.kr/data/15059008/openapi.do), [SGIS 경계 신청](https://sgis.mods.go.kr/view/pss/openDataIntrcn) · TXT, ZIP, SHP, WFS | 코드·관할 ZIP 6개, 법정동 및 SGIS 시점별 공간 표본 미확보 · R-01~06, X-01/02/06, M-02/03/06, D-01, ML-01/02/03, AN-01 |
| P-RESIDENT/P-AGE · P0/P1 | 행정안전부 [월별 주민등록인구·세대·성별](https://jumin.mois.go.kr/statMonth.do) · [연령별 인구](https://jumin.mois.go.kr/ageStatMonth.do) · CSV | 주민등록 4개 월 관측. 연령별 원본 미확보 · C-05, X-03/04/06, D-02/04, ML-01/02/03, AN-01 |
| P-LIVING/P-LIVING-GRID/P-FOOT/P-RES-DONG/P-RES-AREA/P-WORK · P1 | 서울시 [생활인구 OA-14991](https://data.seoul.go.kr/dataList/OA-14991/S/1/datasetView.do), [250m OA-23019](https://data.seoul.go.kr/dataList/OA-23019/S/1/datasetView.do), 서울신용보증재단 [길단위 OA-15568](https://data.seoul.go.kr/dataList/OA-15568/S/1/datasetView.do), [상주인구-행정동 OA-22183](https://data.seoul.go.kr/dataList/OA-22183/S/1/datasetView.do), [상주인구-상권 OA-15584](https://data.seoul.go.kr/dataList/OA-15584/A/1/datasetView.do), [직장인구 OA-15569](https://data.seoul.go.kr/dataList/OA-15569/S/1/datasetView.do) · 파일/API | 공식 상세·정의 확인, 원본 미확보 · C-05/07, X-03/06, D-02/04, ML-01/03, AN-01 |
| P-MOVE-MUNI/P-MOVE-DONG · P1 | 서울시 [구별·월별 이동 DT201004O0200162020](https://data.seoul.go.kr/dataList/DT201004O0200162020/S/2/datasetView.do), 국가데이터처 [KOSIS 읍면동 조회 안내](https://kosis.kr/civilComplaint/qnaDetail.do?boardIdx=24932) · 표/CSV | 읍면동 이동경계별 연보 표 ID 미확인. 원본 미확보 · X-03/05/06, D-04, ML-02/03, AN-01 |
| I-RAIL/I-BUS/I-SCHOOL/I-ACADEMY/I-HOSPITAL/I-PHARMACY/I-POI · P1 | [지하철 15171250](https://www.data.go.kr/data/15171250/fileData.do), [정류소 OA-15067](https://data.seoul.go.kr/dataList/OA-15067/A/1/datasetView.do), [학교 15021148](https://www.data.go.kr/data/15021148/standard.do), [학원 15096277](https://www.data.go.kr/data/15096277/standard.do), [병원 15001698](https://www.data.go.kr/data/15001698/openapi.do), [약국 15051059](https://www.data.go.kr/data/15051059/fileData.do), [상가업소 15083033](https://www.data.go.kr/data/15083033/fileData.do) · CSV/API | 상세·접근 확인, 실제 위치·활성 기간·이력 미검증 · R-05/07, M-03/04/07, D-02/04, ML-01/03 |
| E-MORT/E-LOAN/E-CPI/E-CCSI · P0 후보/P1 | 한국은행 [ECOS](https://ecos.bok.or.kr/api/) · JSON, 항목별 ID·지역 상세는 [거시 출처](residential-facilities-macro-evidence.md#거시경제-소스와-관측) | 전국 월 제한 응답. 지역 CPI 후보는 지역 표 별도 확인 · R-05~07, X-03/04/06, ML-01/02/03, AN-01 |
| E-PERMIT/E-START/E-COMPLETE/E-RENT-RATIO · P1 | 국토교통부 [인허가 31](https://stat.molit.go.kr/portal/cate/statMetaView.do?hRsId=31) · [착공 471](https://stat.molit.go.kr/portal/cate/statMetaView.do?hRsId=471) · [준공 468](https://stat.molit.go.kr/portal/cate/statMetaView.do?hRsId=468), 한국부동산원 [연립 전환율 15047774](https://www.data.go.kr/data/15047774/fileData.do) · [오피스텔 전환율 15116742](https://www.data.go.kr/data/15116742/fileData.do) · XLS/CSV | 표·정의 확인. 실제 서울 전환율·공급량 파일 및 아파트 표 ID 검증 대기 · R-05/06/08, X-06, D-04, ML-01/02 |
| C-CATCHMENT/C-SALES-CATCHMENT/C-SPEND-AREA/C-SPEND-CATCHMENT/C-FACILITY-AREA/C-FACILITY-CATCHMENT/C-APT-AREA/C-APT-CATCHMENT · P2 | 서울신용보증재단 [배후지 OA-22159](https://data.seoul.go.kr/dataList/OA-22159/S/1/datasetView.do), [배후지 매출 OA-15573](https://data.seoul.go.kr/dataList/OA-15573/S/1/datasetView.do), [상권 소비 OA-21278](https://data.seoul.go.kr/dataList/OA-21278/S/1/datasetView.do), [배후지 소비 OA-15571](https://data.seoul.go.kr/dataList/OA-15571/S/1/datasetView.do), [상권 집객 OA-15580](https://data.seoul.go.kr/dataList/OA-15580/S/1/datasetView.do), [배후지 집객 OA-15581](https://data.seoul.go.kr/dataList/OA-15581/S/1/datasetView.do), [상권 아파트 OA-15566](https://data.seoul.go.kr/dataList/OA-15566/S/1/datasetView.do), [배후지 아파트 OA-15574](https://data.seoul.go.kr/dataList/OA-15574/S/1/datasetView.do) · SHP/CSV/API | 파일 미확보. 소득 항목 제공 종료 및 소비 갱신 제한은 [상업 원천 증거](commercial-evidence.md). C-07, X-03/04/06용 후보 · ML-03, AN-01 |

## 초기 기획에서 참고한 추가 출처

다음 링크는 초기 목록을 보존한 것입니다. 해당 링크로부터 확보 여부·데이터 수준·이용 조건은 검증하지 않았으며, 위 목록의 검증된 자료를 대체하지 않습니다.

- [부동산 실거래가 CSV 후보](https://www.data.go.kr/data/3050988/fileData.do)
- [상권배후지 점포 후보](https://data.seoul.go.kr/dataList/OA-15578/A/1/datasetView.do)
- [생활인구 후보](https://data.seoul.go.kr/dataList/OA-22178/S/1/datasetView.do)
