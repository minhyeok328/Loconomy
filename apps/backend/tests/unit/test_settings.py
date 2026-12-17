from loconomy_api.settings import Settings
from pytest import MonkeyPatch


def test_supplies_database_role_from_its_own_environment(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("LOCONOMY_DB_HOST", "local-db")
    monkeypatch.setenv("LOCONOMY_DB_PASSWORD", "test-only!@:/")
    monkeypatch.setenv("LOCONOMY_MLFLOW_DB_PASSWORD", "unrelated-test-value")
    settings = Settings()
    assert settings.db_host == "local-db"
    assert "test-only" not in repr(settings)
    assert settings.database_url().password == "test-only!@:/"
    assert "db_user" in settings.model_dump()
    assert all("mlflow" not in key for key in settings.model_dump())
