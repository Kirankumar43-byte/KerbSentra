# Architecture decisions

Decisions below apply from Phase 1. Later phases may supersede one only by adding a new decision that names the decision it replaces. Phase 2 implements the decisions it marks as implemented; later-phase items remain plans.

## ADR-001 — Repository was empty

**Status:** Accepted

The home workspace was not a git repository and contained no KERBSENTRA tree. `CloudSentinel` is an unrelated local Python script set and is out of scope. This repository was created at `C:\Users\Kiran Kumar\KerbSentra` and initialized with git. Phase 1 adds documentation only.

## ADR-002 — Product name is KERBSENTRA

**Status:** Accepted and confirmed by the owner on 25 November 2026

The official product display name is **KERBSENTRA**. The repository slug, Docker project name, and Python package are `kerbsentra`. The engineering prompt originally contained the legacy name `KERVANTA`; that name is rejected and is retained in this decision only as a historical record of the correction. Current documentation, package metadata, API metadata, UI titles, and configuration use KERBSENTRA or `kerbsentra` as appropriate. The physical working directory was not renamed because the owner did not request it; path references therefore still contain the original directory name.

## ADR-003 — Do not scaffold unimplemented modules

**Status:** Accepted

The target tree includes `frontend/`, `backend/`, `detection-rules/`, `lab/`, `infrastructure/`, `scripts/`, and `.github/workflows/`. Those directories are specified in [ARCHITECTURE.md](ARCHITECTURE.md) and will be created in the phase that puts real files in them. Empty packages and placeholder pages would look like a product that cannot run.

## ADR-004 — PostgreSQL is the system of record

**Status:** Accepted

Alerts, incidents, identities, evidence metadata, rules, approvals, and audit records live in PostgreSQL. OpenSearch is a derived search index for normalized events and investigations. If OpenSearch is unavailable, ingestion must still persist raw and normalized events in PostgreSQL, and search features must report degraded health. Redis is a cache, rate-limit store, and Celery broker. Redis is not an event archive.

## ADR-005 — Platform users are not directory identities

**Status:** Accepted

`users` are KERBSENTRA operators (analysts and administrators). `identities` are monitored Active Directory or Windows principals. The two sets use different tables, different identifiers, and different authentication. A match between an operator email and a directory UPN is a documented link, not an automatic privilege grant.

## ADR-006 — Single deployment, not multi-tenant SaaS, in the first release

**Status:** Accepted

The first design is one organization per deployment. Tables do not carry a speculative `tenant_id`. A later multi-tenant design needs its own decision, migration, and authorization tests. Lab and production data still must not share a database.

## ADR-007 — Authentication shape for a split frontend and API

**Status:** Accepted. Implemented in Phase 2 for operator authentication; optional TOTP MFA implemented in Phase 11.

- Access tokens are short-lived JWTs (default 15 minutes).
- Refresh tokens are rotated on use. Reuse of a revoked refresh token revokes the session family.
- Refresh tokens are stored only as hashes.
- Preferred deployment is a same-site reverse proxy so the public frontend and API share a site. In that deployment the refresh token is an `HttpOnly`, `Secure`, `SameSite=Strict` cookie, and cookie-authenticated requests use CSRF protection.
- The access token stays in memory in the browser. It is not written to `localStorage` or `sessionStorage`.
- Cross-site cookie authentication from a public Vercel origin to a private API is not the default. If a later phase requires it, that phase must add `SameSite=None; Secure`, a CSRF double-submit check, and an explicit threat-model update.
- Passwords are hashed with Argon2id. The database never stores the password or a reversible secret.
- Authorization is enforced in the API from roles and permissions. The UI hiding a control is not an access-control boundary.

## ADR-008 — Response actions start in simulation

**Status:** Accepted

`RESPONSE_MODE=simulation` is the only supported mode until a later phase has environment allowlisting, RBAC, human approval, target verification, audit, and failure handling. Simulation writes an audit record and does not change Active Directory, firewalls, or sessions. AI output cannot enqueue a real or simulated action by itself.

## ADR-009 — AI is optional and untrusted

**Status:** Accepted

Deterministic detection, correlation, and incident storage do not call a model. The investigation assistant sends a minimized, sanitized context to a provider interface. The first provider is Ollama with a configurable Qwen 2.5 7B model name. Responses must validate against the investigation schema. Invalid or unavailable model output is stored as a failed investigation run and is not treated as evidence.

## ADR-010 — Telemetry classes stay labeled

**Status:** Accepted

Every event source and fixture set uses one class: `lab_live`, `synthetic_fixture`, or `demo`. Demo records may appear only on screens that say they are demo data. Synthetic fixtures are for detection tests and replay. Lab-live events come from an authorized lab collector. The schema does not have a production-customer telemetry class in Phase 1.

## ADR-011 — Initial dependency targets

**Status:** Accepted as a Phase 2/3 verification list, not a lockfile

Observed on this workstation on 25 November 2026:

| Tool | Version |
| --- | --- |
| Python | 3.12.0 |
| Node.js | 24.12.0 |
| npm | 11.6.2 |
| Docker | 29.6.2 |
| Git | 2.55.0.windows.1 |

