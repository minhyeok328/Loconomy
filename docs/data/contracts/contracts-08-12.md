# Data Contracts 08~12 — 확정 논리 계약

> ACCEPTED · 2026-12-15 · DEC-18~20 승인. 구현 및 실측 검증과 구분한다.
> [01~06](contracts-01-06.md) · [07 Aggregation](aggregation.md) · [미결정 등록부](decision-register.md)

## 08 Missing Data

MD-01 계층별 선택 관리: Raw 원문 보존, Manifest 수집 범위/실패 기록, Staging 정규화/격리, Core 및 Mart의 중요한 지표에 상태/사유, Feature 모델별 처리, API/UI 필요한 상태 전달. 범용 결측 테이블이나 모든 컬럼의 상태 컬럼을 강제하지 않는다.

| Value Status | 의미 |
| --- | --- |
| OBSERVED | 유효 원천값 |
| DERIVED | 유효 입력의 계산값 |
| MISSING | 확보/계산 불가, NULL |
| NOT_APPLICABLE | 지표 자체 적용 불가, NULL |

| Missing Reason | 의미 |
| --- | --- |
| UNKNOWN | 원인 불명 |
| NOT_PUBLISHED | 공식 공개 전임을 확인 |
| OUT_OF_COVERAGE | 조사/제공 범위 외 |
| SOURCE_NULL | 원천 레코드 내부 결측 |
| COLLECTION_FAILED | 수집 실패 |
| JOIN_FAILED | 유효 결합 미확보 |
| INVALID_VALUE | 유효성 검사 실패 |
| SUPPRESSED | 공식 공개 제한 근거 존재 |
| INSUFFICIENT_INPUT | 파생 계산 입력 부족 |

- 정상 OBSERVED/DERIVED에는 결측 사유 없음. 실제 0은 결측이 아니다. NOT_APPLICABLE은 조사 범위 외와 다르다. 원천 결측 표현을 정규화할 때 변환 근거 보존. 추측으로 SUPPRESSED 부여 금지.
- 거래 0건은 수집 범위 완전성과 실제 부재가 확인될 때만 0; 가격은 NULL. 매출 미관측은 NULL/UNKNOWN. 수집 실패는 0이 아니다.
- 합계는 비중복 관측 범위만 표현하고 불완전 합계를 전체 총량으로 표시하지 않는다. 평균/중위값은 유효 표본과 N/범위 표시. 분모 0/결측, 비교 불가능한 경계·정의, 부분 분기와 완료 분기 비교는 일반 증감률 NULL. 달력 분기를 건너뛰지 않는다.
- 가상 예시(동일 상권·업종·완료 분기, 만원): 2025Q1 1200, Q2 NULL, Q3 900, Q4 1000. Q3 QoQ NULL, Q4 QoQ=(1000-900)/900=11.11%; Q3와 Q1 비교를 QoQ라고 하지 않는다.
- DEC-18: 지표별 유효성/이용 조건으로 선택 제공. Geometry 실패는 공간 의존 기능만 제한. 원천 보존, 집계, Feature, Label, 지도, 게시 적격성은 독립 판단.
- API 논리 정보: metric_code, value, value_status, missing_reason(필요시). 03의 BIGINT/NUMERIC 문자열 및 비율 규칙 유지. UI는 0, 관측 자료 없음, 공개 대기, 조사 대상 외, 공개 제한, 계산 자료 부족, 해당 없음 구분. 저표본·미승인·요청 오류는 별도 품질/서비스 상태. 물리 응답은 TASK-005.

## 09 Version & Lineage

| 대상 | 버전 변경 기준 |
| --- | --- |
| Source Snapshot | 원천 내용/수집 범위 변경 |
| Dataset | 정규화·결합·집계 결과 변경 |
| Spatial | 경계·코드·매핑 변경 |
| Metric | 공식·단위·분모·결측 정책 변경 |
| Feature | 정의·전처리·입력 계약 변경 |
| Label | 타깃·임계값·적격성 변경 |
| Model | 학습 Artifact 변경 |

실행 ID와 논리 버전은 별개. 기존 Manifest/MLflow와 버전 관리 설정을 재사용하고 별도 Catalog/Lineage 플랫폼은 제외한다.

| 위치 | 최소 추적 정보 |
| --- | --- |
| 수집 Manifest | 출처, 요청 범위, 수집 시각, 원천 해시(SHA-256 기본), 가용성 근거 |
| ETL | 입력/출력 버전, 코드/설정, 실행 ID, 품질 검사 |
| Feature/Label Snapshot | Dataset, 공간/지표/Feature/Label 정의 참조, as_of, 트랙, 타깃 관측 버전 |
| MLflow | Snapshot, 분할, 전처리, 파라미터, Seed, 평가, Artifact |
| Prediction | 모델/입력 참조, 기준·목표 기간, 실행 시각 |
| Publication | 승인 범위, 활성 버전, 게시/철회 근거 |

