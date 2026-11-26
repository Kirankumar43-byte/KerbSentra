from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def _read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def _compose_services() -> dict[str, dict[str, object]]:
    document = yaml.safe_load(_read("docker-compose.yml"))
    services = document.get("services")
    assert isinstance(services, dict)
    return services


def test_phase12_deployment_files_exist() -> None:
    required = (
        "backend/Dockerfile",
        "backend/.dockerignore",
        "frontend/Dockerfile",
        "frontend/.dockerignore",
        "frontend/nginx.conf",
        "docker-compose.yml",
        "infrastructure/nginx/tls.conf",
        "docs/DEPLOYMENT.md",
        "docs/BACKUP_RESTORE.md",
        ".github/workflows/backend.yml",
        ".github/workflows/frontend.yml",
        ".github/workflows/containers.yml",
    )
    missing = [path for path in required if not (ROOT / path).is_file()]
    assert missing == []


def test_backend_image_uses_pinned_tooling_and_non_root_user() -> None:
    dockerfile = _read("backend/Dockerfile")
    assert "python:3.12.12-slim" in dockerfile
    assert "uv==0.13.10" in dockerfile
    assert "uv sync --frozen --no-dev --no-editable" in dockerfile
    assert "USER appuser" in dockerfile
    assert "api/v1/health" in dockerfile
    assert "api/v1/ready" in dockerfile
    assert "TRUSTED_HOSTS" in dockerfile
    assert '"--host", "0.0.0.0"' in dockerfile


def test_backend_dockerignore_excludes_secrets_and_runtime_data() -> None:
    ignored = _read("backend/.dockerignore").splitlines()
    for pattern in (".env", ".env.*", "var/", "*.pem", "*.key", "secrets/", ".venv/"):
        assert pattern in ignored


def test_frontend_image_builds_static_assets_without_runtime_secrets() -> None:
    dockerfile = _read("frontend/Dockerfile")
    assert "node:24.12.0-bookworm-slim" in dockerfile
    assert "npm ci" in dockerfile
    assert "npm run build" in dockerfile
    assert 'ARG VITE_API_BASE_URL=""' in dockerfile
    assert "nginxinc/nginx-unprivileged:1.29-alpine" in dockerfile
    assert "COPY --from=build" in dockerfile


def test_frontend_dockerignore_excludes_local_files() -> None:
    ignored = _read("frontend/.dockerignore").splitlines()
    for pattern in (".env", ".env.*", "node_modules/", "dist/", "tests/", "e2e/"):
        assert pattern in ignored


def test_web_nginx_uses_same_origin_api_proxy() -> None:
    config = _read("frontend/nginx.conf")
    assert "listen 8080;" in config
    assert "location /api/" in config
    assert "proxy_pass http://api:8000" in config
    assert "try_files $uri $uri/ /index.html" in config
    assert "vite" not in config.lower()


def test_compose_contains_only_implemented_components() -> None:
    services = _compose_services()
    assert set(services) == {"postgres", "redis", "api", "web", "proxy"}
    compose_text = _read("docker-compose.yml").lower()
    assert "opensearch" not in compose_text
    assert "celery" not in compose_text
    assert "worker" not in compose_text


def test_compose_keeps_data_services_private() -> None:
    services = _compose_services()
    for name in ("postgres", "redis", "api"):
        service = services[name]
        assert isinstance(service, dict)
        assert "ports" not in service
    web = services["web"]
    proxy = services["proxy"]
    assert isinstance(web, dict)
    assert isinstance(proxy, dict)
    web_ports = web.get("ports")
    proxy_ports = proxy.get("ports")
    assert isinstance(web_ports, list) and len(web_ports) == 1
    assert isinstance(proxy_ports, list) and len(proxy_ports) == 1
    assert str(web_ports[0]).startswith("127.0.0.1:")
    assert str(proxy_ports[0]).startswith("127.0.0.1:")
    all_interfaces = "0" + ".0.0.0"
    assert all(all_interfaces not in str(port) for port in [*web_ports, *proxy_ports])


