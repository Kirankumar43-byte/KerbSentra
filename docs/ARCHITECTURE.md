# Architecture

KERBSENTRA is an identity-centric security operations platform. This document defines the target architecture. Phase 1 does not include running services, schemas, or user interfaces.

The product name in all packages and interfaces is KERBSENTRA. See [DECISIONS.md](DECISIONS.md).

## System context

```mermaid
flowchart LR
  analyst[SOC analyst browser]
  proxy[Same-site TLS proxy]
  api[KERBSENTRA API]
  worker[Celery workers]
  db[(PostgreSQL)]
  cache[(Redis)]
  search[(OpenSearch)]
  ollama[Ollama optional]
  collector[Authorized lab collector]
  directory[Lab Active Directory and Windows events]

  analyst --> proxy --> api
  api --> db
  api --> cache
  api --> search
  api --> worker
  worker --> db
  worker --> cache
  worker --> search
  worker --> ollama
  collector --> api
  directory --> collector
```

The analyst reaches only the public frontend and the authenticated API through TLS. PostgreSQL, Redis, OpenSearch, Ollama, Windows Server, and the collector listen on a private network. The ingestion route is authenticated, but it is not a public internet service.

## Trust boundaries

| Boundary | Inside | Outside |
| --- | --- | --- |
| Browser | UI state and in-memory access token | API, tokens at rest, telemetry |
| API | Authentication, authorization, validation, orchestration | Analyst, collectors, model |
| Data services | System of record, queue, search index | API and workers only |
| Lab network | Domain controllers, endpoints, Wazuh, collectors | KERBSENTRA production data |
| Model | Sanitized investigation context | Tools, credentials, response execution |

Workers and the API share the database and must use separate database roles when deployment is implemented. The model provider is outside the trust boundary even when it runs locally.

## Backend contexts

Code will live under `backend/app/` when Phase 2 starts. Contexts match the target tree and do not import sideways to reach into another context's tables without a service interface.

| Package | Responsibility | First phase |
| --- | --- | --- |
| `api` | HTTP routers, dependencies, error translation | 2 |
| `core` | Settings, logging, security primitives, database session | 2 |
| `models` | SQLAlchemy models | 2, then expanded by later migrations |
| `schemas` | Pydantic request and response models | 2 |
| `services` | Use-case orchestration shared by routers and workers | 2 |
| `identity` | Directory principals, groups, privilege and risk history | 7, implemented |
| `ingestion` | Authenticated intake, deduplication, normalization | 4 |
| `detections` | Deterministic rule evaluation and fixtures | 5 |
| `correlation` | Entity links, timelines, attack-graph projection | 7, implemented |
| `ai` | Provider interface, prompt minimization, schema validation | 8, implemented |
| `incidents` | Cases, notes, evidence metadata, reports | 9, implemented |
| `response` | Simulation-only execution; gated live execution later | 9, implemented |
| `integrations` | Wazuh, threat-intel providers, directory sync | 4, 6; Phase 10 adds the intel adapter subset |

`identity` and `correlation` are implemented in Phase 7, `ai` in Phase 8, `incidents` and `response` in Phase 9, and the no-provider-first intel/workbench/quality subset in Phase 10. Other phase numbers in this table remain target assignments.

`main.py` wires routers and middleware. Business rules stay in services so tests can run without HTTP.

## Request and event flows

### Operator request

1. The browser sends the in-memory access token.
2. The API validates the signature, expiry, issuer, and audience, then loads the session and permissions.
3. The handler validates input with Pydantic.
4. The service uses a database transaction.
5. State changes that matter for accountability append an audit record in the same transaction when the action is security-relevant.
6. Errors return a stable code and a message that does not include SQL, stack traces, or secret values.

### Telemetry

