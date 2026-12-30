# 미결정 사항

같은 질문에 붙은 계약·스키마 ID는 한 행에 모았습니다. 승인된 규칙은 [계약](README.md), [테이블 명세](../schema/table-specification.md), [ADR](../../architecture/decision-log.md)에 반영하고 여기서는 제외합니다.

| ID | 결정할 사항 | 상태 | 결정 시점 | 필요한 근거 |
| --- | --- | --- | --- | --- |
| ID-TBD-01 · S06 | 거래와 개별 건축물 확정 연결 | BLOCKED | Phase 06 재검토 | 단지와 구분되는 공식 건축물 키, 정확도·좌표·이용 조건, 다중 후보 비율과 필지 관계 |
| ID-TBD-02 · S02 · TMP-TBD-03 | 거래 영구 키 및 정정·해제 연결 | TBD | Phase 06 | 공식 ID, 명시적 취소·정정 이력과 연속 완전본 대조 |
| DTU-TBD-01 · S01 | NUMERIC 정밀도·소수 자릿수, 원천 음수 예외 | TBD | Phase 06 적재 전 | 최댓값·소수 분포, 단위 환산 오차, 공급자 정정 규정 |
| TMP-TBD-01 | 출처별 Track A 지연 가정 | TBD | Phase 06 | 공식 릴리즈 로그/수집 날짜, 민감도 분석 |
| TMP-TBD-02 · S09 | Track B 과거 버전과 가용 시점 증거 | TBD | Phase 06~07, 최종 평가 전 | 당시 공개·확보 기록과 체크섬, 날짜 경계와 1~4분기별 재현 가능 표본 |
| TMP-TBD-04 | 조사 기간·부분 분기 완전성 기준 | TBD | Phase 06 | 원천 조사 시점, 제공기관 코드북/분기별 커버리지 |
| TMP-TBD-05 | 모델 as_of 및 실행 주기·NOWCAST | TBD | Phase 07~08 | 사업 규칙, 공개 지연, 모델/서비스 검증 |
| SPT-TBD-01 · S04 | 과거 행정동·주소·코드와 경계 | TBD | Phase 06 | 변경 고시와 해당 버전, 미연결 5개 코드의 시점별 관계 |
| SPT-TBD-02 | 단지·건물 공식 좌표와 이용 조건 | TBD | Phase 06 | 공식 좌표/정밀도/라이선스 |
| SPT-TBD-03 · S05 | Geometry 복구 허용 오차 | TBD | Phase 06~07 | 타입·면적·위상 차이와 지역별 배제율 |
| SPT-TBD-04 · S07 | 상권 주거 Feature 배분 | TBD | Phase 06~07 | 위치 수준별 포함·면적·인구 방식 비교, 총량 및 편향, 건물·수요 가중치 민감도 |
| SPT-TBD-05 | 직선거리 기준점·반경 | TBD | Phase 06~07 | 단지/시설 좌표와 출입구 정의, Feature 검증 |
| SPT-TBD-06 | 지도 표시 Geometry 단순화/상권 전송 | TBD | Phase 09 | 위상 보존, GeoJSON 크기, Viewport 조회 성능 |
| JON-TBD-01 | 개별 원천 Join Key와 허용 Match Rate | TBD | Phase 06 | 원천 유일성, 18→304 팬아웃 사례, 지역별 커버리지 |
| JON-TBD-02 | 매출 미관측의 공식 제공 규칙 | TBD | Phase 06 | 원천 지표 제공 조건/비공개 정의, 점포↔매출 누락 분포 |
| AGG-TBD-01 · S08 | 저표본 경고와 자료 품질·매칭률 기준 | TBD | Phase 06~07 적용 전 | 지역·업종·분기별 결측·표본과 공개 조건, 분모·반올림 검증 |
| AGG-TBD-02 | 개폐업률 원천 반올림/절사 규칙 | TBD | Phase 06 | 제공기관 계산 정밀도·공식 예시 |
| AGG-TBD-03 | 점포당 매출 분모 모집단 | DEFERRED | M02 전 재검토 | 실제 매출 추정 대상과 점포 수 포함 범위의 동일성 |
| AGG-TBD-04 | 명목 vs 실질 매출/구성 보정 실험 | DEFERRED | M02 / ML Stage | CPI/업종 정의, 예측 Label 안정성·Baseline 비교 |
| AGG-TBD-05 | 최소 매출 커버리지, 비교 가능성 | TBD | Phase 06~07 | 업종별 결측/편향 및 통계 영향 |
| AGG-TBD-06 | Lag/Rolling Window·최소 관측 수 | TBD | Phase 07 / Holdout 전 | 충분한 분기, 누수 점검, 학습 성능 |
| REL-TBD-01 | 서비스 공개·예측별 표본/커버리지 임계값 | TBD | Phase 06~09 / Release Gate | 데이터 품질·모델 평가·이용 조건 |
| ML-TBD-01 · S10 | ML-03 쇠퇴 라벨의 2/3 조건·임계값과 피처 적격성 | TBD | Phase 07 최종 Holdout 전 | 클래스 분포, 완전·부분 관측 선택 편향, 시간순 Fold 평가 |
| ML-TBD-02 · S11 | 모델별 승인 기준·필수 범위 | TBD | Phase 07 최종 Holdout 전 | 기준선, Track B 표본·검증 성능·보정과 오너 결정. 최종 Holdout은 판정용 |
| MD-TBD-01 | 지표별 최소 관측률(매출은 AGG-TBD-05) | TBD | Phase 06 | 지역·업종·분기별 결측 분포 |
| MD-TBD-02 | Feature별 결측 허용률 및 대체 | TBD | Phase 07 / Holdout 전 | Fold별 표본 감소·대체 성능 |
| VL-TBD-01 · S12 | 보존 기간·복구 정책 | TBD | Phase 05~06 | 이용 조건, 저장 비용, 재현 의무·복원 실험 |
| FT-TBD-03 | 최소 학습 표본 수 | TBD | Phase 07 / Holdout 전 | 학습 곡선·지역·업종·Horizon 분포 |
| PR-TBD-02 | 불확실성·확률 보정 기준 | TBD | Phase 07 / Holdout 전 | 오차 분포·Calibration |
| PR-TBD-03 | 재평가·철회 임계값 | TBD | Phase 07~08 | 성능 저하·입력 분포 |
| PB-TBD-03 | 게시 최신성 기준 | TBD | Phase 08~09 | 공개 주기·서비스 요구 |
| PB-TBD-04 | 위험 등급 구간 | TBD | Phase 07~09 / 공개 전 | 보정 확률·위험 해석·UI 검증 |
| S03 | 원천별 추가 차원·수집 범위·완전성·버전 순서 | TBD | Phase 06 소스 승인 전 | 연도별 헤더와 코드북, 페이지·건수 대조, 배포 순서와 중복 검사 |
| S13 | 파티셔닝·BRIN | DEFERRED | 적재·조회 실측 후 | 규모·물리 정렬과 스캔 비용, 파티션 키와 유일성 호환 |
| S14 | Materialized View·공유 캐시 | DEFERRED | 조회 실측 후 | 반복 쿼리 비용, 새로고침·철회 정합성, 지연·메모리 |
| S15 | 잠금 방식·재시도·정리 | TBD | 구현 전 | 동시 백필·게시·철회, 프로세스 중단 및 복구 검증 |
| M01 | 핵심 3개 업종의 실제 가용 범위 | TBD | Phase 06 | 분기·지역·업종별 커버리지와 모델 적격성 |
| 출처 | 자료별 확보·이용 범위 | DEFERRED | 각 마일스톤 구현 전 | [타당성 보고서](../data-feasibility-report.md)와 이용 조건 |
| R-08 | 시장 전월세전환율 | DEFERRED | M02 전 | 공식 출처와 기간·유형·지역별 적용 범위 |
| 상세 | 지도 상세 오버레이 적용 | PROPOSED | 화면 통합 전 | 직접 진입·새로고침·뒤로 가기와 지도 상태 복원 |
| 지도 | 공개 운영과 지오코딩 공급자 | DEFERRED | 공개 전 | 서울 커버리지, 이용 조건, 요청 한도와 비용 |
| 화면 | [지도 디자인](../../design/ui-ux-design.md#확정한-지도-화면)의 전체 기능 적용 | TBD | v1.0 검수 전 | 화면별 접근성·반응형 검증 |
| 배포 | 호스팅·Nginx·CDN, 갱신과 모니터링 방식 | DEFERRED | Phase 10 | 전체 서비스의 자원 사용량·지연 실측과 운영 비용 |
