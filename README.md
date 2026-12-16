<div align="center">
  <img src="assets/branding/logo.png" alt="Loconomy" width="420" />
  <h1>Loconomy</h1>
  <p><strong>One Location, Two Perspectives.</strong></p>
  <p>주거·상업 시장 연계 데이터 분석 및 AI 예측 플랫폼</p>
</div>

> **Project Phase 04 — TASK-005 REST API 계약 설계 완료 · TASK-002 원천 부분 검증.** 서울 전체의 아파트 매매·커피/음료 업종 자료로 일부 결합 가능성을 검증했습니다. 그래프의 모델 성능은 가상 예시입니다.

## 1. 프로젝트 개요

Loconomy는 서울의 주거 시장과 상업 시장 데이터를 연결해 지역의 현재 상태와 향후 변화를 살펴보는 지도 기반 서비스입니다. 과거 데이터로 예측 성능을 검증하고 상대 시장 데이터를 추가했을 때의 효과를 평가합니다.

| 사용자 | 핵심 질문 |
| --- | --- |
| 실거주자 | 거래가격과 전월세 시세는 어느 수준이며 생활 인프라는 어떤가? |
| 주택 투자자 | 지역의 가격과 거래 흐름은 어떠하며 향후 가격 전망은 어떤가? |
| 예비 창업자 | 주거 시장 변화와 배후 수요를 고려할 때 업종별 상권 전망은 어떠한가? |
| 상가 투자자 | 상권과 배후 수요는 어떻게 변하고 있으며 임대료·공실률 자료를 확인할 수 있는가? |

### MVP 범위

- 서울 전체의 아파트·오피스텔·연립 및 다세대와 개별 상권·업종을 분석합니다. 행정동을 공통 결합 단위로 사용합니다.
- 2021~2025년과 2026년 최신 가용 자료를 수집 대상으로 삼습니다. 분기별로 분석하고 지역 가격과 쇠퇴 위험은 향후 1~4분기를 예측합니다.
- 핵심 기능 33개를 포함합니다. 회원가입 없이 지도에서 시작해 상세 분석과 동일 유형 최대 3개 대상 비교를 이용합니다.

### 개발 전 문서

| 기획 | 설계와 근거 |
| --- | --- |
| [서비스 개요](docs/planning/service-overview.md) | [데이터 설계](docs/design/data-design.md) |
| [MVP 범위](docs/planning/mvp-scope.md) | [머신러닝 설계](docs/design/ml-design.md) |
| [기능 요구사항](docs/planning/functional-requirements.md) | [UI/UX 설계](docs/design/ui-ux-design.md) |
| [완료 및 검수 기준](docs/planning/acceptance-criteria.md) | [기술 스택과 로컬 개발 전략](docs/design/tech-stack.md) · [데이터 출처와 공개 시점](docs/DATA_SOURCES.md) |

- 아키텍처 초안 — [시스템 아키텍처](docs/architecture/system-architecture.md) · [데이터 흐름](docs/architecture/data-flow.md) · [모듈 경계](docs/architecture/module-boundaries.md) · [의사결정 기록](docs/architecture/decision-log.md)
- TASK-004 · Phase 04 PostgreSQL/PostGIS — [물리 설계 목차](docs/data/schema/README.md) · [ERD](docs/data/schema/physical-erd.md) · [테이블 명세](docs/data/schema/table-specification.md) · [검수표](docs/data/schema/validation-strategy.md)
- TASK-005 · Phase 04 REST/API — [응답 계약](docs/design/api/README.md) · [OpenAPI](docs/design/api/openapi.json) · [검토 기록](docs/design/api/validation.md)
- TASK-003 · Phase 04 Data Contract — [계약 인덱스](docs/data/contracts/README.md) · [확정 계약 01~06](docs/data/contracts/contracts-01-06.md) · [집계 계약 07](docs/data/contracts/aggregation.md) · [확정 계약 08~12](docs/data/contracts/contracts-08-12.md) · [미결정 등록부](docs/data/contracts/decision-register.md)
- TASK-002 · Phase 04-00 Data Discovery — [출처 카탈로그](docs/data/source-catalog.md) · [원천 스키마](docs/data/source-schema.md) · [데이터 사전](docs/data/data-dictionary.md) · [매핑 초안](docs/data/source-to-target-mapping.md) · [타당성 보고서](docs/data/data-feasibility-report.md) · [프로파일링 Notebook](notebooks/02_source_profiling.ipynb)