Public releases checked the same day, and the constraint they impose:

| Component | Observed release | Constraint for KERBSENTRA |
| --- | --- | --- |
| FastAPI | 0.165.0 (18 November 2026) | Requires Python >= 3.11. Compatible with the installed 3.12.0. Pin the exact version and hash in Phase 2. |
| Tailwind CSS | 4.3.5 | Tailwind 4.2.0 added Vite 8 support. Use the first-party Vite plugin. |
| Vite | 8.3.8 current stable; 7.3.8 still receiving fixes | Phase 3 pins whichever version `create vite` react-ts emits, then confirms Tailwind and Vitest support. |
| React | 19.3.1 | Use the React 19 line. Confirm Recharts and shadcn/ui peer support at install time. |
| TypeScript | 7.0.2 reported as stable by a version index | Do not jump to TypeScript 7 unless the Vite template and shadcn/ui both support it. Otherwise pin the template's TypeScript 5 release. |
| Celery | 5.7.0 | PyPI metadata allows Python >= 3.10. The project README says 5.7.x runs on Python 3.11+ and is the last 5.x line that still supports 3.11, while 5.8 or 6 targets 3.12+. Phase 2 must import the pinned Celery on Python 3.12.0 before locking it. |
| opensearch-py | 3.2.0 | Python >= 3.10 and < 4. OpenSearch server compatibility must be checked against the client matrix when the image is pinned. |
| Pydantic | 2.12.5 seen in a January 2026 dependency update | Use Pydantic v2. Confirm the current 2.x patch while resolving the lockfile. |
| Alembic | 1.18.0 seen in that same update | Use the Alembic 1.18 line or newer 1.x after the resolver runs. |
| SQLAlchemy | 2.0 line confirmed in current FastAPI/PostgreSQL kits | Pin the current 2.0 patch. Do not adopt a 2.1 line without a separate decision. |
| PostgreSQL | A version index listed 19.0 in November 2026 | That listing was not verified on postgresql.org. The initial Docker image target is PostgreSQL 17, chosen because it is a current, widely packaged major. Confirm the official image tag in Phase 2. |

Phase 2 and Phase 3 create lockfiles. This document does not pretend those pins already exist.

### Backend library choices to apply when those phases start

- API: FastAPI with Pydantic v2 models and Pydantic Settings.
- Database access: SQLAlchemy 2.0 async sessions and `asyncpg` in the API. Celery workers may use a synchronous psycopg driver if the worker stack is synchronous. Both paths use parameterized queries.
- Migrations: Alembic only. No startup schema creation in the application.
- Password hashing: Argon2id.
- Tokens: a maintained JWT library such as PyJWT or joserfc, selected in Phase 2 for the one that supports the chosen algorithms and key types. Algorithm is pinned. `none` is rejected.
- Tests: pytest and pytest-asyncio. HTTP tests use a client against the ASGI app and a migrated test database.
- Lint and types: Ruff and Pyright. Mypy 2.4.1 was attempted but blocked by workstation Application Control; see ADR-018.
- Frontend tests: Vitest and Testing Library for components. Playwright for end-to-end flows after the login path exists.

## ADR-012 — Secrets and configuration

**Status:** Accepted

- Configuration comes from the environment.
- `.env.example` lists keys and safe non-secret defaults. Secret values in that file stay empty.
- `.env`, private keys, and lab captures are gitignored.
- Logs must not include passwords, tokens, refresh-token cookies, ingestion secrets, or raw credential material from events.
- Integration secrets live in the secret store or environment, not in `integration_configurations`. That table may store a secret reference name, never the secret value.
- Production TLS terminates at the reverse proxy or managed edge. Compose files for later phases must not publish PostgreSQL, Redis, OpenSearch, or the ingestion port on a public interface.

## ADR-013 — Time and identity of events

**Status:** Accepted

Each raw event stores the source timestamp, the ingest timestamp, the normalized UTC timestamp, the source timezone when known, and the measured clock skew when a collector reports its clock. Detection windows use the normalized UTC timestamp and record which timestamp they used. Deduplication uses a source-scoped idempotency key, not timestamp equality alone.

## ADR-014 — Evidence integrity claims stay narrow

**Status:** Accepted

Evidence records store SHA-256, collector identity, collection time, and an append-only custody history. Documentation and UI copy must not describe the hash chain as proof against an attacker who can write to the database or the backup. Protection depends on restricted database roles, separate backup storage, and operational access control. Those controls are later-phase work and are not claimed as present.

## ADR-015 — No comparative superiority claims

**Status:** Accepted

KERBSENTRA does not document itself as better than Wazuh, Splunk, or Microsoft Sentinel. It also does not copy their navigation or information architecture. Detection text describes what a rule checks and which telemetry it requires.

## ADR-016 — Local workspace artifacts are not product scaffolding

**Status:** Accepted

