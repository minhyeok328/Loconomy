# Loconomy 모듈 경계

**Project Phase 04 · TASK-001-R1 승인 정책 및 TASK-006 경로·의존 규칙 반영본**

애플리케이션별 책임과 의존성 규칙을 정의합니다. 경로·공개 의존·데이터 위치의 기준은 [모노레포 구조 명세](repository-layout.md)입니다. 아래 도메인·계층의 책임은 그대로 유지합니다. 시스템의 실행·저장 경계는 [시스템 아키텍처](system-architecture.md), 상태별 흐름과 버전은 [데이터 흐름](data-flow.md)에 정리합니다.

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

HTTP와 게시 데이터·Artifact 계약이 애플리케이션 사이의 주 인터페이스입니다. API가 참조할 수 있는 ML 추론 Runtime은 전처리·서명 검증·역직렬화·추론에 한정된 패키지 공개 인터페이스입니다. 배치와 실시간 추론이 이를 함께 사용합니다. 위 Runtime을 `packages/loconomy_inference`로 분리하고 API가 학습·튜닝·평가·Registry 클라이언트·CLI를 import하는 의존성은 허용하지 않습니다.

## 프런트엔드

| 모듈 | 책임과 허용 의존성 |
| --- | --- |
| Routing | App Router 레이아웃과 지도·독립 상세·비교 경로를 조합합니다. 도메인 화면과 서버 조회 경계의 진입점을 사용합니다. |
| UI Components | 재사용할 shadcn/ui 기반 버튼·패널·폼과 레이아웃을 구성합니다. Tailwind CSS, Motion, Lucide React를 사용하고 API와 도메인 저장소를 직접 참조하지 않습니다. |
| Domain Features | 주거, 상권, 교차 시장, 예측, 비교와 지도 탐색 화면의 데이터·동작을 조합합니다. 공개 조회 훅, 뷰 모델, UI와 시각화 컴포넌트를 사용합니다. |
| API Client | Axios로 전송, 취소, 응답 상태와 오류 변환을 담당합니다. UI 또는 Zustand에 의존하지 않습니다. |
| Runtime Validation | Zod로 OpenAPI 기반 JSON·GeoJSON과 오류 응답을 검증합니다. 검증 통과 후 Adapter에 전달합니다. |
| Adapter / View Model | API 단위·기간·미제공 상태와 Geometry를 화면 모델로 변환합니다. UI 프레임워크나 상태 저장소에서 독립적인 변환으로 유지합니다. |
| Server State | TanStack Query가 API 호출, 캐시 키, 취소·갱신과 대기 상태를 관리합니다. |
| Client State | Zustand와 URL이 사용자 선택 및 Viewport 복원의 책임을 나눕니다. 응답 데이터 캐시의 원본은 TanStack Query에 둡니다. |
| Map Visualization | Next.js 정적 행정 경계와 API 동적 지표의 버전·Feature ID가 맞는 뷰 모델을 소비합니다. MapLibre Feature State를 적용·초기화·복원하고 이벤트를 기능 모듈로 전달합니다. |
| Chart Visualization | ECharts에 시계열·비교·영향 요인 모델을 연결합니다. 화면의 지역 선택·업종 필터나 데이터 요청을 직접 소유하지 않습니다. |

일반 호출은 화면의 기능 모듈 → 조회 훅·서버 조회 → API Client → Zod 검증 → Adapter → 렌더링입니다. 지도나 차트에서 발생한 이벤트는 기능 모듈로 반환합니다. 다른 기능의 내부 스토어·컴포넌트를 가져올 필요가 있으면 공용 UI 또는 상위 화면 조합으로 경계를 조정합니다.

## 백엔드 도메인

| 도메인 | Router | Service | Repository |
| --- | --- | --- | --- |
| Residential | 주거 대상·유형·기간 조건 검증 | 매매·전월세, 형태별 관측과 추세의 범위 적용 | 거래 Fact, 주거 집계와 관련 차원 조회 |
| Commercial | 상권·업종·기간 조건 검증 | 매출·점포·인구 지표와 공식 조사 범위 가공 | 상권 Fact·지표·공식 조사 범위 조회 |
| Cross Market | 행정동, 비교할 지표와 기간을 검증 | 두 시장 시계열, 상관·시차, AN-01 및 실험 요약을 조합 | 교차 시장 Analytics와 공개 가능 실험 요약 조회 |
| Geospatial | Viewport·확대·레이어·검색·경계 버전 조건 검증 | 정적 경계 에셋의 계약과 일치하는 동적 지표·지역명·Viewport 객체 제공. 개별 상권 제공 방식은 검토 | Geospatial Mart, 경계 원본·ID·동적 지표와 객체 조회 |
| Prediction | 대상·모델 과제·기간·입력 조건 검증 | 승인 및 지원 범위 적용, ML-01 추론 호출, 게시 결과의 예측과 설명 정합성 확인 | 게시 예측·승인 메타데이터와 읽기 전용 피처 조회 |
| Comparison | 대상 종류·중복과 최대 3개 조건 검증 | 동일 유형의 관측·기간·공간·지표·단위·버전·업종 호환을 확인하고 행정동은 두 시장을 조합 | 공개 Service를 우선 이용하며 별도 읽기 모델은 필요할 때 검토 |
| Common Infrastructure | 앱 조립, 로깅·요청 ID와 공통 오류 변환 | 유스케이스와 무관한 설정·보안 설정·수명주기 제공 | 세션·연결 풀·마이그레이션 인터페이스 제공 |

