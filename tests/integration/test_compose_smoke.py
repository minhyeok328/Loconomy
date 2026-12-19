"""Run against a separately named, disposable Compose project (see docs)."""

import json
import os
import subprocess
from urllib.request import urlopen
from uuid import uuid4

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("LOCONOMY_SMOKE") != "1", reason="run explicitly against smoke Compose"
)


def compose(*args: str) -> str:
    return subprocess.check_output(
        ["docker", "compose", "--env-file", ".env.example", *args], text=True
    ).strip()


def get(base: str, path: str) -> bytes:
    with urlopen(base + path, timeout=10) as response:
        assert response.status == 200
        return response.read()


def test_local_entrypoint() -> None:
    api = os.environ["LOCONOMY_SMOKE_API_URL"]
    frontend = os.environ["LOCONOMY_SMOKE_WEB_URL"]
    tracking = os.environ["LOCONOMY_SMOKE_MLFLOW_URL"]
    assert json.loads(get(api, "/healthz")) == {"status": "ok"}
    assert json.loads(get(api, "/readyz")) == {"status": "ready"}
    assert json.loads(get(frontend, "/healthz")) == {"status": "ok"}
    assert b'data-api-status="ready"' in get(frontend, "/")
    get(tracking, "/health")


def sql(db: str, query: str) -> str:
    return compose(
        "exec", "-T", "db", "psql", "-X", "-v", "ON_ERROR_STOP=1",
        "-U", "loconomy_bootstrap", "-d", db, "-Atqc", query,
    )


def test_database_boundary_and_migration() -> None:
    assert sql("loconomy", "SELECT PostGIS_Version()")
    assert sql("loconomy", "SELECT version_num FROM alembic_version") == "0004_observation_api"
    assert sql(
        "loconomy", "SELECT has_database_privilege('loconomy_web','loconomy_mlflow','CONNECT')"
    ) == "f"
    assert sql(
        "loconomy", "SELECT has_database_privilege('loconomy_tracking','loconomy','CONNECT')"
    ) == "f"
    assert sql(
        "loconomy", "SELECT has_schema_privilege('loconomy_web','public','CREATE')"
    ) == "f"
    assert sql("loconomy", "SELECT to_regclass('public.experiments') IS NULL") == "t"
    assert sql(
        "loconomy_mlflow", "SELECT to_regclass('public.experiments') IS NOT NULL"
    ) == "t"
    api_env = set(compose("exec", "-T", "api", "sh", "-c", "env | cut -d= -f1").splitlines())
    web_env = set(compose("exec", "-T", "web", "sh", "-c", "env | cut -d= -f1").splitlines())
    assert "LOCONOMY_DB_PASSWORD" in api_env
    assert not {"LOCONOMY_MLFLOW_DB_PASSWORD", "LOCONOMY_BOOTSTRAP_PASSWORD"} & api_env
    assert not any(name.endswith("PASSWORD") for name in web_env)


def test_named_volumes_persist_through_container_recreation() -> None:
    # CI and locally documented smoke commands use their own disposable project.
    # Never recreate services in the ordinary development project.
    assert os.environ.get("COMPOSE_PROJECT_NAME", "").startswith("loconomy-smoke")
    sentinel = f"smoke-{uuid4().hex}"
    compose("exec", "-T", "mlflow", "sh", "-c", 'printf %s "$1" > /artifacts/smoke', "_", sentinel)
    sql("loconomy", "CREATE TABLE IF NOT EXISTS public.task_007_smoke (id text primary key)")
    sql("loconomy", f"INSERT INTO public.task_007_smoke (id) VALUES ('{sentinel}')")
    compose("up", "-d", "--wait", "--force-recreate", "db", "migrate", "mlflow", "api", "web")
    assert sql("loconomy", f"SELECT id FROM public.task_007_smoke WHERE id='{sentinel}'") == sentinel
    assert compose("exec", "-T", "mlflow", "cat", "/artifacts/smoke") == sentinel
    test_local_entrypoint()
