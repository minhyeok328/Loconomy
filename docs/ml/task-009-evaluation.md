# TASK-009 · M01 모델 평가 경로 (합성 검증)

[Issue #10](https://github.com/minhyeok328/Loconomy/issues/10) · [ML 설계](../design/ml-design.md) · [Data Contract 10/11](../data/contracts/contracts-08-12.md#10-feature) · [TASK-008 원천 검증](../data/task-008-m01-evidence.md)

**이 문서는 합성 평가 경로만 다룬다.** 실제 Track A 탐색은 [EDA 종합](task-009-eda-summary.md)과 [실험별 재현 기록](task-009-research.md)에서 확인한다. TASK-008은 관측 Fact를 실제 적재했지만, 같은 공간·당시 가용 시점을 함께 입증한 역사 Mart를 만들지 못했다. 제한된 2026 표본이나 현재 주소를 당시 검증된 Track B 정답 또는 피처로 간주하지 않는다. CLI는 합성 자료만 생성하며 실제 데이터 경로, 모델 등록·게시, 최종 Holdout 옵션을 받지 않는다.

| 모델 | 합성 기준선과 비교 | 평가 단위 |
| --- | --- | --- |
| ML-01 아파트 매매가 추정 | 유사 거래 기준(합성 입력), 선형 회귀, Gradient Boosting | 개별 계약, KRW; MAE, RMSE, MAPE, R², ±20% 내 비율은 진단 지표 |
| ML-02 아파트 가격 전망 | 직전 가격 유지, 전년 동기 기준(합성 입력), 선형 회귀, Gradient Boosting | 행정동·기준 분기 × 목표 1~4분기; 기준 대비 직접 누적 변동률, MAE·RMSE·방향 |
| ML-03 업종별 쇠퇴 | 현재 상태 유지, 균형 가중 로지스틱, Gradient Boosting | 개별 상권 × 한식·미용실·커피·음료 × 목표 1~4분기; 평균 정밀도(AP, PR-AUC 요약), Recall 등, Brier·확률 보정 구간 |

한국 분기 경계를 UTC로 변환해 검사하고 기준 분기와 발행시각을 구분한다. 같은 분기의 지역을 한 Fold에 묶고, 목표 중첩·라벨 가용성을 검사해 최종 검증 구간은 열지 않는다. 훈련 창에서만 결측 대체·스케일러를 적합한다. Track B는 관측 종료, 당시 출처 버전의 가용 시각과 공간 매핑 증거를 요구한다. Track A는 가정 가용성을 별도로 취급한다. 늦은 타 시장 피처는 제외하고 알아볼 수 없는 선택 피처 수를 보고한다.

교차 실험의 두 트리는 관측 키·Fold·파라미터가 동일하다. 달라지는 것은 타 시장 피처의 포함 여부뿐이다. 보고서는 두 평가 관측 키의 체크섬과 건수를 남긴다. ML-03 기본 라벨은 3신호 모두 관측된 경우에만 유지한다. 두 신호 관측으로 판정 가능한 경우도 별도 민감도 값일 뿐 학습에 넣지 않는다. 소표본·한 클래스 구간에는 점수를 계산하지 않는다. 코드의 분류 컷오프·샘플 하한은 합성 smoke 전용이지 제품 승인 기준이 아니다. 지역별 분포는 기록하지만 독립 공간 검증과 예측 구간은 아직 입증하지 않았다.

## 실행

~~~bash
uv sync --locked --all-packages
uv run --locked pytest ml/tests -q
uv run --locked loconomy-ml --synthetic --track B --model ML-02 --scope APARTMENT --horizon 4 --out artifacts/task-009-smoke
~~~

실험 기록은 별도 tracking 환경을 쓴다. 동일 출력 파일은 덮어쓰지 않는다. A/B는 SQLite의 별도 실험에 저장하며 로컬 집계만 남긴다. 네트워크 추적 서버·Registry·원본 업로드 경로는 없다.

~~~bash
UV_PROJECT_ENVIRONMENT=.venv-tracking uv sync --locked --no-default-groups --group tracking --package loconomy-ml
UV_PROJECT_ENVIRONMENT=.venv-tracking uv run --locked --no-default-groups --group tracking --package loconomy-ml loconomy-ml --synthetic --track A --model ML-01 --scope APARTMENT --horizon 0 --out artifacts/task-009-mlflow --mlflow
~~~

## 실제 검증 전 필요한 근거와 결정

- 실제 Feature Snapshot: Track A 출처별 지연 가정, Track B 당시 원본 및 시점별 도형·코드, 유사 거래/전년 동기 입력의 실제 생성 경로와 PIT 점검.
- ML-03: 2/3 사건 후보의 최종 감소율, 모집단과 공식 지표 비교, 불균형·완전 관측 선택 편향 검토. 이 CLI는 실제 신호를 계산하지 않는다. 별도 [실데이터 연구](task-009-persistence.md)에서 잠정 임계를 적용했지만, 제품 라벨로 승인한 것은 아니다.
- 80%는 모델 공통 합격 기준이 아니다. 기준선·개발 검증 후 모델별 기준·표본·지역 안정성·불확실성과 필수 승인 범위를 최종 Holdout 전에 확정한다. 이 합성 경로에는 실제 성능, 예측, 모델 승인·게시 결과가 없다.
