# 기술 스택

| 영역 | 채택한 기술과 용도 |
| --- | --- |
| 웹 | Next.js App Router와 React로 지도 화면을 구성합니다. TypeScript strict로 선택한 지역과 응답 데이터의 타입을 검사합니다. |
| 지도 | MapLibre GL JS로 OpenFreeMap Bright 위에 지명과 선택 마커를 표시합니다. [첫 화면 설정](ui-ux-design.md#확정한-지도-화면) |
| API | FastAPI와 Pydantic으로 요청과 응답을 검증하고 [OpenAPI](api/openapi.json)로 웹과 계약을 공유합니다. |
| 저장 | PostgreSQL과 PostGIS에서 거래·상권 자료와 공간 관계를 함께 조회합니다. SQLAlchemy로 DB에 접근하고 Alembic으로 스키마 변경 순서를 관리합니다. |
| 데이터·연구 | Python으로 원천을 정제하고 Parquet으로 분석 입력을 보존합니다. scikit-learn으로 기준선을 비교하고 MLflow로 실험 조건과 결과를 추적합니다. |
| 개발 환경 | Docker Compose로 DB·API·웹·MLflow를 함께 실행합니다. pnpm과 uv의 잠금 파일로 의존성 버전을 맞춥니다. |

[실행과 테스트](../architecture/local-development.md) · [선택 근거](../architecture/decision-log.md)
