# Loconomy 작업 지침

Loconomy는 서울의 주거·상업 시장을 공간·시간으로 연결해 지도에서 분석하고, 교차 시장 데이터의 예측 기여도를 검증하는 서비스입니다. MVP는 33개 기능이며 현재는 **Project Phase 03 — 시스템 아키텍처 설계**입니다. 실제 구현·배포 여부는 작업별 요청과 저장소 상태를 확인합니다.

## 작업 전 참조

- 서비스 범위와 기준은 [MVP 범위](docs/planning/mvp-scope.md), [기능 요구사항](docs/planning/functional-requirements.md), [검수 기준](docs/planning/acceptance-criteria.md)을 확인합니다. 나머지 기획·설계 문서는 [README](README.md#개발-전-문서)에서 찾습니다.
- 현재 [시스템 아키텍처](docs/architecture/system-architecture.md), [데이터 흐름](docs/architecture/data-flow.md), [모듈 경계](docs/architecture/module-boundaries.md), [의사결정 기록](docs/architecture/decision-log.md)을 검토합니다. 새 기술·범위·아키텍처 변경은 사용자 승인 후 적용하고, 승인 전에는 Proposed로 문서화합니다.

## 구현 원칙

- Next.js App Router·React·TypeScript strict, MapLibre GL JS, FastAPI·Pydantic·OpenAPI, PostgreSQL·PostGIS·SQLAlchemy, Python ETL과 MLflow를 구현 기준으로 삼습니다. 세부 도구와 검토 중인 항목은 [기술 스택](docs/design/tech-stack.md)을 따릅니다.
- 로컬 우선, 모노레포, 모듈러 모놀리스, 도메인별 책임과 API-first 계약을 유지합니다. 배포 환경은 전체 서비스 완성과 실측 뒤 결정합니다. MVP의 분산 인프라·별도 Feature Store는 도입 범위 밖입니다.
- [마일스톤](docs/planning/mvp-scope.md#개발-마일스톤)에서 작업의 범위·선행 조건을 확인합니다. Project Phase 06~09는 수직 기능 단위로 반복합니다. v0.x는 Preview이며 v1.0은 [Release Quality Gate](docs/planning/acceptance-criteria.md#품질-검증-gate)로 판정합니다.
- 기존 모듈과 계약을 재사용하고 생산자와 소비자의 책임을 분리합니다. 공통 패키지는 여러 실행 단위에 필요한 계약·타입 중심으로 유지합니다. 타입·입력을 경계에서 검증하고 변경 범위에 해당하는 실패·재실행·동시성 흐름을 확인합니다.
- 구현 단계에서는 관련 단위·계약·통합 테스트를 실행합니다. 공간 쿼리는 실제 PostGIS로 검증하고 핵심 지도·상세·비교 흐름은 브라우저에서 확인합니다. 문서는 경로·내부 링크·Mermaid와 코드·요구사항 일치를 확인합니다. 미실행 검증은 이유를 보고합니다.

## 데이터와 모델

- 민감한 설정, 외부 키, DB 자격 증명, 원본 데이터를 커밋하거나 로그에 남기지 않습니다. 원천 단위·버전·출처·관측 시점과 이용 가능 시점의 근거를 보존합니다. [데이터 출처 정책](docs/DATA_SOURCES.md#백테스트-적용-기준)
- 데이터 파이프라인 구현 전 Data Feasibility Gate를 확인합니다. 원천 Grain과 시점별 지역 매핑, 결합 카디널리티를 검증하며 미확인 매핑은 통합 집계·학습에서 격리합니다. Track A 가정형 결과와 Track B 실측 시점 검증을 구분합니다. [데이터 설계](docs/design/data-design.md) · [ML 평가 트랙](docs/design/ml-design.md#백테스트)
- 모델은 기준선, 시계열 분할, 라벨 중첩·누수 검사, 양방향 Ablation과 최종 홀드아웃으로 검증합니다. 최종 Holdout 전에 합격선과 필수 승인 범위를 정합니다. 모델 등록과 서비스 게시 승인을 구분하고 승인된 세부 범위만 노출합니다. [머신러닝 설계](docs/design/ml-design.md)

## Git과 결과 보고

- 시작할 때 브랜치와 기존 변경사항을 확인합니다. 사용자 작업을 보존하고 스테이징·커밋·푸시는 작업 요청이 있을 때만 수행합니다.
- 승인된 변경의 영향을 받는 코드·계약과 참조 문서를 함께 갱신합니다. 확정·제안·미결정과 실제 검증 증거를 구분합니다.
- 보고에는 변경 파일과 목적, 확정 사항과 제안, 발견한 충돌·미결정 사항, 실행한 검증과 미검증 항목을 포함합니다.