1. An authorized collector submits a batch to the ingestion API.
2. The API authenticates the collector and applies a size limit.
3. The raw payload is stored with its source, hash, and receipt time.
4. Normalization produces a canonical event linked back to the raw row.
5. A deduplication key suppresses repeats without deleting the first raw record.
6. Phase 5 detection does not fire automatically on intake. It runs only through bounded replay or fixture-test APIs and reads stored `normalized_events`. Phase 7 now correlates stored Phase 5 and Phase 6 evidence deterministically; it does not change detection semantics.
7. OpenSearch indexing remains planned and is not deployed. Phase 5 search and detections read PostgreSQL, so no index failure can delete the PostgreSQL event.

### Investigation

1. An analyst opens an incident built from alerts and linked events.
2. Optional AI receives a reduced view: entities, timeline summaries, rule IDs, and evidence references. It does not receive secrets, full raw authentication blobs, or response credentials.
3. The provider response is validated. On failure, the deterministic incident remains usable.
4. Analysts create response approval requests themselves. Nothing in the AI path creates or executes them.

## Frontend architecture

The frontend is a Vite React TypeScript application implemented from Phase 3 onward. Only routes with a working API or an honest empty state are registered.

| Area | Role |
| --- | --- |
| `src/pages` | Route screens |
| `src/layouts` | Shell, navigation, severity and loading treatment |
| `src/components` | Shared visual components |
| `src/features` | Feature state, forms, and queries |
| `src/hooks` | Reusable view hooks |
| `src/services` | Typed API client |
| `src/types` | Shared TypeScript types |
| `src/lib` | Formatting, severity maps, class helpers |
| `tests` | Vitest and, later, Playwright |

TanStack Query owns server state. React Hook Form and Zod own form validation. The client repeats validation for usability and the API repeats it for enforcement.

Visual direction is a persistent dark/light SOC workspace with layered navy or cool-gray surfaces, restrained cyan/blue accents, accessible contrast, and explicit severity. A single token layer in `frontend/src/index.css` is consumed by shared primitives and feature screens; see [THEME_SYSTEM.md](THEME_SYSTEM.md). Charts use Recharts only for data the API returned or for clearly labeled demo fixtures. Empty, loading, and error states are part of each screen. Navigation items stay unregistered until the screen is real.

## Data ownership

| Store | Owns | Must not own |
| --- | --- | --- |
| PostgreSQL | Operators, authorization, identities, raw and normalized events, alerts, incidents, evidence metadata, approvals, configuration references, audit | Live secrets, model weights, packet captures |
| Redis | Rate limits, short-lived cache, Celery broker data | The only copy of an event or audit record |
| OpenSearch | Search documents derived from normalized events | The only copy of evidence or incidents |
| Local evidence file directory (Phase 9); object storage later | Original uploads stored outside the web root under `backend/var/evidence` (tests use `backend/var/evidence-test`) | Unbounded public uploads, executable file content, and public download URLs |
| Ollama host | Model files | Investigation authority or response execution |

## Detection and analytics boundary

Deterministic rules say whether required events matched configured conditions. Statistical baselines say whether behavior differs from an observed history, and they include the method and the sample size. The UI and the data model keep those result types distinct. A rule without its required telemetry is stored as `not_evaluable`. That result is neither a detection nor a clean pass.

Attack-graph edges are `observed` or `inferred`. An inferred edge is a directory or session relationship. It is not labeled exploitable. Phase 7 implements this separation with evidence-backed risk snapshots, correlations, and statistical anomaly records.

## Configuration and secret handling

Settings load through one typed settings object. Missing required secrets fail startup in environments that need them. Local documentation uses `.env.example`.

| Rule | Detail |
| --- | --- |
| Storage | Environment or a secret manager. Not source code, not committed `.env`, not database secret columns. |
| Rotation | Signing keys, ingestion secrets, and provider keys are replaceable without a schema change. |
| Logging | Structured JSON logs. A redaction list covers authorization headers, cookies, passwords, and ingestion secrets. |
| CORS | Explicit origin list. Credentials and a wildcard origin are not combined. |
| TLS | Required in any shared or production deployment. Local HTTP is limited to loopback. |
| Retention | Durations live in configuration and are enforced by jobs once those jobs exist. Defaults are in the database design. |
| Response | `RESPONSE_MODE` defaults to `simulation`. An empty allowlist means no live response target. |
| AI | `AI_ENABLED=false` skips provider calls. Detection does not check this flag. |

