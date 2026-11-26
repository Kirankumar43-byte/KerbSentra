# Phase 4 Report — Secure Event Ingestion, Normalization, and Telemetry Views

**Date:** 25 November 2026  
**Status:** Complete and verified.  
**Repository:** `C:\Users\Kiran Kumar\KerbSentra`  
**Branch:** `master`, no commits made during Phase 4.

## 1. Scope

Phase 4 added authenticated batch intake, raw and normalized event storage, documented normalization for a subset of Windows Security, Sysmon, and Wazuh events, PostgreSQL-backed event search, telemetry health/gaps APIs, and two API-backed frontend screens: Live Events and Telemetry Health.

Phase 5 was not started. Detection rules, alerts, identities, assets, graph views, AI, incident response, OpenSearch, live lab collectors, and public deployment remain unimplemented.

## 2. Implemented features

### Backend

- `POST /api/v1/ingestion/events` accepts authenticated batches with `X-Collector-Token`.
- Collector credentials are SHA-256 hashed and compared with `hmac.compare_digest`; operator bearer tokens are rejected on ingestion.
- Batch and per-event validation, required `data_class`, envelope validation, and explicit clock-skew checks.
- Idempotency by header, event idempotency key, or canonical payload hash; replay returns the original result and key reuse with a different payload returns 409.
- Malformed events remain in `raw_events` with `parse_status = malformed` and never create normalized rows.
- Normalizers for documented subsets of Windows Security 4624, Sysmon process creation, and Wazuh alert fields; unsupported IDs become malformed.
- Raw payloads are retained for traceability while normalized attributes are redacted for known secret fields.
- `GET /api/v1/events`, `GET /api/v1/events/{id}`, and `GET /api/v1/events/{id}/raw` provide filtered, cursor-paginated reads with separate raw-payload permission.
- `GET /api/v1/telemetry/health` and `GET /api/v1/telemetry/gaps` report intake-derived health, gaps, search-disabled status, and limitations.
- Body size, batch length, event payload size, and rate limits are enforced with 413 and 429 responses.
- Three new operator permissions were added: `events.read`, `events.raw.read`, and `telemetry.read`; role-permission rows increased from 10 to 20.

### Frontend

- Live Events shows only normalized events returned by `GET /api/v1/events`, with source, identity, and event-code filters, cursor pagination, manual refresh, and periodic refetching.
- Telemetry Health shows only API records from the health and gaps endpoints, with explicit search-disabled and limitation states.
- Navigation now includes only API-backed destinations: Overview, System Health, Administration, Live Events, and Telemetry Health.
- Dashboard text no longer advertises Telemetry Health as unavailable.

## 3. Files added and changed

### Backend added

- `backend/app/schemas/ingestion.py`
- `backend/app/schemas/telemetry.py`
- `backend/app/services/ingestion.py`
- `backend/app/services/normalization.py`
- `backend/app/services/events.py`
- `backend/app/services/telemetry.py`
- `backend/app/api/v1/ingestion.py`
- `backend/app/api/v1/events.py`
- `backend/app/api/v1/telemetry.py`
- `backend/migrations/versions/0002_phase4_telemetry.py`
- `backend/migrations/versions/0003_association_constraint_alignment.py`
- `backend/tests/test_ingestion.py`
- `backend/tests/test_events.py`
- `backend/tests/test_telemetry.py`
- `backend/tests/fixtures/windows_security_4624.json`
- `backend/tests/fixtures/sysmon_process_create.json`
- `backend/tests/fixtures/wazuh_alert.json`

### Backend changed

- `backend/app/core/config.py`
- `backend/app/core/permissions.py`
- `backend/app/models/entities.py`
- `backend/app/models/__init__.py`
- `backend/app/schemas/events.py`
- `backend/app/api/v1/router.py`
- `backend/app/main.py`
- `backend/tests/conftest.py`
- `backend/tests/test_auth.py`
- `backend/tests/test_admin.py`
- `backend/tests/test_schema.py`
- `backend/tests/test_health.py`
- `backend/.env` was updated locally only to use port `55448`; no secret value was printed or committed.

### Frontend added

