# 조회 경로와 인덱스

[목차](README.md) · [테이블 명세](table-specification.md) · [DB 불변조건](validation-strategy.md)

**제약을 지키는 인덱스와 조회를 빠르게 하는 인덱스를 구분한다.** 아래는 물리 설계다. 현재 인덱스를 생성했거나 응답 시간을 실측한 결과가 아니다. V는 `dataset_version_id`, Q는 `period_id`다.

## 무결성에 필요한 키

1. 각 테이블의 PK와 명세의 U는 기본 B-tree다. 같은 열·순서·조건의 조회 인덱스를 다시 만들지 않는다. FK의 참조 대상은 PK 또는 비부분 UNIQUE로 두며, 자식 쪽 조회용 인덱스는 접근 경로를 보고 정한다.
2. 상업 네 Fact 각각에 `(V, source_record_key)`와 `(V, raw_region_code 또는 raw_district_code, Q, raw_industry_code, extra_dimension_key)` 두 유일 키가 필요하다. 전자는 같은 원본 행의 재적재, 후자는 다른 행 번호로 들어온 동일 관측을 막는다. 시점별 매핑 후의 충돌은 별도 적재 검증이다.
3. `transaction_region_mapping`의 `(V, sale_transaction_id) WHERE mapping_status = 'VERIFIED'`는 부분 UNIQUE다. 후보는 여러 건 가능하다. `region_id IS NULL`인 대상 없는 판정에도 V·거래별 별도 부분 UNIQUE를 둔다. 후보 재중복 키는 명세를 따른다. `industry_scope`는 SINGLE에 `(industry_id)`, ALL에 `(scope_type)` 부분 UNIQUE를 둔다.
4. 코드 매핑별 동일 원천·네임스페이스·매핑 버전·원천 코드의 확정 EXACT끼리만 유효기간 중첩을 금지한다. 아래는 지역의 **제약 표현**이다. 업종과 상권에는 각각 해당 원천 코드를 쓴다. 같은 방식으로 계층의 확정 관계는 버전·자식·관계 유형별 부모 충돌을 막는다.

```sql
EXCLUDE USING gist (
    data_source_id WITH =,
    code_namespace WITH =,
    dataset_version_id WITH =,
    raw_region_code WITH =,
    daterange(valid_from, valid_to, '[)') WITH &&
)
WHERE (mapping_status = 'VERIFIED' AND mapping_type = 'EXACT'
       AND valid_from IS NOT NULL)
```

스칼라 동등 비교의 `btree_gist` 사용 가능 여부는 마이그레이션 전에 확인한다. 불가하면 같은 키 쓰기를 직렬화하고 커밋 전 충돌을 다시 검사하는 대안을 검증한다. 시작일 불명은 PIT 부적격이다. 기간을 모르는 행을 제약에서 제외한 것만으로 유효하다고 보지 않는다. 후보·분할·다른 버전을 일괄 금지하지 않는다.

5. 게시 슬롯의 비어 있지 않은 정규 키에 다음 **부분 UNIQUE**를 적용한다. 동적 시각 비교를 조건에 쓰지 않는다. 미래 예약본을 활성 행으로 선등록하지 않는다.

```sql
CREATE UNIQUE INDEX uq_publication_active_scope
ON metadata.publication (publication_scope_code)
WHERE publication_status = 'PUBLISHED' AND ended_at IS NULL;
```

이 키는 활성본 **최대 한 개**만 보장한다. 유효 승인·자료 품질·실행 일치까지 보장하지 않는다. 첫 게시처럼 잠글 기존 행이 없어도 같은 범위의 쓰기를 직렬화한다. 충돌·중단 시 전체 전환을 롤백하고 기존 버전과 승인 상태를 다시 조회한다.

## 접근 패턴별 기본 설계

B-tree는 동등 조건을 앞에, 기간·정렬 조건을 뒤에 둔다. 분기 ID는 시간 순서를 보증하지 않는다. 대상 달력 분기를 period에서 구한 뒤 키로 제한하고 `start_date`로 정렬한다.

