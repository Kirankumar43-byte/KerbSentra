# Authentication rate-limit failure verification report

Date: 28 November 2026. Scope: authentication rate limiting, login UX, and the necessary local/dev configuration only.

## Root cause

The exact text **“rate limiting is unavailable”** comes from `backend/app/core/rate_limit.py`, in `RedisRateLimiter._unavailable()`. It is returned as `503 security.control_unavailable` when Redis is configured but unavailable.

The observed failure was not a frontend invention and not a missing npm dependency:

1. The untracked local `backend/.env` had `REDIS_ENABLED=true` and `RATE_LIMIT_BACKEND=redis`.
2. Docker Desktop was stopped, so both `kerbsentra-redis-local` and `kerbsentra-postgres` were down. `GET /api/v1/ready` returned `{"status":"not_ready","checks":{"database":"down","redis":"down"}}`.
3. `enforce_login_rate_limit()` runs before user lookup. With Redis selected but unreachable, every login attempt failed closed before credentials were checked.
4. The frontend did not map `security.control_unavailable`, so `formatApiError()` displayed the raw backend message.

Reproduction with Redis stopped returned:

```json
{"error":{"code":"security.control_unavailable","message":"rate limiting is unavailable"}}
```

with HTTP `503` and `Retry-After: 900`. No real account was used in that reproduction.

Two secondary defects were confirmed by code review and fixed:

- `RedisRateLimiter._fallback_increment()` returned `-1` when `EXPIRE` failed after `INCR`, which evaluated as allowed. This is now a fail-closed error.
- Production configuration did not reject the in-process memory limiter. Production now requires Redis.

## Files changed

Backend and configuration:

- `backend/app/core/rate_limit.py`
- `backend/app/core/config.py`
- `backend/tests/test_rate_limit_configuration.py`
- `.env.example`

Frontend:

- `frontend/src/lib/apiErrors.ts`
- `frontend/src/features/auth/LoginForm.tsx`
- `frontend/tests/ApiErrors.test.ts`
- `frontend/tests/LoginForm.test.tsx`
- `frontend/e2e/public-ui.spec.ts`

Documentation:

- `README.md`
- `docs/AUTHENTICATION_RATE_LIMITING.md`
- `docs/AUTH_RATE_LIMIT_VERIFICATION_REPORT.md`

Local-only, untracked change: `backend/.env` was switched to `REDIS_ENABLED=false` and `RATE_LIMIT_BACKEND=memory` for plain Uvicorn development. It is not committed.

## Fix summary

- Authentication rate limiting remains enabled for every login attempt, before user lookup.
- Local Uvicorn uses the documented in-process limiter; Redis is not required. This is limited to single-process development and resets on restart.
- Compose and production continue to use shared Redis. `APP_ENV=production` now rejects `RATE_LIMIT_BACKEND=memory`.
- Redis failures, missing expiry, and unavailable clients fail closed with `503 security.control_unavailable`; no unrestricted fallback exists.
- The frontend maps backend codes to stable, professional messages and no longer displays raw backend messages for unmapped errors.
- The login form shows a loading state, prevents duplicate submissions, sets `aria-busy`, and announces errors through an alert region.

## Verification executed

Backend:

| Check | Result |
| --- | --- |
| `python -m pytest -q tests/test_rate_limit_configuration.py tests/test_auth.py tests/test_phase11_failure_paths.py tests/test_phase11_limits.py` | 33 passed |
| `python -m pytest -q` | 269 passed, 1 upstream anyio warning |
| `python -m ruff format --check app tests migrations` | 149 files already formatted |
| `python -m ruff check .` | All checks passed |
| `node node_modules/pyright/index.js` | 0 errors, 0 warnings, 0 informations |
| `python -m alembic check` | No new upgrade operations detected |
| `python -m uv run --extra dev python -m pip_audit` | No known vulnerabilities; local `kerbsentra` package skipped from PyPI audit |

Frontend:

| Check | Result |
| --- | --- |
| `npm run format:check` | All matched files use Prettier code style |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | 35 test files, 91 tests passed |
| `npm run build` | Vite 8.3.8 build succeeded in 1.82s |
| `npm audit --audit-level=high` / `npm audit --omit=dev --audit-level=high` | `found 0 vulnerabilities` |
| `npx playwright test --reporter=list` | 30 passed |

An initial E2E run found one selector ambiguity in the new test; the selector was corrected and the complete suite was rerun successfully.

Live API smoke with the local verification account:

| Check | Result |
| --- | --- |
| `/api/v1/ready` with memory backend and Redis stopped | `{"status":"ready","checks":{"database":"up","redis":"disabled"}}` |
| Invalid password | `401 auth.invalid_credentials` |
| Valid login | `200`; access/refresh/CSRF tokens issued and user profile returned; values not printed |
| Protected `/api/v1/auth/me` with access token | `200` |
| Logout | `200` |
| Protected `/api/v1/auth/me` after logout with the same token | `401` |
| Repeated invalid attempts | `429 auth.rate_limited` with `Retry-After` |
| Redis stopped while backend configured for Redis | `503 security.control_unavailable`; raw internal detail not exposed |
| Browser unavailable-control flow | Safe message with retry interval; raw backend text absent |

Session expiration, refresh rotation, refresh reuse revocation, CSRF enforcement, RBAC denials, MFA limits, and audit logging were covered by the executed backend and Playwright suites. No passwords, tokens, cookies, or secret values were printed or committed.

## Exact local startup commands

Prerequisite on this workstation: Docker Desktop must be running for PostgreSQL on `127.0.0.1:55448`. Redis is optional with the memory limiter.

```powershell
Start-Process -FilePath "C:\Users\Kiran Kumar\AppData\Local\Programs\DockerDesktop\Docker Desktop.exe"
docker start kerbsentra-postgres kerbsentra-redis-local

cd C:\Users\Kiran Kumar\KerbSentra\backend
uv sync --extra dev
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd C:\Users\Kiran Kumar\KerbSentra\frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Keep `REDIS_ENABLED=false` and `RATE_LIMIT_BACKEND=memory` in `backend/.env` for this plain local setup. For the private Compose profile with shared Redis, use [DEPLOYMENT.md](DEPLOYMENT.md).

## Security review

- Authentication bypass: none introduced; limiter runs before credential evaluation.
- Rate-limit bypass: fixed the missing-expiry fail-open path; production must use shared Redis.
- Session handling: live login/me/logout/post-logout checks and backend session tests passed.
- Password handling: unchanged Argon2id verification; no password printed or committed.
- JWT/session security: expired access/refresh, refresh rotation, and reuse revocation tests passed.
- CSRF: refresh CSRF tests passed; unchanged header requirement.
- Authorization: permission and denied-route E2E tests passed.
- Sensitive logging: unavailable-control responses remain generic; frontend fallback no longer shows raw backend messages.
- Production configuration: memory limiter is now rejected in production.
- Demo-mode boundaries: unchanged; demo E2E passed.

## Remaining limitations

- The local memory limiter is per-process and resets on API restart; it is intentionally not a production backend.
- Production behind proxies must configure trusted proxy headers correctly for IP-based limits.
- Redis must be available in production; login fails closed while it is down.
- Session expiration was verified by automated tests, not by waiting for a live 15-minute token expiry.
- Playwright runs Chromium only, with no visual-regression baselines.
- Hosted CI, production deployment, and independent security assessment were not performed.
