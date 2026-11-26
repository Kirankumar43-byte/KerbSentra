# Phase 2 report

**Date:** 25 November 2026  
**Status:** Complete for the approved Phase 2 slice. No Phase 3+ feature was started. Re-verified from the current working tree on 25 November 2026 before this report was updated.

## Scope

Phase 2 delivered a runnable FastAPI backend on PostgreSQL with operator authentication, first RBAC permissions, audit logging, health and readiness, migrations, tests, and local operator tooling.

Explicitly out of scope and still unimplemented: frontend, React, dashboard, telemetry ingestion, Wazuh, Sysmon, normalized events, detection engine, Sigma, alerts, graph, incidents, evidence, AI/Ollama, response execution, collector credentials, full Docker Compose, CI/CD, and public deployment.

## Implementation summary

| Area | Result |
| --- | --- |
| Project layout | `backend/app`, `backend/migrations`, `backend/tests`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/package.json`, `backend/package-lock.json`, `backend/pyrightconfig.json` |
| Settings | Environment-only secrets; `JWT_SIGNING_KEY` minimum 32 characters; `DATABASE_URL` or `POSTGRES_*`; production cookie and CORS guards |
| Database | SQLAlchemy 2 async engine and sessions; asyncpg driver; NullPool in tests |
| Migration | `0001_phase2_authentication` with 7 domain tables, `alembic_version`, seeds, indexes, and constraints |
| Authentication | Argon2id, HS256 access JWTs, SHA-256 refresh and CSRF hashes, rotation, reuse detection, logout, disabled-user rejection, generic auth errors |
| Authorization | Four mandated roles and five Phase 2 permissions; server-side dependency; 403 on missing permission |
| Audit | Action, actor, target, source IP, request ID, and redacted JSON context; no password or token values |
| Transport security | Security headers, explicit CORS, refresh cookie scoped to `/api/v1/auth`, HttpOnly/SameSite Strict, CSRF header on refresh, request IDs |
| Rate limiting | Login limit per IP and per email; in-memory default, optional Redis backend |
| Tooling | Ruff formatter/linter, Pyright strict type checker, pytest with async HTTP and real PostgreSQL integration tests |

## Implemented endpoints

| Status | Method | Path |
| --- | --- | --- |
| Implemented | GET | `/api/v1/health` |
| Implemented | GET | `/api/v1/ready` |
| Implemented | POST | `/api/v1/auth/login` |
| Implemented | POST | `/api/v1/auth/refresh` |
| Implemented | POST | `/api/v1/auth/logout` |
| Implemented | GET | `/api/v1/auth/me` |
| Implemented | GET | `/api/v1/admin/users` |
| Implemented | POST | `/api/v1/admin/users` |
| Implemented | PATCH | `/api/v1/admin/users/{user_id}` |
| Implemented | GET | `/api/v1/admin/sessions` |
| Implemented | POST | `/api/v1/admin/sessions/{session_id}/revoke` |
| Implemented | GET | `/api/v1/admin/audit` |

All routes outside this table remain planned in [API_DESIGN.md](API_DESIGN.md).

## Dependency pins

Resolved with `uv 0.13.10` on Python 3.12.0. Direct runtime pins in `backend/uv.lock`:

| Package | Version |
| --- | --- |
| FastAPI | 0.165.0 |
| SQLAlchemy with asyncio extra | 2.0.58 |
| Alembic | 1.20.1 |
| asyncpg | 0.32.0 |
| Pydantic | 2.14.4 |
| pydantic-settings | 2.16.3 |
| PyJWT | 2.15.1 |
| argon2-cffi | 25.1.0 |
| redis | 8.2.0 |
| uvicorn with standard extra | 0.54.0 |
| email-validator | 2.4.0 |

Direct development pins:

| Package | Version |
| --- | --- |
| pytest | 9.2.0 |
| pytest-asyncio | 1.5.0 |
| httpx | 0.28.1 |
| asgi-lifespan | 2.1.0 |
| Ruff | 0.17.6 |

Type checking uses `pyright@1.1.414`, pinned in `backend/package.json` and `backend/package-lock.json`. Mypy 2.4.1 was removed after Application Control blocked it; see ADR-018 in [DECISIONS.md](DECISIONS.md).

## Verification commands and real results

Re-verified from the current working tree before this report was updated:

| Command or check | Verified result |
| --- | --- |
| `docker ps --filter name=kerbsentra-postgres` | Container `kerbsentra-postgres` was running with `127.0.0.1:55432->5432/tcp` |
| `uv lock --check` | `Resolved 49 packages in 3ms` |
| `python --version` | `Python 3.12.0` |
| `ruff format --check .` | `40 files already formatted` |
| `ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m alembic current`, `downgrade base`, `upgrade head`, `current` | `0001_phase2_authentication (head)` -> base -> `0001_phase2_authentication (head)` |
| Non-secret settings check | `app_env=local`, `app_name=KERBSENTRA`, `api_version=0.2.0`, `postgresql+asyncpg` on `127.0.0.1:55432/kerbsentra`, `rate_limit_backend=memory`, `redis_enabled=False`, `auth_cookie_secure=False` |
| `python -m pytest -q` | `27 passed in 19.00s` |
| Live Uvicorn on `127.0.0.1:8011` | `/api/v1/health` 200 with `{"status":"ok","service":"KERBSENTRA","version":"0.2.0"}`; `/api/v1/ready` 200 with `{"status":"ready","checks":{"database":"up","redis":"disabled"}}` |
| OpenAPI route check | Exactly 11 Phase 2 paths were exposed: health, ready, four auth routes, and five admin routes |
| `python -m app.cli --help` | Listed `create-user` and `list-users` |
| `python -m app.cli list-users` against `kerbsentra_test` | Completed with no output; the test database had no operator rows |

The earlier setup checks below were recorded when the repository was built:

| Command | Result |
| --- | --- |
| `uv lock` | Resolved 49 packages; `backend/uv.lock` generated |
| `uv sync --extra dev` | Installed into `backend/.venv`; package `kerbsentra==0.2.0` |
| Docker PostgreSQL 17 container `kerbsentra-postgres` | Ready on `127.0.0.1:55432`; databases `kerbsentra` and `kerbsentra_test` created |
| `python -m alembic upgrade head` | Applied `0001_phase2_authentication` |
| `python -m alembic downgrade base` | Removed all domain tables; only `alembic_version` remained |
| `python -m alembic upgrade head` | Reapplied successfully |
| Schema query | 8 public tables; 4 roles; 5 permissions; 10 role-permission rows |
| `python -m pytest -q` | 27 passed in about 20 seconds |
| `ruff format .` | Pass; files formatted |
| `ruff check .` | All checks passed |
| `node node_modules/pyright/index.js` | 0 errors, 0 warnings, 0 informations in strict mode |
| `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` | Started successfully |
| `GET /api/v1/health` | HTTP 200; `{"status":"ok","service":"KERBSENTRA","version":"0.2.0"}` |
| `GET /api/v1/ready` | HTTP 200; `{"status":"ready","checks":{"database":"up","redis":"disabled"}}` |
| `python -m app.cli create-user ...` | Created bootstrap Super Administrator; password supplied through an environment variable |
| `python -m app.cli list-users` | Listed the active bootstrap operator |

`uv run alembic` and `uv run mypy` entry points were blocked by the workstation Application Control policy. The Alembic commands were run as `python -m alembic`; the type-checker role moved to Pyright. These are environment constraints, not skipped checks.

## Test coverage

The 27 tests cover:

- Login success, unknown email, bad password, disabled user, identical generic failure responses, and Argon2id hash storage.
- Access-token validation, expired access token, revoked session, logout, and cookie deletion.
- Refresh rotation, CSRF failure, expired refresh, old-token reuse detection, family revocation, and rejection of the rotated successor after reuse.
- Login rate limiting through HTTP 429 with `Retry-After`.
- Audit persistence, request-ID propagation, and absence of secrets in validation/error responses.
- `GET /health`, `GET /ready`, readiness database failure, security headers, generated and supplied request IDs.
- Database failure returning a 503 error envelope without exception details.
- Authentication required on admin routes; SOC Viewer receiving 403; SOC Administrator and Super Administrator receiving allowed results.
- User creation, validation, duplicate email, unknown role, empty roles, role changes, self-disable and self-role-change rejection.
- Disable-user session revocation, admin session revocation, and audit filters.
- Seeded role/permission matrix and Phase 2 schema checks against real PostgreSQL.

## Roadmap acceptance mapping

| Acceptance check | Result |
| --- | --- |
| `alembic upgrade head` works against a clean PostgreSQL database | Pass; also passed downgrade and re-upgrade |
| Four authentication routes behave as documented | Pass; implemented and covered by HTTP tests |
| Revoked or reused refresh token cannot obtain an access token | Pass; covered by logout and reuse tests |
| Caller without permission receives 403 | Pass; SOC Viewer and unauthenticated cases covered |
| Secrets read from environment; tests do not print them | Pass; `.env` gitignored; no secret values in `.env.example`; tests assert no echo |
| Formatter, linter, type checker, and tests run; failures fixed | Pass; Ruff, Pyright strict, and 27 tests |
| README says what can and cannot be called | Pass; implemented and unimplemented route groups separated |

## Brand correction report

- Official display name is KERBSENTRA everywhere in product-facing text, code metadata, API metadata, examples, and configuration.
- Package slug, Docker project name, and Python distribution name are `kerbsentra`.
- Final scan found `KERVANTA` in exactly two text locations: ADR-002 in [DECISIONS.md](DECISIONS.md) as the explicit rejected historical name, and this report's audit statement.
- Final scan found `KerbSentra` in exactly four text locations: the literal repository path in README, ADR-001, and the Phase 1 report, plus this report's audit statement. That physical directory was intentionally not renamed.
- No Python source, schema identifier, endpoint, dependency metadata, lockfile, or configuration file contains the rejected name.

## Limitations and risks

- The local `backend/.env` contains generated development credentials and is gitignored. Production secret storage, rotation, TLS, and reverse-proxy deployment are not implemented.
- `AUTH_COOKIE_SECURE=false` is intentional for local HTTP. Production configuration enforces `true`; that path has not been deployed or tested.
- Login rate limiting is implemented; refresh, ingestion, AI, and general read limits in API_DESIGN are still planned. The Redis limiter path is implemented but not exercised because no Redis instance was started.
- `mfa_enabled` exists in the schema, but MFA challenge and enrollment are not implemented.
- Tests use a real migrated `kerbsentra_test` database and truncate data between tests. They do not create or destroy databases automatically.
- Redis is reported as `disabled` by `/ready`; OpenSearch and Ollama are not part of Phase 2.
- No git commit was made. All Phase 2 files are present in the working tree and remain untracked on branch `master`.
- No full-platform Docker Compose, CI pipeline, backup/restore test, or production hardening review was performed.

## Start commands after this phase

```powershell
cd backend
uv sync --extra dev
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Create a first operator with `python -m app.cli create-user`; supply the password through an environment variable. Full local PostgreSQL and test commands are in [README.md](../README.md).
