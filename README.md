<div align="center">
  <img src="assets/branding/logo.png" alt="Loconomy" width="360" />
  <h1>Loconomy</h1>
  <p><strong>One Location, Two Perspectives.</strong></p>
  <p>서울의 주거와 상권을 한 지도에서 살펴봅니다.</p>
</div>

> **현재: M01 관측 데이터 API 착수.** 개발 환경과 첫 ETL, 가정형 예측 연구를 진행했습니다. [EDA 종합](docs/ml/task-009-eda-summary.md)에서 연구 결과를, [진행 현황](docs/README.md#현재-진행-현황)에서 구현 범위를 확인할 수 있습니다. 지도·상세 기능과 예측 모델은 아직 서비스하지 않습니다.

개발 서버의 [성수동 지도 화면](docs/design/ui-ux-design.md#확정한-지도-화면)에서는 실제 배경 지도와 예시 지표로 지역 탐색, 상세 분석 및 비교를 확인할 수 있습니다.

## 프로젝트 개요

Loconomy는 서울의 주택 거래와 상권 지표를 같은 행정동·분기에서 살펴보는 지도 기반 프로젝트입니다. 실거주자와 예비 창업자가 지역을 알아볼 때 거래가격, 상권 매출, 점포 수가 어떻게 바뀌었는지 확인하는 데 쓰입니다.

연구 질문은 두 가지입니다. **상권 지표가 주거 가격 예측에 도움이 되는가? 주거 지표가 상권 쇠퇴 예측에 도움이 되는가?** 상대 시장 데이터를 넣기 전후를 같은 표본과 평가 조건에서 비교합니다. 개선이 없으면 그 결과도 기록합니다. [서비스 개요와 연구 질문](docs/planning/service-overview.md)

## 첫 버전 범위

| 항목 | M01 · v0.1 Preview |
| --- | --- |
| 지역·자료 | 서울 전체 아파트 매매, **한식음식점·미용실·커피-음료** 3개 업종을 각각 분석 |
| 기간 | 2021~2025년과 2026년 최신 가용 자료가 수집 목표. 실제 관측 범위는 검증 결과를 따름 |
| 이용 흐름 | 지도에서 행정동·상권 탐색 → 지역 요약 → 상세 지표 조회 |
| 예측 | 첫 수직 기능은 개별 아파트 가격 추정(ML-01)과 상권 쇠퇴(ML-03). M01 안에서 지역 가격 전망(ML-02) 최소 범위를 추가. 검증·승인된 범위만 게시 |

오피스텔·연립/다세대·전월세와 추가 데이터는 M02, 같은 유형 최대 3개 비교와 목적별 지표 전환은 M03입니다. 전체 33개 기능과 로컬 v1.0의 완료 조건은 [MVP 범위](docs/planning/mvp-scope.md)와 [검수 기준](docs/planning/acceptance-criteria.md)에 있습니다.

## 지금 확인한 것

- **데이터**: 서울 아파트 매매와 한식·미용실·커피/음료 상권 관측을 첫 ETL에서 검증했습니다. 역사적 경계·가용 시점이 미확인인 관측은 검증된 역사 집계로 게시하지 않습니다. 원천 타당성은 `PARTIALLY_VERIFIED`입니다. [ETL·원천 검증](docs/data/task-008-m01-evidence.md)
- **설계**: 논리 데이터 계약 12종, 물리 테이블과 제약, REST 응답 계약, 모노레포 구조가 정리됐습니다.
- **예측 연구**: 유사 아파트 거래 기준은 공통 표본에서 평균 가격 오차를 줄였지만, 교차시장 변수와 신규 쇠퇴 경보는 안정적인 개선을 입증하지 못했습니다. 실제 당시 자료로 하는 검증(Track B)과 2025년 최종 평가는 남아 있습니다.

### 설계를 읽을 때 나오는 두 용어

- **Grain(한 행의 단위)**: 아파트 매매 원본의 한 행은 ‘거래 한 건’, 집계 표의 한 행은 ‘한 행정동·한 분기·한 부동산 유형’입니다. 이를 구별해야 같은 거래를 여러 번 세지 않습니다.
- **PIT(Point-in-Time, 기준일에 실제로 알 수 있었던 데이터만 사용)**: 5월 10일에 공개된 1분기 매출은 4월 1일 기준 예측에 넣지 않습니다. 지표의 대상 기간과 공개 시점은 다릅니다.

## 개발 전 문서

처음 읽는다면 [문서 길잡이](docs/README.md)에서 목적에 맞는 문서를 골라 보세요.

| 찾는 내용 | 기준 문서 |
| --- | --- |
| 누구를 위한 서비스인가? | [서비스 개요](docs/planning/service-overview.md) · [MVP와 마일스톤](docs/planning/mvp-scope.md) |
| 데이터가 믿을 만한가? | [출처와 공개 시점](docs/DATA_SOURCES.md) · [타당성 보고서](docs/data/data-feasibility-report.md) |
| 데이터를 어떻게 저장하는가? | [Data Contract 12종](docs/data/contracts/README.md) · [물리 ERD와 테이블 명세](docs/data/schema/README.md) |
| 지도와 상세가 어떤 응답을 받는가? | [REST 계약](docs/design/api/README.md) · [OpenAPI](docs/design/api/openapi.json) |
| 어디에서 무엇을 구현하는가? | [시스템 아키텍처](docs/architecture/system-architecture.md) · [모노레포 구조](docs/architecture/repository-layout.md) |

## 8. 개발 로드맵

Project Phase는 진행 단계, Milestone은 실제 사용자 흐름을 연결하는 범위입니다. Phase 06~09는 마일스톤별로 반복합니다.

| Project Phase | 작업 영역 |
| --- | --- |
| 01~03 | 서비스 기획 및 MVP, 기술 스택, 시스템 아키텍처 |
| 04 | 상세 설계. Data Contract·ERD·REST API·구조 확정 |
| 05 | 개발 환경 및 테스트 기반 구축 |
| 06~09 | 데이터 수집·탐색, ML 개발·검증, 백엔드, 프런트엔드 |
| 10 | 통합 검수와 배포 검토 |

| Milestone | 범위 |
| --- | --- |
| M01 · v0.1 Preview | 아파트 매매와 핵심 업종 3개를 연결해 지도·상세·교차 분석 확인 |
| M02 · v0.5 Preview | 주거 유형·전월세·업종·입지 자료 확장, 시장 유형과 시차 분석 |
| M03 · v1.0 | 비교·목적별 지표를 완성하고 33개 기능과 필수 데이터·모델 범위를 로컬에서 검수 |

[마일스톤 상세](docs/planning/mvp-scope.md#개발-마일스톤) · [기능별 일정](docs/planning/functional-requirements.md)

## 기술 스택과 저장소

- **웹**: Next.js, React, TypeScript, MapLibre GL JS
- **API·저장**: FastAPI, PostgreSQL + PostGIS, SQLAlchemy, Alembic
- **데이터·모델**: Python ETL, Parquet/GeoParquet, scikit-learn, MLflow
- **개발 환경**: Docker Compose, pnpm, uv 기반 로컬 개발 환경을 마련했습니다. 배포 환경은 전체 기능을 로컬에서 연결하고 실측한 뒤 결정합니다.

[기술 스택 상세](docs/design/tech-stack.md) · [저장소 구조·의존성 규칙](docs/architecture/repository-layout.md)

## 라이선스

[LICENSE](LICENSE)를 확인하세요.
