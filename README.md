# KERBSENTRA

Identity threat intelligence and AI-assisted security operations platform.

**Tagline:** Detect. Correlate. Investigate. Respond.

**Status:** Phases 1–12 are implemented and locally verified: backend foundation, frontend console, secure telemetry ingestion, deterministic detection with a narrow Sigma-compatible subset, alerts, replay, coverage, fixture-backed integration readiness with lab authorization, identity/asset inventory, and integration status APIs, plus deterministic identity intelligence, correlation graph, investigation timeline, statistical behavior anomalies, privilege exposure, optional AI investigation, case-scoped incidents with evidence custody and simulation-only response, Phase 10 threat intelligence and detection workbench, Phase 11 optional TOTP MFA and security QA, and Phase 12 private/loopback Compose deployment, container images, CI workflows, and deployment/backup documentation, plus Phase 13 persistent dark/light SOC themes with semantic design tokens and a responsive, accessible UI pass. Live integrations, live threat-intelligence provider calls, live response, OpenSearch indexing, hosted CI execution, public deployment, full Sigma compatibility, an independent security assessment, worker/Celery, and full CI/CD are not claimed.

## UI overview

The frontend provides two clearly separated experiences that share one persistent, token-driven theme system:

- `/` — public, premium security homepage with animated network visual, platform features, threat intelligence summary, architecture flow, demo statistics, and project footer.
- `/login` — premium operator sign-in with a security-focused hero and accessible form.
- `/dashboard` — permission-aware SOC console with collapsible sidebar, global search, operational notices, persistent dark/light SOC themes, animated metric cards, severity-filtered event volume, activity timeline, real health probes, and an explicitly labeled synthetic threat snapshot in demo mode.
- `/demo` — synthetic SOC workspace that displays fictional identities, endpoints, events, alerts, detections, risk, investigations, incidents, and telemetry with explicit `DEMO DATA` / `DEMO ENVIRONMENT` labeling.

Screenshots:

- `docs/screenshots/homepage.png` — placeholder for the public homepage capture.
- `docs/screenshots/dashboard.png` — placeholder for the console overview capture.
- `docs/screenshots/demo.png` — placeholder for the synthetic demo workspace capture.

### Features

- Persistent dark/light SOC themes with accessible header switchers, pre-paint theme bootstrap, semantic CSS tokens, `#070B14` dark canvas, cool-gray light canvas, cyan/blue accents, and status-specific severity colors.
- Shared token-driven primitives for buttons, cards, inputs, tables, badges, dialogs, dropdowns, alerts, skeletons, charts, and navigation so every registered route inherits the same theme.
- Responsive public navigation with mobile dialog, anchor sections, direct console access, and the same persisted theme switcher.
- Permission-aware console navigation with animated collapsible sidebar, command search (`Ctrl/Cmd+K`), operational notices, live-status indicator, breadcrumbs, page transitions, session status, demo toggle, and operator menu.
- Reusable dashboard components for metrics, sparklines, severity filters, event tables, activity timelines, threat cards, relationship maps, system health probes, shimmer skeletons, empty states, and animated numbers.
- Subtle card entrance, chart, hover, focus, and loading animations with `prefers-reduced-motion` support; theme selection is applied before first paint to avoid a flash.

### Local setup and demo mode

Start the backend and frontend as documented in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), then open `http://localhost:5173`. The public homepage is available without authentication; console routes require an operator session.

Demo mode is off by default. Enable it with either the console header toggle or `VITE_DEMO_MODE=true` in `frontend/.env.local`. The toggle preference is stored in `localStorage` under `kerbsentra.demo-mode`; an environment override always forces demo mode on. Demo data is generated only in the frontend under `frontend/src/data/demoData.ts`, uses fictional `northwind.lab` identities and RFC 5737 addresses, and never calls a backend endpoint. Theme preference is stored separately in `localStorage` under `kerbsentra.theme`, defaults to dark SOC, and applies to both public and console routes. See [THEME_SYSTEM.md](docs/THEME_SYSTEM.md) for token and provider details.

### UI architecture

- `src/pages/` — route pages for public, login, and console experiences.
- `src/components/marketing/` — public navbar, footer, architecture flow, and animated network visual.
- `src/components/dashboard/` — metric cards, sparklines, severity filters, threat network, system health panel, tables, timelines, and badges.
- `src/components/common/` — shared demo banner, animated number, theme switcher, skeleton, empty state, and page header.
- `src/features/theme/` — dark/light SOC theme context, provider, and localStorage preference.
- `src/features/demo/` — demo-mode context and localStorage preference.
- `src/hooks/usePrefersReducedMotion.ts` — shared reduced-motion preference used by animated numbers and charts.
- `src/data/demoData.ts` — synthetic datasets with `data_class: 'demo'`.

Technology stack: React 19, TypeScript, React Router 7, TanStack Query, Tailwind CSS 4, Radix UI primitives, React Hook Form, Zod, Recharts, Lucide icons, Vitest, and Playwright. No runtime UI dependency was added for this upgrade.

### UI verification

