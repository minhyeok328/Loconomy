# TASK-003 계약 미결정·근거 등록부

> 2026-12-15 기준. 이 표는 **추적용 논리 등록부**이며 해당 작업이 착수/완료되었다는 의미가 아니다. 기본 상태: ACCEPTED(승인), PROPOSED(검토), TBD(근거 필요), DEFERRED(후속), BLOCKED(외부 의존/제약). 이 문서의 결정 상태와 구현 우선순위(CORE/EXTENSION/RELEASE/DEFERRED)는 별개.

## 확정 결정

| ID | 결정 | status | decision_due | required_evidence |
| --- | --- | --- | --- | --- |
| DEC-18 | 지표별 유효 관측 선택 제공 | ACCEPTED | 2026-12-15 | 오너 승인; Contract 08/12 |
| DEC-19 | 기본 지도학습 완전 관측 Label, 부분 관측 별도 연구 | ACCEPTED | 2026-12-15 | 오너 승인; Contract 10 |
| DEC-20 | 승인 범위별 부분 공개, 미승인 API/UI 비노출, v1.0 기준 유지 | ACCEPTED | 2026-12-15 | 오너 승인; Contract 11/12 |

## 주요 후속 결정

| ID | 미결정 사항 | status | decision_due | required_evidence |
| --- | --- | --- | --- | --- |
| ID-TBD-01 | 단지↔건축물↔거래 최종 식별 키 | TBD | TASK-004 / Phase 06 | K-apt·건축HUB·실거래 원천 ID, 다중 후보 비율, 주소/필지 관계 |
| ID-TBD-02 | 정정·취소 거래의 버전 연결 | TBD | TASK-004 / Phase 06 | 원천 거래 ID/변경 이력, 스냅샷 비교 |
| GRN-TBD-01 | 물리 유일성/Bridge 및 Mart 테이블 | TBD | TASK-004 | source Grain, Cardinality, 접근 패턴, 적재량 |
| DTU-TBD-01 | NUMERIC precision/scale 및 예외 | TBD | TASK-004 / Phase 06 | 컬럼 프로파일·단위/최대값과 정밀도 |
| TMP-TBD-01 | 출처별 Track A 지연 가정 | TBD | Phase 06 | 공식 릴리즈 로그/수집 날짜, 민감도 분석 |
| TMP-TBD-02 | Track B의 실제 과거 스냅샷 충분성 | TBD | Phase 06~07 / Holdout 전 | 해당 버전과 당시 공개 또는 확보의 검증 가능한 증거 |
| TMP-TBD-03 | 거래 정정 이력/과거 유효 상태 | TBD | TASK-004 / Phase 06 | 수정·해제 이력과 실제 수집 시각 |
| TMP-TBD-04 | 조사 기간·부분 분기 완전성 기준 | TBD | Phase 06 | 원천 조사 시점, 제공기관 코드북/분기별 커버리지 |
| TMP-TBD-05 | 모델 as_of 및 실행 주기·NOWCAST | TBD | Phase 07~08 | 사업 규칙, 공개 지연, 모델/서비스 검증 |
| SPT-TBD-01 | 역사적 행정동 경계·5개 코드 관계 | TBD | Phase 06 | 공식 경계 파일 및 변경/관할 코드 이력 |
| SPT-TBD-02 | 단지·건물 공식 좌표와 이용 조건 | TBD | Phase 06 | 공식 좌표/정밀도/라이선스 |
| SPT-TBD-03 | Geometry 복구 허용 오차·커버리지 | TBD | Phase 06~07 | 복구 전후 위상/면적, 지역별 제외 분포, 모델 영향 |
| SPT-TBD-04 | 개별 상권 주거 Feature 배분 | TBD | Phase 06~07 | 위치 식별 수준, 방식별 오차/기여도 |
| SPT-TBD-05 | 직선거리 기준점·반경 | TBD | Phase 06~07 | 단지/시설 좌표와 출입구 정의, Feature 검증 |
| SPT-TBD-06 | 지도 표시 Geometry 단순화/상권 전송 | TBD | TASK-005 / Phase 09 | 위상 보존, GeoJSON 크기, Viewport 조회 성능 |
| JON-TBD-01 | 개별 원천 Join Key와 허용 Match Rate | TBD | TASK-004 / Phase 06 | 원천 유일성, 18→304 팬아웃 사례, 지역별 커버리지 |
| JON-TBD-02 | 매출 미관측의 공식 제공 규칙 | TBD | Phase 06 | 원천 지표 제공 조건/비공개 정의, 점포↔매출 누락 분포 |
| JON-TBD-03 | As-of/Bridge 물리 구조 | TBD | TASK-004 | PIT 조회/재처리 패턴, 유효 기간, N:M 의도 |
| AGG-TBD-01 | 저표본 경고 구간과 예측 적격성 | TBD | Phase 06~07 / 공개 전 | 행정동×분기 표본/지표 안정성, 원천 공개조건 |
| AGG-TBD-02 | 개폐업률 원천 반올림/절사 규칙 | TBD | Phase 06 | 제공기관 계산 정밀도·공식 예시 |
| AGG-TBD-03 | 점포당 매출 분모 모집단 | DEFERRED | M02 전 재검토 | 실제 매출 추정 대상과 점포 수 포함 범위의 동일성 |
| AGG-TBD-04 | 명목 vs 실질 매출/구성 보정 실험 | DEFERRED | M02 / ML Stage | CPI/업종 정의, 예측 Label 안정성·Baseline 비교 |
| AGG-TBD-05 | 최소 매출 커버리지, 비교 가능성 | TBD | Phase 06~07 | 업종별 결측/편향 및 통계 영향 |
| AGG-TBD-06 | Lag/Rolling Window·최소 관측 수 | TBD | Phase 07 / Holdout 전 | 충분한 분기, 누수 점검, 학습 성능 |
| AGG-TBD-07 | 개폐업률 공식 분모 | ACCEPTED | 2026-12-15 | 공식 분모=전체점포, 공급자 제공률 대조; 반올림 별도 |
| AGG-TBD-08 | Metric Definition 7개 필드 논리 형식 | ACCEPTED | 2026-12-15 | 7개 필드 설정 우선; 물리 구현은 GRN-TBD-01 및 TASK-004 |
| REL-TBD-01 | 서비스 공개·예측별 표본/커버리지 임계값 | TBD | Phase 06~09 / Release Gate | 데이터 품질·모델 평가·이용 조건 |
| ML-TBD-01 | ML-03 자체 쇠퇴 라벨의 2/3 조건·임계값 | TBD | Phase 06~07 / Final Holdout 전 | 명목 매출·점포·개폐업 클래스 분포, 공식 지표 비교, 완전/부분 관측 선택 편향 |
| ML-TBD-02 | 모델별 최종 통과 기준/필수 승인 범위 | TBD | Phase 07 / Final Holdout 전 | Baseline·Track B·수준별 표본 |
| MD-TBD-01 | 지표별 최소 관측률(매출은 AGG-TBD-05) | TBD | Phase 06 | 지역·업종·분기별 결측 분포 |
| MD-TBD-02 | Feature별 결측 허용률 및 대체 | TBD | Phase 07 / Holdout 전 | Fold별 표본 감소·대체 성능 |
| VL-TBD-01 | 원천 보존 기간 | TBD | Phase 05~06 | 이용 조건·규모·재현 요구 |
| FT-TBD-03 | 최소 학습 표본 수 | TBD | Phase 07 / Holdout 전 | 학습 곡선·지역·업종·Horizon 분포 |
| PR-TBD-02 | 불확실성·확률 보정 기준 | TBD | Phase 07 / Holdout 전 | 오차 분포·Calibration |
| PR-TBD-03 | 재평가·철회 임계값 | TBD | Phase 07~08 | 성능 저하·입력 분포 |
| PB-TBD-03 | 게시 최신성 기준 | TBD | Phase 08~09 | 공개 주기·서비스 요구 |
| PB-TBD-04 | 위험 등급 구간 | TBD | Phase 07~09 / 공개 전 | 보정 확률·위험 해석·UI 검증 |