A re-inspection on 25 November 2026 found an empty `backend/` directory and a `.venv/` containing only Python 3.12.0 and `pip` 23.2.1. They contain no KERBSENTRA source, manifests, migrations, or tests. `.venv/` is gitignored and `backend/` has no tracked content, so a fresh clone contains only Phase 1 documentation. They are treated as local workspace artifacts, not as the Phase 2 backend. Phase 2 creates `backend/` contents deliberately, and Phase 1 makes no application-code claim.

## ADR-017 — Phase 2 operator roles

**Status:** Accepted, supersedes the Phase 1 role list in DATABASE_DESIGN.md

The Phase 1 database document proposed `administrator`, `analyst`, `detection_engineer`, `approver`, and `auditor`. The owner's Phase 2 instruction mandates a different initial set:

| Role | Phase 2 permissions |
| --- | --- |
| `Super Administrator` | All seeded permissions |
| `SOC Administrator` | `users.read`, `users.write`, `sessions.read`, `sessions.revoke`, `audit.read` |
| `SOC Analyst` | No Phase 2 administration permissions; investigation permissions arrive with their feature phase |
| `SOC Viewer` | No Phase 2 administration permissions; read-only feature permissions arrive with their feature phase |

This is a deliberate supersession, not an accidental drift. Later phases add permissions to these roles or add specialist roles only when the corresponding feature and its authorization tests exist. The migration seeds the four roles and the Phase 2 permission rows. Unused future permissions are not seeded.

## ADR-018 — Type checker is Pyright

**Status:** Accepted for Phase 2

Mypy 2.4.1 was pinned, installed, and attempted. Both `uv run mypy app` and `uv run python -m mypy app` were blocked by the workstation Application Control policy while loading the compiled `mypy.internal` module. The project therefore uses Pyright 1.1.414, pinned in `backend/package.json` and `backend/package-lock.json`, with a strict `backend/pyrightconfig.json`. The Python dev dependency on mypy was removed and `backend/uv.lock` was regenerated. Ruff remains the formatter and linter. `reportUnknownMemberType` is disabled because Redis and PyJWT ship partially unknown member types; all Phase 2 application code otherwise passes strict checking.

## ADR-019 — Frontend toolchain is pinned through npm

**Status:** Accepted for Phase 3

Phase 3 uses Vite 8.3.8, React 19.3.1, TypeScript 5.9.3, Tailwind 4.3.5, Vitest 5.1.1, ESLint 10.15.0, and shadcn-style components built directly on Radix, CVA, `clsx`, and `tailwind-merge`. Every dependency is exact-pinned in `frontend/package.json`, and `frontend/package-lock.json` is committed. TypeScript 7.0.2 was rejected because `typescript-eslint@8.74.0` declares a peer range of `>=4.8.4 <6.1.0`. jsdom 27.4.0 was selected instead of 31.0.1 because the workstation has Node 24.12.0 and jsdom 31 requires at least Node 24.15.0.

## ADR-020 — Browser session material stays in memory and HttpOnly cookies

**Status:** Accepted for Phase 3

The access token is kept only in React state. The refresh token remains in the backend-set HttpOnly cookie and is sent with `credentials: 'include'`. The CSRF token returned by login and refresh is copied into a readable, same-site `kerbsentra_csrf` cookie so it can be supplied in `X-CSRF-Token` after a full page reload; no access or refresh token is written to `localStorage`, `sessionStorage`, or a readable cookie. Logout clears the React session and the CSRF cookie regardless of the API response.

## ADR-021 — Navigation lists only working destinations

**Status:** Accepted for Phase 3 and later

The 16-item prompt navigation is the product backlog, not a set of placeholders. Phase 3 renders only Overview, System Health, and Administration because those screens call implemented Phase 2 APIs. Profile is reachable from the operator menu because `GET /api/v1/auth/me` is implemented. Later modules are added to navigation only when their screen renders real API data or an explicit API-backed empty state.

## ADR-022 — Dashboard metrics come from real records only

**Status:** Accepted for Phase 3

The dashboard does not add `GET /api/v1/overview` in Phase 3. It derives operator, MFA, unrevoked session, and audit-event counts from `GET /api/v1/admin/users`, `GET /api/v1/admin/sessions`, and `GET /api/v1/admin/audit`. Alerts, critical alerts, identity risk, assets, telemetry health, detection status, and recent alerts are shown as unavailable with the missing API contract named in the phase report. Recharts renders only audit counts returned by the API.

## ADR-023 — Phase 4 collector authentication uses a hashed shared secret

**Status:** Accepted. Implemented in Phase 4.

`POST /api/v1/ingestion/events` accepts `X-Collector-Token` containing the lab-wide ingestion secret configured by `INGESTION_SHARED_SECRET`. The API stores no collector secret. The presented token is SHA-256 hashed and compared with `hmac.compare_digest` against the configured secret digest. A batch also supplies its source name, source type, and data class; the service creates or reuses the named `event_sources` row after authentication. Operator bearer tokens are rejected on the ingestion route, and collector tokens are not accepted on operator routes. Individual source credentials and mTLS are deferred because no lab collector inventory exists yet; the shared secret is a single lab-network credential and is never a public API credential.

