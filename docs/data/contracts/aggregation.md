# Contract 07 — Aggregation

> **상태: ACCEPTED** — 2026-12-15 최종 승인. 정량 임계값과 물리 구현은 후속 검증.
>
> 1인 MVP 원칙: 정책 ID AGG-01~29는 기존 논의 추적용으로 유지하되 **CORE / EXTENSION / RELEASE**로 구현 시점을 분리하고, 첫 단계에는 최소 지표 정의만 사용한다.

## 1. Milestone 01 · CORE 안전 규칙

| 분류 | CORE 정책 |
| --- | --- |
| 가산성 | 거래량·금액 등 비중복 additive만 합산; 인구·점포(시점 Stock)는 기간 합산 금지; 중위값·비율·확률은 non-additive |
| Grain | 거래→행정동×분기×아파트, 상업은 **행정동/개별 상권 각각 ×분기×한식/미용실/커피-음료 업종별**로 독립 집계 |
| 가격 | 개별 유효 거래의 `price_per_sqm_krw=transaction_price_krw / exclusive_area_sqm`, 지역 대표가격은 그 **중위값**. 거래 구성/표본 수 동반 표시 |
| 비율 | 분모 모집단과 분자 범위가 같을 때만 계산; 여러 지역의 비율을 단순 평균하지 않고 분자·분모 재계산 |
| 결측 | 매출 미관측은 NULL/UNKNOWN, 임의의 0 금지. 기준 분기·분모가 없거나 0이면 증감률 NULL 및 reason code |
| 공간 | 중첩 상권 간 거래·매출을 서울 총량으로 합산하지 않음. 공식 행정동 상업 Fact 우선 |
| 기간 | 부분 분기와 완료 분기의 일반 QoQ/YoY 비교 금지. 원천 월·분기 관측 형태 보존 |
| Feature | 실제 달력 분기 기준 Lag/Rolling, PIT의 당시 가용 버전만 포함. 결측 분기 앞당기기 금지, 미래 포함 centered rolling 금지 |
| 검증 | 핵심 키·Grain 유일성, Join 팬아웃, 유효 거래·매출 합계(대상 범위 동일), 누락/표본 수와 기본 출처·버전 기록 |
| UI | 실거래 공개 허용 시 저표본 중위가격도 표시하되 `표본 부족 (N건)` 경고. 최근 4분기의 **원거래 풀링 중위값**을 보조 표기할 수 있으나 지도 본 색상 지표와 혼합 금지 |

비율(소수 저장)의 기본 공식: `growth_rate=(current-base)/base`, 단 `base == 0` 또는 결측이면 NULL. 표시용 퍼센트와 원래 decimal ratio를 분리한다. 0건 거래의 거래량은 원천 커버리지 확인 시 0일 수 있지만 **가격 통계는 NULL**이다. 관측 가능한 0과 미관측은 별개다.

### MVP 주거 지표

| metric_code | source → target grain | method | formula/constraint | null policy |
| --- | --- | --- | --- | --- |
| `transaction_count` | 유효 매매 계약 → 행정동×분기×아파트 | COUNT | 검증된 거래 ID/상태·기간·행정동; 정정/취소 PIT 적용 | 대상 범위 미확보시 UNKNOWN |
| `total_transaction_price_krw` | 동일 | SUM | 유효 거래금액 KRW 합계; 팬아웃 0 | 범위 미확보시 NULL |
| `median_price_per_sqm_krw` | 동일 | MEDIAN | 거래별 KRW/㎡의 중위; 전용면적 >0 | 표본 0/부적격 시 NULL |
| `transaction_count_yoy_growth_rate` | 행정동×분기×아파트 | CUSTOM | (당기-전년동기)/전년동기 | 분모 0·기간 미완성→NULL |
| `median_price_per_sqm_yoy_growth_rate` | 동일 | CUSTOM | 지표 정의·기간·표본 호환 시 계산 | 분모 0·저품질→NULL 또는 경고 |

중위가격은 **지역 자체의 순수 가격지수와 동치가 아니다**. 거래 면적/연식/단지 구성이 바뀌면 가격 변화율이 달라질 수 있다. ML-02 초기 타깃은 중위 ㎡당 가격 변동률 후보를 유지하고 구성 보정 지수는 후속 비교한다.

### MVP 상업 지표 — **업종 개별 지표만**

| metric_code | source grain | rule |
| --- | --- | --- |
| `estimated_sales_krw` | 행정동 또는 상권×분기×업종 | 공급처 제공 추정매출 원값. 업종별 관측값 보존. 결측 0 대체 금지 |
| `store_count` | 동일 | 원천 점포 정의를 보존한 분기 관측값. 분기간 합산 금지 |
| `opening_store_count` / `closing_store_count` | 동일 | 원천 제공 건수. 공식 기준에 맞춰 사용 |
| `opening_rate` / `closure_rate` | 동일 | 원천 제공 백분율은 소수로 표준화. 범위 호환 시 분자·분모 기반 재집계; 원천값 유지 |
| `sales_yoy_growth_rate` / `store_yoy_growth_rate` | 동일 | 동일 업종·공간·기간·정의로 비교; 결측·기준 0이면 NULL |