## 실제 확인된 근거와 차단 사항

- K-apt 기본정보(15058453) **인증 성공, 단지 수준**: 건축HUB 개별 건축물·거래와의 일관된 직접 ID 연결 및 좌표는 불충분. 개별 건축물 식별 불가를 정확한 위치라고 표시하지 않는다.
- 서울시 행정동·개별 상권 매출·점포는 2021~2025년 실제 파일과 2026Q2 제한 표본까지 검증. 정식 키 HTTPS 경로 문제와 Track B 과거 최초 공개 증거는 해결되지 않았다. 원천 공개의 현시점 정의는 적용 직전 재확인한다.
- 행정동 경계 425건 유효, 상권 경계 1,650건 중 무효 6건, 유효 상권 간 중첩 53쌍이라는 TASK-002 보고에 근거. 공간 결측은 Geometry 종속 기능을 선별 제한하고 별도 커버리지 경고를 남긴다.
- 매출과 점포의 동일 키 매칭이 비대칭이므로 미관측 값을 0 또는 '쇠퇴 없음'으로 치환하지 않는다.
- 이 표는 기존 [Data Feasibility Report](../data-feasibility-report.md), [Commercial Evidence](../commercial-evidence.md), [Decision Log](../../architecture/decision-log.md)의 최신 증거를 대체하지 않는다. 블로커/실측 상태 변경은 해당 근거 문서에 먼저 반영한다.

## 관리 규칙

새로운 미결 항목은 `ID / 사항 / status / decision_due / required_evidence`를 갖추어 추가한다. 상태를 임의로 ACCEPTED로 바꾸지 않는다. 모델 Label·Feature·공개/승인 결과를 바꾸는 결정은 **최종 Holdout 이전**에 고정한다. 과도한 등록/테이블 생성은 피하고 관련 Task에서 근거를 얻은 항목만 상세화한다.