## Proposed repository layout

Created when the corresponding phase adds real files:

```text
KERBSENTRA/
├── frontend/
│   ├── src/{components,pages,layouts,features,hooks,services,types,lib}
│   └── tests/
├── backend/
│   ├── app/{api,core,models,schemas,services,detections,ingestion,correlation,identity,ai,incidents,response,integrations}
│   ├── migrations/
│   └── tests/
├── detection-rules/{sigma,custom,fixtures}
├── lab/{windows-server,sysmon,wazuh,simulations}
├── infrastructure/{docker,opensearch,postgres,monitoring}
├── docs/
├── scripts/
├── .github/workflows/
├── docker-compose.yml
├── .env.example
├── PROJECT_MASTER_PROMPT.md
└── README.md
```

Phase 1 creates `docs/`, the prompt, the example environment file, the gitignore, and this decision record. It does not create `docker-compose.yml` or application packages.

## Operational limits already accepted

- One organization per deployment.
- Lab telemetry only, and only after the lab phase is authorized and connected.
- No live response actions in the initial response module.
- No invented threat-intelligence hits.
- No claim that a hash chain defeats a privileged database attacker.
- AI outage leaves detection and case management available.
- Search outage leaves PostgreSQL records available and marks search degraded.

## Security testing target

Phase 11 tested the implemented system against the OWASP Application Security Verification Standard and the OWASP API Security Top 10 items that apply to this API. Results are recorded in [PHASE_11_REPORT.md](PHASE_11_REPORT.md).

## Phase 6 integration architecture

Phase 6 adds an adapter seam under `backend/app/services/integrations/` for Wazuh and directory sources. Fixture adapters are the only verified implementations. Live adapters are explicit unverified seams and fail closed with `integrations.live_unverified`; they do not perform network calls in this build.

`backend/app/services/integrations_service.py` owns status rows, validation/sync orchestration, bounded fixture polling, and sanitized error recording. `backend/app/services/entities.py` owns identity/asset reconciliation and Windows endpoint views. `backend/app/services/lab.py` owns lab authorization state and the `lab_live` ingestion gate called from `ingestion.py`.

All Phase 6 mutations are synchronous, operator-triggered, permission-checked, and audited. PostgreSQL remains the system of record; no OpenSearch, Celery, scheduler, secret store, or public infrastructure component is added. Integration rows hold secret reference names only, never secret values. The frontend reaches these services only through Zod-validated API client methods and does not fabricate connector health.

## Phase 7 identity intelligence architecture

Phase 7 is implemented as a deterministic analytics layer over stored Phase 4 normalized events, Phase 5 alerts and alert evidence, and Phase 6 identity and asset inventory. PostgreSQL remains the system of record. Schema and route details are in [DATABASE_DESIGN.md](DATABASE_DESIGN.md) and [API_DESIGN.md](API_DESIGN.md).

### Backend contexts

- `backend/app/analytics/` holds the pure calculation modules: `config.py` for bounded, versioned configuration and a config hash; `risk.py` for evidence-backed snapshots and indicator explanations; `correlation.py` for bounded shared-identifier and sequence rules; `privilege.py` for verified or unknown exposure; `timeline.py` for UTC event ordering with source references; and `behavior.py` for statistical baselines and anomalies.
- `backend/app/services/analytics.py` orchestrates bounded loading, deduplication, persistence, read models, and audited recalculation/replay. It never calls a rule engine, a model provider, or a response path.
- `backend/app/api/v1/analytics.py`, `identity_investigation.py`, `correlations.py`, and `timeline.py` expose the API. Server-side `require_permission` checks remain authoritative; `graph.read` controls correlation and graph reads, while `analytics.replay` is limited to administrators.

### Deterministic evidence flow

