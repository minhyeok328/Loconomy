# 데이터를 결합하기 전에 확인할 두 가지

## 한 행의 단위 (Grain)

아파트 매매 한 건에 건물 후보 세 개를 바로 연결하면 같은 거래가 세 번 집계됩니다. 거래와 후보 관계를 따로 저장하고, 해당 시점의 행정동이 확인된 거래만 지역·분기·유형별로 집계합니다. [원천별 단위](../data/contracts/contracts-01-06.md#02-grain) · [집계 규칙](../data/contracts/aggregation.md) · [테이블 명세](../data/schema/table-specification.md)

## 기준 시점 (PIT)

1분기 매출을 5월 10일에 공개했다면 4월 1일자 예측에는 사용할 수 없습니다. 이후 정정한 값도 마찬가지입니다. 당시 공개된 버전을 입증할 수 없으면 공개 지연을 가정한 연구와 실제 시점 검증을 구분합니다. [공개 시점 근거](../DATA_SOURCES.md#백테스트-적용-기준) · [시간 계약](../data/contracts/contracts-01-06.md#04-temporal)