- `frontend/src/features/events/LiveEventsPage.tsx`
- `frontend/src/features/telemetry/TelemetryHealthPage.tsx`
- `frontend/tests/LiveEventsPage.test.tsx`
- `frontend/tests/TelemetryHealthPage.test.tsx`

### Frontend changed

- `frontend/src/types/api.ts`
- `frontend/src/services/api.ts`
- `frontend/src/App.tsx`
- `frontend/src/config/navigation.ts`
- `frontend/src/components/layout/Sidebar.tsx`
- `frontend/src/features/dashboard/DashboardPage.tsx`
- `frontend/tests/Sidebar.test.tsx`

### Documentation and root files

- `.env.example`
- `README.md`
- `docs/API_DESIGN.md`
- `docs/DECISIONS.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/PHASE_4_REPORT.md`

## 4. Migration notes

- `0002_phase4_telemetry` created `event_sources`, `raw_events`, `normalized_events`, `telemetry_health`, and the three Phase 4 permissions.
- The first upgrade attempt failed because `op.execute()` was called with bound parameters. The migration was corrected to use `op.get_bind().execute(...)`; transactional DDL rolled back cleanly and the rerun succeeded.
- `python -m alembic check` then found that Phase 2 association tables had primary keys named `uq_user_roles_user_role` and `uq_role_permissions_role_permission`, while the ORM also expected separate unique constraints with those names.
- `0003_association_constraint_alignment` non-destructively renames those primary keys to `pk_user_roles` and `pk_role_permissions`, then creates the expected unique constraints. `alembic check` now reports `No new upgrade operations detected.`
- Final current revision: `0003_constraint_alignment (head)`.

## 5. Environment notes

- The workstation's Windows TCP excluded range was `55348 55447 *`, so the existing PostgreSQL container could not restart on `127.0.0.1:55432`.
- The container was safely recreated with the same `postgres:17` image, environment, network, and preserved volume `71a37ab2226a16712fb599213b6392908beb6e0d9690160dd76c47c168710771:/var/lib/postgresql/data`, using `127.0.0.1:55448:5432`.
- `backend/.env` was updated to port `55448`; readiness reported `database: up`.

## 6. Verification commands and actual results

All backend commands were run in `backend/`; frontend commands were run in `frontend/`.

| Command | Actual result |
| --- | --- |
| `python -m alembic upgrade head` | Pass; current revision `0003_constraint_alignment (head)`. |
| `python -m alembic check` | Pass; `No new upgrade operations detected.` |
| `python -m ruff format --check app tests migrations` | Pass; `55 files already formatted`. |
| `python -m ruff check .` | Pass; `All checks passed!` |
| `node node_modules/pyright/index.js` | Pass; `0 errors, 0 warnings, 0 informations`. |
| `python -m pytest -q` | Pass; `42 passed, 1 warning in 31.29s`. Warning is the upstream anyio `CallSpec2` pytest-plugin deprecation. |
| `npm run format` | Pass; all matched files formatted. |
| `npm run format:check` | Pass; `All matched files use Prettier code style!` |
| `npm run lint` | Pass; no ESLint findings. |
| `npm run typecheck` | Pass; no TypeScript findings. |
| `npm test` | Pass; `Test Files 7 passed (7)`, `Tests 13 passed (13)`, final run 26.00s. |
| `npm run build` | Pass; 2,990 modules transformed; `index-iLEsVv3o.css` 30.67 kB and `index-BtIX49j3.js` 1,020.31 kB (gzip 306.59 kB). Vite reported a chunk-size warning above 500 kB. |

### Backend test coverage

- Windows Security 4624 normalization, storage, detail, raw trace, and secret redaction.
- Sysmon process creation normalization.
- Wazuh offset timestamp conversion to UTC.
- Duplicate batch replay, duplicate counting, and 409 idempotency conflict.
- Malformed retention for invalid envelope, unsupported event id, and clock skew.
- Collector auth failure, wrong secret, missing secret, and operator bearer token rejection.
- Event list filters, pagination, missing event, invalid cursor, and raw-event RBAC.
- Telemetry health, stale source gaps, degraded sources, search-disabled status, and limitations.
- Role-permission matrix and health API version (`0.4.0`).
- Schema tables, 4 roles, 8 permissions, 20 role-permission rows, and aligned unique constraints.
- Oversized request body returns 413.
- Oversized batch returns 413.
- Repeated ingestion returns 429 with `Retry-After`.