1. Phase 5 text fields (`identity_name`, `target_identity_name`, `asset_name`, and `source_ip`) remain authoritative for detection semantics. Phase 6 entity foreign keys are consumed as additive metadata for Phase 7 correlation and investigation.
2. Risk recalculation reads scoped events, alerts, stored correlations, privilege observations, and identity inventory. It writes immutable `identity_risk_snapshots` with `identity_risk_indicators`, calculation version, config hash, status, sufficiency, and record-id evidence.
3. Correlation replay reads the same stored records and writes `correlations` with typed `correlation_evidence` references to events, alerts, identities, assets, or privilege observations. Edges are `observed` or `inferred`, include rule id and window metadata, and never claim exploitability.
4. The investigation timeline is assembled from stored normalized events, alert evidence, and correlations. Every entry carries a mandatory `source_event_id`, timestamp reliability, clock-skew detail, and data class. No second timeline table is created.
5. Recalculation and replay are operator-triggered, bounded, idempotent by dedupe key, and audited. Missing telemetry produces `insufficient_telemetry`, `unknown`, or an explicit limitation, not a clean pass.

### Statistical separation

`identity_baselines` and `identity_anomalies` are statistical only. Each record carries its method, method version, period, sample size, sufficiency, and evidence references. Anomalies are labeled `statistical`; they never become deterministic alerts and are never described as confirmed detections.

### Frontend identity pages

React Query pages under `src/features/identity/` are API-backed and permission-aware: Identity Risk Overview, Identity Risk Profile, Identity Investigation Details, Correlation Graph, Attack Timeline, and Privileged Identity Exposure. The graph uses a local SVG projection without a new dependency. All pages preserve data class, loading/error/empty states, and explicit limitations; none ships a fixed inventory.

### Operational limits

Phase 7 adds no AI analysis, response execution, account or endpoint action, live directory or Wazuh connection, live telemetry claim, scheduler, OpenSearch dependency, or proven attack path. Graph edges express stored correlation evidence and timelines are reconstructed investigation sequences, not confirmed chains of exploitation.

## Phase 8 AI investigation architecture

Phase 8 adds an optional model path without changing the deterministic detection or analytics path. Schema and route details are in [DATABASE_DESIGN.md](DATABASE_DESIGN.md), [API_DESIGN.md](API_DESIGN.md), and [AI_INVESTIGATION.md](AI_INVESTIGATION.md).

### Backend AI boundary

- `backend/app/ai/context.py` reads only Phase 7 investigation services. It produces an allowlisted, bounded, cleaned payload with an untrusted-data instruction boundary and canonical SHA-256 request hash.
- `backend/app/ai/provider.py` defines the narrow provider interface. `backend/app/ai/ollama.py` is the only network adapter and requires a private/loopback IP literal, timeout, and response-size limit.
- `backend/app/ai/schemas.py` and `validation.py` enforce a strict closed output schema, evidence IDs known to the context, local MITRE IDs, and non-executing action types.
- `backend/app/services/ai_investigation.py` owns enabled-state checks, rate limiting, provider selection, persistence, audit, and commit. It has no import or call path to response execution, incident management, or directory writes.
- `backend/app/api/v1/ai_investigation.py` exposes run and configuration routes with server-side permissions.

### Failure behavior

AI is disabled by default. Disabled routes fail with HTTP 409 without constructing a provider. Provider failure is stored as `unavailable` and returned as HTTP 503. Invalid model output is stored as `invalid_output` with no response object. Detection, alerting, risk, correlation, graph, privilege, anomaly, and timeline routes are unaffected by these failures.

### Frontend AI workspace

`frontend/src/features/ai/AIInvestigationPage.tsx` is an API-backed, permission-aware workspace. It displays run status, request hashes, validated output, evidence references, limitations, and model configuration. The UI labels all output as model-generated and provides no response-action controls.

### Operational limits

Phase 8 does not add live model verification, incidents, response execution, account or endpoint actions, live directory/Wazuh connections, live telemetry claims, schedulers, OpenSearch dependencies, public model endpoints, or deployment Compose files. The model host remains outside the trust boundary even when it runs locally.

