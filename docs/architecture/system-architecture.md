# Loconomy 시스템 아키텍처

**Project Phase 03 · TASK-001-R1 승인 정책 반영본**

Loconomy는 서울 전역에서 매매·전월세, 상권 현황과 주거·상업 교차 분석을 지도에서 탐색하는 서비스입니다. 지역 가격 변동과 상권 쇠퇴 위험은 1~4분기를 각각 예측합니다. 본 설계는 [기능 요구사항](../planning/functional-requirements.md) 33개와 [기술 스택](../design/tech-stack.md)을 기준으로 합니다. 승인 상태와 대안은 [의사결정 기록](decision-log.md)에 있습니다.

## 목표와 원칙

| 원칙 | 적용 |
| --- | --- |
| Local-first, 비용 효율, 과설계 방지 | 하나의 PC에서 통합 실행하고 성능과 리소스를 측정한 뒤 배포 환경을 선정합니다. 마이크로서비스, Kubernetes, Kafka, 별도 Feature Store와 분산 처리 시스템은 MVP 범위 밖입니다. |
| 모노레포, 모듈러 모놀리스, 책임 분리 | 한 저장소에서 UI·API·데이터·ML을 관리합니다. API는 도메인별 모듈로 나누고 수집·학습·배치 추론은 독립 작업으로 실행합니다. |
| API-first, 타입 안정성, 테스트 가능성 | OpenAPI를 HTTP 계약의 기준으로 삼고 Pydantic과 Zod로 경계를 검증합니다. DB·외부 데이터·모델은 테스트에서 교체할 수 있는 인터페이스를 둡니다. |
| 재현성, 데이터 계보, 시점 정합성 | 원천 버전과 확보 증거, 결합 정책, 데이터·피처·모델 실행 버전을 연결합니다. 분석용 데이터와 시점 검증용 데이터를 구분합니다. |

## 전체 시스템 구성도