### Frontend test coverage

- Live Events renders only API-returned events and handles empty state.
- Filters and cursor pagination call the typed API client with the expected query values.
- Telemetry Health renders health, gaps, search-disabled state, and limitations from API data.
- Sidebar includes the two new API-backed destinations.
- Existing API, auth, dashboard, and login tests continue to pass.

## 7. Live smoke verification

A real Uvicorn process and a real Vite dev server were started, checked, and stopped. Ports 8000 and 5173 were confirmed clear afterward.

| Request | Result |
| --- | --- |
| `GET http://127.0.0.1:8000/api/v1/health` | HTTP 200; `{"status":"ok","service":"KERBSENTRA","version":"0.4.0"}` |
| `GET http://localhost:5173/api/v1/health` | HTTP 200 |
| `GET http://localhost:5173/api/v1/ready` | HTTP 200; `{"status":"ready","checks":{"database":"up","redis":"disabled"}}` |
| `GET http://localhost:5173/api/v1/events` | HTTP 401 without operator or collector credentials |
| `GET http://localhost:5173/api/v1/telemetry/health` | HTTP 401 without operator credentials |
| `GET http://localhost:5173/api/v1/telemetry/gaps` | HTTP 401 without operator credentials |
| `GET http://localhost:5173/` | HTTP 200 |
| `GET http://localhost:5173/live-events` | HTTP 200 |
| `GET http://localhost:5173/telemetry-health` | HTTP 200 |

No authenticated browser login was exercised because no known live operator password was present in the workspace.

## 8. Decisions

- ADR-023: hashed shared collector secret.
- ADR-024: synchronous PostgreSQL-backed ingestion; no Celery worker.
- ADR-025: PostgreSQL search only; no OpenSearch dependency and no liveness claims.
- ADR-026: event identity and asset references remain text until those entities exist.
- ADR-027: normalized event reads, raw payload reads, and ingestion are separately authorized.
- ADR-028: the association-table constraint drift is fixed with a non-destructive forward migration.

## 9. Limitations and untested paths

- Wazuh support is limited to the documented alert shape and fixtures. There is no real Wazuh manager, agent, or lab collector; this is `IMPLEMENTED BUT NOT LIVE-INTEGRATION TESTED`.
- Windows Security and Sysmon support is limited to the documented event subset, not a full event catalog.
- Telemetry health is derived from accepted intake records and does not prove that an endpoint, agent, forwarder, or manager is online.
- Search is served from PostgreSQL. OpenSearch is not deployed, indexed, or tested.
- Identity and asset references are text, not entity foreign keys, because those entities are Phase 6/7 work.
- No detection rules, alerts, replay, or `not_evaluable` behavior exists yet; those are Phase 5.
- No authenticated browser E2E suite was added; component tests and unauthenticated live proxy checks were performed.
- The production JavaScript bundle exceeds Vite's 500 kB warning threshold; route-level splitting is deferred.
- No CI/CD, public deployment, TLS configuration, or full Docker Compose stack was added.
- The shared collector credential is intended for an authorized lab network only.

## 10. Start commands

Backend:

```powershell
cd backend
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Frontend, in a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Keep `backend/.env` and any generated secrets out of version control.

## 11. Acceptance checklist

- [x] Authenticated batch intake and collector credential rejection are tested.
- [x] Duplicate batches do not create a second normalized event.
- [x] Key reuse with a changed payload returns 409.
- [x] Malformed events are retained without normalized rows.
- [x] Every accepted normalized event points at one raw event.
- [x] `data_class` is required, stored, and returned.
- [x] Body, batch, event, and rate limits have explicit settings and 413/429 tests.
- [x] Timezone and clock-skew behavior are tested.
- [x] Event list, detail, and raw endpoints are permission-separated and tested.
- [x] Telemetry health and gaps report only API-derived data and limitations.
- [x] Live Events and Telemetry Health render only API data.
- [x] Backend formatter, linter, type checker, Alembic check, and tests pass.
- [x] Frontend formatter, linter, type checker, Vitest, and build pass.
- [x] Live API and UI smoke checks pass through the Vite origin.
- [x] Phase 5 was not started.