## Phase 9 incident, evidence, and response architecture

Phase 9 adds case management, evidence handling, and a controlled response workflow over stored Phase 4–8 records. Schema and route details are in [DATABASE_DESIGN.md](DATABASE_DESIGN.md) and [API_DESIGN.md](API_DESIGN.md). Migration `0009_phase9_incidents_evidence_response` (revision `0009_phase9_incidents_response`, down revision `0008_phase8_ai_investigations`) is applied locally at Alembic head with no drift from `alembic check`.

### Backend boundary

- `backend/app/services/incidents.py` owns case creation from stored alerts/events, notes, links, case timeline, report, and audited transitions. Legal transitions are `new -> investigating`, `new -> closed`, `investigating -> contained_simulated`, `investigating -> closed`, and `contained_simulated -> closed`; closing needs a closure summary.
- `backend/app/services/evidence.py` canonicalizes stored event bytes for event evidence, hashes raw upload bytes, enforces extension/MIME/size validation, writes files under `backend/var/evidence` (tests use `backend/var/evidence-test`) with opaque names, and records SHA-256 verification and custody entries.
- `backend/app/services/response_simulation.py` owns playbook listing, requests, decisions, single-use simulation execution, and rejection audits. `backend/app/api/v1/incidents.py`, `backend/app/api/v1/response.py`, and their evidence/playbook routers expose the HTTP routes. Reads and writes use `require_audited_permission` so denials carry stable action codes.
- `backend/app/core/config.py` accepts only `RESPONSE_MODE=simulation`. Four enabled simulation playbooks and one disabled reserved live playbook are seeded; no live-response permission is seeded.

### Incident, evidence, and response flow

1. An operator opens a case from stored alert/event ids, adds notes and linked sources, reviews the case timeline/report, and applies an allowed transition. Illegal transitions are rejected and audited.
2. Evidence is collected from canonical event bytes or a bounded raw/JSON upload. Verification recomputes SHA-256 and appends custody metadata. Hash and custody records are integrity metadata, not a guarantee against privileged database or backup writers, and uploads are served only as attachments from outside the web root.
3. A requester creates a response approval from an enabled simulation playbook; creation never executes. A second person approves, and neither the requester nor the approver may execute. Execution rechecks approval, expiry, consumption, target/environment, enabled simulation playbook, and permission, then records a result stating that no external change was made.

### AI link and frontend

`investigation_runs.incident_id` is a nullable link. AI stays subject-scoped; incident investigation routes require `incidents.read` plus `ai.invoke` or `ai.read`, and AI output never triggers a response. The frontend registers `/incidents`, `/incidents/:incidentId`, and `/response` with permission-aware IncidentsPage, IncidentDetailPage, and ResponsePage screens. Incident detail exposes workflow actions, timeline, notes, linked sources, evidence custody/verify/download, and response request/approve/execute; the response page shows playbooks and the approval queue. Simulation-only wording is explicit.

### Operational limits

Phase 9 adds no live response, directory/network/session change, live telemetry, live Wazuh or directory integration, OpenSearch dependency, Redis/Celery worker, Compose deployment, CI verification, or Phase 11 functionality. No commit, push, or deployment was made.

## Phase 10 threat intelligence, analytics, and workbench architecture