```mermaid
flowchart TD
    A[주거 시장 데이터] --> C[통합 데이터 파이프라인]
    B[상업 시장 데이터] --> C
    D[인구·교통·경제 데이터] --> C
    C --> E[EDA · 시차 및 공간 분석]
    E --> F[ML-01 · 거래가격 추정]
    E --> G[ML-02 · 지역 가격 예측]
    E --> H[ML-03 · 상권 쇠퇴 예측]
    E --> I[AN-01 · 시장 유형 분류]
    F --> J[지도 · 상세 분석 · 비교]
    G --> J
    H --> J
    I --> J
```

## 2. 연구 질문 및 분석 가설

### 2.1 부동산 관점에서 상권 분석

상권의 특성과 변화는 부동산 거래가격을 설명하는 데 얼마나 유효한가?

| 가설 | 검증할 내용                                     |
| -- | ------------------------------------------ |
| H1 | 생활밀착형 상권이 발달한 지역은 유사 조건의 부동산보다 가격이 높은가?    |
| H2 | 상권 매출 감소와 폐업률 증가는 부동산 가격 하락에 선행하는가?        |
| H3 | 유흥 중심 상권과 생활 중심 상권은 주거 가격과 서로 다른 관계를 가지는가? |
| H4 | 상권의 규모보다 업종 다양성이 부동산 가격과 더 밀접한 관계를 가지는가?   |
| H5 | 아파트와 오피스텔은 주변 상권 특성에 따라 서로 다른 가격 패턴을 보이는가? |

이 분석의 핵심은 **어떤 상권이 어떤 주거 형태와 관련성이 높은지** 확인하는 것입니다.

### 2.2 상권 관점에서 부동산 분석

**연구 질문: 주거 시장의 변화는 상권의 성장과 쇠퇴를 예측하는 선행 지표가 될 수 있는가?**

| 가설  | 검증할 내용                                    |
| --- | ----------------------------------------- |
| H6  | 부동산 거래량 증가 이후 상권 매출이 증가하는가?               |
| H7  | 신규 아파트 입주 이후 특정 업종의 수요가 증가하는가?            |
| H8  | 부동산 가격 상승률과 상권 폐업률 사이에 관계가 존재하는가?         |
| H9  | 오피스텔 밀집 지역과 아파트 밀집 지역은 소비 패턴이 다른가?        |
| H10 | 주거 인구 증가 속도보다 점포 증가 속도가 빠르면 폐업 위험이 높아지는가? |

부동산 거래량에는 투자 목적의 거래나 기존 주민 간 거래도 포함됩니다. 실제 인구 유입을 파악하기 위해 전입·전출 인구, 세대수, 신규 입주 데이터를 함께 분석합니다.

### 2.3 시차 및 공간 분석

![시차 분석 예시](assets/examples/lag-analysis.png)

거래량 증가가 실제 인구 유입이나 매출 증가에 선행하는지 검증합니다. 분석 방법으로 Pearson/Spearman, CCF, Granger 검정, 패널 회귀, Moran's I를 검토합니다. 시차 분석 결과는 변수 간 선후 관계로 해석합니다. 계절성, 공통 추세 및 금리 등 교란 요인도 고려합니다.

## 3. 데이터 확보 및 이용 정책

아래 표는 기존 기획에서 선정한 공식 데이터 후보와 당시 기록한 이용 조건을 정리한 것입니다. 표의 이용 조건과 API 제공 여부는 실제 수집 전에 다시 확인합니다. 확인 항목은 제공 기간, 호출 한도, 상업적 이용, 재배포, 출처 표기 및 결합 가능성입니다.

