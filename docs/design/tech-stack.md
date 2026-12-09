# MVP 기술 스택

아래 구성은 MVP 구현의 기준이 되는 기술 설계 초안입니다. 세부 설계는 확보한 데이터와 실험 결과를 바탕으로 조정합니다. 기능 범위와 출시 기준은 [MVP 범위](../planning/mvp-scope.md)와 [검수 기준](../planning/acceptance-criteria.md)에 정리합니다.

## 프런트엔드

| 영역 | 기술과 책임 |
| --- | --- |
| UI와 라우팅 | Next.js App Router, React, TypeScript strict |
| 스타일과 컴포넌트 | Tailwind CSS, shadcn/ui, Motion, Lucide React |
| 상태 관리 | TanStack Query는 API 데이터의 캐시·갱신, Zustand는 지도 위치·필터·비교함 등 클라이언트 상태 |
| API 연동 | Axios로 요청하고 Zod로 응답을 검증합니다. Adapter / View Model에서 API 데이터를 화면 모델로 변환합니다. |
| 시각화 | Apache ECharts로 시장 지표, 예측 결과, 모델 평가 차트를 구성합니다. |

지도와 비교 화면은 클라이언트 렌더링 중심으로 구성합니다. 지도 모듈은 Client Component에서 로드합니다. 공유 가능한 상세·행정동 분석 화면은 서버 렌더링과 클라이언트 인터랙션을 조합하고, 데이터·모델 소개 화면은 정적 또는 서버 렌더링을 검토합니다. 상세 화면 이동과 복귀 시 지도 위치와 필터를 유지합니다. [UI/UX 설계](ui-ux-design.md)

## 지도와 공간 시각화

MapLibre GL JS와 react-map-gl을 사용합니다. **Static Geometry**는 서울시·자치구·행정동 경계, **Dynamic Metrics**는 FastAPI가 필터와 기준 기간에 맞춰 제공하는 시장·예측 지표입니다.

| 구분 | 계약 |
| --- | --- |
| 정적 경계 | PostGIS에 원본 지오메트리를 보존하고 시각화용 경계만 단순화합니다. Geometry Validity, 위상 보존과 이웃 경계의 틈·중첩을 검증해 안정적 Feature ID를 가진 EPSG:4326 GeoJSON을 버전별로 내보냅니다. 로컬은 Next.js 정적 에셋과 브라우저 캐싱을 적용합니다. |
| 동적 지표 | 실거래가격·거래량·가격 변동률, 매출·점포·개폐업률, 승인 예측 및 시장 유형을 경계 버전·기간·단위와 ID별 값·상태로 제공합니다. 일반 결측, 미승인, 실제 0을 구별합니다. |
| 개별 공간 객체 | 개별 부동산 위치는 Viewport 기반 API를 우선 적용합니다. 개별 상권 경계는 정적 제공과 Viewport 조회를 비교합니다. |

행정동 수 425개는 특정 검증 자료의 기록입니다. 행정동 수와 경계·ID 목록은 적용 버전에서 읽습니다. 과거 기준의 지표에는 일치하는 경계 버전을 사용하고, 일치하지 않으면 검증된 매핑으로 재집계한 지표 또는 버전 불일치·미제공 상태를 반환하는 방안을 상세 설계에서 결정합니다.

MapLibre는 `promoteId`로 안정적 Feature ID를 사용하고 `setFeatureState`로 동적 값을 적용하는 방향입니다. 필터 변경 시 이전 상태를 지우고 현재 요청의 조건과 경계 버전이 맞는 응답만 반영합니다. 스타일·Source 재로딩 후 현재 필터의 상태를 다시 적용합니다. 상태·레이어 갱신 방식, 단순화 오차의 세부 수치는 프로토타입에서 확인합니다.

아래 값은 구조 설명용 가상 예시입니다. 최종 API 명세는 Project Phase 04에서 정의합니다.

```json
{
  "boundary_version": "2025-12",
  "period": "2025Q4",
  "metric": "median_sale_price",
  "unit": "KRW",
  "values": {
    "region_a": 1250000000,
    "region_b": 980000000,
    "region_c": null
  }
}
```

JSON에 없는 상세 상태 구분 방식은 API 계약에서 정의합니다. MVT는 전송·렌더링 병목 실측 후, CDN은 배포 환경 선정 이후 검토합니다. 지도 타일·지오코딩은 국내 커버리지·이용 조건·출처 표기·한도·비용의 근거를 확보한 뒤 선정합니다.

## 백엔드

Python, FastAPI, Uvicorn을 사용합니다. 주거·상권·공간·예측 기능을 한 API 애플리케이션의 모듈로 구성하고 Router → Service → Repository로 요청 검증, 분석 로직, 데이터 접근의 책임을 나눕니다.

