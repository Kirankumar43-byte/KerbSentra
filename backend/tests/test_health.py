from __future__ import annotations

from httpx import AsyncClient


async def test_health_and_readiness(client: AsyncClient) -> None:
    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "KERBSENTRA", "version": "0.5.0"}

    ready = await client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json() == {
        "status": "ready",
        "checks": {"database": "up", "redis": "disabled"},
    }


async def test_readiness_reports_database_failure(client: AsyncClient, monkeypatch) -> None:
    from app.api.v1 import health

    async def database_down() -> bool:
        return False

    monkeypatch.setattr(health, "check_database", database_down)
    response = await client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"]["database"] == "down"
    assert response.headers["Retry-After"] == "5"


async def test_security_headers_and_request_id(client: AsyncClient) -> None:
    supplied = "phase2-test-request"
    response = await client.get("/api/v1/health", headers={"X-Request-ID": supplied})
    assert response.headers["X-Request-ID"] == supplied
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Cache-Control"] == "no-store"
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]

    generated = await client.get("/api/v1/health", headers={"X-Request-ID": "bad"})
    assert generated.headers["X-Request-ID"] != "bad"
    assert len(generated.headers["X-Request-ID"]) == 32


async def test_validation_errors_do_not_echo_secrets(client: AsyncClient) -> None:
    secret = "DoNotEchoThisPassword1!"
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "not-an-email", "password": secret},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert secret not in response.text


async def test_database_failure_returns_503_envelope(client: AsyncClient) -> None:
    from sqlalchemy.exc import OperationalError

    from app.core.db import get_session
    from app.main import app

    async def failing_session():
        raise OperationalError("SELECT 1", {}, Exception("database down"))
        yield

    app.dependency_overrides[get_session] = failing_session
    try:
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "db@example.com", "password": "WrongPassword123!"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
    assert "database down" not in response.text
