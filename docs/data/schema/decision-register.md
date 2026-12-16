# TASK-004 설계 결정과 남은 근거

[물리 설계 목차](README.md) · [논리 계약 미결정 등록부](../contracts/decision-register.md) · [검수표](validation-strategy.md)

## 승인 결정

2026-12-16 기준 아래 32건은 모두 **ACCEPTED**다. 선택 기호는 당시 대안의 번호다. ERD-DEC는 물리 설계 번호로, 논리 계약 DEC-18~20이나 아키텍처 ADR 번호와 별개다.

| ID | 단계 | 선택 | 결정 |
| --- | --- | --- | --- |
| ERD-DEC-01 | ERD-01 | B | PostgreSQL 한 DB를 core·analytics·features·predictions·metadata로 구분 |
| ERD-DEC-02 | ERD-01 | A | Raw·Processed·학습 Snapshot은 파일, 조회 데이터와 추적 정보는 DB |
| ERD-DEC-03 | ERD-01 | A | M01 중심 명세, 이후 범위는 확장 관계만 정의 |
| ERD-DEC-04 | ERD-02 | A | 내부 BIGINT 식별자와 원천 코드 분리, 실행 ID는 UUID |
| ERD-DEC-05 | ERD-02 | A | 고정 분류는 TEXT + CHECK |
| ERD-DEC-06 | ERD-02 | A | 공통 기간 차원과 개별 이벤트 DATE를 병행 |
| ERD-DEC-07 | ERD-03 | A | 매매는 유형 통합 Fact, 임대차는 별도 |
| ERD-DEC-08 | ERD-03 | B | 거래 정정·취소를 관측 버전으로 보존 |
| ERD-DEC-09 | ERD-03 | A | 필지·단지·건축물·세대·계약은 독립 개체 |
| ERD-DEC-10 | ERD-04 | A | 행정동과 개별 상권 Fact 분리 |
| ERD-DEC-11 | ERD-04 | A | 매출과 점포는 독립 적재 후 검증된 키로 결합 |
| ERD-DEC-12 | ERD-04 | C | 핵심 수치 컬럼 우선, 세부 차원은 필요할 때 확장 |
| ERD-DEC-13 | ERD-05 | 유지 | EPSG:4326 저장, 5179 또는 검증한 Geography로 거리·면적 연산 |
| ERD-DEC-14 | ERD-05 | B | 공간 개체와 경계 버전 분리 |
| ERD-DEC-15 | ERD-05 | B | 원천 코드와 후보 매핑 이력 분리 |
| ERD-DEC-16 | ERD-05 | B | 상권과 행정동 간 N:M Bridge |
| ERD-DEC-17 | ERD-05 | B | 거래와 행정동 매핑을 Fact 밖에서 버전 관리 |
| ERD-DEC-18 | ERD-06 | C | 물리 분기 집계 + 일반 View, Materialized View는 병목 입증 후 |
| ERD-DEC-19 | ERD-06 | C | 주요 파생값 사전 계산, 지표별 상태만 제한된 JSONB |
| ERD-DEC-20 | ERD-06 | C | 학습 Snapshot은 Parquet, DB는 필요한 서빙 입력만 |
| ERD-DEC-21 | ERD-06 | B | 예측 생성·모델 승인·게시 이력 분리 |
| ERD-DEC-22 | ERD-07 | B | 중앙 Dataset Version으로 결과 식별 |
| ERD-DEC-23 | ERD-07 | B | 핵심 계보는 관계형 DB, 상세는 Manifest |
| ERD-DEC-24 | ERD-07 | B | MLflow 실험·Artifact와 운영 메타데이터의 역할 분리 |
| ERD-DEC-25 | ERD-07 | B | 모델과 적용 범위·Horizon별 독립 승인 이력 |
| ERD-DEC-26 | ERD-07 | B | 명시적인 게시 버전 선택, 단순 최신값 금지 |
| ERD-DEC-27 | ERD-08 | C | DB 제약 + ETL 검증 + 게시 Gate |
| ERD-DEC-28 | ERD-08 | B | 참조 삭제 RESTRICT 기본, 핵심 관측과 결과는 새 버전 |
| ERD-DEC-29 | ERD-08 | B | 시점·매핑 유형에 따른 유일성과 기간 충돌 제어 |
| ERD-DEC-30 | ERD-08 | B | 조회 경로별 선택적 B-tree·GiST |
| ERD-DEC-31 | ERD-08 | A | 일반 테이블로 시작, 실측 후 최적화 |
| ERD-DEC-32 | ERD-08 | B | 검증된 적재 단위별 트랜잭션과 별도의 원자적 게시 전환 |

## 승인 시 추가한 적용 조건