| 대상과 요청 | 인덱스 또는 재사용 키 | 이유 |
| --- | --- | --- |
| source_snapshot, 기준 시점의 완전본 후보 | B-tree (data_source_id, scope_key, completeness, available_at DESC) | 가용 후보 축소. 발행 순서·증거·동률은 별도 검사 |
| dataset_version, dataset_lineage | U(dataset_code, version), 산출본별 두 입력 U 재사용 | 게시본에서 입력·원천으로 역추적. 반대 방향은 정정 영향 조회량에 따라 추가 |
| sale_transaction, 유형·법정동별 기간 | B-tree (V, property_type_id, contract_date), (V, legal_region_id, contract_date) | 단일 버전의 관측 범위 제한. 행정동 검색은 매핑을 거친다. |
| transaction_region_mapping, 행정동별 확정 거래 | B-tree (V, region_id, sale_transaction_id) 중 VERIFIED | 확정 거래만 역조회. 거래→행정동은 부분 U 재사용 |
| 세 코드 매핑, 원천 코드의 당시 대상 | B-tree (data_source_id, code_namespace, 원천 코드, V, valid_from) | 코드·버전 한정 후 기간·상태 확인. GiST 배제 제약만으로 후보 조회를 대체하지 않는다. |
| region_boundary, commercial_district_boundary, 지도 범위 | 각각 GiST (geom) + 기존 U(V, 공간 ID) | 경계 버전과 Viewport로 후보를 좁히고 정확한 공간 조건을 재검사한다. |
| district_region_bridge, 상권의 행정동 후보 | B-tree (V, commercial_district_id, mapping_method) | 같은 Bridge 버전·방법만 선택한다. |
| residential_quarterly, 지역별 추이·동일 유형 비교 | U(V, region_id, property_type_id, Q) | 버전·행정동·유형 고정. 비교는 호환되는 동일 유형 최대 3개다. |
| admin_commercial_quarterly, district_commercial_quarterly | 각각 U(V, region_id, industry_id, Q), U(V, commercial_district_id, industry_id, Q) | 지도 선택 대상의 업종별 분기 이력. 상권과 행정동 ID를 섞지 않는다. |
| ml02_price_forecast, ml03_decline_forecast | 실행·공간·유형 또는 업종 범위·기준 분기·Horizon U | 활성 실행부터 좁혀 조회한다. 전체 결과에서 최신 행을 찾지 않는다. |
| model_approval, 정확한 범위의 최신 결정 | B-tree (model_version_id, task_code, property_type_id, horizon, decision_seq DESC) 또는 업종 범위용 대응 키 | 과제에 맞는 범위에서 철회까지 검사한다. APPROVED만 색인해 과거 승인을 되살리지 않는다. |
| publication, 현재 게시본 | 활성 부분 U 재사용 | 과거 이력은 필요 시 (publication_scope_code, effective_at DESC)를 별도 검토한다. |

## 구현 단계의 측정

원천 크기·분기별 편차를 반영한 데이터로 지도 전역/좁은 Viewport, 지역 상세·비교, 업종별 추이, 원천 재처리·계보, 철회 조회를 비교한다. `EXPLAIN (ANALYZE, BUFFERS)`로 추정/실행 행 수, 필터 손실, 버퍼 읽기, 정렬·임시 파일을 확인한다. 적재 시간·인덱스 크기·쓰기 비용도 기록한다. 공간 검색 조건의 좌표계를 맞추고 검색 대상 geom에 매번 변환 함수를 씌워 인덱스 경로를 잃지 않는지 확인한다.

전역 지도의 분기 우선 인덱스, 지역명 검색, BRIN·파티셔닝·Materialized View·공유 캐시·복제는 실측 이후 결정한다. 파티션 키와 기존 업무 유일성이 충돌하거나 철회 후 캐시를 즉시 차단할 수 없다면 도입하지 않는다. [보류 근거](../contracts/decision-register.md)