```mermaid
flowchart LR
    Browser["브라우저 · React UI"] --> Map["MapLibre · 지도 레이어"]
    Browser --> Web
    Map -.-> Tile["배경 타일 · 공급자 미정"]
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

브라우저와 Next.js의 화살표는 각각 클라이언트 조회와 서버 렌더링에서 API를 소비할 수 있음을 뜻합니다. 흐름의 읽기·쓰기 및 버전 경계는 [데이터 흐름](data-flow.md), 코드 의존성은 [모듈 경계](module-boundaries.md)를 따릅니다.

| 구성 요소 | 역할 및 실행 방식 |
| --- | --- |
| 브라우저·MapLibre | Next.js 정적 경계와 FastAPI 동적 지표를 경계 버전·ID로 결합하고 배경 타일을 합성합니다. 승인 범위의 예측만 레이어로 표시합니다. |
| Next.js | 화면 라우팅과 상세 화면의 서버 렌더링을 담당합니다. 로컬 개발 세션 동안 실행합니다. |
| FastAPI | REST/OpenAPI로 동적 지표·공간 객체를 제공하고 ML-01을 호출합니다. 정적 행정 경계는 Next.js 에셋을 사용합니다. |
| PostgreSQL + PostGIS | 서비스 조회, 공간 연산, 분석·피처·예측·이력 저장을 담당합니다. MLflow 메타데이터는 로컬 인스턴스를 공유하더라도 별도 DB와 자격 증명으로 접근하는 초안입니다. |
| ETL·학습·배치 추론 | 원천 스냅샷을 보존합니다. 학습은 분리된 Track A/B 데이터셋을, 사용자용 배치는 승인 모델과 검증된 피처 버전을 사용합니다. Typer CLI를 수동 또는 Cron으로 실행하고 성공·실패 상태를 기록한 후 종료합니다. |
| MLflow Tracking·Registry | 실험, 평가 증거와 모델 버전을 관리합니다. 학습·등록 시 실행하며 일반 API 조회는 Tracking 서버에 의존하지 않습니다. |
| 로컬 파일·공유 모듈 | 파일 저장소는 원천·중간 파일·모델 Artifact의 버전을 영속화합니다. 공유 모듈은 프로세스가 각자 사용하는 타입과 데이터 계약입니다. |
| 외부 공급처 | 국토교통부·서울시 등 공급처 자료는 ETL이 수집합니다. 첫 화면에서 브라우저가 OpenFreeMap Bright 배경 지도를 직접 요청합니다. 행정동 검색은 화면의 지역 목록을 사용하며 지오코딩 공급자는 미정입니다. |

## 프런트엔드 아키텍처

전체 화면 서울 지도 위에 Floating Header, Search / Filter, Side Panel, Layer Controls, Compare Tray를 배치합니다. 상세는 Expanded Analysis Workspace와 독립 분석 경로를 사용하고 모바일의 요약 패널은 Bottom Sheet로 제공합니다. 사용자는 목적별 지표 우선순위를 상세·비교 화면에서 전환할 수 있습니다. [UI/UX 설계](../design/ui-ux-design.md)

| 경계 | 책임 |
| --- | --- |
| Server Component·SSR | App Router 레이아웃, 공유 가능한 부동산·상권·행정동 분석의 초기 데이터와 문서 구조를 담당합니다. 사용자별 일시 상태 없이 동일 입력으로 렌더링합니다. |
| Client Component·CSR | 지도·검색·필터·레이어·트레이·차트 상호작용과 비교 화면을 처리합니다. react-map-gl과 ECharts는 브라우저 경계에서 사용합니다. |
| URL과 Zustand | 제안으로 공유 가능한 대상·카테고리·분기·업종은 URL에 둡니다. 패널 열림, 이동 중 Viewport, 비교함 편집 등 세션 상태는 Zustand에 둡니다. 중복 표현이 필요하면 URL이 초기 진입·뒤로 가기의 기준입니다. |
| TanStack Query | 서버 응답과 캐시·오류·재시도를 관리합니다. 조회 키에는 정규화한 Viewport, 확대 수준, 레이어와 적용된 필터를 반영합니다. SSR에서 가져온 초기 응답은 같은 조회 키로 인계하는 방식을 검토합니다. |
| Axios·Zod·Adapter | 요청, 수신 데이터 검증, UI 모델 변환을 순서대로 수행합니다. MapLibre·ECharts에는 검증된 뷰 모델을 전달합니다. |
| Viewport와 검색 | 지도 이동·조건 확정 시 Viewport 객체와 동적 지표를 필요한 범위에서 갱신합니다. 오래된 응답은 무시하고 복귀 시 [지도·비교함의 전체 상태](../design/ui-ux-design.md#사용자-흐름)를 복원합니다. |

Floating Side Panel은 요약, Expanded Analysis Workspace는 독립 URL의 심층 분석을 담당합니다. 지도 출발 상세는 오버레이를 우선 검토하고 Parallel Routes·Intercepting Routes의 적합성은 프로토타입에서 확인합니다. [ADR-008](decision-log.md#adr-008)

## 백엔드 아키텍처

FastAPI/Uvicorn은 Residential, Commercial, Cross Market, Geospatial, Prediction, Comparison을 한 모듈러 모놀리스 안에 구성합니다. Router는 Pydantic 검증과 HTTP 변환을, Service는 조회·분석 조합과 가용 범위 정책을, Repository는 비동기 SQLAlchemy·PostGIS 접근을 담당합니다. 도메인 조합은 공개 조회 인터페이스에서 수행합니다. 동적 지표는 JSON, Viewport 공간 객체는 GeoJSON을 사용합니다. 공개 계약에 경계 버전, 미제공 상태, 관측 시점, 단위·출처를 반영합니다. Comparison은 동일 유형 최대 3개를 검증합니다. 상세 URL, 요청 형식, 오류 스키마는 Project Phase 04에서 정의합니다. [모듈 경계](module-boundaries.md)

## 논리 저장 아키텍처

| 계층 | 저장 위치 및 대표 Grain |
| --- | --- |
| Raw | 로컬 파일. 공급처×자료×관측 범위×확보 버전의 원본 응답 또는 파일을 보존합니다. |
| Processed | Parquet/GeoParquet 중간 파일과 검증을 통과한 PostgreSQL `core`. 개별 매매·임대차 계약, 개별 상권×업종×분기, 행정동×업종×분기 자료를 서로의 Grain으로 보존합니다. 임대료·공실률은 공식 조사 단위를 유지합니다. |
| Analytics | `analytics`. 행정동×부동산 유형×분기, 상권·업종×분기, 행정동×분기 교차 분석 및 변수쌍×시차×분석 창의 통계. 다중 유형·업종 조합은 지표별 Grain을 정합니다. |
| Feature | `features`는 조회 가능한 피처, Parquet 스냅샷은 재현 가능한 학습 입력 후보입니다. 기준 시점과 피처 정의 버전이 있는 부동산·행정동·상권별 모델 입력 및 평가 타깃을 구분합니다. |
| Prediction | `predictions`. 과제×대상×기준 시점×목표 기간×실행 버전을 보존합니다. AN-01은 분류 대상 분기와 규칙·모델 버전을 사용합니다. |
| Metadata | `metadata`. 원천 버전, 수집·적재·집계·추론 실행, 품질 증거, 릴리스 및 게시 참조. MLflow 실험·Registry 메타데이터는 별도 DB, Artifact는 독립 파일 경로에 둡니다. |

행정구역과 경계 이력, 부동산·유형, 상권, 업종, 시간을 Dimension으로 두고 거래와 관측 지표는 각 Grain의 Fact로 관리합니다. 원본의 CRS를 보존하고 DB 공간 데이터와 GeoJSON 기본 좌표계에는 EPSG:4326을 사용합니다. 지도의 경위도 순서를 검증하며 국내 평면 거리·면적은 EPSG:5179로 변환하거나 적합한 geography 연산을 사용합니다. 경계·마커에는 GiST, 식별·기간 조회에는 B-tree와 복합 인덱스를 검토합니다. 쿼리와 실행 계획으로 필요성을 검증합니다.

Grain에 따라 논리적 유일성을 보장하고 공급처의 수정·해제는 버전으로 보존합니다. 입력 키가 같아도 원본이 여러 실제 거래를 뜻할 수 있으므로 중복 판정은 출처별 계약에서 정의합니다. 집계나 피처의 새 버전은 검증 뒤 게시하여 이전 버전과 혼합되는 것을 방지합니다. 일반 접근은 SQLAlchemy 2.x와 GeoAlchemy2, 복잡한 조인·집계는 SQL, 대량 적재는 Psycopg 3와 PostgreSQL COPY를 사용합니다.

**백업 제안**은 서비스·MLflow DB 백업, 보존 권한이 확인된 원천 파일, Manifest, 모델 Artifact를 일관된 버전 묶음으로 보관하는 방식입니다. 임시 볼륨에 복원해 참조된 파일과 체크섬, 마이그레이션 버전, 이전 모델 로드 및 대표 지도 조회를 확인합니다. 주기와 보관 용량은 로컬 검증에서 정합니다. Fact, 행정동·개별 상권의 독립성과 표준 지역 매핑은 [데이터 설계](../design/data-design.md#공간시간-결합), 분석 목적별 집계와 Fan-out 검증은 [Grain Contract](../design/data-design.md#grain-contract와-목적별-mart)를 따릅니다. 위 저장 위치의 세부 물리 구조는 후속 설계 사항입니다.

## ML 아키텍처

| 과제 | 실행·서빙 |
| --- | --- |
| ML-01 | 주거 유형별 모델. API 시작 시 승인 모델을 로드하고 입력 및 피처 검증 후 제한된 CPU 작업에서 실시간 추론합니다. |
| ML-02 | 행정동·유형별 1~4분기 가격 전망. Global Model으로 분기 배치 실행하고 결과를 DB에서 조회합니다. |
| ML-03 | 개별 상권·업종별 1~4분기 쇠퇴 위험. 분기 배치로 예측·설명 정보를 생성하고 승인 범위만 게시합니다. |
| AN-01 | 행정동 기반 시장 유형. 규칙 기반 분류와 군집 결과를 비교하고 채택한 방식의 결과를 분기 배치에서 게시합니다. |

학습은 기준선과 후보 모델을 비교합니다. Track A는 연구·Preview, Track B는 실제 시점 근거를 요구하는 서비스 승인 평가에 사용합니다. MLflow Registry와 세부 범위별 게시 상태는 분리하고 모델·데이터 버전으로 연결합니다. [ML 승인 정책](../design/ml-design.md#세부-범위별-승인과-게시) · [데이터 흐름](data-flow.md)

## 로컬 인프라 아키텍처

| 실행 단위 | 시작 조건과 데이터 접근 |
| --- | --- |
| PostgreSQL/PostGIS | 로컬 네트워크에서 DB 준비 상태를 확인한 뒤 스키마 전환을 시작합니다. DB 파일은 영속 볼륨에 보존합니다. |
| 마이그레이션 | 배포 또는 개발 세션의 스키마 변경 시 Alembic을 단일 작업으로 실행합니다. 성공 및 기대 버전 확인 후 API·쓰기 작업을 시작합니다. |
| FastAPI·Next.js | Compose 내부 서비스 이름은 컨테이너 사이에서 사용합니다. 호스트에서 직접 실행하거나 브라우저에서 접근할 때는 로컬 공개 주소를 사용합니다. |
| MLflow | 학습·등록 시 기동합니다. 별도 메타데이터 연결과 Artifact 경로를 사용하며 필요한 프로세스에만 권한을 부여합니다. |
| ETL Job | Raw 저장 경로와 쓰기 가능한 DB 세션을 사용합니다. 검증된 데이터 버전을 게시한 뒤 종료합니다. |
| Training Job | 데이터 스냅샷을 읽고 MLflow와 Artifact 경로에 결과를 남깁니다. 승인 후보 생성까지 담당합니다. |
| Batch Inference Job | 승인 버전과 검증된 Feature 스냅샷이 준비된 후 실행합니다. 실행이 끝나고 검증된 결과만 API 조회 대상으로 전환합니다. |

개발자는 앱을 pnpm·uv로 직접 실행하고 DB·MLflow를 Compose로 띄우거나 전체를 Compose로 실행할 수 있습니다. 통합 테스트에는 운영 작업과 격리된 테스트 DB·볼륨을 사용합니다. 실제 PostGIS와 Alembic을 적용한 뒤 합성 또는 승인된 소형 Fixture로 테스트합니다. 외부 데이터 API는 Fixture로 대체하고 테스트·개발 스케줄러가 실자료를 갱신하지 않도록 실행 구성을 분리합니다.

일회성 작업의 잠금은 작업 종류와 데이터 범위에 맞춰 관리하는 제안입니다. 같은 게시 범위의 예약 작업, 수동 재시도와 백필이 겹치면 차단하거나 대기시킵니다. 게시·체크포인트는 커밋 경계를 확인하고 갱신합니다. 프로세스 생존과 요청 준비 상태를 별도로 확인하고 ML-01 미입점 상태는 관측값 조회와 구분합니다. 환경설정, 볼륨 및 복구 정책의 선택지는 [ADR-007](decision-log.md#adr-007)을 참고합니다.

## 공통 관심사

| 관심사 | 적용 방향 |
| --- | --- |
| 계약·입력 검증 | OpenAPI와 Pydantic, UI의 Zod로 타입·단위·공간 범위·기간·비교 최대 3개를 검증합니다. 오류 응답에 안정적인 오류 유형과 요청 ID를 두는 방안을 제안합니다. |
| 오류 처리 | 검증 실패, 대상 없음, 자료 미제공·저표본, 모델 미승인·장애와 일시적 실패를 구별합니다. 사용자 메시지에 내부 경로·쿼리·스택을 노출하지 않습니다. |
| 보안·설정 | MVP 공개 조회에는 가입·인증이 없습니다. 관리 작업은 공개 API에서 분리합니다. 환경별 Pydantic Settings와 비밀이 없는 `.env.example`을 사용하고 DB 자격 증명·외부 키는 서버나 작업에만 주입합니다. |
| CORS·SQL Injection | 브라우저 직접 호출이 필요한 경우 로컬 프런트엔드 Origin만 허용합니다. SQL 값은 바인딩하고 동적 정렬·레이어 식별자는 허용 목록에서 매핑합니다. 조회 API·ETL·이력 저장 계정 권한은 각각 최소화합니다. |
| API Rate Limiting | 지연이 큰 공간 조회·실시간 추론의 요청 규모와 동시 실행 수에 상한을 둡니다. 애플리케이션 내 제한을 우선 검토하고 구체적인 키·한도와 배포 시 적용 위치는 실측 뒤 정합니다. |
| 로깅·관측 | 앱은 요청 ID와 지연·결과 분류, 작업은 실행 ID, 원천 버전과 처리 건수, 모델은 버전과 지연을 기록합니다. 비밀·원시 입력은 로그에 남기지 않습니다. 로컬 로그·헬스 체크와 실행 이력으로 오류율, 지연, 데이터 갱신 상태를 확인합니다. |
| 데이터·모델 품질 | Pandera와 도메인 규칙으로 스키마·키·결합률·시점을 검증하고, 모델은 기준선·시점 검증·성능과 재현성 증거를 묶어 승인합니다. |
| 테스트 | Vitest·RTL·MSW, Pytest·HTTPX, Testcontainers PostGIS, Playwright로 각 경계와 사용자 전체 흐름을 검증합니다. |
| 접근성 | 키보드로 검색·필터·패널·비교를 조작할 수 있게 하고 모달 초점과 지도 복귀를 검증합니다. 색상 범례에는 텍스트를 병기하고 모션 감소 설정을 지원합니다. |
| 성능 | 버전별 정적 경계 캐시와 동적 지표 분리, Viewport 제한과 쿼리 취소, 사전 집계를 사용합니다. k6·Lighthouse·실행 계획으로 측정한 뒤 MVT 도입 여부를 검토합니다. |

## 품질 검증 Gate

소스는 Data Feasibility 후 구현 대상으로 삼고, 적재·게시 입력은 Data Quality를 거칩니다. 연구용 실험은 Research Validation, 서비스 후보는 Track B를 포함한 Model Quality를 각각 거칩니다. Serving Quality는 모델 등록과 별도로 승인 범위의 게시·갱신·철회를 제어합니다. 코드·테스트는 Software Quality, 기능 33개와 필수 데이터·모델 승인 및 성능·안정성은 Release Quality에서 검증합니다. [통과·실패 기준](../planning/acceptance-criteria.md#품질-검증-gate)

Preview는 일부 미승인 범위를 가진 내부 검증 단계입니다. 최종 Holdout 전까지 합격선과 필수 승인 범위를 확정하고 증거 부족 시 로컬 v1.0 완료를 보류합니다. 커버리지와 응답 시간은 [잠정 목표](../design/tech-stack.md#테스트와-코드-품질)입니다. 평가 지표는 [기존 ML 설계](../design/ml-design.md#평가-목표와-서비스-제공)를 따릅니다.

## 주요 설계 결정과 미해결 사항

독립 ETL·ML 작업을 두면 API의 응답 시간과 실행 수명주기를 분리할 수 있지만 데이터와 모델 버전을 명시적으로 맞춰야 합니다. 정적 GeoJSON과 동적 지표의 분리는 경계 재전송을 줄이는 설계이며 경계·ID 버전 일치와 MapLibre 상태 복원이 필요합니다. 성능 효과는 실측합니다. 실시간·배치 추론을 나누면 사용자 입력을 반영하면서 반복 계산을 피할 수 있지만 배치 최신성과 결과 재현성을 관리해야 합니다. [의사결정 기록](decision-log.md)

오너가 Project Phase 03 종료를 확인하면 Project Phase 04에서 데이터 계약, 물리 ERD, 상세 REST/OpenAPI, 디렉터리·패키지 구성, 개발·테스트 규칙을 구체화합니다. 단계별 선행 조건은 [후속 결정 및 검증](decision-log.md#후속-결정-및-검증)에 기록합니다.
