# DB 불변조건

- 같은 입력 묶음을 다시 적재해도 행 수와 금액이 달라지지 않습니다. [M01 재적재 테스트](../../../tests/integration/test_m01_postgis.py)
- 조회에는 해당 범위의 활성 버전만 사용합니다. [관측 지표 테스트](../../../tests/integration/test_observation_postgis.py)
- 게시를 철회한 자료는 검색 결과에 노출하지 않습니다. [지역 검색](../../../tests/integration/test_region_postgis.py)

테이블별 키와 제약은 [테이블 명세](table-specification.md)를 따릅니다.
