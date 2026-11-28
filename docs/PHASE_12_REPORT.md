# Phase 12 report — Docker, CI/CD, deployment, and documentation

**Status:** Implemented and locally verified on 26 November 2026. Prior phase limitations are preserved.

## Scope

Phase 12 adds a repeatable local/private Compose deployment, container images, CI workflows, operator deployment/backup documentation, artifact tests, and this evidence report. It follows the approved plan in [PHASE_12_PLAN.md](PHASE_12_PLAN.md) and the PD-001 decision that no worker or OpenSearch service is invented. It does not start Phase 13.

No live Wazuh, live directory, live telemetry, live threat-intelligence provider, live response, Ollama, public deployment, independent security assessment, commit, push, tag, or production cutover was added or claimed. GitHub Actions workflows were created and their commands were reproduced locally; the hosted CI service itself was not run.

## Deliverables

- `backend/Dockerfile` and `backend/.dockerignore`: pinned Python 3.12.12 base, pinned uv 0.13.10, frozen non-dev install from `backend/uv.lock`, non-root `appuser`, `/api/v1/health` and `/api/v1/ready` healthcheck, and Uvicorn on container port 8000. The healthcheck sends the first configured `TRUSTED_HOSTS` name as the Host header.
- `frontend/Dockerfile`, `frontend/.dockerignore`, and `frontend/nginx.conf`: pinned Node 24.12.0 build stage, `npm ci`, same-origin empty `VITE_API_BASE_URL`, static non-root nginx runtime, `/api/` proxy to `http://api:8000`, and SPA fallback.
- `docker-compose.yml`: services `postgres`, `redis`, `api`, `web`, and optional `proxy`. PostgreSQL, Redis, and API are private-network only; web and proxy publish only to loopback. No worker, Celery, ingestion publisher, or OpenSearch service was added.
- `infrastructure/nginx/tls.conf`: optional TLS-terminating proxy profile using operator-supplied certificates; no certificates or private keys are committed.
- `.github/workflows/backend.yml`, `.github/workflows/frontend.yml`, and `.github/workflows/containers.yml`: backend/frontend/compose gates with generated throwaway secrets.
- `.env.example`: Compose-only settings and secret-generation notes; no secrets added.
- `backend/pyproject.toml` and `backend/uv.lock`: added pinned `pip-audit==2.10.1` and `tzdata==2026.6`, then regenerated the lockfile. `tzdata` is required on Windows, where `zoneinfo` has no system database and the timeline API otherwise rejects its default `UTC` zone.
- `docs/DEPLOYMENT.md` and `docs/BACKUP_RESTORE.md`: operator commands, private-network boundaries, TLS profile, backup procedure, and restore procedure.
- `backend/tests/test_phase12_deployment.py`: 17 artifact/invariant tests for deployment files, images, Compose topology, CI workflows, docs, and the healthcheck fixes found during smoke testing.
- `docs/PHASE_12_REPORT.md`: this report.

## Verification

Backend from `backend/`, final state:

| Check | Result |
| --- | --- |
| `python -m uv lock --check` | Pass; resolved 74 packages |
| `python -m uv sync --extra dev` | Pass; checked 73 packages |
| `python -m ruff format --check app tests migrations` | `148 files already formatted` |
| `python -m ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m alembic upgrade head` | Pass; local database at Phase 11 head |
| `python -m alembic current` | `0011_phase11_security_hardening (head)` |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `.\.venv\Scripts\python.exe -m pytest -q` with `REDIS_ENABLED=false` and `RATE_LIMIT_BACKEND=memory` overrides | `266 passed in 284.65s (0:04:44)` |
| `python -m pip_audit` in the project venv | `No known vulnerabilities found`; local `kerbsentra` skipped as not on PyPI |

The backend workflow activates the uv environment before `python -m pip_audit`. Locally, the same environment was audited with `.\.venv\Scripts\python.exe -m pip_audit`; running the module against the unrelated global Python environment surfaced unrelated global packages and is not the CI-equivalent result.

Frontend from `frontend/`:

| Check | Result |
| --- | --- |
| `npm ci` | `added 346 packages, and audited 353 packages in 56s`; `found 0 vulnerabilities` |
| `npm run format:check` | `All matched files use Prettier code style!` |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | `30` test files, `77` tests passed in `55.79s` |
| `npm run build` | Vite 8.3.8 build succeeded in `2.85s`; hashed JS/CSS assets emitted |
| `npm audit --audit-level=high` | `found 0 vulnerabilities` |
| `npm audit --omit=dev --audit-level=high` | `found 0 vulnerabilities` |
| `npx playwright install --with-deps chromium` | Pass |
| `npx playwright test --reporter=dot` | `21 passed (3.1m)` |

