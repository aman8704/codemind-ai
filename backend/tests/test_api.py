from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, SecretStr

from app.db.base import Base


def test_health_ok(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "version": "1.0.0"}
    assert response.headers["X-Request-ID"]


def test_health_degraded_without_tables(app: FastAPI, client: TestClient) -> None:
    Base.metadata.drop_all(app.state.engine)

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"


def test_config_never_returns_secrets(app: FastAPI, client: TestClient) -> None:
    app.state.settings.llm_api_key = SecretStr("sk-secret-value")

    response = client.get("/api/config")

    assert response.json()["llm_api_key_configured"] is True
    assert "sk-secret-value" not in response.text


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/api/nope")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "http_error"
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_oversized_body_is_rejected(client: TestClient) -> None:
    response = client.post("/api/health", content=b"x" * 2001)

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_oversized_chunked_body_is_rejected(client: TestClient) -> None:
    response = client.post("/api/health", content=iter([b"x" * 1200, b"x" * 1200]))

    assert response.status_code == 413


def test_validation_error_does_not_echo_input(app: FastAPI, client: TestClient) -> None:
    class Payload(BaseModel):
        count: int

    @app.post("/api/_echo")
    def echo(payload: Payload) -> Payload:
        return payload

    response = client.post("/api/_echo", json={"count": "hunter2"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert "hunter2" not in response.text


def test_unhandled_error_hides_details(app: FastAPI, client: TestClient) -> None:
    @app.get("/api/_boom")
    def boom() -> None:
        raise RuntimeError("internal detail")

    response = client.get("/api/_boom")

    assert response.status_code == 500
    assert "internal detail" not in response.text
    assert response.json()["error"]["request_id"] != "-"