## ADR-024 — Phase 4 ingestion is synchronous and PostgreSQL-backed

**Status:** Accepted. Implemented in Phase 4.

Batch intake validates the envelope with Pydantic, retains each malformed event as a `raw_events` row with `parse_status = malformed`, normalizes accepted events in the request transaction, and commits raw and normalized rows together. No Celery worker is introduced because no queue exists to operate correctly in this phase. Redis is used only through the existing rate limiter when configured; if `RATE_LIMIT_BACKEND=redis` and Redis is unavailable, ingestion fails closed with 503. Body size, batch length, event payload size, and clock skew limits are explicit settings. Duplicate keys do not create a second normalized event; a reused key with different canonical bytes returns 409.

## ADR-025 — Phase 4 search stays in PostgreSQL and health does not claim agent online

**Status:** Accepted. Implemented in Phase 4.

`docs/ARCHITECTURE.md` and `docs/DATABASE_DESIGN.md` describe OpenSearch as a derived index, but no OpenSearch dependency or service is added in Phase 4 because there is no search deployment to verify. Event search is served directly from PostgreSQL with typed filters and cursor pagination. `GET /api/v1/telemetry/health` reports `search.status = disabled` and states that ingestion health is derived from accepted intake records only. It never claims that an agent, syslog forwarder, or Wazuh manager is online. OpenSearch degradation remains a later-phase concern.

## ADR-026 — Phase 4 event entity references are text until identities and assets exist

**Status:** Accepted. Implemented in Phase 4.

The database ERD links `normalized_events` to `identities` and `assets`, but Phase 4 does not create those tables. Normalized events store nullable `identity_name`, `target_identity_name`, and `asset_name` text columns instead of foreign keys, with original identifiers retained in `attributes`. This avoids foreign keys to unimplemented tables and preserves source assertions without inventing resolved entities. Later phases migrate these fields into real entity links.

## ADR-027 — Event reads are separated from raw-event reads and ingestion

**Status:** Accepted. Implemented in Phase 4.

`events.read`, `events.raw.read`, and `telemetry.read` are added as operator permissions. Super Administrator and SOC Administrator receive all three. SOC Analyst and SOC Viewer receive `events.read` and `telemetry.read`; only administrators receive `events.raw.read`. Ingestion uses the collector credential only and is never authorized by operator permissions. This keeps raw payload access stricter than normalized event search while allowing analyst triage of normalized fields.

## ADR-028 — Association-table constraint drift is fixed forward

**Status:** Accepted for Phase 4 verification

The Phase 2 association tables were created with a single named primary key reusing the names intended for their unique constraints. `alembic check` therefore reported two missing unique constraints. Migration `0003_constraint_alignment` renames those primary keys to `pk_user_roles` and `pk_role_permissions`, creates the expected `uq_user_roles_user_role` and `uq_role_permissions_role_permission` unique constraints, and preserves all rows. This is a forward migration; earlier migrations are not rewritten.

## ADR-029 — Phase 5 detection replay is synchronous and bounded

**Status:** Accepted for Phase 5

Detection evaluation runs in the API process over stored `normalized_events`. No Celery worker, queue, OpenSearch index, Redis dependency, or AI provider is required for a rule to fire. Replay requests are limited by event count, rule count, time range, and rate limit before any query executes. This preserves Phase 4's synchronous durability model and avoids claiming an asynchronous worker that the repository does not operate.

## ADR-030 — Phase 5 alert entity references remain text

**Status:** Accepted for Phase 5

Identity and asset tables do not exist until later phases. Alerts therefore copy `identity_name`, `target_identity_name`, `asset_name`, and `source_ip` from normalized events as text instead of inventing foreign keys. Alert evidence still links to immutable normalized event ids, so traceability is preserved. Later phases may migrate these text references into entity relations without changing alert semantics.

## ADR-031 — Phase 5 RBAC separates reading, management, replay, and feedback

**Status:** Accepted for Phase 5

New permissions are `rules.read`, `rules.write`, `rules.replay`, `alerts.read`, and `alerts.feedback`. Super Administrator and SOC Administrator receive all five. SOC Analyst receives read, alert feedback, and no write/replay permission. SOC Viewer receives only rule and alert read permissions. UI controls reflect these permissions, but authorization is enforced on the server. Rule changes, replay, alert state changes, notes, and feedback are audited.

## ADR-032 — Sigma support is a validated data-only subset

**Status:** Accepted for Phase 5

Sigma text is parsed as data and converted into a fixed declarative mapping. Only documented exact-match fields, scalar lists, and boolean conditions are accepted. Aggregations, regex/content modifiers, near/timeframe, field references, dynamic field access, and arbitrary expressions are rejected with stable validation codes. Imported rules remain disabled until an administrator publishes and enables a version. Full Sigma compatibility is not claimed.

## ADR-033 — Alert deduplication, grouping, suppression, and feedback are deterministic

**Status:** Accepted for Phase 5