An earlier global-environment pytest run emitted `PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.` from installed `anyio` dependencies; the final project-venv rerun emitted no warnings. No security test was skipped or disabled.

Container and Compose checks from the repository root:

| Check | Result |
| --- | --- |
| Image manifest inspection | `python:3.12.12-slim`, `node:24.12.0-bookworm-slim`, `postgres:17-bookworm`, `redis:8-alpine`, and `nginxinc/nginx-unprivileged:1.29-alpine` resolved. |
| `docker compose config` | Pass with stdout suppressed to avoid printing generated values; values were generated only in the shell process. |
| `docker compose config --quiet` | Pass |
| `docker compose build` | Pass; `kerbsentra-api:latest` and `kerbsentra-web:latest` built. API was rebuilt once after the healthcheck correction. |
| Service health | `postgres`, `redis`, and `api` reached `healthy`; `web` started after API health. |
| Documented origin smoke | `root=200 health=200 ready=200` through `http://127.0.0.1:8080`. |
| Compose migrations | Migrations applied from base through `0011_phase11_security_hardening`; `current` reported the head and `check` reported no drift. |
| Bootstrap/login/authorized route | Generated operator `bootstrap.super@example.com`; `login=ok authorized_users=1` on `/api/v1/admin/users`. |
| Backup/restore smoke | `pg_dump` streamed into a disposable `restore_test` database; public table counts matched `47` source and `47` restored tables. The test database was dropped. |
| Cleanup | `docker compose down -v` removed the disposable Compose network and PostgreSQL, Redis, and evidence volumes. No production data was touched. |

## Failure evidence and fixes

| Failure found during smoke | Cause | Fix and final result |
| --- | --- | --- |
| Redis container unhealthy with `AUTH failed: WRONGPASS` | The healthcheck expanded `$REDIS_PASSWORD` inside the Redis container, but the variable was only interpolated into the command argument and was not present in the service environment. | Added `REDIS_PASSWORD` to the Redis service environment and added a regression test. Redis reached `healthy`. |
| API container unhealthy with `HTTP 400: Invalid host header` | Starlette `TrustedHostMiddleware` compares hostnames without ports; the Compose default included `127.0.0.1:8080`. | Changed `TRUSTED_HOSTS` defaults and docs to hostnames without ports and made the image healthcheck send the first configured trusted hostname. API reached `healthy`. |
| `No module named alembic` inside the API container | The runtime dependencies are installed in `/app/.venv`; the one-shot command used the base interpreter. | Updated deployment docs and the smoke command to use `uv run --no-sync --no-dev python -m ...`. Migrations and bootstrap passed. |

These were deployment/configuration defects found by the smoke test. No auth rule, detection semantic, risk score, or AI/response contract was changed.

## Local Windows runtime verification and fixes

After the Phase 12 smoke, the complete localhost dev stack was exercised on Windows from `backend/` with Uvicorn on `127.0.0.1:8000`, `frontend/` with Vite on `localhost:5173`, the existing local PostgreSQL container on `127.0.0.1:55448`, and a private loopback Redis container on `127.0.0.1:6379`. Secrets were generated locally and remain gitignored.

Two additional verified defects were fixed without adding features:

| Defect | Evidence | Fix |
| --- | --- | --- |
| `GET /api/v1/timeline?limit=100` returned `400 analytics.invalid_timezone` on Windows | `zoneinfo.ZoneInfo('UTC')` failed with `ZoneInfoNotFoundError` because Windows has no system tzdata and the project did not install the `tzdata` package | Pinned `tzdata==2026.6` in `backend/pyproject.toml` and `backend/uv.lock`; the same request returned `200` with `items=[]` after the fix |
| Browser console reported duplicate React keys on Detection Workbench and Threat Intelligence | Four `Encountered two children with the same key` warnings appeared when limitations from multiple API responses contained identical strings | Deduplicated the merged limitations arrays in `DetectionWorkbenchPage.tsx` and `ThreatIntelPage.tsx`; a fresh browser pass reported zero console errors, zero page errors, and zero failed API responses |

The post-fix browser pass loaded all 23 permission-filtered navigation routes through the Vite API proxy, verified login and `Session verified`, and found no console errors, page errors, error-boundary text, or failed `/api/` responses.