| 데이터                                                                                                  | 제공기관     | 이용 정책       |
| ---------------------------------------------------------------------------------------------------- | -------- | ----------- |
| [아파트 매매 실거래가](https://www.data.go.kr/data/15126469/openapi.do)                | 국토교통부    | 제한 없음 (재확인 필요)       |
| [아파트 매매 상세정보](https://www.data.go.kr/data/15126468/openapi.do)                | 국토교통부    | 제한 없음 (재확인 필요)       |
| [부동산 실거래가 CSV](https://www.data.go.kr/data/3050988/fileData.do)               | 국토교통부    | 제한 없음 (재확인 필요)       |
| [상권 추정매출](https://data.seoul.go.kr/dataList/OA-22175/S/1/datasetView.do)      | 서울신용보증재단 | 개별 정책 추가 확인 |
| [상권 점포·개폐업 정보](https://data.seoul.go.kr/dataList/OA-15577/F/1/datasetView.do) | 서울신용보증재단 | 제한 없음 (재확인 필요)       |
| [상권배후지 점포 정보](https://data.seoul.go.kr/dataList/OA-15578/A/1/datasetView.do)  | 서울신용보증재단 | 제한 없음 (재확인 필요)       |
| [상주인구](https://data.seoul.go.kr/dataList/OA-22183/S/1/datasetView.do)         | 서울신용보증재단 | 제한 없음 (재확인 필요)       |
| [생활인구](https://data.seoul.go.kr/dataList/OA-22178/S/1/datasetView.do)         | 서울신용보증재단 | 공공누리 1유형 (재확인 필요)    |
| [상권변화지표](https://data.seoul.go.kr/dataList/OA-15575/A/1/datasetView.do)       | 서울신용보증재단 | 제한 없음 (재확인 필요)       |

### 추가 데이터 후보

| 분류  | 데이터         | 활용 목적          |
| --- | ----------- | -------------- |
| 부동산 | 오피스텔 매매·전월세 | 주거 형태별 특성 비교   |
| 부동산 | 아파트 전월세     | 매매가 대비 임대 수요   |
| 부동산 | 신규 입주·준공 정보 | 미래 배후 수요       |
| 부동산 | 상가 임대료      | 창업 비용 및 수익성 분석 |
| 인구  | 전입·전출 인구    | 실제 인구 이동 파악    |
| 인구  | 연령별 인구·세대수  | 업종별 잠재 소비자 분석  |
| 교통  | 지하철·버스 승하차  | 교통 접근성         |
| 생활  | 학교·병원·공원    | 주거 편의성         |
| 경제  | 기준금리·물가     | 외부 경제 요인 통제    |
| 공간  | 행정구역 경계     | 공간 데이터 결합      |

공식 API 및 공개 파일을 우선 사용하며, 매물 크롤링은 허가된 범위에서만 수행합니다. 원본 데이터와 API 키는 Git에 커밋하지 않습니다. 성동구 1차 검증에 사용한 원본의 출처, 공개 일정, 파일 수정일, 결합 키는 [데이터 출처와 공개 시점](docs/DATA_SOURCES.md)에 정리했습니다.

## 4. ML 모델 설계 및 검증

### ML-01 — 부동산 거래가격 추정

| 구분     | Feature                   |
| ------ | ------------------------- |
| 건물 특성  | 전용면적, 건축연도, 층수, 건물 유형     |
| 거래 특성  | 최근 거래가격, 거래량, 가격 변동률      |
| 상권 특성  | 업종별 점포 수, 매출, 폐업률, 업종 다양성 |
| 인구 특성  | 상주인구, 생활인구, 세대수           |
| 입지 특성  | 교통 접근성, 생활 편의시설           |
| 경제 특성  | 금리, 물가, 거래 시점             |
| Target | 실제 거래가격                   |

유형별 회귀 모델을 학습하고 과거 유사 거래 중앙값과 선형 회귀를 기준선으로 사용합니다. MAE, RMSE, 오차 범위 내 적중률과 예측 구간을 평가합니다.

![Model A 가상 성능 비교](assets/examples/model-a.png)

상권 데이터를 추가한 모델과 제외한 모델을 동일한 평가 데이터에서 비교합니다. 그림의 34.6% 개선 수치는 가상 예시입니다.

### ML-02 — 지역 가격 변동 예측

행정동·주거 유형별 ㎡당 매매가격 지표의 향후 1~4분기 변동률을 예측합니다. 여러 행정동을 함께 학습하는 모델에 시차 피처를 사용하고, 방향 적중률과 오차를 기준선과 비교합니다.

### ML-03 — 상권 쇠퇴 위험 예측

| 구분     | Feature                 |
| ------ | ----------------------- |
| 상권 특성  | 매출, 점포 수, 개업률, 폐업률      |
| 경쟁 특성  | 동종 업종 밀집도, 업종별 점포 수 및 변화       |
| 부동산 특성 | 매매 거래량, 가격 변동률, 전월세 거래량 |
| 인구 특성  | 인구 증가율, 전입인구, 연령대       |
| 시계열 특성 | 최근 4분기 변화율, 이동평균        |
| Target | 개별 상권·업종의 향후 1~4분기 쇠퇴 여부 |

공식 상권변화지표와 자체 쇠퇴 기준을 병행하고 세부 임계값은 EDA 후 확정합니다. 현재 상태 유지와 Logistic Regression 등과 비교하고 PR-AUC, Precision, Recall, 오경보율과 확률 보정 성능을 평가합니다.

![Model B 가상 성능 비교](assets/examples/model-b.png)

### AN-01 — 지역 유형 분류

두 시장의 변화 방향을 조합한 규칙과 클러스터링 결과를 비교해 지역 유형의 해석 가능성과 안정성을 확인합니다.

![Model C 가상 군집화](assets/examples/model-c.png)

### 공통 평가 원칙

- 시간 순서 기반 분할과 공간적 홀드아웃, 공개 시점 기준 Feature 생성
- 동일 모델·분할에서 상대 시장 데이터의 추가 효과를 Ablation Study로 검증
- SHAP 등으로 모델의 예측 근거를 설명하되 인과 효과로 해석하지 않음
- 단순 기준 모델이 더 우수하거나 추가 데이터의 효과가 없다면 그 결과도 보고
- 향후 4분기 타깃의 관측 완료 시점과 학습·검증 구간 중첩 방지
- 80% 수준은 잠정 목표로 두고, EDA와 기준선 실험 후 최종 테스트 전에 모델별 합격 기준 확정

## 5. 웹 서비스 기획

| 부동산 분석 모드 | 상권 분석 모드 |
| --- | --- |
| 사용자 입력 호가와 추정 거래가격 비교 | 업종별 매출 추세 및 쇠퇴 위험 전망 |
| 유사 거래 및 가격 범위 | 배후 주거 수요 및 경쟁 환경 |
| 주변 상권·생활환경 지표 | 거래량·전입 인구·폐업 추이 |
| 예측 근거와 불확실성 | 예측 근거와 불확실성 |

사용자가 호가를 입력하면 추정 거래가격과 비교합니다. 개별 점포의 성공 확률이나 투자 수익을 보장하지 않습니다. 이후에는 LLM이 검증된 통계와 모델 결과를 조회하고 설명하도록 확장합니다.

## 6. 기술적 과제

| 문제                | 해결 방향                  |
| ----------------- | ---------------------- |
| 법정동과 행정동 불일치      | 행정구역 매핑 및 Spatial Join |
| 월별 거래와 분기별 상권 데이터 | 시계열 집계 단위 통일           |
| 행정구역 변경           | 시점별 행정구역 코드 관리         |
| 지역별 거래량 편차        | 세대수 대비 거래량 정규화         |
| 부동산 유형별 가격 차이     | 유형별 모델   |
| 거래 신고 지연 및 취소     | 데이터 재수집 및 정합성 검증       |
| 미래 데이터 누수         | 실제 공개일 기준 Feature 생성   |
| 지역별 가격 편차         | 공간적 교차검증               |
| 물가 상승에 따른 매출 증가   | M01은 명목 매출 기준, CPI 보정은 후속 검증              |
| 모델 예측 불확실성        | 예측 구간 및 신뢰도 제공         |

## 7. 기술 스택 및 운영 구조

| 영역 | 설계 방향 |
| --- | --- |
| 프런트엔드 | Next.js App Router, React, TypeScript, Tailwind CSS, shadcn/ui |
| 지도·차트 | MapLibre GL JS, react-map-gl, 버전별 정적 행정 경계 GeoJSON, FastAPI 동적 지표, Apache ECharts. 배경 지도·지오코딩 공급자는 검토 중 |
| 백엔드 | Python, FastAPI, Pydantic, REST API + OpenAPI |
| 저장·접근 | PostgreSQL + PostGIS, SQLAlchemy, GeoAlchemy2, Psycopg 3, Alembic |
| 데이터·ML | Python 모듈형 ETL, Parquet/GeoParquet, Pandera, scikit-learn, MLflow, SHAP |
| 로컬 개발·검증 | GitHub 모노레포, Docker Compose, pnpm, uv, GitHub Actions |
| 배포 | 전체 서비스의 로컬 구현과 실측 이후 환경·비용 결정 |

```mermaid
flowchart LR
    A[공식 API / CSV] --> B[Python 수집·검증]
    B --> C[학습 및 배치 추론]
    C --> D[집계·예측 결과 저장]
    D --> E[지도 기반 웹 서비스]
    E --> F[사용자]
    D -. 추후 .-> G[LLM 분석 도구]
```

개별 부동산 가격은 FastAPI에서 실시간 추론합니다. 지역 가격, 상권 쇠퇴, 시장 유형은 배치로 계산하고 API가 저장된 결과를 조회합니다. [기술 스택](docs/design/tech-stack.md)

## 8. 개발 로드맵

| Project Phase | 작업 영역 |
| --- | --- |
| 01 | 서비스 기획 및 MVP 정의 |
| 02 | 기술 스택 선정 |
| 03 | 시스템 아키텍처 설계 |
| 04 | 상세 설계 |
| 05 | 개발 환경 구축 |
| 06 | 데이터 수집 및 EDA |
| 07 | 머신러닝 개발 및 검증 |
| 08 | 백엔드 개발 |
| 09 | 프런트엔드 개발 |
| 10 | 통합 테스트 및 배포 검토 |

Project Phase 06~09는 마일스톤별로 반복하는 작업 영역입니다. 공식 데이터에서 ETL·PostGIS·ML·FastAPI·Next.js/MapLibre까지 최소 범위를 먼저 연결합니다.

| Milestone | 버전 | 범위 |
| --- | --- | --- |
| 01 · Core Vertical Slice | v0.1 Preview | 서울 전체 아파트 매매와 핵심 업종 3~5개를 연결해 지도·상세·교차 분석을 검증합니다. |
| 02 · Domain Expansion | v0.5 Preview | 오피스텔·연립/다세대·전월세, 추가 업종·피처, 시장 유형과 시차 분석을 확장합니다. |
| 03 · MVP Completion | v1.0 | 비교·목적별 지표를 완성하고 33개 기능과 필수 데이터·모델 범위를 로컬에서 검수합니다. |

머신러닝 내부 작업 순서는 **ML Stage**, 프로젝트 단계는 **Project Phase**, 서비스 통합 단위는 **Milestone**으로 표기합니다. 식별자는 작업 `TASK-XXX`, 아키텍처 결정 `ADR-XXX`, 기능 요구사항 `R-XX`·`C-XX`·`X-XX`·`M-XX`·`D-XX`, 머신러닝 과제 `ML-01`~`ML-03`, 분석 과제 `AN-01`을 사용합니다. [마일스톤과 Preview 정책](docs/planning/mvp-scope.md#개발-마일스톤) · [기능별 일정](docs/planning/functional-requirements.md)

## 9. 모노레포 구조 초안

```text
loconomy/
├── apps/
│   ├── frontend/           # Next.js
│   └── backend/            # FastAPI
├── pipelines/              # 수집·검증·변환·적재
├── ml/                     # 학습·평가·추론
├── packages/
│   └── loconomy_core/      # Python 공통 모듈 후보
├── assets/
│   ├── branding/logo.png
│   └── examples/           # 가상 분석 및 모델 이미지
├── data/                   # 원본 데이터는 Git에서 제외
├── notebooks/              # EDA 및 실험
├── infra/                  # 로컬 컨테이너 환경
├── docs/
├── compose.yaml
└── README.md
```

## 10. 차별화 목표 및 현재 상태

현재 **Project Phase 04 — 상세 설계**입니다. TASK-003 논리 계약 01~12, TASK-004 물리 설계와 TASK-005 REST/OpenAPI 계약을 정리했습니다. 실제 적재·마이그레이션·API/화면 구현과 성능 검증은 별도입니다. 서울 아파트 매매와 커피·음료 업종의 과거 데이터 결합은 일부 검증했습니다. 전체 데이터 확보 범위, 시점 검증 및 모델 성능은 후속 검증 대상입니다. v1.0은 로컬에서 판정하고 배포 환경은 전체 서비스 완성과 실측 이후 선정합니다. [의사결정 기록](docs/architecture/decision-log.md)