A match is deduplicated with a stable key derived from rule version, correlation entity, window bucket, and sorted evidence ids. Grouping uses the same identity at a coarser bucket. Suppression is checked per rule version and correlation entity before alert creation and records a `not_evaluable`-independent evaluation reason. Analyst feedback is stored with attribution and audit history; it never silently edits thresholds, disables a rule, or changes future matches.

## ADR-034 — Phase 5 fixtures are synthetic and locally reproducible

**Status:** Accepted for Phase 5

All detection fixtures are `synthetic_fixture` records with committed positive, negative, boundary, duplicate, out-of-order, missing-field, malformed, timezone, and clock-skew cases. The repository has no CI/CD pipeline before Phase 12, so Phase 5 verifies fixtures with the repository's pytest commands and records that CI integration remains a later-phase task. No live lab or production telemetry is used.

## ADR-035 — Phase 6 is a fixture-backed readiness slice

**Status:** Accepted for Phase 6

No authorized Windows/AD lab, Wazuh manager/indexer, event forwarder, Sysmon collector, or lab credential was available. Phase 6 therefore implements contracts, safety gates, status, inventory, and fixture-backed flows, and records the exact blocker instead of claiming live integration. Live adapters remain unverified and return `integrations.live_unverified` (HTTP 501). See [PHASE_6_REPORT.md](PHASE_6_REPORT.md).

## ADR-036 — Lab authorization gates lab-live ingestion

**Status:** Accepted for Phase 6

`lab_live` batches are rejected with HTTP 409 `lab.authorization_required` unless a current, unrevoked authorization covers the source type and host/domain scope. Authorization create and revoke require `lab.authorize`, are audited, and contain no secrets. The same guard is available for future decoy registration; no decoy API is implemented in Phase 6.

## ADR-037 — Identity and asset tables now exist with additive links

**Status:** Accepted for Phase 6; supersedes only the “no tables yet” timing in ADR-026 and ADR-030

Migration `0006_phase6_integrations` creates `identities`, `assets`, `lab_authorizations`, and `integration_statuses`, and adds nullable `identity_id`, `target_identity_id`, and `asset_id` columns to `normalized_events` and `alerts`. Phase 5 text fields remain authoritative for detection semantics. New links are additive metadata for inventory and future correlation; alert meaning and rule behavior do not change.

## ADR-038 — Phase 6 sync is synchronous, read-only, and permission-separated

**Status:** Accepted for Phase 6

Directory and Wazuh operations are operator-triggered, bounded, audited, and synchronous. No Celery worker, scheduler, or public endpoint is introduced. New permissions are `integrations.read`, `integrations.write`, `integrations.sync`, `identities.read`, `assets.read`, and `lab.authorize`. Super Administrator alone receives `lab.authorize`; SOC Administrator receives integration write/sync; Analyst and Viewer roles receive read access only. UI controls reflect permissions but authorization is enforced by the API.

## ADR-039 — Deterministic risk snapshots

**Status:** Accepted for Phase 7

The earlier Phase 6 ADR-038 remains historical and unchanged; Phase 7 ADRs continue from ADR-039. Identity risk is calculated deterministically from stored events, alerts, identities, assets, and configuration, then persisted as immutable calculation snapshots with stable indicator keys, contributions, evidence references, reasons, status, sufficiency, method/calculation version, config hash, and window metadata. No AI provider, model output, analyst feedback, live telemetry, or response action participates in a score. Explanations contain record IDs, rule codes, reasons, and counts only, never raw payloads, passwords, tokens, secret fields, or credentials. See [IDENTITY_RISK_ENGINE.md](IDENTITY_RISK_ENGINE.md) and [PHASE_7_REPORT.md](PHASE_7_REPORT.md).

## ADR-040 — Observed/inferred correlation with no exploitable claim

**Status:** Accepted for Phase 7

Correlations are persisted only from bounded rules over stored records and carry `basis: observed | inferred`, supporting record IDs, rule id/version, time window, and strength. An inferred edge is an evidence-backed hypothesis, not proof of access, control, or exploitability; no `exploitable` field or claim is emitted. Time proximity alone does not create an edge. Graph reads are read-only and do not execute response actions. See [CORRELATION_ENGINE.md](CORRELATION_ENGINE.md) and [PHASE_7_REPORT.md](PHASE_7_REPORT.md).

## ADR-041 — Timeline source-event requirement

**Status:** Accepted for Phase 7

Every investigation timeline entry must reference at least one stored source event ID directly or through alert evidence or a correlation. Entries without a source are rejected by construction and tests; no synthetic narrative is inserted as an event. Timeline copy and UI labels describe a reconstructed investigation sequence in UTC order, not a proven attack chain. See [ATTACK_TIMELINE.md](ATTACK_TIMELINE.md) and [PHASE_7_REPORT.md](PHASE_7_REPORT.md).

## ADR-042 — Statistical anomaly separation

**Status:** Accepted for Phase 7

Behavior baselines and anomalies are deterministic statistical observations with method, method version, period, sample size, parameters, sufficiency, observed values, comparison, reason, and evidence references. They are labeled `statistical`, stored separately from deterministic alerts, and are never converted into alerts or treated as proof of malicious intent. Insufficient data produces an explicit insufficient or unknown state rather than a fabricated anomaly. See [IDENTITY_RISK_ENGINE.md](IDENTITY_RISK_ENGINE.md) and [PHASE_7_REPORT.md](PHASE_7_REPORT.md).