| Check | Result |
| --- | --- |
| `npm run format:check` | All matched files use Prettier code style |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | 35 test files, 91 tests passed |
| `npm run build` | Vite 8.3.8 build succeeded in 1.82s |
| `npm audit --audit-level=high` | `found 0 vulnerabilities` |
| `npm audit --omit=dev --audit-level=high` | `found 0 vulnerabilities` |
| `npx playwright test` | 30 passed, including public homepage, dark/light theme persistence, computed SOC tokens, reduced motion, mobile/tablet/desktop navigation, demo workspace, sign-in, unavailable security-control messaging, upgraded console, console routing, permissions, MFA, and incident flows |

Phase 13 theme and responsive UI evidence is in [docs/PHASE_13_REPORT.md](docs/PHASE_13_REPORT.md).

### Authentication verification

| Check | Result |
| --- | --- |
| `python -m ruff format --check app tests migrations` | Pass; 149 files already formatted |
| `python -m ruff check .` | Pass; All checks passed! |
| `node node_modules/pyright/index.js` | Pass; 0 errors, 0 warnings, 0 informations |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `python -m pytest -q` | Pass; 269 tests passed, 1 upstream anyio warning |
| `python -m uv run --extra dev python -m pip_audit` | No known vulnerabilities; local `kerbsentra` package skipped from PyPI audit |
| Live readiness with memory limiter | `{"status":"ready","checks":{"database":"up","redis":"disabled"}}` |
| Live invalid password | `401 auth.invalid_credentials` |
| Live valid login, protected route, logout | `login=200`, `me=200`, `logout=200`, `me_after_logout=401`; access/refresh/CSRF tokens issued without printing values |
| Live rate-limit enforcement | `429 auth.rate_limited` with `Retry-After` after the configured attempt count |
| Redis-down reproduction | `503 security.control_unavailable`; frontend now shows a safe retry message instead of raw backend detail |

The exact root cause, files changed, and remaining limitations are recorded in [docs/AUTH_RATE_LIMIT_VERIFICATION_REPORT.md](docs/AUTH_RATE_LIMIT_VERIFICATION_REPORT.md).

## What this repository contains

| Path | Purpose |
| --- | --- |
| [PROJECT_MASTER_PROMPT.md](PROJECT_MASTER_PROMPT.md) | Engineering requirements supplied for this product. |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Requirements breakdown and explicit non-claims. |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System architecture, module boundaries, and configuration rules. |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | PostgreSQL entities, relationships, indexes, and retention. |
| [docs/API_DESIGN.md](docs/API_DESIGN.md) | Planned API with Phase 2, Phase 4, Phase 5, fixture-backed Phase 6, Phase 7, Phase 8, Phase 9, and Phase 10 subsets marked as implemented. |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) | Threats, mitigations, and residual risk. |
| [docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md) | Phases 1–12 and acceptance criteria. |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture decisions, naming correction, and type-checker decision. |
| [docs/PHASE_1_REPORT.md](docs/PHASE_1_REPORT.md) | Phase 1 inspection findings, checks, risks, and acceptance checklist. |
| [docs/PHASE_2_REPORT.md](docs/PHASE_2_REPORT.md) | Phase 2 implementation, verification commands, results, limitations, and risks. |
| [docs/PHASE_3_REPORT.md](docs/PHASE_3_REPORT.md) | Phase 3 frontend implementation, verification commands, results, limitations, and risks. |
| [docs/PHASE_4_REPORT.md](docs/PHASE_4_REPORT.md) | Phase 4 ingestion, normalization, telemetry views, verification commands, results, limitations, and risks. |
| [docs/PHASE_5_REPORT.md](docs/PHASE_5_REPORT.md) | Phase 5 detection engine, Sigma subset, alerts, replay, coverage, verification commands, results, limitations, and risks. |
| [docs/PHASE_6_PLAN.md](docs/PHASE_6_PLAN.md) | Phase 6 implementation plan and architectural conflict analysis. |
| [docs/PHASE_6_REPORT.md](docs/PHASE_6_REPORT.md) | Phase 6 implementation, verification commands, results, limitations, and risks. |
| [docs/PHASE_7_PLAN.md](docs/PHASE_7_PLAN.md) | Phase 7 implementation plan, scope decisions, and completed-slice status. |
| [docs/PHASE_7_REPORT.md](docs/PHASE_7_REPORT.md) | Phase 7 implementation, verification commands, results, limitations, and risks. |
| [docs/PHASE_9_PLAN.md](docs/PHASE_9_PLAN.md) | Phase 9 implementation plan, rules, permissions, and verification baseline. |
| [docs/PHASE_9_REPORT.md](docs/PHASE_9_REPORT.md) | Phase 9 completion report: scope, deliverables, verification, controls, and limitations. |
| [docs/PHASE_10_PLAN.md](docs/PHASE_10_PLAN.md) | Phase 10 implementation plan, rules, permissions, and verification baseline. |
| [docs/PHASE_10_REPORT.md](docs/PHASE_10_REPORT.md) | Phase 10 completion report: scope, deliverables, verification, controls, and limitations. |
| [docs/PHASE_11_PLAN.md](docs/PHASE_11_PLAN.md) | Phase 11 implementation plan, security scope, conflicts, and verification strategy. |
| [docs/PHASE_11_REPORT.md](docs/PHASE_11_REPORT.md) | Phase 11 completion report: OWASP checklist, verification, limit evidence, dependency review, and residual risks. |
| [docs/PHASE_12_PLAN.md](docs/PHASE_12_PLAN.md) | Phase 12 implementation plan, PD-001 decision, and acceptance matrix. |
| [docs/PHASE_12_REPORT.md](docs/PHASE_12_REPORT.md) | Phase 12 completion report: Compose/container evidence, CI commands, smoke/restore results, risks, and untested items. |
| [docs/AUTHENTICATION_RATE_LIMITING.md](docs/AUTHENTICATION_RATE_LIMITING.md) | Authentication rate-limit backends, fail-closed behavior, and environment rules. |
| [docs/AUTH_RATE_LIMIT_VERIFICATION_REPORT.md](docs/AUTH_RATE_LIMIT_VERIFICATION_REPORT.md) | Root-cause analysis, fix evidence, verification results, and remaining limitations. |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Operator guide for the local/private Compose profile and optional TLS proxy. |
| [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md) | PostgreSQL logical backup, evidence volume backup, and disposable restore procedure. |
| [docs/IDENTITY_RISK_ENGINE.md](docs/IDENTITY_RISK_ENGINE.md) | Deterministic identity risk snapshots, indicators, explanations, and evidence rules. |
| [docs/CORRELATION_ENGINE.md](docs/CORRELATION_ENGINE.md) | Observed/inferred correlations, graph semantics, and evidence boundaries. |
| [docs/ATTACK_TIMELINE.md](docs/ATTACK_TIMELINE.md) | Source-event-backed investigation timeline and reconstruction limits. |
| [docs/WINDOWS_LAB_SETUP.md](docs/WINDOWS_LAB_SETUP.md) | Isolated Windows lab setup guidance; no live lab is claimed. |
| [docs/WAZUH_INTEGRATION.md](docs/WAZUH_INTEGRATION.md) | Wazuh fixture adapter, live connector requirements, and status behavior. |
| [docs/SYSMON_SETUP.md](docs/SYSMON_SETUP.md) | Sysmon event coverage and lab guidance. |
| [docs/AD_INTEGRATION.md](docs/AD_INTEGRATION.md) | Read-only directory sync design and fixture behavior. |
| [docs/TELEMETRY_MAPPING.md](docs/TELEMETRY_MAPPING.md) | Phase 6 telemetry fields, entity links, and fixture mapping. |
| [backend/](backend/) | FastAPI application, SQLAlchemy models, Alembic migration, tests, and tooling. |
| [frontend/](frontend/) | React, TypeScript, Tailwind, shadcn-style UI, API client, auth session handling, and Vitest tests. |
| [.env.example](.env.example) | Configuration template with empty secrets. |
| [.gitignore](.gitignore) | Ignores secrets, dependencies, build output, and lab captures. |