- 버전별 가용성은 04의 증거 우선순위 및 Track A/B를 유지. 2025Q4 매출 v1 1억원이 2026-03-15 공개, v2 9000만원이 2026-05-10 정정 공개된 가상 예에서 2026-04-01 as_of 입력은 v1만 허용(해당 버전 증거 전제).
- 소급 덮어쓰기 금지. 신규 품질 실패 버전 비활성, 일관된 버전 조합 게시. 과거 재현과 최신 재계산 구분. 원천 보존/재배포 조건 준수. 잠금·전환·보존 기간의 물리 구현은 후속 결정(ADR-006 자동 승인 아님).

## 10 Feature

첫 Vertical Slice는 ML-01 아파트 추정과 ML-03 핵심 업종 쇠퇴를 우선 연결한다. M01 전체에는 ML-02 아파트 지역 전망 최소 구현도 포함하며, R-06 최초 01/범위 완료 03을 유지한다. M02 유형·업종·입지 확장 및 AN-01, M03 필수 범위 승인/검수. [마일스톤](../../planning/mvp-scope.md) · [기능 요구사항](../../planning/functional-requirements.md).

| 모델 | Grain / 타깃 |
| --- | --- |
| ML-01 | 개별 유효 아파트 계약(추론 요청 단위) / 매매 추정가 |
| ML-02 | 행정동×유형×기준 분기 / 기준 대비 목표 분기 중위 ㎡당 가격 누적 변동률 |
| ML-03 | 개별 상권×업종 범위×기준 분기 / 특정 목표 분기 쇠퇴 사건 |

후보: 면적·층·연식, 거래량·중위가격, 업종별 매출·점포·개폐업, 달력 Lag/Rolling/QoQ/YoY, 검증된 공간·직선거리, 가용 인구·거시, 상대 시장 지표, 표본 수·결측 Indicator. 후보가 필수 입력이라는 뜻은 아니다. 개별 상권 주거 Feature는 검증된 공간 관계만 사용; 미검증 행정동 값 복제 금지.

경량 정의: feature_code, feature_version, grain, source_metric(또는 원천 속성 참조), transform, availability_policy, missing_policy, required. Metric Definition 재사용; 별도 Feature Store 없음.

- PIT: 관측 기간, 버전 available_at <= as_of_at, 당시 경계/코드, 트랙 적격성 모두 검사. Track A의 assumed_available_at은 연구 전용; Track B는 실제 당시 버전 증거 필수. 미래 값/centered rolling/후일 정정·취소 소급 금지.
- 필수 Feature 결측은 해당 모델 적격성 제한; 선택 Feature는 검증된 Native Missing 또는 대체, Indicator 사용 가능. 대체/Scaler 등은 학습 Fold 안에서만 적합하고 추론 동일 계약 적용. 대체값을 원천/관측 통계에 역반영 금지.
- Label 결측은 기본 지도학습 확정 Label로 사용 금지. 목표 분기 관측 완료·공개 지연·Label 버전 검증; 시간순 분할과 Horizon Label 중첩 누수 검사. 동일 표본/조건 Ablation, 제외 표본의 지역·업종·규모·클래스 분포 기록. 최종 Holdout 전 정의/전처리/평가 기준 고정.

### ML-03 Label — DEC-19

연구 후보: 명목 매출 YoY <= -10%, 점포 YoY <= -5%, 폐업 건수 > 개업 건수 중 2개 이상. 임계값과 최종 규칙은 EDA/기준선/공식 지표 비교 후 Holdout 전에 고정. 공식 상권변화지표는 업종 Label로 직접 변환하지 않는다.

기본 지도학습은 세 신호 모두 평가 가능한 표본만 사용. 신호별 TRUE/FALSE/UNKNOWN과 사건 판정, 학습 적격성을 분리한다. 매출 UNKNOWN, 점포 -6%, 폐업 3 > 개업 2라면 관측 신호 2개, 후보 규칙상 양성 확정 가능, 그러나 기본 학습 Label NULL/부적격. 미관측을 0/FALSE로 대체하지 않는다. 부분 관측 연구에서는 TRUE 2개면 1, FALSE 2개면 0, 나머지 NULL; 기본 학습과 분리하고 완전 관측 선택 편향 및 부분 관측 클래스 편향을 비교한다. 정책 변경은 별도 승인 및 Holdout 전 고정.

## 11 Prediction

ML-01 실시간 추정 매매가격(KRW, 감정가/실제 계약 보장 아님). ML-02 분기 배치, 기준 대비 목표 분기 누적 변동률(거래 구성 영향, 순수 가격지수 아님). ML-03 분기 배치, 특정 목표 분기 쇠퇴 확률(폐업 확률이나 누적 확률 아님). AN-01은 M02.

