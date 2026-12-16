# TASK-003 — Data Contract 결정 현황

> 기준일: 2026-12-15 · Project Phase 04 상세 설계 · **논리 계약**, 물리 DDL/ETL 구현 완료를 뜻하지 않음.

Loconomy는 **서울의 주거·상업 시장을 각 원천 Grain 그대로 보존하고, 검증된 시간·공간·식별 관계에 한해 결합**한다. 확정된 계약과 미결 세부 구현을 구분한다.

## 계약별 상태

| No. | 계약 | 결정 상태 | 상세 |
| --- | --- | --- | --- |
| 01 | Entity Identity | ACCEPTED | [01~06](contracts-01-06.md#01-entity-identity) |
| 02 | Grain | ACCEPTED | [01~06](contracts-01-06.md#02-grain) |
| 03 | Data Type & Unit | ACCEPTED | [01~06](contracts-01-06.md#03-data-type--unit) |
| 04 | Temporal | ACCEPTED | [01~06](contracts-01-06.md#04-temporal) |
| 05 | Spatial | ACCEPTED | [01~06](contracts-01-06.md#05-spatial) |
| 06 | Join | ACCEPTED | [01~06](contracts-01-06.md#06-join) |
| 07 | Aggregation | ACCEPTED | [07](aggregation.md) |
| 08 | Missing Data | ACCEPTED | [08~12](contracts-08-12.md#08-missing-data) |
| 09 | Version & Lineage | ACCEPTED | [08~12](contracts-08-12.md#09-version--lineage) |
| 10 | Feature | ACCEPTED | [08~12](contracts-08-12.md#10-feature) |
| 11 | Prediction | ACCEPTED | [08~12](contracts-08-12.md#11-prediction) |
| 12 | Publication | ACCEPTED | [08~12](contracts-08-12.md#12-publication) |

**01~12 논리 계약 승인 완료.** 실제 데이터·모델 검증 및 물리 구현과 구분한다. DEC-18~20은 [결정 등록부](decision-register.md)에 기록한다.

## 결정 상태 vs 구현 우선순위

| 종류 | 값 | 의미 |
| --- | --- | --- |
| 결정 상태 | `ACCEPTED` / `PROPOSED` / `TBD` / `DEFERRED` / `BLOCKED` | 정책 승인, 검토, 증거 대기 또는 제약 |
| 이 문서의 계약 진행 상태 | `NOT_STARTED` | 아직 해당 계약 논의를 시작하지 않음 |
| 구현 우선순위 | `CORE` | Milestone 01 · v0.1 Vertical Slice에 필요한 최소 구현 |
| 구현 우선순위 | `EXTENSION` | Milestone 02 · v0.5 확장 |
| 구현 우선순위 | `RELEASE` | Milestone 03 · v1.0 품질/기능 게이트 |
| 구현 우선순위 | `DEFERRED` | v1.0 이후 검토 |

결정이 ACCEPTED여도 모든 메타데이터를 첫날부터 테이블·서비스·설정 API로 구현하지 않는다. **KISS/YAGNI·기존 Manifest 재사용**을 적용하지만 식별/Grain/분모/시간 누수/데이터 버전/재현성 같은 무결성 조건은 CORE에서 제외하지 않는다.

## Milestone 01 적용 범위

- 서울 전체 지도와 **아파트 매매**, **한식음식점·미용실·커피-음료 3개 업종**의 독립 집계.
- 주거: 유효 거래량, 거래금액, 개별 거래 ㎡당 가격의 중위값, 표본 수, QoQ/YoY(조건 충족 시).
- 상업: **업종별** 추정매출·점포 수·개폐업 수/제공률·변화. 결측 매출을 0으로 치환하지 않으며 복수 업종 통합 매출/점포당 매출은 계산하지 않는다.
- Core 결합: 검증된 행정동×분기 공통 Grain, PIT 기반 Lag/Rolling, 모델별 최소 Feature 및 품질 검사. 개별 상권은 독립 Grain으로 보존한다.
- 비교 제한: 저표본 관측 가격은 법적/원천 제한이 없다면 N건 경고와 함께 표시하고 4분기 풀링 통계를 보조로 제공할 수 있다. 예측/지도 색상에 서로 다른 기간 지표를 섞지 않는다.
- 첫 Vertical Slice ML-01/03 우선, M01 전체 ML-02 최소 구현 포함; R-06 범위 완료 M03.
- 모델·소스 품질은 아직 합격 판정된 것이 아니다. v0.x Preview와 v1.0 승인 게이트, Track A/B의 구분은 기존 [검수 기준](../../planning/acceptance-criteria.md) 및 [ML 설계](../../design/ml-design.md)를 따른다.

## 문서 사용법과 참조 우선순위

1. [계약 01~06](contracts-01-06.md) — 이미 승인된 불변 조건과 미정 물리 결정.
2. [계약 07](aggregation.md) — Core/Extension을 분리한 지표·집계 정책.
3. [계약 08~12](contracts-08-12.md) — 결측·계보·Feature·Prediction·Publication.
4. [미결정·근거 등록부](decision-register.md) — `status`, `decision_due`, `required_evidence`; 실제 증거가 있을 때만 상태 변경.
5. [원천 데이터 사전](../data-dictionary.md), [상업 검증 근거](../commercial-evidence.md), [타당성 보고서](../data-feasibility-report.md) — 실측/공식 문서 근거. 이 계약은 원천 스키마 자체를 변경하지 않는다.
6. [데이터 설계](../../design/data-design.md), [의사결정 기록](../../architecture/decision-log.md), [마일스톤](../../planning/mvp-scope.md) — 기존 상위 결정. 모순이 발견되면 해당 문서와 본 계약을 함께 조정한다.

TASK-002 원천 검증의 Gate는 `PARTIALLY_VERIFIED`이며, 공식 과거 버전, 주소·건축물 정밀 연결, 일부 좌표/경계, 이용 조건 등은 아직 완전 검증되지 않았다. 승인한 논리 계약을 구체화한 [TASK-004 물리 설계](../schema/README.md)와 [실측 미결정 항목](../schema/decision-register.md)을 함께 확인한다.
