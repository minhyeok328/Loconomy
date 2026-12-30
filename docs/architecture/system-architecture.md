# 시스템 아키텍처

아래 그림은 목표 구조입니다. [현재 구현 범위](../README.md#현재-진행-현황) · [코드 위치와 의존 규칙](repository-layout.md) · [설계 결정](decision-log.md)

## 전체 시스템 구성도

```mermaid
flowchart LR
    Browser["브라우저 · React UI"] --> Map["MapLibre · 지도 레이어"]
    Browser --> Web
    Map -.-> Tile["배경 타일 · OpenFreeMap Bright"]
    Source["외부 공공 API · 파일"] --> ETL

    subgraph Local["로컬 개발 환경 · Docker Compose 또는 앱 직접 실행"]
        subgraph Running["개발 세션 동안 실행"]
            Web["Next.js · App Router와 정적 경계"] --> API["FastAPI · 동적 지표와 ML-01"]
            Web --> Map
            API --> DB["PostgreSQL · PostGIS"]
            API --> Online["ML-01 · 제한된 CPU 추론"]
            Tracking["MLflow Tracking · Registry"] --> TrackingDB["MLflow 메타데이터 DB"]
        end
        subgraph Jobs["수동 또는 일정에 따라 종료형으로 실행"]
            ETL["ETL · 수집과 적재"]
            Train["ML · 학습과 평가"]
            Batch["ML-02 · ML-03 · AN-01 배치 추론"]
            Migrate["Alembic · 마이그레이션"]
        end
        Raw["로컬 Raw 파일"]
        Shared["공유 Python 계약 · loconomy_core 후보"]
        Artifacts["로컬 모델 Artifact"]
        ETL --> Raw
        Raw --> ETL
        ETL --> DB
        DB --> Train
        Train --> Tracking
        Tracking --> Artifacts
        Artifacts --> Online
        Artifacts --> Batch
        DB --> Batch
        Batch --> DB
        Migrate --> DB
        API -.-> Shared
        ETL -.-> Shared
        Train -.-> Shared
        Batch -.-> Shared
    end

    Browser --> API
```

## 애플리케이션 관계

```mermaid
flowchart LR
    Web["apps/frontend · Next.js"] --> Contract["REST · OpenAPI · JSON과 GeoJSON"]
    Contract --> Backend["apps/backend · FastAPI"]
    Backend --> Shared["packages/loconomy_core · 제한된 공용 계약"]
    Backend --> Serving["packages/loconomy_inference · 승인 Artifact 추론 Runtime"]
    Serving --> Shared
    ETL["pipelines · ETL CLI"] --> Shared
    ML["ml · 학습과 배치 CLI"] --> Shared
    ML --> Serving
    Backend --> DB["packages/loconomy_db · 물리 DB 매핑"]
    ETL --> DB
    ML --> DB
    ETL --> Handoff["게시 데이터 · Feature 스냅샷 · Manifest"]
    Handoff --> ML
    Handoff --> Backend
```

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

## 공간·시간 결합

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