가상 ML-02 예: 기준 2025Q4 중위 ㎡당 1000만원, 2026Q1~Q4 각각 1020/1035/1010/1045만원이면 기준 대비 +2/+3.5/+1/+4.5%; 합산 금지. 실제 as_of/발행 시각은 기준 분기와 별도이며 PIT 및 목표 미래성 검증 필수.

최소 논리 정보: Prediction ID, 과제/대상 Entity, 유형/업종 범위, as_of, 기준·목표 분기/Horizon(해당시), 실행 시각, 값/단위, 검증된 불확실성, Model/Feature/Dataset/Label 참조, 동일 결과 설명, 입력 적격성/승인 참조. 03의 직렬화 규칙 유지.

생성 GENERATED/FAILED/NOT_ELIGIBLE, 승인 PENDING/APPROVED/REJECTED/REVOKED, 게시 상태 별개. Registry 등록은 승인 아님.
승인 단위: ML-01 유형, ML-02 유형×Horizon, ML-03 상권 전체 또는 업종 범위×Horizon. 지역별 추가 승인은 충분한 독립 검증 근거 필요.
평가: ML-01 MAE/RMSE/상대 오차/허용오차 적중률, ML-02 MAE/RMSE/방향 적중률, ML-03 PR-AUC/Recall/Precision/F1/Calibration. 기존 잠정 목표 유지, 최종 합격선은 Holdout 전 확정. 확률을 모델 정확도로 표시하거나 임의 예측구간 생성 금지. 신규 모델 자동 교체 금지; 성능·분포·정정·호환 문제의 영향 평가 후 재승인/철회.

## 12 Publication

관측 지표는 Data Feasibility의 해당 범위 근거, Data Quality, 이용 조건을 충족할 때 선택 제공(DEC-18). 예측은 데이터/연구 검증, Track B Model Quality, Serving Quality 및 명시적 승인 범위가 필요. 가설 지지 자체는 승인 필수 조건 아님.

게시 상태 PUBLISHED/WITHHELD/WITHDRAWN. 미제공 사유 기본값 DATA_UNAVAILABLE, INSUFFICIENT_SAMPLE, QUALITY_FAILED, MODEL_NOT_APPROVED, PIT_UNVERIFIED, OUT_OF_SCOPE, LICENSE_RESTRICTED, VERSION_INCOMPATIBLE, MODEL_REVOKED. 상태 코드 물리 구현은 후속.

DEC-20: 승인 단위 내 부분 공개. 예: 한식 1·2분기 승인, 3·4분기 Track B 부족이면 1·2만 공개하고 나머지 미제공. 미승인/철회 예측 수치와 파생 설명은 사용자 API 및 화면/캐시에서 비노출(프론트만 숨기기 금지). Preview에서도 미승인 결과 내부 전용. 부분 공개는 v1.0 필수 승인 범위/33개 기능/Release Gate를 완화하지 않는다.

지도·상세는 동일 지표/기간/경계 버전, 실제 0·미관측·미승인·저표본 구분, 색상과 텍스트 범례 제공. 저표본 관측 가격은 이용 조건 허용 시 N건 경고, 4분기 풀링은 보조 지표로만 표시. 위험 등급 임계값 미확정.
신규 실패 버전 대신 기존 유효 승인 버전 유지 가능(실제 기준 분기/갱신 상태 표시). 철회는 API/지도/상세/캐시 모두 반영; 이전 버전도 현재 범위/호환/승인 유효할 때만 복구.

## 구현 우선순위 및 검수

| 계약 | CORE M01 | EXTENSION M02 | RELEASE M03 |
| --- | --- | --- | --- |
| 08 | 결측·0·집계·ML·UI | 원천별 확장 | 커버리지 검수 |
| 09 | Manifest/MLflow/버전 참조 | 계보·재처리 확장 | 복구·추적 검수 |
| 10 | PIT·Label·전처리·Ablation, 첫 ML-01/03 및 M01 ML-02 최소 | 유형·업종·입지/AN-01 | 학습·서빙 일치 |
| 11 | 실시간/배치 계약·승인 단위 | 모델 확장 | 필수 승인·안정성 |
| 12 | 승인 통제·상태 표시 | 확장 게시 | Release Gate |

후속 검증: 0/NULL 및 분기 간격, 원천 총량/팬아웃, 버전 재현 및 PIT, 완전/부분 Label 분리, Fold 누수, Horizon 의미, 승인 범위/철회/캐시 비노출, 링크된 미결 근거. 별도 Feature Store/Catalog/승인 관리자 UI/자동 운영 플랫폼은 MVP 밖. 이 문서는 논리 승인이지 테스트 실행이나 모델 승인 보고서가 아니다.