## ADR-043 — `graph.read` and `analytics.replay` permissions

**Status:** Accepted for Phase 7

`graph.read` grants read access to correlation lists and the node/edge graph for Super Administrator, SOC Administrator, SOC Analyst, and SOC Viewer. `analytics.replay` is limited to Super Administrator and SOC Administrator for deterministic risk and correlation rebuilds; replay actions are audited with actor, target, request id, and bounded context. UI controls reflect these permissions but do not enforce them; every API route enforces authorization server-side. See [CORRELATION_ENGINE.md](CORRELATION_ENGINE.md), [IDENTITY_RISK_ENGINE.md](IDENTITY_RISK_ENGINE.md), and [PHASE_7_REPORT.md](PHASE_7_REPORT.md).

## ADR-044 — Phase 8 AI is optional, explanatory, and untrusted

**Status:** Accepted for Phase 8

AI is disabled by default and is never required by detection, alerting, risk, correlation, timeline, or any other deterministic path. Model output is advisory, labeled model-generated, and never promoted to evidence, a detection, an incident, or a response action. Provider failures do not change deterministic behavior. Tests use an in-process provider stub; no live Ollama availability is claimed. See [AI_INVESTIGATION.md](AI_INVESTIGATION.md) and [PHASE_8_REPORT.md](PHASE_8_REPORT.md).

## ADR-045 — AI investigations are subject-scoped, not incident-scoped

**Status:** Accepted for Phase 8

The Phase 8 API accepts an `identity` or `asset` subject and an optional focus. It does not create incidents, notes, custody records, playbooks, approvals, or executions. This resolves the roadmap's case-based language by keeping incidents strictly in Phase 9 and reusing only Phase 7 deterministic investigation context as model input.

## ADR-046 — Model context and output use closed-world validation

**Status:** Accepted for Phase 8

Context is an allowlisted, bounded, control-character-cleaned projection of Phase 7 investigation data with an explicit untrusted-data boundary and canonical SHA-256 hash. Output must be one strict JSON object with exactly the required fields. Evidence references must exist in the generated context, MITRE IDs must exist in the local catalog, and recommended actions are limited to non-executing review types. Invalid output is persisted as `invalid_output` with no response object.

## ADR-047 — AI permissions, private model URL, and bounded calls

**Status:** Accepted for Phase 8

`ai.read` is granted to all four operator roles, `ai.invoke` to SOC Administrator and SOC Analyst, and `ai.configure` to Super Administrator and SOC Administrator. The Ollama base URL accepts only loopback or private IP literals and never accepts a secret value in the URL. Invoke and configure routes are audited, and invocation is rate limited per operator with HTTP 429 and `Retry-After`. Server-side permission checks remain authoritative over UI controls.

## ADR-048 — Phase 9 incident and evidence model

**Status:** Accepted for Phase 9

Migration `backend/migrations/versions/0009_phase9_incidents_evidence_response.py` (revision `0009_phase9_incidents_response`, down revision `0008_phase8_ai_investigations`) creates `incidents`, `incident_events`, `incident_notes`, `evidence`, `evidence_custody`, `playbooks`, `response_approvals`, and `response_executions`. Incident status is constrained to `new`, `investigating`, `contained_simulated`, and `closed`; allowed transitions are `new -> investigating`, `new -> closed`, `investigating -> contained_simulated`, `investigating -> closed`, and `contained_simulated -> closed`. Closing requires a non-empty closure summary. Illegal transitions are rejected and audited. No reopen or live containment state is added. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md).

## ADR-049 — Evidence uploads and custody limits

**Status:** Accepted for Phase 9

Event evidence hashes canonical event bytes; upload evidence hashes raw bytes. `POST /api/v1/incidents/{incident_id}/evidence` accepts a raw upload body with MIME type and metadata from headers/query, or a JSON event attachment body, without adding a multipart dependency. Uploads enforce extension, MIME, and size limits, plus textual/magic-byte checks, and use opaque storage names with attachment-only download. Files are stored outside the web root under `backend/var/evidence` (tests use `backend/var/evidence-test`) and are gitignored. Verification recomputes SHA-256 and appends custody metadata. Hash and custody records are integrity metadata only, not tamper-proof against privileged database or backup writers. See ADR-014.

## ADR-050 — Simulation-only response and second-person approval

**Status:** Accepted for Phase 9

`RESPONSE_MODE` accepts only `simulation`. Only enabled simulation playbooks can be requested, approved, or executed; four simulation playbooks are enabled and one reserved live playbook is disabled. A request never executes. Approval requires a different person from the requester, and the requester and approver both cannot execute. Execution requires an approved, unconsumed, non-expired request, a compatible target and allowed environment, simulation mode, and `response.execute`. Replayed, expired, rejected, live, disabled, and unauthorized attempts are rejected with stable codes and audited. No live directory, network, or session change is made, and no live-response permission is seeded.