- 도메인 안에서 Router → Service → Repository 방향으로 호출합니다. Router 이외의 계층에는 HTTP 상태 코드나 FastAPI의 요청 객체를 넘기지 않습니다. SQLAlchemy 세션과 모델은 Repository 및 DB 어댑터 경계에서 다룹니다.
- Comparison은 Residential, Commercial, Cross Market, Prediction의 공개 읽기 계약을 조합할 수 있습니다. Cross Market은 시장별 공개 통계와 AN-01 조회를, Geospatial은 승인된 지도용 예측 읽기 모델을 사용할 수 있습니다. 담당 도메인은 호출자를 역참조하지 않습니다. 도메인 간 접근이 필요하면 공개 서비스 또는 명시적인 읽기 프로젝션을 사용합니다.
- 온라인 API는 서비스 조회와 추론을 수행합니다. 공개 요청으로 ETL 레이어·Raw·학습 메타데이터를 변경하지 않습니다. 승인 모델의 메타데이터를 읽는 Prediction 어댑터는 내부 MLflow Track/Registry 계약을 API 모델로 직접 노출하지 않습니다.

## 데이터 엔지니어링과 ML 모듈

| 영역 | 모듈 | 책임 |
| --- | --- | --- |
| ETL | Extractors | 파라미터화한 외부 수집과 Raw 저장, 공급처 제한·버전 기록 |
| ETL | Transformers | 원천 Grain·코드 보존, 시점 기반 표준 지역 매핑·좌표·시간 결합, 미확인 매핑 격리 |
| ETL | Validators | Pandera와 공간·정합성 규칙, 실패 사유 및 커버리지 작성 |
| ETL | Loaders | 스테이징, 트랜잭션 적재, 대상 Grain 유일성 확인 |
| ETL | Aggregators | 목적별 Mart 선집계와 카디널리티·Fan-out·비율 검증 |
| ETL | Feature Engineering | 기준 시점의 공용 피처 계산과 스냅샷 생성 |
| ETL | Orchestration / CLI | Typer를 통해 실행 범위를 받고 단계·잠금·재시도·체크포인트 조합 |
| ML | Dataset Builder / Preprocessing | Manifest 기반 표본과 시점 분할 확정, fold별 전처리 학습 및 재사용 가능한 변환 |
| ML | Model Definitions / Training | 과제별 기준선·후보 비교와 모델 학습 |
| ML | Tuning / Evaluation | Optuna 탐색, Walk-forward, expanding window, 홀드아웃, Ablation 및 Gate 증거 작성 |
| ML | Explainability | SHAP, 회귀 예측구간·분류 확률 보정과 설명 산출 |
| ML | Registry | Track A/B 실험 분리, MLflow 후보 등록, Artifact 서명·버전 검증 |
| ML/서비스 운영 | 게시 승인 책임 | 세부 범위별 Serving Quality 판정·승인·철회 이력을 등록과 분리해 관리합니다. Prediction은 해당 상태를 조회하고 비승인 결과를 숨깁니다. |
| ML | Inference / CLI | 승인 모델 Runtime과 분기 배치 오케스트레이션을 분리하고 Typer로 학습·배치 실행을 노출 |

ETL CLI → Orchestration → 단계별 모듈입니다. 단계는 입력·출력 계약을 공유하되 서로의 실행을 시작하거나 스케줄을 관리하지 않습니다. ML CLI는 Dataset Builder, 학습·평가, Registry·추론 유스케이스를 조합합니다. ETL과 ML은 버전이 부여된 스냅샷과 Manifest로 전달하고 서로의 CLI·Orchestration을 import하지 않습니다.

## 공유 계약과 데이터 접근

| 공통 요소 | 소유 위치와 제한 |
| --- | --- |
| DB Models | 물리 매핑은 `packages/loconomy_db`에서 공유하되 쿼리와 쓰기 책임은 각 소비 프로세스가 소유합니다. `infra/db/migrations/`는 서비스 DB의 단일 Alembic 이력이며 ORM 타입은 API 응답에 노출하지 않습니다. |
| Configuration | 공통 설정 타입, 환경 이름, DB 연결 설정 해석만 공유합니다. 앱별 실제 Secret과 실행 기본값은 각 진입점에서 주입합니다. |
| Domain Types / Data Contracts | 행정 코드, 분기, 공간 식별, 버전 참조, 데이터셋 Manifest와 상태처럼 여러 소비자가 같은 의미로 쓰는 타입을 공유합니다. REST DTO는 백엔드 API 소유입니다. |
| Feature Definitions | 이름·타입·단위·기준 시점을 정의합니다. 전처리와 계산 로직은 이를 소유한 모듈의 공개 Runtime 또는 계약으로 제공합니다. |
| Common Exceptions / Logging | 공통 경계 오류·실행 식별자와 로그 설정을 공유합니다. 재시도·오류 응답·로깅 결과 조합은 각 진입점에서 처리합니다. |