## Phase 2 capabilities

Implemented and callable:

- `GET /api/v1/health` and `GET /api/v1/ready`.
- `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, and `GET /api/v1/auth/me`.
- `GET`/`POST /api/v1/admin/users`, `PATCH /api/v1/admin/users/{id}`.
- `GET /api/v1/admin/sessions`, `POST /api/v1/admin/sessions/{id}/revoke`.
- `GET /api/v1/admin/audit` with optional action and actor filters.
- Argon2id password hashes, HS256 access tokens, rotating refresh tokens, refresh reuse detection, CSRF header validation, login rate limiting, RBAC, audit logs, request IDs, security headers, and explicit CORS.
- CLI bootstrap: `python -m app.cli create-user` and `python -m app.cli list-users`.

## Phase 3 capabilities

Implemented in `frontend/`:

- Operator login, silent session refresh, and logout against the Phase 2 authentication API.
- In-memory access tokens, HttpOnly refresh cookie use, CSRF header handling, and no browser token storage.
- Typed API client with Zod response validation, timeout handling, and API error envelopes.
- Real-data overview from operators, sessions, and audit records; no invented alert or incident counts.
- System Health from `/api/v1/health` and `/api/v1/ready`.
- Administration with searchable operator, session, and audit tables plus confirmed session revocation.
- Profile from `/api/v1/auth/me`.
- Navigation exposes implemented, permission-filtered destinations from Phases 2–11; later modules remain documented, not shown as dead links.

## Phase 4 capabilities

Implemented and callable:

- `POST /api/v1/ingestion/events` with hashed shared collector authentication, idempotent replay, malformed retention, and 413/429 limits.
- `GET /api/v1/events`, `GET /api/v1/events/{id}`, and `GET /api/v1/events/{id}/raw` with permission-separated reads and cursor pagination.
- `GET /api/v1/telemetry/health` and `GET /api/v1/telemetry/gaps` with explicit search-disabled and liveness limitations.
- Normalization for a documented subset of Windows Security, Sysmon, and Wazuh fixture shapes; all Wazuh intake is synthetic-fixture only.
- Live Events and Telemetry Health frontend screens backed only by the implemented APIs.

## Phase 5 capabilities

Implemented and callable:

- Deterministic rule evaluation over stored `normalized_events` only; no model is called by the detection path.
- Immutable rule versions, validation, native authoring, narrow Sigma subset import with provenance, enable/disable, and synthetic fixture tests.
- Bounded synchronous replay with event/rule/time limits, deduplication, grouping, suppression, and audit records.
- Alerts with normalized-event evidence, status, assignment, analyst feedback, notes, filtering, and cursor pagination.
- Rule/test/alert/coverage APIs with Phase 5 RBAC permissions and route-level authorization.
- Detection Rules, Alerts, and Coverage frontend screens backed by Zod-validated API methods.

## Phase 6 capabilities

Implemented and callable:

- `GET /api/v1/integrations/status`, `POST /api/v1/integrations/validate`, `POST /api/v1/integrations/sync`, `POST /api/v1/integrations/ingest-fixture`, and `GET /api/v1/integrations/windows-endpoints`.
- `GET /api/v1/lab/status`, `GET`/`POST /api/v1/lab/authorizations`, and `POST /api/v1/lab/authorizations/{id}/revoke`.
- `GET /api/v1/identities` and `GET /api/v1/assets` with cursor pagination and filters.
- Lab authorization gate for `lab_live` ingestion; fixtures remain usable when no lab exists.
- Read-only directory fixture sync with idempotent identity/asset reconciliation.
- Backend-backed Integrations, Directory Sync, Identity Inventory, Asset Inventory, Windows Endpoints, and Lab Authorization screens.
- New permissions: `integrations.read`, `integrations.write`, `integrations.sync`, `identities.read`, `assets.read`, and `lab.authorize`.

At the end of Phase 6, not implemented and not callable were full Sigma compatibility, AI investigation, incidents, response execution, threat intelligence, deception registration, live Wazuh integration, live directory integration, OpenSearch indexing, and deployment Compose files. Later phases added AI investigation (Phase 8), incidents/simulation-only response (Phase 9), and the local intel/workbench subset (Phase 10); deception registration and live connectors remain unimplemented.

## Phase 7 capabilities

Implemented locally from stored events, alerts, identities, assets, and fixture-backed data:

- Deterministic identity risk snapshots with versioned indicators, explanations, evidence references, sufficiency/status, and history; no AI or model call.
- Persisted observed/inferred correlations with supporting record IDs, rule versions, bounded windows, and a read-only node/edge graph; no `exploitable` claim.
- Investigation timeline assembled from source events, alert evidence, and correlations in UTC order; wording says reconstructed investigation sequence, not proven attack chain.
- Statistical behavior baselines and anomalies labeled with method, version, sample size, and sufficiency; stored separately from deterministic alerts.
- Evidence-backed privilege exposure classification, including unknown status where telemetry does not support a claim.
- Six frontend pages/routes: Identity Risk Overview, Identity Risk Profile, Identity Investigation Details, Correlation Graph, Attack Timeline, and Privileged Identity Exposure.

At the end of Phase 7, not implemented and not claimed were AI investigation, incidents, response actions, live telemetry or live directory/Wazuh connections, and a proven attack chain. Later phases added AI investigation (Phase 8), incidents/simulation-only response (Phase 9), and local threat-intelligence/workbench capabilities (Phase 10). OpenSearch indexing and deployment Compose files also remain out of scope.

## Local verification

Recorded on 25 November 2026:

| Check | Result |
| --- | --- |
| `uv lock` and `uv sync --extra dev` | Pass; `backend/uv.lock` created |
| PostgreSQL 17 container on `127.0.0.1:55432` | Phase 2 historical result; databases created. Port changed to `55448` in Phase 4. |
| Alembic `upgrade head`, `downgrade base`, `upgrade head` | Pass on both databases |
| Schema and seed verification | Pass; 8 Phase 2 tables, 4 roles, 5 permissions, 10 role-permission rows |
| `python -m pytest -q` | 27 passed |
| `ruff format .` and `ruff check .` | Pass |
| Pyright strict type check | 0 errors, 0 warnings |
| Real Uvicorn health and readiness requests | HTTP 200 for `/health` and `/ready` |
| CLI bootstrap and list users | Pass |

Mypy 2.4.1 was replaced by Pyright 1.1.414 because the workstation Application Control policy blocked the compiled `mypy.internal` module. See ADR-018.

Frontend checks recorded on 25 November 2026 with Node 24.12.0 and npm 11.6.2:

| Check | Result |
| --- | --- |
| `npm install` with exact pinned versions | Pass; `frontend/package-lock.json` created |
| `npm run format:check` | Pass; all matched files use Prettier style |
| `npm run lint` | Pass |
| `npm run typecheck` | Pass |
| `npm test` | 5 files passed, 10 tests passed |
| `npm run build` | Pass; production build emitted, with a chunk-size warning |
| Vite proxy to live backend `/api/v1/health` and `/api/v1/ready` | HTTP 200 for both |

Phase 4 checks recorded on 25 November 2026:

| Check | Result |
| --- | --- |
| PostgreSQL container on `127.0.0.1:55448` | Pass; original data volume preserved |
| `python -m alembic upgrade head` | Pass; current revision `0003_constraint_alignment (head)` |
| `python -m alembic check` | Pass; `No new upgrade operations detected.` |
| `python -m ruff format --check app tests migrations` | Pass; 55 files already formatted |
| `python -m ruff check .` | Pass |
| `node node_modules/pyright/index.js` | Pass; 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | 42 passed, 1 upstream anyio warning |
| `npm run format:check`, `npm run lint`, `npm run typecheck` | Pass |
| `npm test` | 7 files passed, 13 tests passed |
| `npm run build` | Pass; production build emitted with a chunk-size warning |
| Live Uvicorn/Vite smoke through frontend origin | HTTP 200 for health, readiness, `/`, `/live-events`, `/telemetry-health`; HTTP 401 for unauthenticated API reads |

Phase 5 checks recorded on 25 November 2026:

| Check | Result |
| --- | --- |
| `python -m alembic upgrade head` / `python -m alembic current` | Pass; current revision `0005_alert_assignment (head)` |
| `python -m alembic check` | Pass; `No new upgrade operations detected.` |
| `python -m ruff format --check app tests` | Pass; 62 files already formatted |
| `python -m ruff check .` | Pass |
| `node node_modules/pyright/index.js` | Pass; 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | 122 passed, 1 upstream anyio warning |
| `npm run format:check`, `npm run lint`, `npm run typecheck` | Pass |
| `npm test` | 10 files passed, 20 tests passed |
| `npm run build` | Pass; production build emitted with a chunk-size warning |

Phase 6 checks recorded on 25 November 2026:

| Check | Result |
| --- | --- |
| `python -m alembic upgrade head` / `python -m alembic check` | Pass; current revision `0006_phase6_integrations`, no drift |
| `python -m ruff format --check app tests migrations` | Pass |
| `python -m ruff check .` | Pass |
| `node node_modules/pyright/index.js` | Pass; 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | 128 passed, 1 upstream anyio warning |
| `npm run format:check`, `npm run lint`, `npm run typecheck` | Pass |
| `npm test` | 13 files passed, 26 tests passed |
| `npm run build` | Pass; production build emitted with the existing chunk-size warning |

Phase 7 checks recorded on 25 November 2026:

| Check | Result |
| --- | --- |
| `python -m alembic upgrade head` / `python -m alembic current` | Pass; current revision `0007_phase7_identity_intel (head)` |
| `python -m alembic check` | Pass; `No new upgrade operations detected.` (no ops) |
| `python -m ruff format --check app tests migrations` | Pass; 99 files unchanged |
| `python -m ruff check .` | Pass |
| `node node_modules/pyright/index.js` | Pass; 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | Pass; 143 passed, 1 upstream anyio warning |
| `npm run format:check`, `npm run lint`, `npm run typecheck` | Pass |
| `npm test` | Pass; 17 files passed, 35 tests passed |
| `npm run build` | Pass; production build emitted with the existing chunk-size warning |

Phase 8 checks recorded on 26 November 2026:

| Check | Result |
| --- | --- |
| `python -m alembic upgrade head` / `python -m alembic current` | Pass; current revision `0008_phase8_ai_investigations (head)` |
| `python -m alembic check` | Pass; `No new upgrade operations detected.` (no ops) |
| `python -m ruff format --check app tests migrations` | Pass; 110 files already formatted |
| `python -m ruff check .` | Pass |
| `node node_modules/pyright/index.js` | Pass; 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | Pass; 151 passed, 1 upstream anyio warning |
| `npm run format:check`, `npm run lint`, `npm run typecheck` | Pass |
| `npm test` | Pass; 19 files passed, 40 tests passed |
| `npm run build` | Pass; production build emitted with the existing chunk-size warning |

Phase 8 adds an optional AI investigation assistant over stored Phase 7 context. It is disabled by default, fails closed, validates output against a closed schema, and never performs response actions. See [docs/PHASE_8_REPORT.md](docs/PHASE_8_REPORT.md) and [docs/AI_INVESTIGATION.md](docs/AI_INVESTIGATION.md).

## Phase 9 capabilities

Implemented and locally verified on 26 November 2026 with migration `backend/migrations/versions/0009_phase9_incidents_evidence_response.py` (Alembic revision `0009_phase9_incidents_response`, down revision `0008_phase8_ai_investigations`). The local database is at Alembic head and `alembic check` reported no new upgrade operations.

- Cases opened from stored alerts/events with notes, links, timeline, generated report, and audited transitions: `new -> investigating`, `new -> closed`, `investigating -> contained_simulated`, `investigating -> closed`, and `contained_simulated -> closed`. Closing requires a closure summary; illegal transitions are rejected and audited.
- Evidence collected from canonical event bytes or bounded raw/JSON uploads, with extension/MIME/size validation, SHA-256 verification, and custody records. Files live outside the web root under `backend/var/evidence` (tests use `backend/var/evidence-test`) and are gitignored. Hash and custody are integrity metadata, not tamper-proof against privileged database or backup writers.
- Simulation-only playbooks with second-person approval: requesters cannot approve or execute, and approvers cannot execute. Replayed, expired, live, disabled, and unauthorized attempts are rejected; no live directory, network, or session change is made. Four enabled simulation playbooks and one disabled reserved live playbook are seeded; no live-response permission is seeded.
- Permissions `incidents.read`, `incidents.write`, `evidence.read`, `evidence.write`, `response.read`, `response.request`, `response.approve`, and `response.execute`: read for all roles, write/request for Super Administrator/SOC Administrator/SOC Analyst, and approve/execute only for Super Administrator/SOC Administrator. Unauthorized reads and writes are audited with denial action codes through `require_audited_permission`.
- Thin AI link: `investigation_runs` has a nullable `incident_id`; AI stays subject-scoped, incident investigation routes require `incidents.read` plus `ai.invoke` or `ai.read`, and AI output never triggers response.
- Frontend `/incidents`, `/incidents/:incidentId`, and `/response` pages with workflow actions, timeline, notes, linked sources, evidence custody/verify/download, and response request/approve/execute. Simulation-only wording is explicit.

Not implemented and not claimed in Phase 9: live response, live telemetry or directory/Wazuh integration, OpenSearch/Redis/Celery/Compose claims, CI verification, commit/push/deploy, or Phase 11 work. See [docs/PHASE_9_REPORT.md](docs/PHASE_9_REPORT.md).

Phase 9 checks recorded on 26 November 2026:

| Check | Result |
| --- | --- |
| Alembic head / `python -m alembic check` | Local DB at head; `No new upgrade operations detected.` |
| `python -m ruff format --check app tests migrations` | Pass; 120 files already formatted |
| `python -m ruff check .` | Pass; All checks passed |
| `node node_modules/pyright/index.js` | Pass; 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | Pass; 158 passed, 1 warning in 99.45s; the warning is anyio/PytestRemovedIn10Warning from installed dependencies, not project code |
| `npm run format:check` | Pass; all files formatted |
| `npm run lint` / `npm run typecheck` | Pass; clean |
| `npm test` | Pass; 21 test files, 44 tests passed |
| `npm run build` | Pass; only the Vite large-chunk warning |

`python -m pyright --version` is unavailable in this workstation environment; use the pinned Node runner shown above. No CI pipeline exists before Phase 12, so these results are local and CI-compatible, not CI-verified.

## Phase 10 capabilities

Implemented and locally verified on 26 November 2026 with migration `backend/migrations/versions/0010_phase10_workbench.py` (Alembic revision `0010_phase10_workbench`, down revision `0009_phase9_incidents_response`). The local database is at Alembic head and `python -m alembic check` reported `No new upgrade operations detected.`

- Provider-backed indicator enrichment with no-provider-first behavior: an empty provider returns `not_configured`, stores no indicator/enrichment, and keeps fixture output explicitly synthetic. No live provider call was made during verification.
- Derived coverage categories `covered`, `partial`, `untested`, and `missing_telemetry` with precedence `missing_telemetry` > `untested` > `partial` > `covered`; missing telemetry is never a clean pass.
- `/detection-workbench` combines coverage, telemetry gaps, and feedback reviews. Review decisions are `reviewed`, `rule_change_proposed`, and `closed_no_change`; no silent rule mutation occurs.
- Identity-risk history shows stored factors, calculation version, and config hash without recomputing scores.
- Deterministic investigation-quality checks use `phase10-quality-v1`, regenerate allowlisted Phase 7 context, report check codes and bounded recommendations, and never create evidence, alerts, incidents, rules, or response actions.
- Permissions `intel.read` for all four roles and `intel.write` for Super Administrator, SOC Administrator, and SOC Analyst; new routes use audited permission dependencies. No `intel.configure` route or permission was added.
- Frontend `/threat-intel` and `/detection-workbench` pages, updated navigation, and quality-check panel are API-backed. No new npm dependency was added.

Not implemented and not claimed in Phase 10: live threat-intelligence calls, deception registration, live Wazuh/directory/telemetry connections, OpenSearch/Redis/Celery/Compose claims, CI verification, commit/push/deploy, automatic rule mutation, AI-generated evidence, live response, or Phase 11 work. See [docs/PHASE_10_REPORT.md](docs/PHASE_10_REPORT.md).

Phase 10 checks recorded on 26 November 2026:

| Check | Result |
| --- | --- |
| Alembic head / `python -m alembic check` | `0010_phase10_workbench (head)`; `No new upgrade operations detected.` |
| `python -m ruff format --check app tests migrations` | Pass; 138 files already formatted |
| `python -m ruff check .` | Pass; All checks passed! |
| `node node_modules/pyright/index.js` | Pass; 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | Pass; 170 tests passed, 1 warning: `PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.` from installed anyio dependencies |
| `npm run format:check`, `npm run lint`, `npm run typecheck` | Pass |
| `npm test` | Pass; 26 test files, 53 tests passed |
| `npm run build` | Pass; emitted the normal hashed JS/CSS assets |

## Phase 11 capabilities

Implemented and locally verified on 26 November 2026 with migration `backend/migrations/versions/0011_phase11_security_hardening.py` (Alembic revision `0011_phase11_security_hardening`, down revision `0010_phase10_workbench`). The local database is at Alembic head and `python -m alembic check` reported `No new upgrade operations detected.`

- Optional TOTP MFA: enrollment, activation, status, login challenge, TOTP/recovery verification, disable, single-use recovery codes, recovery regeneration, expiry, MFA rate limits, and admin reset with reason. Password-only login remains unchanged for users without active/required MFA, and challenge tokens cannot authenticate normal routes.
- MFA APIs under `/api/v1/auth/mfa/*` and `POST /api/v1/admin/users/{id}/mfa/reset`; no new `mfa.*` permission was added, and admin reset requires `users.write`.
- Audited function/object authorization denials with stable `authz.function_denied`, `authz.object_denied`, and `authz.not_found` codes; audit context serializes UUIDs safely and never includes secrets, codes, tokens, raw provider bodies, or stack traces.
- Limiter and response hardening: atomic limiter increments, fail-closed `503 security.control_unavailable`, stable `409 response.conflict` on uniqueness races, and audited replay/expiry/self-approval/self-execution/unauthorized execution attempts.
- Backend security evidence: route/function authorization matrix, MFA lifecycle, malformed logs/timezone/clock skew, missing telemetry, model/Redis/database failure simulation, OpenSearch N/A recording, evidence abuse, unavailable intel, and configured-limit boundaries.
- Frontend: MFA challenge/enrollment/recovery UI, permission-filtered navigation, `RequirePermission`, global 401/403 handling, session state, advisory AI/intel/response labels, and unavailable quality-check surfacing.
- Local Playwright E2E harness with 21 Chromium tests over login/MFA, unauthenticated redirect, session restore/logout, permission filtering, event/telemetry, rule/alert/coverage/workbench, AI success/failure/denial, identity/correlation/timeline, incident evidence/closure, intel states, response simulation/denial, read-only controls, and admin MFA reset reason.

Not implemented and not claimed in Phase 11: live integrations, live response, OpenSearch/Celery/Compose/CI, database role separation, backup tamper resistance, independent security assessment, commit/push/deploy, or Phase 12 work. See [docs/PHASE_11_REPORT.md](docs/PHASE_11_REPORT.md).

Phase 11 checks recorded on 26 November 2026:

| Check | Result |
| --- | --- |
| Alembic head / `python -m alembic check` | `0011_phase11_security_hardening (head)`; `No new upgrade operations detected.` |
| `python -m ruff format --check app tests migrations` | Pass; 147 files already formatted |
| `python -m ruff check .` | Pass; All checks passed! |
| `node node_modules/pyright/index.js` | Pass; 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | Pass; 249 tests passed, 1 upstream anyio warning |
| Targeted Phase 11 backend tests | Pass; 79 tests passed, 1 upstream anyio warning |
| `npm run format:check` / `npm run lint` / `npm run typecheck` | Pass |
| `npm test` | Pass; 30 test files, 77 tests passed |
| `npm run build` | Pass; hashed JS/CSS assets emitted |
| `npx playwright test --reporter=dot` | Pass; 21 E2E tests passed |
| `npm audit --audit-level=high` | Pass; 0 vulnerabilities reported |

## Phase 12 deployment capabilities

Implemented and locally verified on 26 November 2026:

- `backend/Dockerfile` builds a non-root API image from `python:3.12.12-slim`, pinned uv 0.13.10, and `uv sync --frozen --no-dev --no-editable`; the image healthcheck calls `/api/v1/health` and `/api/v1/ready` with a trusted Host header.
- `frontend/Dockerfile` builds static assets with Node 24.12.0 and serves them from non-root `nginxinc/nginx-unprivileged:1.29-alpine`; `frontend/nginx.conf` proxies `/api/` to the API on the same origin.
- `docker-compose.yml` runs `postgres`, `redis`, `api`, `web`, and an optional `proxy`; data services and the API are private-network only, while published web/TLS ports are bound to loopback. No worker, Celery, ingestion publisher, or OpenSearch service was added under PD-001.
- Compose enables shared Redis login rate limiting, Redis-backed readiness, response simulation, read-only directory mode, and disabled Wazuh/directory integration modes.
- `.github/workflows/` contains backend, frontend, and container workflows using the same commands verified locally. Hosted GitHub Actions was not run.
- `docs/DEPLOYMENT.md` and `docs/BACKUP_RESTORE.md` document the commands that were smoke tested, including `uv run --no-sync --no-dev python -m alembic ...` inside the API image.
- `backend/tests/test_phase12_deployment.py` asserts deployment artifacts and invariants; the final targeted run was `17 passed`.

Phase 12 checks recorded on 26 November 2026:

| Check | Result |
| --- | --- |
| `python -m uv lock --check` / `python -m uv sync --extra dev` | Pass; 74 packages resolved |
| `python -m ruff format --check app tests migrations` | Pass; 148 files already formatted |
| `python -m ruff check .` / `node node_modules/pyright/index.js` | Pass; 0 Pyright errors/warnings/informations |
| `python -m alembic current` / `python -m alembic check` | `0011_phase11_security_hardening (head)`; no drift |
| `python -m pytest -q` | Pass; 266 tests, final project-venv rerun had no warnings |
| `python -m pip_audit` in project venv | No known vulnerabilities; local package skipped from PyPI audit |
| Frontend format/lint/typecheck/test/build | Pass; 77 unit tests and 21 Playwright E2E tests |
| `npm audit --audit-level=high` / `npm audit --omit=dev --audit-level=high` | Pass; 0 vulnerabilities |
| `docker compose config` / `docker compose config --quiet` / `docker compose build` | Pass locally |
| Compose smoke | `root=200 health=200 ready=200`; login and authorized route passed |
| Backup/restore smoke | Disposable database restore matched source table count `47` |

Local Windows verification also found and fixed two runtime defects: `zoneinfo` needed the pinned `tzdata==2026.6` package for the timeline API's default `UTC` zone, and merged limitation lists on the Detection Workbench and Threat Intelligence pages were deduplicated to remove React duplicate-key console warnings. See [docs/PHASE_12_REPORT.md](docs/PHASE_12_REPORT.md).

Not implemented or not claimed in Phase 12: TLS proxy smoke with operator certificates, hosted CI, container vulnerability scanning, database role separation, backup tamper resistance, live integrations, live telemetry, live response, OpenSearch, worker/Celery, public deployment, independent security assessment, or Phase 13. The initial GitHub backup commit/push is recorded in the final localhost/push report. See [docs/PHASE_12_REPORT.md](docs/PHASE_12_REPORT.md).

## Running the backend locally

Set real secrets in the environment or in a gitignored `backend/.env`; the repository-root `.env.example` is the template. Do not commit secrets.

Start PostgreSQL:

```powershell
docker run --name kerbsentra-postgres `
  -e POSTGRES_USER=kerbsentra `
  -e POSTGRES_PASSWORD='<generated-password>' `
  -e POSTGRES_DB=kerbsentra `
  -p 127.0.0.1:55448:5432 `
  -d postgres:17
```

Port `55448` is used because this workstation's Windows TCP excluded range includes `55432`; the original PostgreSQL volume was preserved.

Then:

```powershell
cd backend
uv sync --extra dev
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

For plain Uvicorn local development, keep `REDIS_ENABLED=false` and `RATE_LIMIT_BACKEND=memory` in `backend/.env`. Authentication remains rate limited by an in-process limiter, so Redis is not required. The Compose profile uses shared Redis instead; production rejects the memory backend. Restart Uvicorn after changing either value because settings are cached. See [AUTHENTICATION_RATE_LIMITING.md](docs/AUTHENTICATION_RATE_LIMITING.md).

Create the first operator:

```powershell
$env:KERBSENTRA_BOOTSTRAP_PASSWORD = '<strong-password>'
python -m app.cli create-user `
  --email bootstrap.super@example.com `
  --display-name 'Bootstrap Super Administrator' `
  --role 'Super Administrator' `
  --password-env KERBSENTRA_BOOTSTRAP_PASSWORD
```

Run checks:

```powershell
python -m alembic check
python -m pytest -q
python -m ruff format --check app tests migrations
python -m ruff check .
node node_modules/pyright/index.js
```

Tests use `TEST_DATABASE_URL` when set. Without it, the suite reads `backend/.env` and uses the `kerbsentra_test` database on the same server.

## Running the frontend locally

With the backend running on `127.0.0.1:8000`:

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to the backend. Set `VITE_API_BASE_URL` only for a separately hosted API; leave it empty for the local proxy. Set `VITE_API_PROXY_TARGET` when the backend is not on the default target.

Frontend checks:

```powershell
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
npm run test:e2e:install
npm run test:e2e
```

The Phase 11 E2E suite builds and previews the local frontend on `127.0.0.1:4173` and uses mocked API routes. It does not require or contact a live backend or external service.

## Repository notes

- The product repository is `C:\Users\Kiran Kumar\KerbSentra`. That physical directory name was intentionally not renamed; KERBSENTRA is the product name and `kerbsentra` is the package and project slug.
- The existing repository URL is `https://github.com/Kirankumar43-byte/KerbSentra.git`; the first tracked commit is the Phase 1–12 source backup on branch `master`.
- `.env`, `.env.local`, `backend/.venv/`, `backend/node_modules/`, `frontend/node_modules/`, `frontend/dist/`, caches, and lab captures are gitignored.

## Next step

Phases 1–13 are complete and reported in the phase reports, including [PHASE_13_REPORT.md](docs/PHASE_13_REPORT.md). The authentication rate-limit failure was diagnosed and fixed as recorded in [AUTH_RATE_LIMIT_VERIFICATION_REPORT.md](docs/AUTH_RATE_LIMIT_VERIFICATION_REPORT.md). No live integration, production deployment, or independent security assessment is claimed. Re-read [DECISIONS.md](docs/DECISIONS.md), [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md), [API_DESIGN.md](docs/API_DESIGN.md), [THREAT_MODEL.md](docs/THREAT_MODEL.md), [DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md), and the phase reports before any future work.
