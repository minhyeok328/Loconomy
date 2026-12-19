# TASK-006 · 모노레포 구조와 의존 규칙

[Issue #7](https://github.com/minhyeok328/Loconomy/issues/7) · [검토 기록](repository-layout-review.md) · [도메인 경계](module-boundaries.md)

이 문서는 코드를 둘 경로, 허용하는 의존 방향, Git에 올릴 파일을 정합니다. 서비스별 책임과 경계를 나눈 이유는 [모듈 경계](module-boundaries.md)를 보세요. 아래 트리는 TASK-006에서 정한 목표 구조입니다. 실제로 구현된 범위는 [현재 진행 현황](../README.md#현재-진행-현황)을 따릅니다.

## TASK-006 설계 당시와 목표 트리

TASK-006 착수 기준에 Git으로 확인된 상위 경로는 assets/, data/manifests/, data/profiling/, docs/, notebooks/ 및 README.md·AGENTS.md·.gitignore·LICENSE다. 노트북과 산하 Python은 TASK-002 조사 증거다. 아래에서 기존으로 표시하지 않은 앱·패키지·테스트·인프라 경로는 **후속 구현 목표**다. 빈 디렉터리나 README만 있는 가짜 패키지를 미리 만들지 않는다.

~~~text
Loconomy/
├── apps/
│   ├── frontend/
│   │   ├── src/app/                    # App Router 진입·페이지 조합
│   │   ├── src/features/               # map, residential, commercial, cross_market, prediction, comparison
│   │   ├── src/lib/api/                # HTTP client, Zod 응답 검증, 오류·타입
│   │   ├── src/components/             # 공용 UI, 지도·차트 프리미티브
│   │   └── public/boundaries/           # 검증된 버전별 정적 경계 에셋(생성물)
│   └── backend/
│       └── src/loconomy_api/
│           ├── app.py                  # 조립·의존 주입·수명주기
│           ├── http/                   # 공통 HTTP 오류·입력/출력·공용 엔드포인트 조합
│           ├── domains/                # residential, commercial, cross_market, geospatial, prediction, comparison
│           └── infrastructure/         # 설정·읽기 세션·적격 Artifact 로드
├── pipelines/src/loconomy_etl/
│   ├── cli.py, orchestration/
│   ├── extractors/, transformers/, validators/, loaders/
│   └── aggregators/, features/, publication/    # 관측 게시만
├── ml/src/loconomy_ml/
│   ├── cli.py, datasets/, models/, training/, evaluation/
│   └── registry/, batch/, publication/         # 등록·배치, 예측 후보와 게시 전환 분리
├── packages/
│   ├── loconomy_core/src/loconomy_core/         # Python 공용 데이터 계약
│   ├── loconomy_db/src/loconomy_db/             # 물리 테이블·세션 생성 기반
│   └── loconomy_inference/src/loconomy_inference/ # 공통 추론 전용 Runtime
├── tests/                               # 경계를 넘는 contract/, integration/, e2e/, fixtures/
├── infra/                               # DB migrations, 컨테이너·운영 스크립트(로컬)
├── compose.yaml                        # 로컬 서비스 조합, 후속 TASK-007
├── pyproject.toml, uv.lock               # Python workspace/group과 잠금, 후속
├── pnpm-workspace.yaml, pnpm-lock.yaml    # 웹 workspace와 잠금, 후속
├── .github/workflows/                   # 변경 범위 검증 및 CI, 후속
├── assets/                             # 기존 브랜딩 및 가상 예시 이미지
├── docs/                               # 기존 설계·정책·OpenAPI
├── notebooks/                          # 기존 연구·프로파일링
├── data/                               # 기존 공유 요약과 별도 로컬 데이터 경로
├── artifacts/                          # 로컬 MLflow·서빙·실행 결과(Git 미추적)
└── secrets/                            # 로컬 전용 파일(Git 미추적)
~~~

쉼표로 묶은 이름은 같은 상위 경로의 독립 파일·디렉터리다. 각 Python 실행 단위와 공유 패키지는 자신의 pyproject.toml과 src/ 패키지를 사용한다. 웹·Python 도구와 형식은 이미 합의된 pnpm·uv를 유지한다. 실제 workspace 구성, 버전 핀, 이미지 이름, 볼륨 구성, Health Check, CI 잡은 [TASK-007](https://github.com/minhyeok328/Loconomy/issues/8)에서 구현·검증한다.

## 실행 단위와 책임

| 위치 | 소유하는 일 | 두지 않는 것 |
| --- | --- | --- |
| apps/frontend | 라우팅과 브라우저 UX, 검색·지도·상세·비교, Axios → Zod → 도메인 Adapter/뷰 모델, TanStack Query 서버 상태, Zustand·URL 화면 상태 | DB/ML 접근, 백엔드 구현 import, 모델 승인 판단, 지표 공식의 재구현 |
| apps/backend | TASK-005 HTTP Request/Response와 FastAPI 조립, 도메인 공개 읽기, 서비스에서 승인/버전 통제, ML-01 요청 처리 | ETL·배치 실행, Registry 실험 탐색, 공개 요청의 원본·모델 상태 변경 |
| pipelines | 원천 수집 → 변환·격리 → 검증 → 적재 → 지표·시점별 피처 → 관측 게시 후보·전환 | HTTP DTO, 모델 훈련·평가, 등록·별도 모델 승인 |
| ml | 검증 Snapshot으로 Dataset을 고정하고 학습·평가·설명·Registry 등록·배치 실행. 지정된 비공개 절차에서 예측 게시·철회 기록 | 공개 HTTP, 원천 재수집, 실험 등록의 자동 승인 |
| packages/loconomy_core | 기간·공간 키·단위·상태·버전 참조, Snapshot/Manifest와 Feature 정의 같은 **동일 의미/수명**의 공용 계약 | FastAPI/Pydantic HTTP 모델, SQLAlchemy 매핑, 공급처 SDK, 실행/네트워크/학습 오케스트레이션 |
| packages/loconomy_db | SQLAlchemy 물리 테이블·타입·스키마와 연결/세션 생성 기반. 읽기·쓰기 역할 및 설정은 소비 프로세스가 주입 | Repository 조회, 비즈니스·HTTP 모델, 적재/서빙 작업 실행, 별도 Migration 이력 |
| packages/loconomy_inference | Artifact 서명/체크섬 검증 계약, 저장된 전처리 적용, 모델 로드·추론 결과 타입. 웹 API와 배치가 같은 실행 경계를 사용 | 학습·튜닝·평가·CLI, MLflow Tracker/Registry 클라이언트, SQL·외부 경로 탐색, 승인 판정 |
| infra | infra/db/migrations/는 서비스 DB의 **단일 Alembic 이력**. 루트 compose.yaml은 로컬 서비스 조합, infra는 빌드 정의·DB 초기화/운영 보조 | 서비스의 도메인 규칙, 실행 중인 볼륨/DB 덤프, MLflow용 앱 모델 |
| notebooks | 데이터 확인·EDA·케이스 재현의 연구 경로. 근거가 검증된 흐름은 담당 모듈로 옮김 | 런타임 의존, CI가 가져오는 원본·출력, 운영 ETL/학습 진입점 |
| tests | tests/contract/는 OpenAPI·DTO/GeoJSON·버전의 생산자/소비자 계약, tests/integration/은 PostGIS와 적재/승인/철회 경계, tests/e2e/는 브라우저 지도→상세→비교 | 실서비스 키·데이터·외부 API에 의존하는 기본 테스트 |

단위 테스트는 관련 프로젝트 안의 tests/에 둔다. 웹 UI와 Adapter 단위 테스트의 예는 apps/frontend/tests/unit/, Python 실행·공유 패키지는 각 프로젝트의 tests/unit/이다. 상위 tests/용 fixture는 합성 자료가 기본이고, 검토·이용 허용된 소형 샘플만 별도로 둔다. Notebook은 기존 연구 기록으로 유지하되 새로 커밋할 때 셀 출력·메타데이터에 원본 행·로컬 경로·비밀이 없는지 검토한다. .gitignore가 셀 출력을 제거하지는 않는다. 원본에서 비밀만 지워 무조건 공유 가능하다고 판단하지 않는다. CI가 쓸 테스트 인스턴스의 DB·데이터·볼륨은 개발 인스턴스와 분리한다. 실제 도구와 명령은 TASK-007에서 구성한다.

## 의존 방향과 계약

아래 화살표는 실행 시 import/호출 가능한 방향이다. HTTP와 DB/파일은 전달 경계로, Python 프로젝트간 import가 아니다.

~~~text
frontend ──HTTP: OpenAPI──> loconomy_api
loconomy_api ──> loconomy_core, loconomy_db, loconomy_inference
loconomy_etl ───> loconomy_core, loconomy_db
loconomy_ml ────> loconomy_core, loconomy_db, loconomy_inference
loconomy_db ────> loconomy_core (공용 타입이 실제 필요할 때)
loconomy_inference ────> loconomy_core
loconomy_core ──> 다른 Loconomy 패키지 없음
~~~

1. **도메인 내부:** Router → Service → Repository. Repository만 물리 모델·세션을 직접 다룬다. DB row·Raw/ORM/MLflow 객체를 HTTP 응답에 곧바로 반환하지 않는다. 조합 엔드포인트(공간 대상 상세 등)는 앱 조립/HTTP 공개 읽기 서비스에서 조합하고, 한 도메인이 다른 도메인의 내부 Repository를 가져오지 않는다.
2. **도메인 사이:** Comparison은 Residential/Commercial/Cross Market/Prediction의 공개 읽기를 조합하고, Cross Market은 Residential/Commercial의 게시 통계 또는 자신의 읽기 프로젝션, Geospatial은 Prediction의 승인된 읽기 서비스 또는 승인 통제를 거치는 프로젝션만 사용한다. 어느 쪽도 호출자를 역참조하지 않는다. 통합 대상 조회용 ID·기간·버전 타입은 공통 계약을 쓰되 개별 API DTO·시각화 변환은 공통 Python에 두지 않는다.
3. **API 계약:** [OpenAPI](../design/api/openapi.json)가 공개 필드·오류·버전·예시의 기준이다. 서버 Pydantic DTO와 프런트 Zod/TS는 이를 검증하며, 앱 사이의 공유 소스는 HTTP 명세다. BIGINT/NUMERIC 문자열, NULL↔0, 버전·Feature ID, 미승인 응답 제한을 Python 공용 타입이 임의로 바꾸지 않는다. 타입 생성 자동화는 검증 근거가 생기면 별도 도입하며 미리 언어 공용 패키지를 만들지 않는다.
4. **ETL ↔ ML:** 검증된 데이터 Snapshot·Manifest와 논리 계약 04·09의 시점/버전 규칙을 전달한다. ML이 ETL CLI를 import하거나 API 요청이 두 작업을 새로 시작하지 않는다. 공용 피처의 시점별 데이터 계산은 ETL, 학습에 맞춘 전처리 학습은 ML, 승인 Artifact의 동일 전처리 적용과 추론은 Runtime. 배치와 실시간에서 전처리를 각각 재작성하지 않는다.
5. **ORM/저장 접근:** [물리 설계](../data/schema/README.md)의 core·analytics·features·predictions·metadata 5개 스키마는 하나의 서비스 DB다. ETL은 원천/정제/차원·Mart 및 관측 게시, ML/배치는 학습·예측 실행과 승인된 관리 경로의 예측 게시 기록을 담당한다. 승인/철회는 명시적으로 권한 있는 결정만 기록한다. API는 게시용 조회와 승인 상태 확인에만 접근하며 요청 추론을 기본으로 영속화하지 않는다. async API와 sync ETL/ML은 각자 별도 풀/권한을 사용한다. MLflow 메타데이터는 별도 DB와 자격 증명으로 접근하고, 독립 Artifact 저장 위치를 사용한다. Migration 작업은 API 시작 시 자동 실행하지 않고 별도 진입점과 권한을 사용한다.
6. **금지 예:** frontend가 SQL/백엔드 내부를 가져오기, API가 학습·Registry 클라이언트를 import, loconomy_core가 앱을 import, Geospatial이 승인 확인이 없는 predictions 테이블을 서빙, fixtures가 Raw를 읽거나 배치 스케줄러를 기동. 순환 참조가 생기면 조합을 상위 Service로 옮긴다. 공통화는 실제 두 소비자가 같은 의미·수명을 쓰거나 스키마가 단일 소유여야 할 때만 한다.

## 설정·데이터·산출물과 Git 경계

| 대상 | 위치 | Git / 실행 규칙 |
| --- | --- | --- |
| 앱 설정·예시 | 루트 .env.example 및 필요한 앱의 .env.example, apps/backend·pipelines·ml의 타입 설정. 실제 값은 환경 또는 배포 후 정해진 비밀 제공 경로 | 예시는 공개 가능한 변수 이름·가짜 값만 추적. 실제 .env·키·인증서·런타임 Secret은 제외. 앱마다 필요한 설정만 받으며 NEXT_PUBLIC_*에는 공개 설정만. |
| 로컬 수집·정제·피처·배치 출력·백업 | data/raw/, data/staging/, data/processed/, data/features/, data/predictions/, data/backups/ | 파이프라인이 설정으로 로컬 데이터 루트/볼륨을 받을 수 있다. 위 기본 경로의 원본, 파생 파일·실험 입력·백업은 무추적. 파일 위치만으로 승인을 판단하거나 외부 반출하지 않는다. |
| Manifest·프로파일 | 기존 data/manifests/, data/profiling/ | 공유 승인된 집계/메타데이터만 유지. 새 런타임 Manifest(수집 URL 토큰·원천 위치·환경 경로 등이 남을 수 있음)는 해당 무추적 실행 경로에 둔다. 숫자·시각·버전·해시와 검증 근거처럼 공개 가능한 부분만 선별한다. |
| 모델·실험 산출물 | artifacts/mlflow/ (트래킹 결과), artifacts/serving/ (검증된 승인 패키지), artifacts/reports/ (실행 품질·분석 결과) | 전부 Git 무추적. 운영 승인·효력은 경로/MLflow 등록이 아니라 서비스 게시 기록으로 판단. API에는 검증된 서빙 Artifact 읽기 권한만 주고 전용 DB·볼륨 접근은 분리. |
| 데이터베이스 파일·덤프·로그 | 관리 볼륨, 로컬 data/backups/, 로컬 실행 파일 | 실 DB/MLflow 볼륨을 Git/CI에 넣지 않는다. DB 구성·Alembic revision은 코드로 추적한다. |
| 지도 Display GeoJSON | apps/frontend/public/boundaries/ | 배포물에 필요한 경계만 검증하여 버전별로 생성/스테이징하는 경로. Raw나 분석용 PostGIS 원본을 직접 사용하지 않는다. 라이선스·검증 조건 통과분만 배포 가능하며 생성 디렉터리는 Git 무추적. 합성 GeoJSON 예시는 테스트 fixture로만 추적 가능. |
| 테스트·빌드 산출물 | .next/, Node/Python 설치·도구 캐시, coverage/, test-results/, playwright/.cache/·.auth/(앱 테스트 포함), 외부 캐시 | 추적하지 않는다. 소스·테스트 코드·작은 공개 허용 fixture·인프라 명세·lockfile은 추적 대상으로 설계한다. |

[.gitignore](../../.gitignore)는 새 파일의 추적 방지 장치이지 보안 경계가 아니다. 이미 추적된 파일에는 적용되지 않으며 강제 추가로 우회할 수 있다. 릴리스/푸시 전 staging 목록과 공개 허용 여부를 검토한다. 비밀이 이미 커밋되면 파일을 지우는 것만으로 노출이 없어지지 않으므로 별도 폐기·회전 및 저장소 조치가 필요하다. 이 TASK에서 Secret 파일, 디렉터리, 볼륨 또는 데이터는 만들거나 옮기지 않는다.

[Git 제외 규칙 참고](https://git-scm.com/docs/gitignore) · [시스템 아키텍처](system-architecture.md) · [데이터 흐름](data-flow.md) · [기술 스택](../design/tech-stack.md)