## ADR-051 — Phase 9 permissions and audited denials

**Status:** Accepted for Phase 9

`incidents.read`, `evidence.read`, and `response.read` are granted to all four roles. `incidents.write`, `evidence.write`, and `response.request` are granted to Super Administrator, SOC Administrator, and SOC Analyst. `response.approve` and `response.execute` are granted only to Super Administrator and SOC Administrator. Incident, evidence, and response reads and writes use `require_audited_permission`, so unauthorized attempts produce denial action codes in the audit log. UI controls reflect permissions but are not the authorization boundary.

## ADR-052 — Thin incident-to-AI links

**Status:** Accepted for Phase 9

Migration `0009` adds a nullable `incident_id` foreign key to `investigation_runs`. AI runs remain subject-scoped to an identity or asset and gain no incident context from notes or uploaded evidence. Incident investigation routes require `incidents.read` plus `ai.invoke` for creation or `ai.read` for listing, and `GET /api/v1/investigations` gains an optional `incident_id` filter while keeping `ai.read`. AI output is never promoted to evidence and never triggers a response request or execution. See ADR-009, ADR-044, and ADR-045.

## ADR-053 — Phase 10 threat intelligence is no-provider-first and untrusted

**Status:** Accepted for Phase 10

`THREAT_INTEL_PROVIDER` is empty by default. `build_provider(settings) -> None` makes `POST /api/v1/intel/enrich` return `not_configured`, write an audit record, and create no indicator or enrichment. Fixture output is explicitly synthetic; the HTTP adapter is bounded by timeout, response size, content type, redirect refusal, and strict output validation. Indicator values are validated tokens and never become URLs, headers, query strings, or request paths. Raw provider bodies, API keys, secret values, and tokens are not returned by APIs or written to audit records; only validated attribution fields are persisted. Enrichment never changes detections, alerts, incidents, risk scores, or responses. See [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

## ADR-054 — Coverage and telemetry gaps are derived from stored evidence

**Status:** Accepted for Phase 10

Coverage categories are exactly `covered`, `partial`, `untested`, and `missing_telemetry`, with precedence `missing_telemetry` > `untested` > `partial` > `covered`. They are derived from active rule versions, committed fixtures, latest fixture results, stored telemetry health, and stable reason codes. No category is inferred from a provider. The workbench joins telemetry gaps to affected rules while leaving `GET /api/v1/telemetry/gaps` semantics unchanged; a rule without usable telemetry is never reported as a clean pass.

## ADR-055 — Risk history reads immutable snapshots without rescoring

**Status:** Accepted for Phase 10

`GET /api/v1/identities/{identity_id}/risk` projects every stored Phase 7 snapshot with its indicator factors, contribution, reason, evidence references, calculation version, and config hash. Reads do not recompute scores or alter snapshots. This keeps historical explanations reproducible even if current configuration changes. See [IDENTITY_RISK_ENGINE.md](IDENTITY_RISK_ENGINE.md).

## ADR-056 — Feedback review is advisory and never edits a rule

**Status:** Accepted for Phase 10

`detection_feedback_reviews` snapshots alert feedback and rule key/version context. Decisions are limited to `reviewed`, `rule_change_proposed`, and `closed_no_change`; `rule_change_proposed` is a recommendation only. Actual rule changes must use the existing immutable version publishing workflow. Feedback review never changes rule enablement, thresholds, severity, MITRE mapping, alert status, risk score, or incident state by itself. `FeedbackReviewView` includes `version_id` from `alert.detection_version_id` so reviewers can identify the exact immutable version.

## ADR-057 — Investigation quality checks are deterministic and closed-world

**Status:** Accepted for Phase 10

`phase10-quality-v1` reads a stored AI run and regenerates an allowlisted Phase 7 context. Its fixed checks cover required output fields, supported evidence references, no invented events, valid MITRE ids, confidence versus sufficiency, explicit missing evidence, limitations, and non-executing recommendations. Disabled AI, unavailable runs, invalid output, and missing context produce explicit `unavailable` or `invalid_output` statuses. Recommendations come from a fixed catalog and may reference only stored context ids. Quality output is untrusted and never creates evidence, alerts, incidents, rules, or response actions. See [AI_INVESTIGATION.md](AI_INVESTIGATION.md).

## ADR-058 — Phase 10 permissions and audited denials

**Status:** Accepted for Phase 10

`intel.read` is granted to all four operator roles; `intel.write` is granted to Super Administrator, SOC Administrator, and SOC Analyst. No `intel.configure` permission or route exists because provider settings remain environment/secret-reference based. Workbench reads reuse `rules.read` plus `telemetry.read`; review decisions reuse `rules.write`; quality checks reuse `ai.invoke` and `ai.read`. All new routes use `require_audited_permission`, so unauthorized attempts produce stable denial action codes. UI controls reflect permissions but are not the authorization boundary.

## ADR-059 — Optional TOTP MFA

**Status:** Accepted for Phase 11

Phase 11 implements per-user TOTP MFA using standard-library HMAC verification and a dedicated signed challenge token with a distinct type claim. Recovery codes are stored only as hashes and are single-use. Password-only login remains unchanged for users without active or required MFA. Login returns a bounded MFA challenge instead of access/refresh material, and protected routes reject the challenge token. Self-service MFA routes require only an authenticated session; admin enforcement/reset reuses `users.write`. No new Python runtime dependency or `mfa.*` permission was introduced. See [PHASE_11_REPORT.md](PHASE_11_REPORT.md).

## ADR-060 — Audited authorization denials

**Status:** Accepted for Phase 11

Function denials use `authz.function_denied`; object existence and relationship denials use `authz.not_found` or `authz.object_denied`; unauthenticated failures record a non-sensitive audit event. Audit context values that are UUIDs are normalized to strings before JSONB serialization. Audit records never include passwords, TOTP/recovery codes, bearer/refresh/challenge tokens, provider bodies, or stack traces. The product remains single-organization, so object-level tests verify existence, permission, and meaningful relationships rather than claiming tenant isolation.

## ADR-061 — Fail-closed limiter and stable response conflict handling

**Status:** Accepted for Phase 11

Redis limiter increments are atomic through a Lua script. When a required limiter store is unavailable, protected rate-limited operations fail closed with `503 security.control_unavailable` instead of bypassing the limit. Response execution handles uniqueness races as `409 response.conflict` and records an audited conflict. Failure injection stays in tests and configuration; no production control-disabling route was added.

## ADR-062 — Local Playwright E2E harness

**Status:** Accepted for Phase 11

`@playwright/test` is a frontend dev dependency. Playwright builds and previews the local app on `127.0.0.1:4173` and runs mocked API fixtures in Chromium. The suite covers MFA, auth redirects, permission-filtered navigation, major analyst journeys, failure states, advisory labels, and admin reset reason capture. It is local evidence only: no hosted browser service, live backend, or external integration is used.

## ADR-063 — Anonymous audit actor and residual deployment controls

**Status:** Accepted for Phase 11

The `ck_audit_logs_actor_type` constraint now permits `anonymous`, allowing unauthenticated denials to be audited without inventing an operator id. Application-level append-only behavior and stable denial codes are verified locally. Database role separation and backup tamper resistance remain unresolved residuals; Phase 12 adds deployment evidence but does not claim either control.

## ADR-064 — Phase 12 Compose topology and PD-001

**Status:** Accepted for Phase 12

Compose contains only implemented components: PostgreSQL, Redis, API, static frontend, and an optional TLS proxy. PostgreSQL, Redis, and API stay on a private network; published web/TLS ports bind to loopback. No Celery worker, ingestion publisher, or OpenSearch service is invented; roadmap wording for those components is recorded as N/A under PD-001. Evidence remains in a private volume outside the web root. See [PHASE_12_REPORT.md](PHASE_12_REPORT.md).

## ADR-065 — Phase 12 CI gates and pinned audit

**Status:** Accepted for Phase 12

Backend CI reproduces lock/sync, Ruff, Pyright, Alembic head/drift, pytest, and `pip-audit` in the activated project environment; `pip-audit==2.10.1` is pinned in `backend/pyproject.toml` and the lockfile was regenerated. Frontend CI reproduces format, lint, typecheck, Vitest, build, audits, and mocked Playwright. Container CI validates Compose config with generated throwaway secrets and builds images. Hosted GitHub Actions was not run; local command results are recorded in the report.

## ADR-066 — Phase 12 backup and disposable restore

**Status:** Accepted for Phase 12

PostgreSQL logical backup uses `pg_dump`; restore procedure uses `pg_restore` into a disposable database, with evidence volume backup handled separately by an operator tool. The recorded smoke test used an equivalent plain-SQL `pg_dump | psql` stream into `restore_test`, compared public table counts (`47`/`47`), and dropped the database. This is not a full disaster-recovery claim; off-host restore, evidence volume restore, backup tamper resistance, and real database overwrite remain untested or out of scope.

## ADR-067 — Trusted hostnames and container healthcheck

**Status:** Accepted for Phase 12

`TRUSTED_HOSTS` contains hostnames only, without ports, because Starlette `TrustedHostMiddleware` compares the parsed host. The API image healthcheck derives its Host header from the first configured trusted hostname rather than embedding a port-bearing value. This resolved the Compose `400 Invalid host header` smoke failure without changing application authorization or API contracts.

## ADR-068 — Windows timezone data and limitation-key deduplication

**Status:** Accepted for local Windows runtime verification

Windows does not provide an IANA timezone database to Python `zoneinfo`, so `ZoneInfo('UTC')` raised `ZoneInfoNotFoundError` and the timeline API returned `400 analytics.invalid_timezone`. `tzdata==2026.6` is pinned as a backend runtime dependency and locked, making the default `UTC` zone portable without changing API semantics. Browser verification also found duplicate React keys when several API responses repeated the same limitation string; the Detection Workbench and Threat Intelligence pages now deduplicate merged limitation arrays. No detection, authorization, risk, AI, or response behavior changed.