Phase 10 adds provider-backed enrichment, derived coverage and telemetry-gap context, feedback review records, risk-history explanation, and deterministic investigation-quality checks over stored Phase 4–9 records. Schema and route details are in [DATABASE_DESIGN.md](DATABASE_DESIGN.md) and [API_DESIGN.md](API_DESIGN.md). Migration `0010_phase10_workbench` (revision `0010_phase10_workbench`, down revision `0009_phase9_incidents_response`) is applied locally at Alembic head with no drift from `alembic check`. See [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

### Backend boundary

- `backend/app/integrations/intel/` owns the strict provider protocol. `build_provider(settings) -> None` is the default no-provider path; `FixtureProvider` emits synthetic data only; `HttpProvider` uses the existing `httpx` dependency with redirects disabled, bounded timeout/response size, and strict validation. No live provider call was made in verification.
- `backend/app/services/intel.py` validates and normalizes `ip`, `domain`, and `sha256` indicators, enforces cache/expiry behavior, writes audited enrichment results, and returns only validated attribution fields. Raw provider bodies, API keys, secret values, and tokens are never returned or written to audit records.
- `backend/app/services/workbench.py` derives `covered`, `partial`, `untested`, and `missing_telemetry` coverage categories from stored rules, versions, fixtures, results, and telemetry health; joins telemetry gaps to affected rules; and records feedback review decisions without editing rules.
- `backend/app/services/analytics.py` projects immutable risk snapshots with stored factors, calculation version, and config hash. `backend/app/services/quality.py` regenerates allowlisted Phase 7 context for a stored AI run and runs `phase10-quality-v1` checks without invoking an AI provider.
- `backend/app/api/v1/intel.py`, `backend/app/api/v1/workbench.py`, and the quality routes in `backend/app/api/v1/ai_investigation.py` expose the HTTP surface. Reads and writes use `require_audited_permission`, so denials carry stable action codes.

### Enrichment, workbench, and quality flow

1. An operator requests enrichment for a validated indicator. With no provider configured, the service returns `not_configured`, writes no indicator/enrichment, and records the empty result. With the fixture provider, stored output is labeled synthetic; with the HTTP provider, only validated, bounded attribution data is persisted and only unexpired `active` enrichments are returned.
2. The workbench combines derived coverage categories, affected-rule telemetry gaps, and feedback reviews. A `rule_change_proposed` decision is advisory; the immutable rule-version workflow remains the only change path.
3. Identity-risk history displays stored snapshot factors without recomputing scores.
4. A quality check reads a stored AI run, regenerates the allowlisted context, validates closed-world references and conservative output shape, persists the result, and returns fixed-code recommendations. It never creates evidence, alerts, incidents, rules, or response actions.

### Frontend and operational limits

The frontend adds API-backed `/threat-intel` and `/detection-workbench` screens, extends `IdentityRiskProfilePage` risk-history detail, and adds a quality-check panel to the AI investigation area. Navigation and titles cover only working destinations. Phase 10 adds no live provider call, deception registration, live telemetry, live Wazuh or directory integration, OpenSearch dependency, Redis/Celery worker, Compose deployment, CI verification, automatic rule mutation, AI-generated evidence, live response, or Phase 11 functionality. No commit, push, or deployment was made.

## Phase 11 security hardening and QA architecture

Phase 11 is a verification-first hardening slice over the Phase 1–10 system plus one narrow runtime capability: optional TOTP MFA. Migration `0011_phase11_security_hardening` (revision `0011_phase11_security_hardening`, down revision `0010_phase10_workbench`) adds MFA state and credential/recovery tables, permits `anonymous` audit actors, and is applied locally at Alembic head with no drift. See [PHASE_11_REPORT.md](PHASE_11_REPORT.md).

### Backend security boundary

- `backend/app/services/mfa.py` owns TOTP enrollment/activation, recovery-code hashing and single-use enforcement, disable/reset state, and audit events. `backend/app/api/v1/mfa.py` exposes self-service routes; `backend/app/api/v1/admin.py` owns reset/enforcement using existing `users.write`.
- `backend/app/services/auth.py` returns a bounded, signed, single-purpose MFA challenge instead of session material when required. Verification creates the same normal session response as password-only login. Challenge tokens are rejected by protected routes.
- `backend/app/core/authorization.py` centralizes audited function/object denial semantics, stable codes, existence/relationship checks, and UUID-safe audit context. `backend/app/api/deps.py` uses those helpers for authenticated and unauthenticated denial paths.
- `backend/app/core/rate_limit.py` uses atomic Redis increment behavior and fails closed when the configured limiter store is unavailable. `backend/app/services/response_simulation.py` converts uniqueness races to audited `409 response.conflict`.
- No production failure-injection endpoint was added. Redis, database, model, provider, and evidence failures are exercised with test-local fakes/monkeypatching and configuration.

### Frontend and test boundary

- `MfaChallenge`, `MfaEnrollment`, `MfaRecovery`, profile, and administration screens connect only to real MFA APIs. Navigation is permission-filtered, and `RequirePermission` plus global 401/403 handling are advisory UI controls; backend authorization remains authoritative.
- `frontend/e2e/` uses Playwright with a local build/preview and mocked API fixtures for 21 Chromium journeys. No hosted browser service or live backend is used.
- Backend evidence is split into route/function authorization matrix tests, MFA lifecycle tests, failure-path tests, and configured-limit boundary tests. OpenSearch-down is recorded N/A because no OpenSearch component exists.

### Operational limits

Phase 11 adds no live provider call, live telemetry, live directory/Wazuh connection, OpenSearch dependency, Redis/Celery worker, Compose deployment, CI pipeline, TLS, backup/restore procedure, live response, or Phase 12 functionality. No commit, push, or deployment was made.

## Phase 12 deployment architecture

Phase 12 adds deployment and CI artifacts around the unchanged Phases 1–11 application boundary. See [DEPLOYMENT.md](DEPLOYMENT.md), [BACKUP_RESTORE.md](BACKUP_RESTORE.md), and [PHASE_12_REPORT.md](PHASE_12_REPORT.md).

### Compose topology

- `docker-compose.yml` defines `postgres`, `redis`, `api`, `web`, and an optional `proxy` profile. PostgreSQL, Redis, and the API are attached to a private network with no published host ports; `web` and `proxy` publish to `127.0.0.1` by default.
- `api` runs the non-root backend image with frozen non-dev dependencies in `/app/.venv`, executes Alembic and CLI commands through `uv run --no-sync --no-dev`, and exposes `/api/v1/health` and `/api/v1/ready` for container health checks. The healthcheck sends the first configured trusted hostname as its Host header.
- `web` runs the non-root nginx image, serves the built SPA, proxies `/api/` to `http://api:8000`, and uses an empty `VITE_API_BASE_URL` so browser calls remain same-origin. The Vite dev proxy is not part of the deployed path.
- Redis is used for shared login rate limiting. PostgreSQL is the system of record. Evidence bytes remain in the private `evidence_data` volume at `/app/var/evidence`, never in the web root.
- PD-001 is applied: no Celery worker, ingestion publisher, or OpenSearch service is introduced. Roadmap wording for those components is N/A.
- The optional `proxy` profile uses `nginxinc/nginx-unprivileged:1.29-alpine` with operator-supplied certificates in `infrastructure/nginx/tls.conf`; no certificate or key is committed. A correctly configured edge must overwrite forwarded headers because the API trusts proxy headers in this profile.

### CI and operator boundary

- `.github/workflows/backend.yml` reproduces the backend lock/sync, Ruff, Pyright, Alembic drift, pytest, and venv `pip-audit` gates.
- `.github/workflows/frontend.yml` reproduces format, lint, typecheck, unit tests, build, audits, and mocked Playwright E2E.
- `.github/workflows/containers.yml` generates throwaway secrets and validates `docker compose config --quiet` plus image builds. Hosted GitHub Actions was not executed locally; the workflow commands were reproduced manually.
- `docs/DEPLOYMENT.md` documents loopback-only startup, migrations, bootstrap login, health checks, and optional TLS; `docs/BACKUP_RESTORE.md` documents logical backup and disposable restore.

### Verified deployment evidence

On 26 November 2026, Compose config/build, image health, same-origin root/health/ready, migration head with no drift, bootstrap login, authorized admin read, and a disposable PostgreSQL restore test passed locally. Table counts matched in source and restored databases. Disposable Compose containers/networks/volumes were removed; no public deployment, production data change, commit, push, tag, or Phase 13 work was performed. TLS with real certificates, hosted CI, container vulnerability scanning, live integrations, backup tamper resistance, and database role separation remain untested or out of scope.
