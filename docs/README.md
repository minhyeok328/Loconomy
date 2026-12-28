# Loconomy 문서 길잡이

프로젝트가 궁금하면 [저장소 README](../README.md)부터, 구현하거나 검토할 때는 아래에서 필요한 기준 문서로 바로 이동하세요. 설계 문서와 실제 검증 증거를 구분했습니다.

## 현재 진행 현황

| 작업 | 확인된 상태 |
| --- | --- |
| [TASK-007 #8](https://github.com/minhyeok328/Loconomy/issues/8) · 개발 환경 | 완료. 로컬 실행·검증 기반을 마련했습니다. |
| 웹 첫 화면 | [성수동 지도 실행 및 화면 범위](design/ui-ux-design.md#확정한-지도-화면). 실제 배경 지도와 개발 전용 예시 지표를 구분합니다. |
| [TASK-008 #9](https://github.com/minhyeok328/Loconomy/issues/9) · 첫 ETL | 확보한 M01 원천 검증 완료. 당시 공간 매핑·가용성을 입증하지 못한 관측은 원천 Fact로 남깁니다. [검증 기록](data/task-008-m01-evidence.md) |
| [TASK-009 #10](https://github.com/minhyeok328/Loconomy/issues/10) · EDA와 예측 연구 | [EDA·실험 결론](ml/task-009-eda-summary.md)을 정리했습니다. 이슈는 열려 있고, 실측 Track B와 2025년 최종 평가·서비스 모델 승인은 남아 있습니다. |
| [TASK-010 #11](https://github.com/minhyeok328/Loconomy/issues/11) · 관측 API | [관측 API 검증](design/api/task-010-observation-verification.md): 지역 검색·관측 지도·상세의 게시 데이터 조회를 합성 PostGIS에서 확인했습니다. 실제 서울 자료·건별 매매·승인된 예측은 아직 제공하지 않습니다. |

## 처음 읽는 순서

1. [서비스 개요](planning/service-overview.md): 누가 무엇을 알아보고, 주거와 상권을 왜 함께 분석하는지.
2. [MVP 범위](planning/mvp-scope.md#개발-마일스톤): 첫 버전에 들어가는 것과 뒤로 미룬 것.
3. [데이터 타당성 보고서](data/data-feasibility-report.md): 자료를 실제로 어디까지 확보하고 결합해 봤는지.
4. 작업할 분야의 설계와 검수 문서를 아래에서 확인.

## 목적에 맞는 문서

| 필요한 것 | 읽을 문서 |
| --- | --- |
| 화면에서 무엇을 해야 하는지 | [기능 요구사항 33개](planning/functional-requirements.md) · [UI/UX와 지도·상세·비교 흐름](design/ui-ux-design.md) |
| 언제 완료라고 판단하는지 | [검수 기준과 품질 Gate](planning/acceptance-criteria.md) |
| 어떤 자료를 확보했는지 | [원천 카탈로그](data/source-catalog.md) · [원천 컬럼과 형식](data/source-schema.md) · [데이터 사전](data/data-dictionary.md) · [표준 필드 매핑](data/source-to-target-mapping.md) |
| 결합이 어디까지 검증됐는지 | [타당성 보고서](data/data-feasibility-report.md) · [상업](data/commercial-evidence.md) · [공간·인구](data/spatial-population-evidence.md) · [주거·시설·거시](data/residential-facilities-macro-evidence.md) · [프로파일링 노트북](../notebooks/02_source_profiling.ipynb) |
| 자료가 언제 공개됐고 이용 가능한지 | [출처·이용 조건·공개 시점](DATA_SOURCES.md) |
| 데이터에서 한 행의 단위와 결측·버전을 어떻게 다루는지 | [데이터 설계](design/data-design.md) · [Data Contract 01~12](data/contracts/README.md) · [집계 규칙](data/contracts/aggregation.md) · [계약 미결정 목록](data/contracts/decision-register.md) |
| DB 테이블과 조회 규칙 | [물리 설계 목차](data/schema/README.md) · [물리 ERD](data/schema/physical-erd.md) · [테이블 명세](data/schema/table-specification.md) · [인덱스](data/schema/indexing-strategy.md) · [DB 검수표](data/schema/validation-strategy.md) |
| 지도·상세·예측의 API 요청과 응답 | [REST 계약](design/api/README.md) · [OpenAPI](design/api/openapi.json) · [API 검토 기록](design/api/validation.md) |
| EDA·예측 연구를 어디서 읽는지 | [EDA 종합](ml/task-009-eda-summary.md) · [실험·차트 재현](ml/task-009-eda-summary.md#부록-실험과-차트-재현) |
| 모델이 무엇을 예측하고 언제 게시되는지 | [ML 설계와 백테스트·승인 기준](design/ml-design.md) |
| 로컬에서 실행하고 테스트하기 | [개발 환경·마이그레이션·스모크 가이드](architecture/local-development.md) |
| 실행 구성과 데이터 이동 | [시스템 아키텍처](architecture/system-architecture.md) · [데이터 흐름](architecture/data-flow.md) · [기술 스택](design/tech-stack.md) |
| 누가 무엇을 맡고 왜 나뉘는지 | [모듈 책임과 협업 경계](architecture/module-boundaries.md) |
| 어느 경로에 코드를 두고 무엇을 참조하는지 | [모노레포 디렉터리·의존 규칙](architecture/repository-layout.md) · [구조 검토 기록](architecture/repository-layout-review.md) |
| 왜 그 방향을 골랐고 무엇이 미정인지 | [아키텍처 의사결정](architecture/decision-log.md) · [물리 설계 결정·남은 검증](data/schema/decision-register.md) |

예측 수치가 나오는 이미지는 설명용입니다. [ML 설계의 가상 예시](design/ml-design.md#가상-분석-예시)와 위의 실제 데이터 검증 보고서를 함께 읽으면 차이를 확인할 수 있습니다.