def test_compose_enables_shared_redis_rate_limiting() -> None:
    api = _compose_services()["api"]
    assert isinstance(api, dict)
    environment = api.get("environment")
    assert isinstance(environment, dict)
    assert environment["RATE_LIMIT_BACKEND"] == "redis"
    assert environment["REDIS_ENABLED"] == "true"
    assert environment["RESPONSE_MODE"] == "simulation"
    assert environment["DIRECTORY_READ_ONLY"] == "true"
    assert environment["TRUSTED_HOSTS"] == "${TRUSTED_HOSTS:-127.0.0.1,localhost}"
    assert "postgres:5432" in str(environment["DATABASE_URL"])
    assert environment["WAZUH_INTEGRATION_MODE"].startswith("${WAZUH_INTEGRATION_MODE:")
    assert environment["DIRECTORY_INTEGRATION_MODE"].startswith("${DIRECTORY_INTEGRATION_MODE:")


def test_compose_redis_healthcheck_uses_configured_password() -> None:
    redis_service = _compose_services()["redis"]
    assert isinstance(redis_service, dict)
    environment = redis_service.get("environment")
    assert isinstance(environment, dict)
    assert str(environment["REDIS_PASSWORD"]).startswith("${REDIS_PASSWORD:")
    healthcheck = redis_service.get("healthcheck")
    assert isinstance(healthcheck, dict)
    assert "REDIS_PASSWORD" in str(healthcheck.get("test"))


def test_compose_persists_postgres_redis_and_evidence() -> None:
    document = yaml.safe_load(_read("docker-compose.yml"))
    volumes = document.get("volumes")
    assert isinstance(volumes, dict)
    assert set(volumes) == {"postgres_data", "redis_data", "evidence_data"}
    api = _compose_services()["api"]
    assert isinstance(api, dict)
    assert any("/app/var/evidence" in str(mount) for mount in api.get("volumes", []))


def test_tls_profile_uses_operator_supplied_certificates() -> None:
    proxy = _compose_services()["proxy"]
    assert isinstance(proxy, dict)
    assert "tls" in proxy.get("profiles", [])
    mounts = [str(mount) for mount in proxy.get("volumes", [])]
    assert any("fullchain.pem" in mount for mount in mounts)
    assert any("privkey.pem" in mount for mount in mounts)
    assert not (ROOT / "infrastructure" / "tls").exists()


def test_backend_workflow_runs_required_checks() -> None:
    workflow = _read(".github/workflows/backend.yml")
    for command in (
        "uv sync --extra dev",
        "python -m ruff format --check app tests migrations",
        "python -m ruff check .",
        "npm ci",
        "npm run typecheck",
        "python -m alembic upgrade head",
        "python -m alembic current",
        "python -m alembic check",
        "python -m pytest -q",
        "python -m pip_audit",
    ):
        assert command in workflow
    assert "3.12.12" in workflow
    assert "0.13.10" in workflow
    assert "token_urlsafe" in workflow


def test_frontend_workflow_runs_required_checks() -> None:
    workflow = _read(".github/workflows/frontend.yml")
    for command in (
        "npm ci",
        "npm run format:check",
        "npm run lint",
        "npm run typecheck",
        "npm test",
        "npm run build",
        "npm audit --audit-level=high",
        "npm audit --omit=dev --audit-level=high",
        "npx playwright install --with-deps chromium",
        "npx playwright test --reporter=dot",
    ):
        assert command in workflow
    assert "24.12.0" in workflow


def test_container_workflow_validates_and_builds_compose() -> None:
    workflow = _read(".github/workflows/containers.yml")
    assert "docker compose config --quiet" in workflow
    assert "docker compose build" in workflow
    assert "token_urlsafe" in workflow


def test_deployment_docs_match_implemented_boundaries() -> None:
    deployment = _read("docs/DEPLOYMENT.md")
    backup = _read("docs/BACKUP_RESTORE.md")
    assert "does not deploy a Celery worker or OpenSearch" in deployment
    assert "/api/v1/ready" in deployment
    assert "uv run --no-sync --no-dev python -m alembic" in deployment
    assert "uv run --no-sync --no-dev python -m app.cli" in deployment
    assert "WAZUH_INTEGRATION_MODE=disabled" in deployment
    assert "DIRECTORY_INTEGRATION_MODE=disabled" in deployment
    assert "does not claim that the platform is fully secure" in deployment
    assert "pg_dump" in backup
    assert "pg_restore" in backup
    assert "does not include those files" in backup


def test_env_template_has_compose_only_settings() -> None:
    template = _read(".env.example")
    for key in ("COMPOSE_PROJECT_NAME", "WEB_PORT", "HTTPS_PORT", "TLS_CERT_DIR"):
        assert f"{key}=" in template
    assert "POSTGRES_PASSWORD=" in template
    assert "JWT_SIGNING_KEY=" in template
    assert "INGESTION_SHARED_SECRET=" in template