Final localhost gates after these fixes passed: backend `266 passed in 284.65s (0:04:44)` with local Redis disabled and in-memory rate limiting for the test process only, and frontend `77 passed` Vitest tests plus `21 passed` Playwright E2E tests. The temporary local `TRUSTED_HOSTS` value was cleared after it caused ASGI test-client host rejection; development server access remained available through `localhost`/`127.0.0.1`.

## Deployment boundaries verified

- Browser traffic reaches the API through the same origin as the frontend: `/api/v1/...` on `127.0.0.1:8080`. The Vite dev proxy is not used in the Compose deployment.
- PostgreSQL, Redis, and API have no published host ports. Only `web` and the optional `proxy` publish to `127.0.0.1` by default.
- Compose sets Redis-backed shared login rate limiting, Redis readiness, `TRUST_PROXY_HEADERS=true`, security headers, response simulation, read-only directory mode, and disabled Wazuh/directory integration modes by default.
- Evidence is stored in the private `evidence_data` volume at `/app/var/evidence`, outside the web root.
- The optional TLS profile uses operator-supplied `fullchain.pem` and `privkey.pem`; it was not smoke tested because no certificate was provided and no key was committed.
- CI secrets are generated per job. Local smoke secrets were generated in a transient shell and were not written to the repository.

## Residual vulnerability and risk register

| ID | Risk | Impact | Disposition |
| --- | --- | --- | --- |
| RV-012 | TLS proxy profile was not exercised with real certificates | Proxy/TLS behavior is unproven despite reviewed config | Untested; use operator-supplied certs in a private deployment before relying on it |
| RV-013 | Hosted GitHub Actions was not executed | Local command reproduction is not hosted CI evidence | Workflows created; local results recorded |
| RV-014 | Container vulnerability scanning was not added | Image CVEs could remain | Untested; no pinned scanner was introduced |
| RV-015 | Compose uses one PostgreSQL role and application-level audit append-only behavior | Privileged DB or backup writer can still alter records | Accepted lab limitation; role separation and tamper-resistant backups remain unimplemented |
| RV-016 | Restore test used a disposable database in the same PostgreSQL instance | Full disaster recovery, off-host restore, and evidence volume restore remain unproven | One logical restore test passed with matching table counts; broader DR is untested |
| RV-017 | Live integrations and public deployment remain unavailable | No real telemetry, directory, provider, model, or response behavior is proven | Out of scope; disabled/fixture behavior remains explicit |
| RV-018 | Worker and OpenSearch remain unimplemented | Roadmap wording asked for both, but no such component exists | PD-001 applied; recorded N/A, not deployed or tested |
| RV-019 | `TRUST_PROXY_HEADERS=true` is correct only when the proxy overwrites forwarded headers | A misconfigured edge could allow header spoofing | Documented; operator must configure the edge or omit TLS profile correctly |
| RV-020 | Playwright tests use mocked APIs | Deployed browser behavior is not proven by E2E suite | Compose smoke verified origin/health/login/authorized API; E2E remains local/mocked |
| RV-021 | Historical global Python environment contains unrelated vulnerable packages | A non-venv `pip_audit` invocation can report false positives | CI and local audit use the activated project environment; project venv audit is clean |

## Final product acceptance matrix

| Final acceptance item | Phase 12 disposition |
| --- | --- |
| Start using documented commands | Pass; Compose config, build, up, health, and down were smoke tested. |
| Apply migrations | Pass; head `0011_phase11_security_hardening`, no drift. |
| Connect frontend and backend | Pass; same-origin `/api` through nginx with dev proxy unused. |
| Authenticate and authorize users | Pass; generated bootstrap login and authorized `/api/v1/admin/users` call, plus Phase 11 auth tests. |
| Ingest real authorized lab telemetry | Untested; no authorized live lab is available. |
| Normalize events | Local fixture evidence only; real lab normalization remains untested. |
| Generate reproducible detections | Pass locally from Phase 5/11 evidence; no live telemetry claim. |
| Trace alerts to source evidence | Pass locally from Phase 5/9 evidence. |
| Reconstruct supported attack timelines | Pass locally from Phase 7 evidence; no proven attack-chain claim. |
| Operate without AI | Pass locally; AI is optional and disabled in Compose defaults. |
| Reject unauthorized response actions | Pass locally from Phase 9/11 evidence; response remains simulation-only. |
| Preserve auditable investigation history | Pass locally; database role separation and backup tamper resistance remain unverified. |
| Pass automated tests | Pass locally with the exact plan commands; hosted CI was not executed. |
| Pass documented deployment smoke tests | Pass; health/readiness, root, migrations, login, authorized route, and restore test recorded. |
| Document untested functionality, vulnerabilities, limitations, and risks | This report and updated README/docs list pass, N/A, and untested items explicitly. |

