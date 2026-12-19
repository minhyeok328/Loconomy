import pytest
from fastapi.testclient import TestClient
from loconomy_api.app import create_app
from loconomy_api.settings import Settings

URL = "/api/v1/regions/search"


@pytest.mark.parametrize(
    "params",
    [
        {"q": " ", "period": "2024Q1"},
        {"q": "성동"},
        {"q": "성동", "period": "0000Q1"},
        {"q": "성동", "period": "2024Q5"},
        {"q": "성동", "period": "2024Q1", "limit": "101"},
        {"q": "성동", "period": "2024Q1", "unexpected": "1"},
        [("q", "성동"), ("q", "마포"), ("period", "2024Q1")],
    ],
)
def test_region_search_rejects_invalid_request(
    params: dict[str, str] | list[tuple[str, str]],
) -> None:
    with TestClient(create_app(Settings())) as client:
        response = client.get(URL, params=params)
    assert response.status_code == 422
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == {"code", "message", "request_id"}
    assert body["code"] == "INVALID_REQUEST"


def test_region_search_fails_closed_without_verified_data() -> None:
    from loconomy_api.regions import RegionSnapshot

    async def no_data(period: str) -> RegionSnapshot | None:
        return None

    with TestClient(create_app(Settings(), region_reader=no_data)) as client:
        response = client.get(URL, params={"q": "성동", "period": "2024Q1"})
    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["code"] == "SERVICE_UNAVAILABLE"
    assert "items" not in response.json()


def test_openapi_exposes_region_search_contract() -> None:
    with TestClient(create_app(Settings())) as client:
        spec = client.get("/openapi.json").json()
        operation = spec["paths"][URL]["get"]
    assert operation["operationId"] == "searchRegions"
    assert set(operation["responses"]) == {"200", "404", "409", "422", "500", "503"}
    assert {p["name"] for p in operation["parameters"] if p.get("required")} == {"q", "period"}
    required = spec["components"]["schemas"]["RegionItem"]["required"]
    assert set(required) == {
        "subject_id",
        "kind",
        "name",
        "district_name",
        "position",
        "feature_id",
    }


def test_search_and_pagination_with_verified_fixture() -> None:
    # Import inside the test so the unimplemented route's HTTP failures remain visible.
    from loconomy_api.regions import RegionItem, RegionSnapshot

    null_fields = {"district_name": None, "position": None, "feature_id": None}
    snapshot = RegionSnapshot(
        version="verified-v1",
        known_versions=frozenset({"verified-v1", "verified-old"}),
        items=(
            RegionItem(subject_id="10", kind="ADMIN_DONG", name="성동동", **null_fields),
            RegionItem(subject_id="2", kind="ADMIN_DONG", name="성동동", **null_fields),
            RegionItem(subject_id="3", kind="DISTRICT", name="성동", **null_fields),
            RegionItem(subject_id="4", kind="ADMIN_DONG", name="마포동", **null_fields),
        ),
    )

    async def load(period: str) -> RegionSnapshot:
        assert period == "2024Q1"
        return snapshot

    params = {"q": " 성동 ", "period": "2024Q1", "limit": "1"}
    with TestClient(create_app(Settings(), region_reader=load)) as client:
        first = client.get(URL, params=params)
        assert first.is_success
        assert first.headers["cache-control"] == "no-store"
        assert first.json()["items"][0] == {
            "subject_id": "3",
            "name": "성동",
            "kind": "DISTRICT",
            "district_name": None,
            "position": None,
            "feature_id": None,
        }
        cursor = first.json()["next_cursor"]
        assert isinstance(cursor, str)
        second = client.get(URL, params={**params, "cursor": cursor})
        assert second.json()["items"][0]["subject_id"] == "2"
        third = client.get(URL, params={**params, "cursor": second.json()["next_cursor"]})
        assert third.json()["items"][0]["subject_id"] == "10"
        assert third.json()["next_cursor"] is None
        assert client.get(URL, params={**params, "q": "없는 이름"}).json() == {
            "items": [],
            "boundary_version": "verified-v1",
            "next_cursor": None,
        }
        mismatch = client.get(URL, params={**params, "q": "마포", "cursor": cursor})
        assert (mismatch.status_code, mismatch.json()["code"]) == (422, "CURSOR_SCOPE_MISMATCH")
        bad_version = client.get(URL, params={**params, "boundary_version": "verified-old"})
        assert (bad_version.status_code, bad_version.json()["code"]) == (
            409,
            "BOUNDARY_VERSION_MISMATCH",
        )
        missing = client.get(URL, params={**params, "boundary_version": "missing"})
        assert (missing.status_code, missing.json()["code"]) == (404, "RESOURCE_NOT_FOUND")
        snapshot = RegionSnapshot(
            version="verified-v2",
            known_versions=frozenset({"verified-v1", "verified-v2"}),
            items=snapshot.items,
        )
        expired = client.get(URL, params={**params, "cursor": cursor})
        assert (expired.status_code, expired.json()["code"]) == (409, "CONTEXT_STALE")


def test_region_reader_unexpected_error_returns_a_safe_response() -> None:
    from loconomy_api.regions import RegionSnapshot

    async def fail(period: str) -> RegionSnapshot:
        del period
        raise RuntimeError("sensitive internal diagnostic")

    with TestClient(create_app(Settings(), region_reader=fail)) as client:
        response = client.get(URL, params={"q": "성동", "period": "2024Q1"})
    assert response.status_code == 500
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["code"] == "INTERNAL_ERROR"
    assert "sensitive internal diagnostic" not in response.text


def test_withdrawal_during_a_request_does_not_return_results_or_a_cursor() -> None:
    from loconomy_api.regions import RegionSnapshot

    async def withdrawn() -> bool:
        return False

    async def read(period: str) -> RegionSnapshot:
        return RegionSnapshot("v1", frozenset({"v1"}), (), publication_id=5, is_current=withdrawn)

    with TestClient(create_app(Settings(), region_reader=read)) as client:
        response = client.get(URL, params={"q": "모형", "period": "2023Q2"})
    assert (response.status_code, response.json()["code"]) == (503, "SERVICE_UNAVAILABLE")
    assert "items" not in response.json()
