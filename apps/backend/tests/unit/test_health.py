from typing import Any
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
from loconomy_api.app import create_app
from loconomy_api.settings import Settings
from sqlalchemy.exc import OperationalError


def test_liveness_without_database() -> None:
    with TestClient(create_app(Settings())) as client:
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_readiness_success() -> None:
    probe = AsyncMock(return_value=True)
    with TestClient(create_app(Settings(), probe=probe)) as client:
        assert client.get("/readyz").json() == {"status": "ready"}
    probe.assert_awaited_once()


def test_readiness_does_not_disclose_database_failure() -> None:
    error: Any = RuntimeError("PRIVATE_TEST_VALUE")
    probe = AsyncMock(side_effect=OperationalError(None, None, error))
    with TestClient(create_app(Settings(), probe=probe)) as client:
        response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert "PRIVATE_TEST_VALUE" not in response.text