- **08·11·22·23**: 자료를 보존하는 것과 집계에 넣는 것은 다르다. 원천별 동일 수집 범위에서 기준 시점에 적격인 완전본 한 개만 쓴다. 부분본은 자동 대체하지 않는다. 누락만으로 거래 취소를 만들지 않는다. 매출과 점포는 각각 원천 관측 키와 결합 키의 유일성을 확인한다.
- **21·25·26·32**: 게시 범위당 활성본은 최대 하나다. 예측 실행과 승인에서 모델 버전·과제·유형 또는 업종 범위·Horizon이 정확히 일치해야 한다. 신규 검증 실패는 기존 **유효** 게시본만 유지할 근거다. 철회는 기존 게시 이력보다 우선하며 캐시에서도 즉시 차단한다.
- **03**: 첫 적재부터 출처와 버전·계보를 추적한다. 모델 승인·철회는 M01 안에서 게시 기능에 앞서 구현할 책임이지 원천 적재의 선행 조건이 아니다.

GRN-TBD-01(물리 Grain·Mart), JON-TBD-03(시점·Bridge)은 [테이블 명세](table-specification.md)로 **설계**를 결정했다. 실측 키, 허용률과 성능은 별도다. AGG-TBD-08의 7개 필드는 버전 관리 설정으로 두며 별도 Metric Store를 만들지 않는다. [ADR-006](../../architecture/decision-log.md#adr-006)의 잠금 구현·파일 보존 정책 전체를 승인한 것은 아니다.

## 후속 결정

기존 계약의 실측 항목은 원 등록부에서 추적한다. 아래는 이번 명세가 의존하는 근거와 결정 시점이다. TBD는 실측 대기, BLOCKED는 식별 근거 부족, DEFERRED는 도입 보류다.

| ID | 항목 | status | decision_due | required_evidence |
| --- | --- | --- | --- | --- |
| S01 | NUMERIC 정밀도·소수 자릿수, 원천 음수 예외 | TBD | Phase 06 적재 전 | 최댓값·소수 분포, 단위 환산 오차, 공급자 정정 규정 |
| S02 | 거래 영구 키 및 정정·해제 연결 | TBD | Phase 06 | 공식 ID, 명시적 취소·정정 이력과 연속 완전본 대조 |
| S03 | 원천별 추가 차원·수집 범위·완전성·버전 순서 | TBD | Phase 06 소스 승인 전 | 연도별 헤더와 코드북, 페이지·건수 대조, 배포 순서와 중복 검사 |
| S04 | 과거 행정동·주소·코드와 경계 | TBD | Phase 06 | 변경 고시와 해당 버전, 미연결 5개 코드의 시점별 관계 |
| S05 | Geometry 복구 허용 오차 | TBD | Phase 06~07 | 타입·면적·위상 차이와 지역별 배제율 |
| S06 | 거래와 개별 건축물 확정 연결 | BLOCKED | Phase 06 재검토 | 단지와 구분되는 공식 건축물 키, 정확도·좌표·이용 조건 |
| S07 | 상권 주거 Feature 배분 | TBD | Phase 06~07 | 위치 수준별 포함·면적·인구 방식 비교, 총량 및 편향 |
| S08 | 자료 품질·매칭률·저표본 기준 | TBD | Phase 06~07 적용 전 | 지역·업종·분기별 결측·표본과 공개 조건, 분모·반올림 검증 |
| S09 | Track A 지연, Track B 과거 원본 충분성 | TBD | Phase 06~07 | 버전별 당시 공개·확보 증거, 날짜만 있는 경우의 경계, 시간별 재현률 |
| S10 | ML-03 라벨·Feature 적격성 | TBD | Phase 07 최종 Holdout 전 | 클래스 분포, 완전·부분 관측 선택 편향, 시간순 Fold 평가 |
| S11 | 모델별 승인 기준·필수 범위 | TBD | Phase 07 최종 Holdout 전 | 기준선, Track B 표본·검증 성능·보정과 오너 결정. 최종 Holdout은 판정용 |
| S12 | 보존 기간·복구 정책 | TBD | Phase 05~06 | 이용 조건, 저장 비용, 재현 의무·복원 실험 |
| S13 | 파티셔닝·BRIN | DEFERRED | 적재·조회 실측 후 | 규모·물리 정렬과 스캔 비용, 파티션 키와 유일성 호환 |
| S14 | Materialized View·공유 캐시 | DEFERRED | 조회 실측 후 | 반복 쿼리 비용, 새로고침·철회 정합성, 지연·메모리 |
| S15 | 잠금 방식·재시도·정리 | TBD | 구현 전 | 동시 백필·게시·철회, 프로세스 중단 및 복구 검증 |
