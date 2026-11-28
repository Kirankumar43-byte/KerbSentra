# Authentication rate limiting

Authentication endpoints remain protected in every supported environment. The limiter runs before user lookup in `backend/app/services/auth.py`, so both valid and invalid sign-in attempts are counted.

## Backends

| Environment | Configuration | Behavior |
| --- | --- | --- |
| Plain local Uvicorn | `REDIS_ENABLED=false`, `RATE_LIMIT_BACKEND=memory` | In-process sliding-window limiter. No Redis service required. Resets on process restart and is limited to one API process. |
| Compose / shared local stack | `REDIS_ENABLED=true`, `RATE_LIMIT_BACKEND=redis` | Shared Redis atomic increment limiter with a fixed window. Requires the password-protected Redis service from `docker-compose.yml`. |
| Staging / production | `APP_ENV=production`, `RATE_LIMIT_BACKEND=redis`, `REDIS_ENABLED=true` | Shared Redis is mandatory. Startup validation rejects the memory backend so limits cannot silently become per-process. |

Changing `REDIS_ENABLED` or `RATE_LIMIT_BACKEND` requires an API restart because settings are cached.

## Fail-closed behavior

- A successful Redis operation that exceeds the limit returns `429 auth.rate_limited` with `Retry-After`.
- A missing Redis client or any Redis failure returns `503 security.control_unavailable` with `Retry-After`. Login is denied; there is no unrestricted fallback.
- If `INCR` succeeds but setting expiry fails, the key is deleted and the request is denied. This prevents an unlimited bucket caused by a missing expiration.
- The backend response contains a stable code and generic message. Connection errors and internal implementation details never reach the client.

## Limits

Defaults in `backend/app/core/config.py`:

- `LOGIN_RATE_LIMIT_ATTEMPTS=10`
- `LOGIN_RATE_LIMIT_WINDOW_SECONDS=900`
- `MFA_RATE_LIMIT_ATTEMPTS=5`
- `MFA_RATE_LIMIT_WINDOW_SECONDS=900`

Login is limited by both client IP and normalized email. Keep these values explicit in each environment and change them deliberately.

## Frontend handling

`frontend/src/lib/apiErrors.ts` maps backend codes to safe messages:

- `auth.invalid_credentials` / `invalid_credentials`: “Email or password was not accepted.”
- `auth.rate_limited`, `auth.mfa_rate_limited`, `ratelimit.exceeded`: retry message using `Retry-After`.
- `security.control_unavailable`: “Security verification is temporarily unavailable…” plus retry interval.
- Unmapped codes and non-API errors return a generic message instead of raw backend text.

The login form disables the submit button while a request is active, guards against duplicate submissions, exposes `aria-busy`, and announces errors through an alert region. Theme switching and responsive layout remain unchanged.

## Local startup

```powershell
cd backend
uv sync --extra dev
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start PostgreSQL on `127.0.0.1:55448` before the API. Redis is not needed with the memory backend. To use the Compose profile instead, follow [DEPLOYMENT.md](DEPLOYMENT.md).

Create an operator only through the CLI and pass the password through an environment variable, never a committed file:

```powershell
$env:KERBSENTRA_BOOTSTRAP_PASSWORD = '<strong-password>'
python -m app.cli create-user `
  --email bootstrap.super@example.com `
  --display-name 'Bootstrap Super Administrator' `
  --role 'Super Administrator' `
  --password-env KERBSENTRA_BOOTSTRAP_PASSWORD
```

## Residual limitations

- The in-process limiter is appropriate only for single-process local development. It is not shared across workers or restarts.
- Production deployments behind proxies must configure trusted proxy headers correctly for IP-based limits to reflect the real client.
- Redis availability is required in production; `/ready` reports `redis: down` and login fails closed until it is restored.