공유 패키지는 API·ETL·ML과 외부 실행 엔트리포인트를 import하지 않습니다. 서비스 규칙과 쿼리, 모델 학습, 작업 제어는 각 소유 모듈에 둡니다. 공통 추출은 실제로 여러 소비자가 동일 의미와 수명주기를 쓰는 경우에 수행합니다. 가로 의존성은 공개 읽기 인터페이스, DTO·Protocol과 앱 조립 시 주입으로 제한합니다. 순환이 생기면 먼저 조합 책임을 상위 Service로 이동합니다. 상세 설계에서는 import 규칙 검사와 경계 단위 테스트를 검토합니다.

| 데이터 | 쓰기 책임 | 소비 방식 |
| --- | --- | --- |
| Raw·Processed 파일과 `core` | ETL | 모델 입력은 검증된 버전, 서비스는 조회용 데이터만 읽습니다. |
| `analytics`와 `features` | ETL·분석 작업의 지정 소유자 | [목적별 Mart](../design/data-design.md#grain-contract와-목적별-mart) 계약을 따릅니다. API는 게시 버전을, ML은 분리된 트랙의 버전 고정 스냅샷을 읽습니다. |
| `predictions` | 배치 추론 | API는 게시 버전만 읽습니다. ML-01은 요청 추론 결과를 응답으로 제공하는 초안입니다. |
| `metadata`·MLflow·Artifact | 실행 소유 작업과 승인·등록 경계 | 실행·모델 버전을 참조할 수 있게 하되 API 응답은 제공 가능한 요약만 포함합니다. |

일반 API는 비동기 연결, ETL·ML은 동기 연결과 별도 풀을 사용합니다. 데이터 계약의 변경은 영향을 받는 생산자와 소비자, 버전 호환 및 재계산 경로를 먼저 확인합니다. 이름과 역할은 TASK-006에서 확정했지만 실제 패키지·설정·마이그레이션 및 의존성 테스트는 아직 구현하지 않았습니다. 공간 병목이 확인되면 Geospatial의 조회 어댑터에서 MVT를 도입할 수 있고, 작업량이 증가하면 실행 인터페이스 뒤에서 스케줄러를 교체할 수 있습니다.

## MVP 요구사항 추적

각 행은 [요구사항 33개](../planning/functional-requirements.md)의 구현 책임을 연결합니다. 기능과 완료 기준은 기존 [기능별 검수](../planning/acceptance-criteria.md#기능별-검수)를 참조합니다.

| ID | 소유 모듈과 데이터·사용자 경로 |
| --- | --- |
| R-01, R-02, R-03, R-04 | Residential + Geospatial + 주거 Feature UI. 거래·유형 필터·분기 가격/거래량을 core 및 Analytics에서 조회 |
| R-05, R-06, R-07 | Prediction + Residential. ML-01 실시간과 ML-02 게시 결과의 전망·설명을 상세에서 조회 |
| R-08 | Residential. 임대차 Fact와 계약 종류별 관측 지표 |
| C-01, C-02, C-03, C-04, C-05 | Commercial + Geospatial. 상권·업종, 매출·점포·개폐업·인구 지표 조회 |
| C-06, C-07 | Prediction + Commercial. ML-03 위험과 해당 결과의 영향 요인, 관측 변화 표시 |
| C-08 | Commercial. 공식 조사 단위의 임대료·공실률 및 미제공 상태 |
| X-01, X-02, X-03, X-06 | Cross Market. 공유 행정동·분기, 시계열·상관·시차와 표본의 조회 |
| X-04 | 학습 Evaluation과 Cross Market. 양방향 Ablation 요약과 비교 조건 조회 |
| X-05 | AN-01 배치와 Cross Market. 시장 유형과 판정 근거 조회 |
| M-01, M-02, M-03, M-05, M-07 | 지도 UI와 Geospatial. 서울 지도, 경계, 지역명 검색, 레이어, 마커 |
| M-04 | Routing·Client State와 도메인 상세. 클릭에서 요약·독립 화면 이동 및 복귀 |
| M-06 | Geospatial + Prediction. 승인 범위의 예측 지도와 범례 |
| D-01 | Comparison과 Compare Tray. 최대 3개 대상과 비교 가능 지표 정렬 |
| D-02, D-03 | 각 도메인의 개요와 Prediction. 관측·예측 요약 및 기간·영향 요인 정합성 |
| D-04 | 상세·비교 Domain Features. 사용자 목적별 표시 우선순위 |
