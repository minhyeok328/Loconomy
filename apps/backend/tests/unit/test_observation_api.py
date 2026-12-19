from fastapi.testclient import TestClient
from loconomy_api.app import create_app
from loconomy_api.settings import Settings

MAP = "/api/v1/map/metrics"
DETAIL = "/api/v1/subjects/ADMIN_DONG/42"
ESTIMATE = "/api/v1/estimates/sale-price"
PARAMS = {
    "period": "2023Q2",
    "level": "ADMIN_DONG",
    "metric": "transaction_count",
    "property_type": "APARTMENT",
}


def test_observation_input_and_unavailable_distinctions() -> None:
    with TestClient(create_app(Settings(db_port=1))) as client:
        for args in (
            {"horizon": 1},
            {"industry_code": "CS100001"},
            {"period": "0000Q2"},
            {"level": "COMMERCIAL_DISTRICT"},
            {"metric": "unknown"},
        ):
            response = client.get(MAP, params=PARAMS | args)
            assert response.status_code == 422
            assert response.json()["code"] == "INVALID_REQUEST"
        assert client.get(MAP, params=PARAMS).status_code == 503
        assert (
            client.get(
                DETAIL, params={"period": "2023Q2", "view": "summary", "from_period": "2023Q1"}
            ).status_code
            == 422
        )
        assert (
            client.get(
                DETAIL.replace("42", "9223372036854775808"), params={"period": "2023Q2"}
            ).status_code
            == 422
        )
        assert (
            client.get(DETAIL, params={"period": "2023Q2", "context": "stale"}).status_code == 409
        )


def test_prediction_surfaces_do_not_run_or_expose_unapproved_predictions() -> None:
    with TestClient(create_app(Settings(db_port=1))) as client:
        p = {
            "property_type": "APARTMENT",
            "region_id": "42",
            "exclusive_area_m2": "84.95",
            "floor": 12,
            "construction_year": 2015,
        }
        response = client.post(ESTIMATE, json=p)
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        assert response.json() == {
            "task": "ML-01",
            "property_type": "APARTMENT",
            "publication_status": "WITHHELD",
            "reason": "MODEL_NOT_APPROVED",
        }
        assert client.post(ESTIMATE, json=p | {"exclusive_area_m2": "0"}).status_code == 422
        m = client.get(MAP, params=PARAMS | {"metric": "price_change_forecast", "horizon": 2})
        assert m.status_code == 503 and set(m.json()) == {"code", "message", "request_id"}
        assert (
            client.get(
                "/api/v1/regions/42/price-forecasts",
                params={"period": "2023Q2", "property_type": "APARTMENT"},
            ).status_code
            == 503
        )
        assert (
            client.get(
                "/api/v1/commercial-districts/61/decline-forecasts",
                params={"period": "2023Q2", "industry_scope": "ALL", "horizon": 5},
            ).status_code
            == 422
        )


def test_openapi_registers_m01_observation_operations_with_contract_parameter_names() -> None:
    import json
    from pathlib import Path

    checkout = Path(__file__).resolve().parents[4]
    approved = json.loads((checkout / "docs/design/api/openapi.json").read_text(encoding="utf-8"))
    with TestClient(create_app(Settings())) as client:
        runtime = client.get("/openapi.json").json()
    for path, methods in approved["paths"].items():
        if path == "/comparisons":
            continue
        for verb, expected in methods.items():
            operation = runtime["paths"]["/api/v1" + path][verb]
            assert operation["operationId"] == expected["operationId"]
            assert set(operation["responses"]) == set(expected["responses"]) - {"429"}
            expected_params = [
                approved["components"]["parameters"][param["$ref"].split("/")[-1]]
                if "$ref" in param
                else param
                for param in expected.get("parameters", [])
            ]
            assert {
                (p["name"], p["in"], p.get("required", False))
                for p in operation.get("parameters", [])
            } == {(p["name"], p["in"], p.get("required", False)) for p in expected_params}