**금지(M01):** 3개 업종 추정매출을 통합 매출로 제공, 관측 업종만 합산해 전체 매출로 표시, 업종 통합 점포당 매출, 복수 업종/상권의 결측 보정 합산. **점포당 매출(단일 업종 포함)**도 모집단 적합성 근거가 없어 M01 필수 지표에서 제외한다.

서울시 상권분석서비스 검증에 따르면 `SIMILR_INDUTY_STOR_CO`는 전체 점포 수, `STOR_CO`는 일반 점포 수, `FRC_STOR_CO`는 프랜차이즈 점포 수로 기록되어 있다. 공식 개업률/폐업률의 분모는 전체 점포 수, 분자는 해당 분기의 신고 개업/폐업 점포 수(제공기관 정의)이다. 분모 0이면 재계산 결과 NULL; **원천 제공률은 별도로 보존**. 원천 반올림·절사 차이는 미해결. [근거](../commercial-evidence.md), [컬럼 사전](../data-dictionary.md).

## 2. 경량 Metric Definition

M01 필수는 **7개 필드**만: `metric_code`, `metric_version`, `grain`, `unit`, `method`, `formula`(필요시 분자/분모 포함), `null_policy`.

```yaml
metric_code: median_price_per_sqm_krw
metric_version: "1.0"
grain: region_quarter_property_type
unit: KRW_PER_SQM
method: MEDIAN
formula: median(transaction_price_krw / exclusive_area_sqm)
null_policy: NULL_IF_NO_VALID_TRANSACTIONS
```

관리 방법은 버전 관리되는 설정/문서부터 시작한다. **M01에 별도의 Metric Store DB, 관리자 API/UI 또는 18개 필수 필드를 도입하지 않는다.** 표본 수/집계상태는 Mart, 실행 ID/원천 버전·수집/검증 결과는 기존 Manifest에 유지할 수 있다. 구체 저장 구조는 TASK-004에서 선택한다.

## 3. 표본 부족과 커버리지

- 시범 구간 `0건 / 1~4건 / 5~19건 / 20건 이상`은 **확정 임계값 아님**. 0건이면 가격 NULL; 나머지는 원천 공개 조건이 허용하면 값+N건 및 품질 표시. `LOW_SAMPLE`과 모델 학습/예측 대상 적격성은 별도 판정.
- 최근 4분기 보조 값은 **개별 거래를 모아 재계산한 중위값**. 4개 분기 중위값의 평균은 원거래 중위값이 아니다. 라벨에 기간과 표본 수 명시.
- 매출 미관측 업종과 부분 분기의 공개/모델 적격성은 계약 08·10·12의 후속 결정. `VALID/LOW_SAMPLE/PARTIAL/SUPPRESSED/INVALID/UNAVAILABLE`는 논리 상태 후보로서 M01에 모든 상태 DB 열 생성 의무 없음.

## 4. ML-03 초기 라벨과 단계별 확장

초기 **연구용** 자체 쇠퇴 라벨은 명목 추정매출 YoY ≤ -10%, 원천 정의에 따른 점포 수 YoY ≤ -5%, 폐업점포 수 > 개업점포 수 중 **2개 이상**이라는 후보를 사용한다. 마이너스 성장 임계값은 **EDA/클래스 분포와 공식 지표 비교 후 최종 결정**, 미관측 매출을 비쇠퇴(0)로 처리하지 않는다. 서울시 공식 상권변화지표는 업종 차원이 없으므로 자체 업종별 Label로 직접 변환하지 않는다. DEC-19: 기본 지도학습은 세 신호 모두 평가 가능한 표본만 사용하며 부분 관측은 별도 민감도 실험으로 제한한다. [Contract 10](contracts-08-12.md#10-feature).

| 우선순위 | 구현 내용 |
| --- | --- |
| CORE · M01 | 위 기본 가격/거래·3개 업종 개별 상권 지표, 근거 있는 개폐업률, PIT Lag/Rolling, 기본 표본·집계 검증 |
| EXTENSION · M02 | 오피스텔·연립/다세대/전월세, 인구/시설/거시, 거래 구성 보정 지수, 필요 시 명목 vs CPI 보정 *추가 실험*, 점포당 매출 분모 검증 후 재논의 |
| RELEASE · M03 | 33개 기능/데이터·모델 승인 커버리지, 공개 적격성, 상세 품질·정합성 검증 |
| DEFERRED · v1.0 이후 | 정당성이 검증되지 않은 복수 업종 통합 매출·가치/수익률 등 고급 분석 |

기존 논의의 AGG-01~29는 삭제하지 않고 **이 문서의 CORE 규칙을 우선 적용**한다. 확장 정책을 빠뜨린 것이 아니라 구현 시점을 조정한 것이다. [미결정 등록부](decision-register.md)와 [ML 설계](../../design/ml-design.md)를 함께 확인한다.
