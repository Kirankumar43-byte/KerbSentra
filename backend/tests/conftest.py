from __future__ import annotations

import os
import secrets
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _load_test_database_url() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL", "").strip()
    if explicit:
        return explicit
    env_path = BACKEND_DIR / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("DATABASE_URL="):
                value = line.split("=", 1)[1].strip()
                if value:
                    return value[: value.rfind("/") + 1] + "kerbsentra_test"
    raise RuntimeError("TEST_DATABASE_URL is required or backend/.env must contain DATABASE_URL")


os.environ["APP_ENV"] = "test"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["DATABASE_URL"] = _load_test_database_url()
os.environ.setdefault("JWT_SIGNING_KEY", secrets.token_urlsafe(64))
os.environ["LOGIN_RATE_LIMIT_ATTEMPTS"] = "3"
os.environ["LOGIN_RATE_LIMIT_WINDOW_SECONDS"] = "900"
os.environ["RATE_LIMIT_BACKEND"] = "memory"
os.environ["AUTH_COOKIE_SECURE"] = "false"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["INGESTION_SHARED_SECRET"] = "test-collector-secret-not-for-deployment"
os.environ["INGESTION_RATE_LIMIT_ATTEMPTS"] = "1000"
os.environ.setdefault("EVIDENCE_STORAGE_DIR", str(BACKEND_DIR / "var" / "evidence-test"))


@dataclass(frozen=True)
class OperatorAccount:
    id: str
    email: str
    password: str
    role: str


@pytest.fixture(scope="session", autouse=True)
def migrate_test_database() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(f"test migration failed:\n{result.stdout}\n{result.stderr}")


@pytest_asyncio.fixture(autouse=True)
async def clean_database() -> None:
    from app.core.db import async_session_factory
    from app.core.rate_limit import reset_rate_limiter

    async with async_session_factory() as session:
        await session.execute(
            text(
                "TRUNCATE alert_feedback, alert_notes, alert_evidence, alerts, "
                "detection_evaluations, correlation_evidence, correlations, "
                "identity_anomalies, identity_baselines, identity_privilege_observations, "
                "identity_risk_indicators, identity_risk_snapshots, investigation_runs, "
                "model_configurations, normalized_events, raw_events, telemetry_health, "
                "event_sources, identities, "
                "assets, integration_statuses, lab_authorizations, sessions, user_roles, "
                "response_executions, response_approvals, evidence_custody, evidence, "
                "incident_notes, incident_events, incidents, investigation_quality_reviews, "
                "detection_feedback_reviews, threat_enrichments, threat_indicators, "
                "mfa_recovery_codes, mfa_credentials, audit_logs, users CASCADE"
            )
        )
        await session.execute(
            text(
                "DELETE FROM detection_rules WHERE EXISTS ("
                "SELECT 1 FROM detection_versions "
                "WHERE detection_versions.rule_id = detection_rules.id "
                "AND detection_versions.provenance->>'origin' IS DISTINCT FROM "
                "'kerbsentra_builtin_catalog'"
                ")"
            )
        )
        await session.commit()
    await reset_rate_limiter()


@pytest.fixture(autouse=True)
def clean_evidence_files() -> None:
    evidence_dir = Path(os.environ["EVIDENCE_STORAGE_DIR"])
    if evidence_dir.exists():
        for path in evidence_dir.iterdir():
            if path.is_file():
                path.unlink()


@pytest_asyncio.fixture
async def client() -> AsyncClient:
    from app.main import app

    async with LifespanManager(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as http:
            yield http


async def create_operator(
    *,
    email: str,
    password: str,
    role: str,
    display_name: str = "Test Operator",
) -> OperatorAccount:
    from app.core.db import async_session_factory
    from app.services.users import create_user

    async with async_session_factory() as session:
        user = await create_user(
            session,
            email=email,
            display_name=display_name,
            password=password,
            role_names=[role],
        )
        await session.commit()
        return OperatorAccount(
            id=str(user.id),
            email=user.email,
            password=password,
            role=role,
        )


async def login(client: AsyncClient, email: str, password: str) -> dict[str, object]:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


@pytest_asyncio.fixture
async def super_admin() -> OperatorAccount:
    return await create_operator(
        email="super.admin@example.com",
        password="CorrectHorseBatteryStaple1!",
        role="Super Administrator",
        display_name="Super Admin",
    )


@pytest_asyncio.fixture
async def soc_admin() -> OperatorAccount:
    return await create_operator(
        email="soc.admin@example.com",
        password="CorrectHorseBatteryStaple2!",
        role="SOC Administrator",
        display_name="SOC Admin",
    )


@pytest_asyncio.fixture
async def soc_analyst() -> OperatorAccount:
    return await create_operator(
        email="soc.analyst@example.com",
        password="CorrectHorseBatteryStaple4!",
        role="SOC Analyst",
        display_name="SOC Analyst",
    )


@pytest_asyncio.fixture
async def soc_viewer() -> OperatorAccount:
    return await create_operator(
        email="soc.viewer@example.com",
        password="CorrectHorseBatteryStaple3!",
        role="SOC Viewer",
        display_name="SOC Viewer",
    )


async def bearer_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}
