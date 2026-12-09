# Loconomy 데이터 흐름

**Project Phase 03 · TASK-001-R1 승인 정책 반영본**

흐름은 수집·적재, 학습·등록, 실시간 추론, 배치 추론, 사용자 조회 순으로 설명합니다. 저장 계층과 실행 단위는 [시스템 아키텍처](system-architecture.md), 인터페이스 소유자는 [모듈 경계](module-boundaries.md)를 따릅니다. 게시 단위, 잠금, 재시도 시점은 상세 설계에서 검토할 제안입니다.

## A. 수집·검증·적재

```mermaid
flowchart LR
    Source["외부 공공 API · 원본 파일"] --> Feasible{"Data Feasibility Gate"}
    Feasible -->|필수 근거 확보| Extract["Extract · 버전과 수집 시각 기록"]
    Feasible -->|필수 근거 부족| Review["범위 보류 · 출처와 매핑 재검토"]
    Extract --> Raw["Raw · 원본과 Manifest"]
    Raw --> Transform["Transform · 단위, 코드, 공간·시간 결합"]
    Transform --> Validate{"Validate · Data Quality Gate"}
    Validate -->|실패| Quarantine["Quarantine · 사유와 범위 기록"]
    Validate -->|통과| Load["Load · 스테이징과 트랜잭션"]
    Load --> Aggregate["Aggregate · Analytics"]
    Aggregate --> Feature["Feature Engineering · 기준 시점 스냅샷"]
    Feature --> Publish["검증된 버전 게시"]
    Publish --> Checkpoint["실행·게시 이력과 체크포인트"]
```

