# TASK-007 · 로컬 개발 환경

첫 화면은 성수역을 중심으로 한 [지도](../design/ui-ux-design.md#확정한-지도-화면)입니다. 호스트 개발 서버에서는 예시 지표로 상세 분석과 비교를 확인할 수 있습니다. Compose는 프로덕션 빌드를 실행하므로 예시 지표가 없습니다. API와 DB의 연결 상태는 아래 준비 상태 주소에서 확인합니다.

## 준비

- Windows에서는 Docker Desktop을 **Linux 컨테이너** 모드로 실행합니다. Docker Compose v2.30 이상을 사용합니다. 컨테이너만 실행한다면 호스트에 Node나 Python을 따로 설치하지 않습니다.
- 호스트에서 직접 실행하거나 테스트하려면 Node **24.x**, pnpm **11.25.0**, Python **3.12.x**, uv **0.13.15**를 사용합니다. 의존성은 Git의 pnpm-lock.yaml과 uv.lock에 고정합니다.
- 저장소 루트에서 PowerShell은 `Copy-Item .env.example .env`, Bash는 `cp .env.example .env`를 실행합니다. **이미 .env가 있으면 덮어쓰지 않습니다.** 일반 개발용 .env에서 예시 비밀번호 네 개를 서로 다른 로컬 값으로 바꾸세요. .env.example은 CI/임시 검증 환경에 한해 공개 예시 값 그대로 사용합니다.

### 한 번에 실행

~~~powershell
docker compose config -q
docker compose up --build --wait --wait-timeout 120
docker compose ps -a
~~~

| 주소 | 확인할 결과 |
| --- | --- |
| [웹](http://127.0.0.1:3000/) | 성수동 지도와 검색창 |
| [웹 헬스](http://127.0.0.1:3000/healthz) | HTTP 200, `{"status":"ok"}` |
| [API 헬스](http://127.0.0.1:8000/healthz) | DB 연결 없이도 HTTP 200, `{"status":"ok"}` |
| [API 준비 상태](http://127.0.0.1:8000/readyz) | PostGIS와 초기 마이그레이션이 확인되면 HTTP 200 `{"status":"ready"}`, 연결에 실패하면 503과 사유를 숨긴 응답 |
| [MLflow](http://127.0.0.1:5000/) | 로컬 추적 UI. [추적 헬스](http://127.0.0.1:5000/health) HTTP 200 |

이미 사용 중인 포트는 .env에서 바꾸고 주소도 그에 맞게 바꿉니다. DB와 추적·웹 포트는 루프백으로만 연결합니다. 배경 지도를 불러오려면 인터넷 연결과 WebGL 2가 필요합니다. MLflow 테스트용 서버는 인증 구성이 없으므로 그대로 외부에 노출하면 안 됩니다.

`migrate`의 `Exited (0)`은 정상입니다. 시작 순서는 **DB 준비 → Alembic 한 번 → API 준비 → 웹**이며, MLflow는 DB가 준비되면 별도로 시작합니다. DB 확인 실패 시 `docker compose logs db migrate api`로 좁혀 확인합니다. 값이 포함되는 `docker compose config` 출력 전체는 공유하지 않습니다.

### Alembic과 종료

~~~powershell
docker compose run --rm migrate
docker compose run --rm migrate alembic -c infra/db/alembic.ini current
docker compose down
~~~

서비스 API는 마이그레이션을 실행하거나 운영 테이블을 생성하지 않습니다. 초기 리비전은 버전 테이블의 읽기 권한만 설정합니다. 도메인 테이블은 이후 작업에서 추가합니다.

일반 `down`은 DB와 MLflow 아티팩트 볼륨을 보존합니다. 초기 DB에서만 역할/비밀번호가 만들어지므로 이미 생성된 볼륨의 암호는 .env만 편집해도 바뀌지 않습니다. 초기화가 필요한 경우에도 먼저 자료를 백업하고 기존 DB를 보존하세요. 아래 **임시 스모크 프로젝트**의 `down -v`를 일반 환경에 복사하지 않습니다.

## 호스트에서 웹과 API 직접 실행

프로젝트를 다시 만들지 않고 DB·MLflow는 컨테이너로, 앱만 호스트에서 실행할 수 있습니다.

~~~powershell
docker compose up --build --wait db mlflow migrate
uv sync --locked --all-packages
npm install --global pnpm@11.25.0
pnpm install --frozen-lockfile
~~~

PowerShell API 터미널:

~~~powershell
$env:LOCONOMY_DB_PASSWORD = Read-Host "로컬 .env의 LOCONOMY_API_PASSWORD"
# LOCONOMY_POSTGRES_PORT를 기본 5432가 아닌 값으로 설정했다면:
# $env:LOCONOMY_DB_PORT = "15432"
uv run --locked uvicorn loconomy_api.app:create_api --factory --host 127.0.0.1 --port 8000
~~~

별도 웹 터미널:

~~~powershell
$env:LOCONOMY_API_INTERNAL_URL = "http://127.0.0.1:8000"
pnpm --filter @loconomy/frontend dev --hostname 127.0.0.1
~~~

Bash에서는 `read -rs -p 'API password: ' LOCONOMY_DB_PASSWORD; export LOCONOMY_DB_PASSWORD`처럼 API 터미널에만 주입하고, 웹은 `export LOCONOMY_API_INTERNAL_URL=http://127.0.0.1:8000`으로 실행합니다. API는 루트의 .env 전체를 읽지 않습니다. 프런트 URL도 서버 쪽 값이며 NEXT_PUBLIC 변수, DB 자격 증명 또는 원본 앱 키를 브라우저에 전달하지 않습니다. Compose 전체 실행 중에는 동일 호스트 포트로 앱을 중복 실행하지 않습니다.

## 검증

~~~powershell
uv sync --locked --all-packages
uv run --locked ruff check apps/backend infra tests
uv run --locked pyright
uv run --locked pytest apps/backend/tests -q
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
~~~

격리 스모크는 API↔웹 응답, PostGIS와 Alembic 버전, DB/역할 분리, 컨테이너 환경 키, 컨테이너를 다시 만들었을 때 DB와 MLflow 아티팩트 영속성을 확인합니다. 일반 개발 환경과 다른 포트 및 Compose 이름을 사용하고 **아래 임시 환경만** 마친 뒤 삭제합니다. PowerShell 예시:

~~~powershell
$env:COMPOSE_PROJECT_NAME = "loconomy-smoke-local"
$env:LOCONOMY_POSTGRES_PORT = "15432"
$env:LOCONOMY_API_PORT = "18000"
$env:LOCONOMY_WEB_PORT = "13000"
$env:LOCONOMY_MLFLOW_PORT = "15000"
$env:LOCONOMY_SMOKE = "1"
$env:LOCONOMY_SMOKE_API_URL = "http://127.0.0.1:18000"
$env:LOCONOMY_SMOKE_WEB_URL = "http://127.0.0.1:13000"
$env:LOCONOMY_SMOKE_MLFLOW_URL = "http://127.0.0.1:15000"
docker compose --env-file .env.example up --build --wait --wait-timeout 120
uv run --locked pytest tests/integration -q
docker compose --env-file .env.example down -v
~~~

GitHub Actions는 같은 요청·볼륨 검사를 Ubuntu에서 실행합니다. 로컬은 기존 데이터 없이 시작하고, GitHub에서도 실제 공공데이터나 비밀키를 사용하지 않습니다. [모노레포 책임 경계](repository-layout.md) · [기술 스택](../design/tech-stack.md) · [TASK-007](https://github.com/minhyeok328/Loconomy/issues/8)