- REST API와 OpenAPI를 계약의 기준으로 사용합니다. Pydantic으로 요청·응답을 검증하고 Pydantic Settings로 실행 환경의 설정을 관리합니다.
- 동적 지도 지표와 조회·추론은 JSON으로 반환합니다. Viewport 기반 공간 객체는 GeoJSON을 사용하고 행정 경계는 정적 에셋으로 제공합니다. Python 표준 로깅으로 요청·오류의 실행 정보를 남깁니다.
- ETL, 학습·평가·모델 등록은 독립 작업으로 실행합니다. API는 저장된 집계·예측 결과를 조회하고 ML-01 요청을 처리합니다. URL, 페이로드 및 오류 형식은 API 설계에서 확정합니다.

## 데이터베이스와 ORM

| 영역 | 기술과 책임 |
| --- | --- |
| 저장·공간 연산 | PostgreSQL + PostGIS |
| 연결·마이그레이션 | SQLAlchemy 2.x, GeoAlchemy2, Psycopg 3, Alembic. 로컬 DB 확인은 DBeaver Community를 사용할 수 있습니다. |
| 연결 방식 | FastAPI는 비동기, ETL·ML은 동기 SQLAlchemy 연결을 사용합니다. 공통 DB 정의를 공유하고 연결 풀은 실행 환경별로 관리합니다. |
| 조회·적재 | 일반 조회는 ORM, 공간 조인·집계는 SQLAlchemy Core 또는 SQL, 대량 적재는 PostgreSQL COPY를 사용합니다. |
| 좌표계 | 원본 좌표계를 보존하고 공간 데이터의 기본 저장과 GeoJSON 응답은 EPSG:4326을 사용합니다. 국내 거리·면적 연산에는 EPSG:5179 또는 PostGIS geography 연산을 검토합니다. |

논리 스키마 초안은 `core`(Dimension/Fact), `analytics`(분기·교차 시장 집계), `features`(모델 입력), `predictions`(추론 결과), `metadata`(실행·품질 이력)입니다. 공간 컬럼에는 GiST, 지역·분기·유형에는 조회 패턴에 맞는 B-tree 및 복합 인덱스를 검토합니다. 자주 조회하는 통계는 사전 집계합니다. 테이블·키·인덱스와 파티셔닝의 적용 범위는 물리 ERD와 성능 실측으로 결정합니다. [데이터 설계](data-design.md)

## 데이터 엔지니어링

| 단계 | 기술과 역할 |
| --- | --- |
| 수집 | HTTPX, Tenacity. 공급처별 호출 제한을 지키고 일시적인 실패를 재시도합니다. |
| 변환·공간 결합 | Pandas, NumPy, GeoPandas, Shapely, PyProj |
| 품질과 적재 | Pandera와 규칙 검증, SQLAlchemy와 PostgreSQL COPY |
| 저장 포맷 | 원본은 공급처 형식으로 보존. 정제·학습 데이터는 Parquet, 공간 중간 산출물은 GeoParquet, 파일 처리는 PyArrow |
| 실행과 탐색 | Typer로 수집·검증·적재·집계·피처 생성을 실행하고, 정기 실행은 Cron으로 구성합니다. EDA는 JupyterLab, Matplotlib, Seaborn, Plotly를 사용합니다. |

실거래는 월 단위로 수집하고, 상권 자료는 공개 주기에 따라 분기별로 수집합니다. 분석·모델 입력은 분기 단위로 맞춥니다. 배치 재실행과 기간별 백필을 지원하고 검증 실패 데이터는 격리합니다. 검증된 배치만 트랜잭션으로 적재하며 원천 버전, 공개·수집 시점과 변환 이력을 추적합니다. [데이터 설계](data-design.md) · [데이터 출처와 공개 시점](../DATA_SOURCES.md)

## 머신러닝과 모델 서빙

| 영역 | 기술과 적용 방향 |
| --- | --- |
| 학습과 통계 | scikit-learn, XGBoost, LightGBM, CatBoost. 선형·로지스틱 회귀, Random Forest, 단순 기준선과 비교합니다. 통계 분석에는 SciPy와 statsmodels를 사용합니다. |
| 최적화 | 기준선과 기본 모델을 먼저 비교하고 유망 후보를 Optuna로 튜닝합니다. |
| 평가 | 확장 학습 창을 사용하는 Walk-forward Validation, 분기별 백테스트, 양방향 교차 시장 Ablation Study, 최종 홀드아웃으로 평가합니다. 1~4분기 예측은 기간별 직접 예측을 적용하는 초안입니다. |
| 해석과 불확실성 | SHAP으로 영향 요인을 설명하고 분류 확률 보정을 평가합니다. 회귀 예측구간에는 Quantile Regression 또는 Conformal Prediction을 검토합니다. |
| 실험과 모델 버전 | MLflow Tracking·Registry에 데이터 버전, 분할, 실행 환경, 지표와 모델 서명을 기록합니다. 승인 모델과 새 후보를 같은 기준으로 비교합니다. 모델은 Joblib 또는 모델별 저장 형식을 사용합니다. |