## Changed files

The branch still has no commits, so git shows all repository files as untracked. Phase 12 created or changed these files:

- `.env.example`
- `.github/workflows/backend.yml`
- `.github/workflows/containers.yml`
- `.github/workflows/frontend.yml`
- `backend/.dockerignore`
- `backend/Dockerfile`
- `backend/pyproject.toml`
- `backend/tests/test_phase12_deployment.py`
- `backend/uv.lock`
- `docker-compose.yml`
- `docs/API_DESIGN.md`
- `docs/ARCHITECTURE.md`
- `docs/BACKUP_RESTORE.md`
- `docs/DATABASE_DESIGN.md`
- `docs/DECISIONS.md`
- `docs/DEPLOYMENT.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/PHASE_12_PLAN.md`
- `docs/PHASE_12_REPORT.md`
- `docs/THREAT_MODEL.md`
- `frontend/.dockerignore`
- `frontend/Dockerfile`
- `frontend/nginx.conf`
- `frontend/src/features/detections/DetectionWorkbenchPage.tsx`
- `frontend/src/features/intel/ThreatIntelPage.tsx`
- `infrastructure/nginx/tls.conf`
- `README.md`

## No commit/CI statement

All application results are local. GitHub Actions workflows were authored and the commands were reproduced locally, but hosted CI was not run. The verification above was completed before the initial GitHub backup commit and push, which are recorded in the final localhost/push report. No public deployment, production cutover, Phase 13 work, worker, OpenSearch implementation, or committed secret was made. Disposable Compose containers, networks, and volumes from the smoke test were removed; the pre-existing local Phase 2–11 PostgreSQL container was left untouched.

## Post-push UI/UX upgrade verification

A frontend-only UI/UX upgrade was added after the initial Phase 12 push. It introduced the public homepage at `/`, premium sign-in at `/login`, console at `/dashboard`, a synthetic workspace at `/demo`, the reusable SOC component library, and the explicit frontend-only demo mode. No backend code, migration, RBAC rule, detection/risk/correlation logic, auth flow, live integration, or runtime dependency was changed.

| Check | Result |
| --- | --- |
| `npm run format:check` | Pass; all matched files use Prettier code style |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | 32 test files, 80 tests passed in 21.44s |
| `npm run build` | Vite 8.3.8 build succeeded in 1.39s |
| `npm audit --audit-level=high` | `found 0 vulnerabilities` |
| `npm audit --omit=dev --audit-level=high` | `found 0 vulnerabilities` |
| `npx playwright test` | 24 passed in 2.9m |

Browser verification covered the exact hero copy, public navigation anchors, `/demo` demo labeling and synthetic tables, sign-in form accessibility, unauthenticated console redirect, seeded-session console navigation, permission-filtered links, MFA flows, incident evidence workflow, and all pre-existing Phase 11 UI checks. Two initial E2E assertion issues were corrected: the password field locator is now role-scoped to avoid the show/hide button, and the synthetic event table now has an explicit accessible label. No application behavior was changed to satisfy either assertion.

## Post-push SOC theme and dashboard upgrade verification

A second frontend-only upgrade added persistent dark/light SOC themes, a pre-paint theme bootstrap, theme-aware CSS tokens across public and console routes, global console search, operational notices, session status, real public health/readiness probes, severity-filtered event volume, sparkline trends, a synthetic threat relationship map, and additional clearly labeled demo events and alerts. No backend code, migration, RBAC rule, detection/risk/correlation logic, auth flow, live integration, or runtime dependency was changed.

| Check | Result |
| --- | --- |
| `npm run format:check` | Pass; all matched files use Prettier code style |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | 33 test files, 82 tests passed in 24.98s |
| `npm run build` | Vite 8.3.8 build succeeded in 2.52s |
| `npm audit --audit-level=high` | `found 0 vulnerabilities` |
| `npm audit --omit=dev --audit-level=high` | `found 0 vulnerabilities` |
| `npx playwright test` | 26 passed, including public and console theme persistence |

Browser verification covered the public and console theme switchers, persistence across navigation, dashboard severity filters, health probe presentation without inferred metrics, synthetic threat relationship labeling, demo-mode labeling, and all previous public/sign-in/console/Phase 11 checks. E2E selectors were scoped to headings and the main content region to avoid ambiguous matches after the dashboard gained additional status headings.
