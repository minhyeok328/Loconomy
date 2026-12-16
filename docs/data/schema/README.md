# TASK-004 · PostgreSQL/PostGIS 물리 설계

**설계 승인 · 2026-12-16 · [Issue #5](https://github.com/minhyeok328/Loconomy/issues/5)**

한 거래가 건물 후보 수만큼 집계되거나 과거 분기에 나중 정정된 수치가 들어가지 않게 한다. 원천 관측, 집계에 선택한 버전, 사용자에게 게시한 버전을 서로 다른 키로 추적한다. 이 문서는 구현 기준이다. 데이터베이스 생성, 마이그레이션, ETL·API 구현, 모델 승인이나 운영 검증 결과가 아니다.

| 확인할 내용 | 명세 |
| --- | --- |
| 저장 위치, 개체 간 관계와 선택적 FK | [물리 ERD](physical-erd.md) |
| 테이블별 Grain, 자료형, PK·FK, 업무 키와 제약 | [테이블 명세](table-specification.md) |
| PIT·지도·상세·비교·게시 조회와 인덱스 근거 | [인덱스 전략](indexing-strategy.md) |
| DB·적재·게시 책임, 반례와 기대 결과 | [검수표](validation-strategy.md) |
| ERD-DEC-01~32, 실측이 필요한 항목과 결정 시점 | [결정 등록부](decision-register.md) |

## 구현 순서

**첫 적재는 첫 Vertical Slice 전체가 아니다.** 아래 구분은 의존 순서다. 조건부 구조는 필요한 원천과 검증 근거가 있을 때만 추가한다.

| 단계 | 범위 | 완료 기준 |
| --- | --- | --- |
| A · 첫 적재 필수 | metadata의 원천·스냅샷·실행·버전·계보·품질, core의 공통 차원과 해당 원천의 매매·상업 Fact, 경계·코드·거래 매핑 | 각 소스 적재 시 해당 구조만 사용한다. 비공개 상태에서 원천과 범위, 입력 버전, 행별 출처, 중복·누락·후보 및 재처리를 설명할 수 있어야 한다. |
| B · M01 내 후속 | 분기별 Mart 3개와 읽기 View, ML-01·03, 승인·게시·철회 통제, 이어서 ML-02 최소 범위 | 첫 수직 기능은 서울 아파트 매매와 한식음식점·미용실·커피-음료 각각, 행정동·상권 지도와 상세를 연결한다. 예측은 검증·승인 범위에서만 제공한다. |
| B · 조건부 | 공식 상권변화지표, 상권↔행정동 Bridge, 검증된 물건 식별·좌표, 최소 인구·거시·입지 입력 및 필요한 서빙 문맥 | 시점·식별·품질을 검증한 범위만 사용한다. 미확인 값은 확정 관계나 필수 학습값으로 만들지 않는다. |
| C · 이후 확장 | 오피스텔·연립/다세대, 전월세, 추가 업종·시설, 조사 임대료·공실률, AN-01, 세대 식별 등 | 검증한 Grain별로 추가한다. M01에 빈 테이블을 미리 만들지 않는다. |

[Milestone](../../planning/mvp-scope.md)과 [기능 요구사항](../../planning/functional-requirements.md)의 R-06은 M01 최초·M03 범위 완료다. 부분 게시로 [v1.0 검수 기준](../../planning/acceptance-criteria.md)의 33개 기능이나 필수 승인 범위를 줄이지 않는다.

## 검토 근거

- [계약 01~06](../contracts/contracts-01-06.md): 식별·Grain·단위·시간·공간·결합. [07](../contracts/aggregation.md): 표본과 분모. [08~12](../contracts/contracts-08-12.md): 결측·버전·Feature·예측·게시. 물리 설계로 이 계약을 완화하지 않는다.
- [타당성 보고서](../data-feasibility-report.md)의 18건→304행 사례 때문에 원거래 키를 집계 기준으로 삼는다. [상업 검증](../commercial-evidence.md)과 [원천 사전](../data-dictionary.md)에 맞춰 점포의 모집단과 제공률을 보존한다.
- [공간·인구 검증](../spatial-population-evidence.md)과 [주거·시설·거시 검증](../residential-facilities-macro-evidence.md)은 후보·경계·월 자료의 검증 범위를 정한다. 원천 Gate는 여전히 **PARTIALLY_VERIFIED**다.
- 상위 기준: [데이터 설계](../../design/data-design.md) · [ML 설계](../../design/ml-design.md) · [아키텍처 결정](../../architecture/decision-log.md#adr-018).
