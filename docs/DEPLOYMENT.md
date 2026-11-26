# Deployment guide — Phase 12 local/private profile

## Scope and non-claims

This guide deploys the implemented Phase 1–11 application as a local or private lab stack. It does not deploy a Celery worker or OpenSearch because neither exists in this repository. It does not enable live Wazuh, live directory, live telemetry, live response, live threat intelligence, or a public internet deployment. It does not claim that the platform is fully secure.

The Compose topology contains:

- `postgres`: system of record, private network only.
- `redis`: shared rate-limit store, private network only.
- `api`: FastAPI/Uvicorn, non-root, private network only.
- `web`: built React assets served by non-root nginx; same-origin `/api` proxy.
- `proxy`: optional TLS-terminating nginx profile, loopback publishing only by default.

The Vite dev proxy in `frontend/vite.config.ts` is not used in this deployment. The browser reaches the API through the same origin as the frontend: `/api/v1/...`.

## Prerequisites

- Docker 29.6.2 or newer with Compose v5.3.1 or newer was available during Phase 12 verification.
- Python 3.12.12 or newer in the 3.12 line for secret generation commands.
- `curl` or PowerShell `Invoke-RestMethod` for smoke checks.
- TLS certificate and private key files supplied by the operator for the optional TLS profile. No certificates are committed.

## Configure a clean lab environment

Docker Compose reads the repository-root `.env`. Backend tests continue to use `backend/.env` or `TEST_DATABASE_URL`.

For a fresh lab only, generate values and write a gitignored root `.env` from PowerShell:

```powershell
$env:POSTGRES_USER = "kerbsentra"
$env:POSTGRES_DB = "kerbsentra"
$env:POSTGRES_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:REDIS_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:JWT_SIGNING_KEY = python -c "import secrets; print(secrets.token_urlsafe(64))"
$env:INGESTION_SHARED_SECRET = python -c "import secrets; print(secrets.token_urlsafe(48))"

@"
COMPOSE_PROJECT_NAME=kerbsentra
APP_ENV=local
API_DOCS_ENABLED=false
POSTGRES_DB=$env:POSTGRES_DB
POSTGRES_USER=$env:POSTGRES_USER
POSTGRES_PASSWORD=$env:POSTGRES_PASSWORD
REDIS_PASSWORD=$env:REDIS_PASSWORD
JWT_SIGNING_KEY=$env:JWT_SIGNING_KEY
INGESTION_SHARED_SECRET=$env:INGESTION_SHARED_SECRET
CORS_ORIGINS=http://127.0.0.1:8080
TRUSTED_HOSTS=127.0.0.1,localhost
WEB_PORT=8080
HTTPS_PORT=8443
WAZUH_INTEGRATION_MODE=disabled
DIRECTORY_INTEGRATION_MODE=disabled
RESPONSE_MODE=simulation
AI_ENABLED=false
"@ | Set-Content -Encoding utf8 .env
```

Do not reuse these values in production. Do not commit `.env`, certificates, keys, backups, evidence, or captures.

## Start and migrate

From the repository root:

```powershell
docker compose config --quiet
docker compose up -d --build postgres redis api web
docker compose run --rm api uv run --no-sync --no-dev python -m alembic upgrade head
docker compose run --rm api uv run --no-sync --no-dev python -m alembic current
docker compose run --rm api uv run --no-sync --no-dev python -m alembic check
```

Expected Alembic revision: `0011_phase11_security_hardening (head)` with `No new upgrade operations detected.` Use `uv run` because the image installs runtime dependencies into `/app/.venv` and does not expose them to the base Python interpreter.

## Smoke checks

The default web origin is `http://127.0.0.1:8080`. If `WEB_PORT` is changed, update `CORS_ORIGINS`. `TRUSTED_HOSTS` contains hostnames only and must not include ports.

```powershell
curl.exe http://127.0.0.1:8080/
curl.exe http://127.0.0.1:8080/api/v1/health
curl.exe http://127.0.0.1:8080/api/v1/ready
```

Expected status for health and readiness is HTTP 200. Readiness requires PostgreSQL and Redis because Compose sets `RATE_LIMIT_BACKEND=redis` and `REDIS_ENABLED=true`.

Create the first operator without writing the password into source control:

```powershell
$env:KERBSENTRA_BOOTSTRAP_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(24))"
docker compose run --rm -e KERBSENTRA_BOOTSTRAP_PASSWORD api uv run --no-sync --no-dev python -m app.cli create-user `
  --email bootstrap.super@example.com `
  --display-name "Bootstrap Super Administrator" `
  --role "Super Administrator" `
  --password-env KERBSENTRA_BOOTSTRAP_PASSWORD
```

Log in and call one authorized route through the documented origin:

```powershell
$body = @{
  email = "bootstrap.super@example.com"
  password = $env:KERBSENTRA_BOOTSTRAP_PASSWORD
} | ConvertTo-Json

$login = Invoke-RestMethod `
  -Uri "http://127.0.0.1:8080/api/v1/auth/login" `
  -Method Post -ContentType "application/json" -Body $body

$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod -Uri "http://127.0.0.1:8080/api/v1/admin/users" -Headers $headers
```

Do not print the generated password, token, cookie, or signing key. Remove `$env:KERBSENTRA_BOOTSTRAP_PASSWORD` after the smoke test where practical.

## Optional TLS profile

The proxy profile terminates TLS on loopback by default. Supply `fullchain.pem` and `privkey.pem` from the operator's certificate pipeline in a directory outside version control, then set `TLS_CERT_DIR`.

For a shared private host, change the environment before starting:

```powershell
$env:APP_ENV = "production"
$env:AUTH_COOKIE_SECURE = "true"
$env:CORS_ORIGINS = "https://kerbsentra.example.internal"
$env:TRUSTED_HOSTS = "kerbsentra.example.internal"
$env:WAZUH_INTEGRATION_MODE = "disabled"
$env:DIRECTORY_INTEGRATION_MODE = "disabled"
```

Update the root `.env` with the same values, then:

```powershell
docker compose --profile tls up -d --build
```

Replace `kerbsentra.example.internal` with the actual private DNS name. Keep the API, collector ingestion, PostgreSQL, Redis, and the model host off public interfaces. `TRUST_PROXY_HEADERS=true` is only correct because the nginx proxy overwrites forwarded headers. If TLS terminates at a managed edge instead, leave the `tls` profile off and ensure the edge overwrites forwarded headers before connecting to the loopback web origin.

Evidence files are stored in the `evidence_data` volume at `/app/var/evidence`; see [BACKUP_RESTORE.md](BACKUP_RESTORE.md).

## Stop

```powershell
docker compose down
```

Use `docker compose down -v` only for disposable lab stacks where loss of the named PostgreSQL, Redis, and evidence volumes is acceptable.

## CI

The workflows in `.github/workflows/` run:

- Backend: Python 3.12.12, uv 0.13.10, Ruff format/lint, pinned Pyright, Alembic upgrade/current/check, pytest, and pinned `pip-audit`.
- Frontend: Node 24.12.0, npm format/lint/typecheck/test/build, npm audits, and mocked Playwright Chromium tests.
- Containers: `docker compose config --quiet` and `docker compose build`.

CI secrets are generated for the job and are not production values. CI success does not prove live integration, live telemetry, or public deployment readiness.
