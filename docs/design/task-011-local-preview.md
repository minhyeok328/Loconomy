# TASK-011 로컬 화면 검증

**현재 판정: 합성자료 기반 로컬 화면 구현. M01 실자료 게시/지도 검증 완료 아님.**

## 실행

Node.js 24 및 프로젝트의 pnpm 버전을 사용합니다. Docker, PostGIS, FastAPI, 외부 지도 타일 또는 키가 필요하지 않습니다. 저장소 루트에서 PowerShell로 실행합니다.

```powershell
corepack pnpm install --frozen-lockfile
$env:LOCONOMY_LOCAL_PREVIEW = '1'
$env:NEXT_TELEMETRY_DISABLED = '1'
corepack pnpm --filter @loconomy/frontend dev --hostname 127.0.0.1 --port 3011
```

- [지도](http://127.0.0.1:3011/preview)
- [가상 행정동 상세 직접 접속](http://127.0.0.1:3011/preview/detail/demo-d1)
- 기본 `/`는 [성수동 지도 화면](ui-ux-design.md#확정한-지도-화면)입니다. API 연결 상태는 첫 화면의 `data-api-status`에 남기고 웹 상태 확인은 `/healthz`에서 제공합니다. 이 문서의 외부 요청 없는 검증은 `/preview`에만 해당합니다.
- `LOCONOMY_LOCAL_PREVIEW=1`인 개발 서버에서만 테스트 경로가 열립니다. 운영 빌드는 해당 값으로 실행해도 404를 반환합니다.

## 화면 및 데이터 흐름

| 화면 | 검증 대상 |
| --- | --- |
| 지도 | MapLibre의 가상 GeoJSON Feature ID, 지도 클릭, 지역 목록/검색, 분기·지표·업종 필터, 범례 |
| 상세 | 독립 URL 및 직접 접속, 관측 비교와 두 분기의 테스트 흐름, 미제공 안내 |
| 비교 | 동일 유형 2~3곳, 중복·유형 혼합·4번째 차단, 결측값 유지 |
| 모바일 | 접이식 바텀시트 및 지도 이동, 표시 지점과 컨트롤, 상세 가로 넘침 방지 |

지도·검색의 지역, 경계 및 수치는 모두 코드로 만든 합성 테스트입니다. 2024년 3·4분기라는 표기는 필터 동작을 검증하기 위한 가상 시간 축입니다. 실제 지역, 당시 시장 관측값, 경계 버전, 출처 승인으로 사용하지 않습니다. 오피스텔·빌라, 실거래 건별 자료, 유동인구 및 미래 예측은 미제공을 표시합니다. 운영용 승인 데이터를 넣거나 공개하지 않았습니다.

`src/preview/model.ts` 는 화면 모델과 URL/비교 규칙, `demo-source.ts` 는 제한된 합성 자료와 응답 시나리오, `map-canvas.tsx` 는 원천과 분리된 MapLibre 렌더링을 담당합니다. `api-adapter.ts` 는 향후 승인된 API 지표의 기간·단위·유형/업종·출처 버전, 안정 객체 ID 일치, 결측값 노출 방지를 검사하는 소비자 경계입니다. 실제 전송 및 승인 경계 자산, 상세/비교 API의 동시 문맥·철회와 프런트 연계는 후속 작업입니다. 실패 시 실제 모드를 합성자료로 대체하지 않습니다.

URL에서 지도 중심·확대·검색·필터·선택·비교함을 복원합니다. 지도와 상세로 이동해도 주소를 직접 복사할 수 있습니다. 합성 모드에서 접근 가능한 정상/지연/빈 응답/오류는 UI 테스트를 위한 분리된 시나리오입니다.

## 검증

```powershell
corepack pnpm --filter @loconomy/frontend test
corepack pnpm --filter @loconomy/frontend typecheck
corepack pnpm --filter @loconomy/frontend lint
corepack pnpm --filter @loconomy/frontend build
```

2026-12-27 Windows: Vitest 6/6, TypeScript strict, ESLint, 운영 빌드 통과. 실제 Chrome에서 데스크톱 1280px 및 모바일 390px 탐색/필터/비교/새로고침/브라우저 뒤로 가기/복원/결측·오류를 확인했습니다. 브라우저 JS 예외 및 외부 요청 0건, 모바일 문서 폭 390px로 화면 폭과 일치했습니다. 운영 빌드에서 지도·상세·비교 테스트 URL 404를 확인했습니다. 승인 실거래와 분석 경계가 제공된 것, Next.js→실 FastAPI 자료 검증, 실제 지도 렌더링, 저표본 정책, 예측 결과 승인은 이 작업의 범위가 아닙니다.

### 브라우저 재현
로컬 서버 실행 상태에서 저장소 루트에서 다음 명령을 실행합니다. 격리된 Chrome 테스트 세션을 쓰며 화면 캡처는 임시 폴더에 기록합니다.

```powershell
$test = (Resolve-Path tests/e2e/task-011-local-preview.js).Path
Push-Location $env:TEMP
try {
    npx --yes --package @playwright/cli playwright-cli -s=loconomy011 open http://127.0.0.1:3011/preview --browser=chrome
    npx --yes --package @playwright/cli playwright-cli -s=loconomy011 run-code --filename="$test"
} finally {
    npx --yes --package @playwright/cli playwright-cli -s=loconomy011 close
    Pop-Location
}
```