구현 전 [Data Feasibility Gate](../DATA_SOURCES.md#데이터-타당성-검증-양식)의 소스별 증거와 범위를 확인합니다. 제한 자료의 확보 실패는 관련 마일스톤 완료에 반영합니다.

1. **Extract·Raw**

   HTTPX로 응답을 수집하고 일시적 네트워크 오류·허용된 일시적 응답에만 Tenacity 재시도를 적용합니다. 공급처의 호출 한도·재시도 대기 지시를 적용합니다. 입력 기간과 요청 식별, 파일 체크섬, 관측 기간, 확인된 배포·최초 확보 시점, 수집 시각(KST), 출처와 버전을 Manifest에 기록합니다. 증분 수집은 마지막 정상 처리 이후와 공급처별 정정 후보 범위를 다루고, 백필은 지정 기간과 원천 버전으로 실행합니다.
2. **Transform·결합**

   Pandas·PyArrow로 형식, 단위, 코드 및 거래 해제 상태를 표준화합니다. GeoPandas·Shapely·PyProj와 PostGIS를 각각 파일 및 DB 공간 연산에 사용합니다. 출처별 Grain을 먼저 검증하고 나서 같은 행정동·분기에서 비교할 수 있도록 집계합니다.
3. **Validate·Quarantine**

   Pandera와 도메인 규칙으로 컬럼 타입, 키 유일성, 값 범위, 좌표·유효 경계, 날짜·분기, 참조·결합 카디널리티, 중복·누락·대표성을 확인합니다. 변환 및 결합 실패 범위와 사유는 격리합니다. 허용 누락률과 배치 전체 또는 일부를 게시할 조건은 상세 데이터 계약에서 정합니다.
4. **Load·Aggregate**

   스테이징에 COPY한 뒤 참조와 행 수를 재검증하고 트랜잭션으로 적재합니다. 같은 범위·입력 버전의 재실행은 동일 결과를 재사용하거나 덮어쓰되 중복 관측을 만들지 않습니다. Analytics에는 집계 정의·단위·표본 수·자료 범위를 함께 남깁니다. 주거·상업 지표는 One-to-many 결합에서 중복 집계되지 않도록 각 Grain에서 따로 집계한 뒤 결합합니다.
5. **Feature Engineering·게시**

   데이터셋의 기준일과 평가 트랙에 따라 가정 또는 검증된 거래·상권·인구·거시 지표로 시차, 이동 통계, 공간 및 교차 시장 피처를 만듭니다. 관측 및 모델용 타깃은 이용 가능 시점으로 따로 검증합니다. 원천, 정제, 집계, 피처 정의 버전과 게시 상태를 이어야 같은 산출물을 재현할 수 있습니다. 실행·데이터셋·범위 단위로 성공 체크포인트를 기록합니다.

로컬 파일과 DB 변경을 하나의 트랜잭션으로 묶을 수 없으므로 **제안**은 버전별 임시 산출물 완성 → Manifest 검증 → DB에서 활성 버전 전환 순서입니다. 장애가 나면 미게시 파일·스테이징을 표시하고 같은 범위를 재시도합니다. 기존 활성 버전을 유지하고, 성공 커밋을 확인한 뒤에만 새 체크포인트를 인정합니다.

### 공간·시간 결합

```mermaid
flowchart TD
    Trade["거래 · 계약과 당시 공개·해제 상태"] --> Join["유효한 주소·경계로 행정동 연결"]
    Address["주소·관련지번 · 행정 경계 버전"] --> Join
    Join --> Unique{"시점 매핑과 귀속이 검증됐는가"}
    Unique -->|아니요| Report["원본 보존 · 통합 및 학습에서 격리"]
    Unique -->|예| Home["행정동 · 유형 · 분기 집계"]
    Business["행정동 상권 원천 · 업종 · 분기"] --> Market["분기 · 공간 Grain 정렬"]
    BusinessArea["개별 상권 · 업종 · 분기"] --> AreaMart["상권 상세와 모델 입력 보존"]
    Home --> Compare["행정동 · 분기 비교 집계"]
    Market --> Compare
    Compare --> Feature["기준일별 가용 버전으로 피처 구성"]
    AreaMart --> Feature
```

- **공간 키**는 시점에 유효한 표준 지역 ID와 경계 버전입니다. 원천 코드를 보존하고 자료의 기준 시점과 당시 가용한 주소·경계를 적용합니다. 미확인 5개 행정동 등은 격리합니다. 공식 행정동 상권 지표와 개별 상권 피처를 독립 유지하고, 상권의 주거 피처 매핑은 별도 검증합니다. [표준 지역 매핑과 Grain](../design/data-design.md#시점-기반-표준-지역-매핑)
- **시간 키**는 관측 기간과 이용 가능 시점입니다. 동일 분기를 비교하되 Track A는 명시한 공개 지연 가정을, Track B는 기준일에 입증된 당시 버전을 사용합니다. 신고·해제·정정·주소 이력을 버전별로 기록하고 결측은 0과 구분합니다.
- **Track B의 Point-in-time Correctness**는 [데이터 출처와 공개 시점](../DATA_SOURCES.md#백테스트-적용-기준)을 따릅니다. 특정 버전의 최초 공개일 또는 증거가 있는 최초 확보일을 적용하며 당시 버전·가용 증거가 없는 구간은 Track B에서 제외합니다. Track A에서는 출처별 가정을 별도 기록하고 정정 시점·주소 버전 미복원의 잠재적 누수를 함께 보고합니다.
- **현재 보유 증거**는 2025년 성동구 표본과 서울 25개 자치구의 2021~2025년 아파트 매매·행정동별 커피·음료 추정매출 및 점포 결합입니다. 서울 전체 검증에는 2025년 12월 주소 스냅샷을 과거 거래에도 적용했습니다. 2025년 결합 1,720개 중 1,618개 조합에 거래·매출·점포가 모두 있었지만, 거래의 최초 공개 이력과 상권의 분기별 당시 버전은 확인이 필요합니다. 이 결합표는 공간 매핑·결합 타당성 증거로 분류합니다. 소급 적용한 결합표로 배포 모델의 과거 성능을 판정할 수 없습니다. [검증 결과 요약](../DATA_SOURCES.md#서울-전체-결합-검증-20212025) · [검증 노트북](../../notebooks/01_data_validation.ipynb)

## B. 학습·평가·등록

```mermaid
flowchart LR
    Feature["Feature 스냅샷 · 가용 시점 근거"] --> Dataset["Dataset Builder · 트랙, 과제, 기준일 고정"]
    Dataset --> Split["시간 분할 · 확장 학습 창 · Final Holdout 보관"]
    Split --> Prep["fold별 전처리"]
    Prep --> Train["기준선 · 후보 학습 · Optuna"]
    Train --> Eval["Walk-forward · Ablation · 설명과 확률 보정"]
    Eval --> Research["Research Validation · 양방향 실험과 한계"]
    Eval -->|Track B 증거 확보| Final["기준 고정 후 Track B Final Holdout 평가"]
    Eval -->|Track A만 또는 실측 부족| Keep
    Final --> Gate{"Model Quality Gate"}
    Gate -->|통과| Registry["MLflow Registry · 승인 후보 버전"]
    Gate -->|실패| Keep["Tracking에 결과와 실패 사유 기록"]
    Registry --> Serving{"Serving Quality · 세부 승인과 서명"}
    Serving -->|승인| Champion["해당 범위의 서비스 게시 참조"]
    Serving -->|미승인 또는 철회| Keep
    Train --> Tracking["MLflow Tracking · 실행과 산출물"]
```

- **Dataset Builder와 시간 분할**은 ML-01, ML-02, ML-03, AN-01에 필요한 공간 단위, 기준일, 가용 데이터 버전과 스키마를 고정합니다. ML-02·03은 1·2·3·4분기별 목표가 관측·확보된 표본으로 분리합니다. 같은 분기 행을 학습과 검증에 나누지 않습니다. 학습 기준일을 지나 공개된 목표와 관측 구간이 검증 구간에 걸친 학습 라벨을 제외합니다. 필요하면 시점 경계에 간격을 둡니다. 일부 지역 홀드아웃은 공간 일반화 점검에 사용합니다.
- **기준선과 후보 평가**는 유사 거래 중앙값·선형 회귀(ML-01), 가격 유지·전년 동기·선형 회귀(ML-02), 현재 상태 유지·로지스틱 회귀(ML-03), 규칙 기반 분류(AN-01)에서 시작합니다. expanding window를 사용해 순차 검증합니다. 각 학습 구간 안에서 전처리와 피처 선택·Optuna 튜닝을 수행합니다. 최종 테스트는 모델·설정·합격선 선택에 사용하지 않습니다.
- **양방향 Ablation**은 주거 모델의 상권 피처 추가 및 상권 모델의 주거 피처 추가를 검증합니다. 동일 표본, 분할, 과제·예측 기간, 통제 피처와 튜닝 예산을 사용합니다. 지역과 기간별 변화, 표본 수, 개선이 없었던 결과도 저장합니다. SHAP, 회귀 예측구간 평가 및 분류 확률 보정은 적용 가능한 과제의 평가 증거에 포함합니다.
- **재현성과 승격**은 Track A/B의 데이터셋·실험·MLflow 기록을 분리하고 데이터·코드·환경·시드·분할·피처 서명·Artifact 체크섬을 실행에 연결합니다. Model Quality Gate 결과와 Registry 등록은 별도이며 Serving Quality Gate 승인 후에만 지원 범위를 게시합니다. 표본 부족, 성능 미달, 게시 승인 철회를 구분해 기록합니다. [모델 승인 정책](../design/ml-design.md#세부-범위별-승인과-게시)
- **Training-Serving Skew 방지**는 학습한 전처리와 모델을 같이 버전 관리하고, 피처 이름·타입·순서·단위·결측 처리와 공개 시점 규칙을 공용 계약에서 검증하는 방식입니다. 동일 Fixture를 오프라인 학습 준비 경로와 실시간·배치 경로에서 대조하는 검증을 제안합니다. 추론에서 전처리를 다시 학습하지 않습니다.

[모델별 잠정 지표와 검증 정책](../design/ml-design.md#평가-목표와-서비스-제공)은 과거 성능의 관측값 없이 설정된 기준안입니다.

## C. 실시간 추론 · ML-01

```mermaid
sequenceDiagram
    participant UI as Next.js 화면
    participant API as FastAPI Prediction
    participant DB as PostgreSQL
    participant Worker as CPU 추론 작업
    UI->>API: 대상과 사용자 입력으로 가격 추정 요청
    API->>API: 요청 형식, 지원 유형, 활성 모델 확인
    API->>DB: 기준 시점을 적용한 대상 피처 조회
    DB-->>API: 버전 포함 피처 또는 미제공 상태
    API->>API: 결합 입력과 모델 서명 검증
    alt 지원 범위이고 모델 준비 완료
        API->>Worker: 승인 모델로 기한 내 추론
        Worker-->>API: 결과 또는 실행 실패
        API-->>UI: 추정가와 검증된 설명 또는 오류 상태
    else 자료 또는 모델 미제공
        API-->>UI: 상태와 관측 정보 조회 가능 여부
    end
```

API 프로세스가 시작할 때 승인 모델·전처리와 버전 참조를 읽고 해시와 서명을 확인합니다. 요청 중에는 같은 버전의 모델·피처 정의를 사용합니다. CPU 추론은 별도 실행 경계에 두고 작업 수·대기·시간을 제한합니다. 스레드와 프로세스 중 실제 모델에서 지연과 메모리를 측정해 결정합니다.

요청 형식 오류, 지원하지 않는 유형·피처 부족, 모델 미승인, 과부하·타임아웃과 예기치 않은 오류를 분리해 반환합니다. 성공 응답은 가격과 단위, 피처 기준 시점, 모델 버전, 검증된 예측구간과 영향 요인을 같은 결과에 연결합니다. SHAP이나 구간을 시간 내에 계산하기 어려우면 동일 모델·입력에 대응하는 별도 설명 계산 또는 가용 여부 표시를 검토합니다. 다른 관측치의 설명을 현재 추정값에 붙이거나 검증되지 않은 구간을 생성하지 않습니다. 기능 검수에서는 임시 미제공 흐름과 지원 대상에서 실제 영향 요인을 제공하는 흐름을 구분합니다. R-05·R-07·D-03은 기존 [검수 기준](../planning/acceptance-criteria.md#기능별-검수)을 따릅니다.

## D. 배치 추론 · ML-02 · ML-03 · AN-01

```mermaid
flowchart LR
    Trigger["분기 일정 또는 수동 실행"] --> Check["스냅샷과 승인 버전 고정 · 잠금 확인"]
    Check --> Forecast["ML-02 · 지역 가격 1~4분기"]
    Check --> Risk["ML-03 · 상권 쇠퇴 1~4분기"]
    Check --> Type["AN-01 · 행정동 시장 유형"]
    Forecast --> Staging["결과 스테이징 · 실행 ID"]
    Risk --> Staging
    Type --> Staging
    Staging --> Gate{"Grain · 기간 · 버전 · Serving 승인 검증"}
    Gate -->|통과| Publish["PostgreSQL 게시 버전 전환"]
    Gate -->|실패| Record["실패 기록 · 이전 버전의 유효성 확인"]
    Publish --> API["FastAPI · 지도, 상세, 비교 조회"]
```

분기 갱신은 원천 공개와 ETL 품질 검증이 끝난 범위에서 수행합니다. 분기 재학습과 결과 갱신은 별도 실행으로 관리합니다. 한 실행은 고정된 Feature 스냅샷과 승인 모델 또는 규칙 버전을 사용하며 범위별 검증을 완료한 결과만 게시합니다. 배치 키, 잠금 및 스테이징은 동일 입력 재실행과 사용자 조회를 분리합니다.

각 결과는 과제, 대상 Grain, **모델·규칙 버전, 데이터 기준 시점, 예측 대상 기간, 생성 시각**, 실행 ID와 데이터·피처 버전에 연결됩니다. ML-02·03은 기준 분기와 목표 분기·예측 기간을 분리합니다. AN-01은 분류 대상 관측 분기를 기록합니다. 게시 후 실패 정정이 필요하면 새 버전으로 내거나 이전 승인 버전으로 되돌리는 방안을 제안합니다. 이전 결과가 있더라도 요청 범위를 지원하거나 최신성을 만족하지 않으면 해당 상태를 표시합니다.

## E. 사용자 요청과 지도 조회

```mermaid
flowchart LR
    User["탐색 · 상세 · 비교"] --> Web["Next.js · 조회 키와 적용 필터"]
    Web --> API["FastAPI · 계약 및 가용 범위 검증"]
    API --> Geo["Geospatial · Viewport와 레이어"]
    API --> Domain["Residential · Commercial · Cross Market"]
    API --> Compare["Comparison · 지표 정렬"]
    API --> Prediction["Prediction · 게시 결과 또는 ML-01"]
    Geo --> Store["PostGIS · 공간 데이터와 집계"]
    Domain --> Store
    Compare --> Domain
    Compare --> Prediction
    Prediction --> Store
    Prediction --> Realtime["승인 모델 CPU 추론 · ML-01만"]
    Geo --> Map["MapLibre · ID별 지표와 Viewport 객체"]
    Static["Next.js 정적 행정 경계 · 버전별 GeoJSON"] --> Map
    Domain --> UI["상세와 비교 · Zod 검증, 뷰 모델"]
    Compare --> UI
    Prediction --> UI
```

| 사용자 요청 | 조회 경로와 응답 역할 |
| --- | --- |
| Viewport 기반 지도 조회 | Next.js 경계 에셋과 FastAPI 동적 지표를 경계 버전·Feature ID로 결합합니다. Viewport API는 개별 부동산 위치에 우선 적용합니다. 상권 경계 제공 방식은 검토 중입니다. 필터 변경·Source 재로딩 후 MapLibre 상태를 갱신합니다. [지도 계약](../design/tech-stack.md#지도와-공간-시각화) |
| 부동산 상세 | Residential이 거래·임대차, 유형별 추세·표본과 가용한 시설을 조회합니다. ML-01 가격 추정 요청과 ML-02의 기저 행정동 전망을 구분합니다. |
| 상권 상세 | Commercial이 상권·업종 분기별 매출·점포·인구를 조회합니다. 공식 조사 범위의 임대료·공실률과 ML-03 위험의 대상 범위를 표시합니다. |
| 행정동 교차 시장 | Cross Market이 정렬된 관측값, 상관·시차·시장 유형과 검증된 Ablation 결과 요약을 조회합니다. 지표의 기간·단위와 표본을 같이 전달합니다. |
| 관심 대상 비교 | Comparison이 동일 유형 최대 3개의 호환된 지표를 조회합니다. 관측 단위·기간·유형·업종·지표·단위·데이터 버전·공간 기준을 검증합니다. 행정동은 주거·상업을 함께 제공하고 결측·비교 불가 사유를 표시합니다. |
| 예측 결과 조회 | Prediction은 게시된 모델·데이터 버전 및 세부 승인 범위의 기준·목표 기간을 확인합니다. 미승인·철회 범위는 비노출하며 일반 결측·실제 0과 구분합니다. |
| 실시간 개별 부동산 추정 | Prediction이 ML-01 요청만 CPU 추론으로 전달합니다. 지도 이동이나 비교 대상의 일반 조회는 실시간 추론을 반복 호출하지 않습니다. |

## 버전과 실패 처리 요약

| 경계 | 추적 및 실패 처리 |
| --- | --- |
| 수집 → 정제 | 원천 버전·체크섬 → 실행 ID → 검증 결과를 연결합니다. 중복·미검증 데이터는 격리하고 권한·스키마 변경은 원인을 확인합니다. |
| 정제 → 조회·학습 | 데이터셋·집계·피처 정의 버전과 기준 시점으로 연결합니다. 계약·결합 실패 시 이전 게시 버전을 보존하고 해당 범위를 다시 처리합니다. |
| 학습 → 등록 → 서빙 | 데이터·분할·코드 → 실행 ID → Registry 모델 버전·Artifact 체크섬 → 승인 및 게시 실행을 연결합니다. 서명이나 입력 불일치는 해당 예측의 게시를 막습니다. |
| 서버 → 화면 | 요청 ID로 오류를 추적하며 일시 오류는 재시도를 안내합니다. 미제공·무효 입력·0·빈 결과를 서로 구분하고 가용한 관측값을 계속 제공합니다. |

실제 열·식별자 형식 및 보존 기간은 상세 데이터 계약과 물리 ERD에서 결정합니다.