ML-01은 FastAPI에서 실시간으로 추론합니다. 서버 시작 시 승인 모델을 로드하고 CPU 연산은 요청 이벤트 루프와 분리합니다. ML-02·03과 AN-01은 Python 배치에서 사전 계산해 PostgreSQL에 저장하고 API에서 읽습니다. 교차 시장 통계도 사전 계산합니다. 학습과 서빙에서 같은 전처리·피처 정의를 사용합니다. 로컬 CPU 실행과 분기별 재학습을 기준으로 삼고, 최종 모델·정량 합격선은 데이터와 실험으로 확정합니다. [머신러닝 설계](ml-design.md)

## 로컬 개발과 배포

- GitHub 모노레포에서 프런트엔드, 백엔드, ETL, ML을 관리합니다. `apps/frontend/`, `apps/backend/`, `pipelines/`, `ml/`, `packages/loconomy_core/`, `infra/`는 디렉터리 초안이며 공통 코드의 경계는 시스템 아키텍처에서 정합니다.
- Docker Compose로 PostgreSQL/PostGIS, MLflow, 앱의 로컬 통합 환경을 구성합니다. 프런트엔드와 API의 로컬 직접 실행도 지원하고 ETL·학습은 필요할 때 실행하는 작업으로 둡니다. 패키지 관리는 프런트엔드 pnpm, Python uv와 `pyproject.toml`을 사용합니다.
- `.env.example`로 필요한 설정을 공유합니다. 개발 단계에서는 Python·Docker 로그와 헬스 체크로 상태를 확인합니다. GitHub Actions로 변경 영역에 맞춰 검사·빌드·테스트를 실행합니다.
- 브랜치 운영 초안은 릴리스용 `main`과 통합용 `develop`을 두고 PR로 병합하는 방식입니다. 실제 저장소 규칙과 브랜치 보호 설정은 도입할 때 결정합니다.
- **전체 서비스를 로컬에서 완성한 뒤 배포 환경을 결정합니다.** 데이터 용량, 메모리, API 응답 시간과 모델 추론 시간을 측정해 호스팅, 관리형 DB 여부, 저장소, 운영 비용과 Nginx 적용 여부를 결정합니다.

## 테스트와 코드 품질

다음은 기술 스택 논의 마지막에 제안된 테스트 도구와 검증 전략입니다. 커버리지와 성능 수치는 개발 중 검토할 목표입니다.

| 영역 | 도구와 검증 내용 |
| --- | --- |
| 프런트엔드 | ESLint, Prettier, TypeScript strict. Vitest, React Testing Library, MSW로 상태, API 변환, UI 동작을 검증합니다. |
| 백엔드·DB | Ruff, Pyright, Pytest, HTTPX. Testcontainers의 실제 PostgreSQL/PostGIS로 API·마이그레이션·공간 쿼리를 검증합니다. |
| 데이터·ML | Pandera와 Pytest로 스키마·집계·공간 및 시점 결합을 검증합니다. scikit-learn과 MLflow로 누수, 기준선, 재현성, 모델 입출력과 품질을 확인합니다. |
| E2E·성능 | Playwright로 지도 → 상세 → 비교, 상태 복원, 미제공·오류 흐름을 검증합니다. k6, Lighthouse, Chrome DevTools, PostgreSQL EXPLAIN ANALYZE로 병목을 측정합니다. |
| 자동화 | pre-commit 검사, GitHub Actions의 타입 검사·단위 테스트·빌드, 변경 범위에 맞춘 API·DB·ETL·ML 통합 및 스모크 테스트 |

PR 코드 검사와 관련 테스트는 Software Quality Gate에 포함합니다. 데이터·연구·모델·게시·로컬 v1.0 판정은 [품질 검증 Gate](../planning/acceptance-criteria.md#품질-검증-gate)를 따릅니다. PR의 모델 검증에는 소형 데이터셋을 활용하고, 전체 학습·백테스트는 별도 실행합니다.

| 코드 커버리지 | 최소 제안 | 권장 제안 |
| --- | ---: | ---: |
| 프런트엔드 전체 / 핵심 로직 | 70% / 80% | 80% / 90% |
| 백엔드 전체 | 80% | 90% |
| ETL 핵심 로직 | 85% | 95% |
| ML 전처리·평가 로직 | 85% | 95% |

핵심 E2E 시나리오는 모두 통과하고 MVP 기능은 33개 모두 검수하는 것이 목표입니다. 코드 커버리지는 Vitest Coverage 및 pytest-cov로 측정합니다. 모델 성능은 [별도 평가 기준](ml-design.md#평가-목표와-서비스-제공)을 따릅니다.

| 성능 측정 항목 | 잠정 목표 |
| --- | --- |
| 일반 API / 지도 공간 조회 p95 | 300ms / 500ms 이하 |
| 상세 분석 / 개별 가격 추론 API p95 | 1초 / 2초 이하 |
| 초기 페이지 LCP / INP / CLS | 2.5초 / 200ms / 0.1 이하 |

동시 요청 수, 캐시 상태, 데이터 규모, 측정 장비를 정의한 뒤 실측합니다.
