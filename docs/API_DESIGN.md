# API design

Phase 2 implements the health, readiness, authentication, and first administration rows marked **Implemented**. Phase 4 implements the Events rows marked **Implemented**. Phase 5 implements every route in the Detections section below. Phase 6 implements the Integration/Lab rows and the identity/asset list rows described below; live connectors remain unverified. Phase 7 implements the analytics, identity/asset investigation, correlation, graph, and timeline routes in the Phase 7 section below. Phase 8 implements the AI investigation and model-configuration routes in the Phase 8 section below. Phase 9 implements the incident, evidence, playbook, response, and thin AI-link routes in the Phase 9 section below. Phase 10 implements the intel, detection workbench, feedback review, and quality-check routes in the Phase 10 section below; deception remains planned. Phase 11 implements the MFA routes and admin reset in the Phase 11 section below. Every other row remains **Planned** and must not be called yet.

## Conventions

| Topic | Rule |
| --- | --- |
| Base path | `/api/v1` |
| Format | JSON. UTF-8. |
| Time | ISO-8601 UTC. |
| Identifiers | UUID strings. |
| Auth | `Authorization: Bearer` access token, except login, refresh, and the health probe. |
| Cookies | Refresh cookie only, as described in ADR-007. Cookie use includes CSRF protection. |
| Authorization | Permission named on each route. Missing permission returns 403. |
| Errors | `{"error": {"code": "stable_code", "message": "safe summary", "request_id": "..."}}` |
| Pagination | `limit` default 50, maximum 200, plus `cursor`. Responses include `next_cursor` or null. |
| Idempotency | Ingestion accepts `Idempotency-Key` and stores it on the raw event. Repeating the same key and payload returns the original result. A reused key with a different payload returns 409. |
| Writes | State changes return the resulting resource. Unsafe actions require a confirmation field that names the target. |
| Demo data | List responses include `data_class` on each item. A demo item is labeled in the body, not only in the UI. |

Status codes used across the API: 200, 201, 202, 204, 400 validation, 401 unauthenticated, 403 unauthorized, 404, 409 conflict, 413 payload too large, 422 semantic validation, 429 rate limited, and 503 when a required dependency for that route is down. Detection routes do not return 503 because Ollama is down.

Validation failures name the field. They do not echo secrets. 500 responses omit stack traces.

## Health

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | GET | `/api/v1/health` | none | Process is up. Returns service name and API version. |
| Implemented | GET | `/api/v1/ready` | none | PostgreSQL readiness; Redis reports `disabled` in Phase 2. Returns 503 with `Retry-After: 5` when the database is down. |
| Planned | GET | `/api/v1/health/dependencies` | `system.read` | PostgreSQL, Redis, OpenSearch, and Ollama status as `up`, `down`, or `disabled`. |

The public probes stay unauthenticated so a load balancer can use them. They do not report versions of internal services.

## Authentication and administration

Phase 2 implements the authentication rows and the first five administration rows. The remaining administration rows wait for their features.

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | POST | `/api/v1/auth/login` | none | Password login. Rate limited. Returns an access token, CSRF token, and sets the refresh cookie at `/api/v1/auth`. |
| Implemented | POST | `/api/v1/auth/refresh` | valid refresh cookie and `X-CSRF-Token` | Rotates the refresh token, revokes the previous token, and returns a new access token. Reuse revokes the family. |
| Implemented | POST | `/api/v1/auth/logout` | authenticated | Revokes the current session family and deletes the refresh cookie. |
| Implemented | GET | `/api/v1/auth/me` | authenticated | Current operator, roles, and permissions. |
| Implemented | GET | `/api/v1/admin/users` | `users.read` | List operators, maximum 200. |
| Implemented | POST | `/api/v1/admin/users` | `users.write` | Create an operator with one or more seeded roles. |
| Implemented | PATCH | `/api/v1/admin/users/{id}` | `users.write` | Disable, rename, or change roles. Self-disable and self-role-change are rejected. |
| Implemented | GET | `/api/v1/admin/sessions` | `sessions.read` | List sessions, maximum 500. |
| Implemented | POST | `/api/v1/admin/sessions/{id}/revoke` | `sessions.revoke` | Revoke a session family. |
| Implemented | GET | `/api/v1/admin/audit` | `audit.read` | Filter audit logs by action and actor, maximum 500. |
| Planned | GET | `/api/v1/admin/model` | `settings.read` | Model configuration without secrets. |
| Planned | PUT | `/api/v1/admin/model` | `settings.write` | Enable, disable, or retarget the model. Stores a secret reference only. |
| Planned | GET | `/api/v1/admin/integrations` | `settings.read` | Non-secret integration settings. |
| Planned | PUT | `/api/v1/admin/integrations/{kind}` | `settings.write` | Update one integration. |
| Planned | GET | `/api/v1/admin/retention` | `settings.read` | Retention durations. |
| Planned | PUT | `/api/v1/admin/retention` | `settings.write` | Update durations. |

Login does not reveal whether the email exists. Phase 2 initially stored `mfa_enabled = false`; Phase 11 implements the MFA routes listed below while preserving the original response for users without active or required MFA.

## Command center

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| GET | `/api/v1/overview` | `overview.read` | Counts and trends computed from stored rows, each metric tagged with `data_class` and `as_of`. |

If a metric cannot be computed, the field is `null` and `limitations` explains why. The API does not substitute a random or constant number.

## Events

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | POST | `/api/v1/ingestion/events` | collector credential | Batch intake. Collector auth is not an operator bearer token. |
| Implemented | GET | `/api/v1/events` | `events.read` | Filter by time, identity, asset, code, source, outcome, and data class. |
| Implemented | GET | `/api/v1/events/{id}` | `events.read` | Normalized event plus raw-event reference. |
| Implemented | GET | `/api/v1/events/{id}/raw` | `events.raw.read` | Raw payload for operators who hold the stricter permission. |
| Implemented | GET | `/api/v1/telemetry/health` | `telemetry.read` | Latest health per source. Search is reported as disabled because PostgreSQL is the only search store. |
| Implemented | GET | `/api/v1/telemetry/gaps` | `telemetry.read` | Documented blind spots from health and rule requirements. |

Ingestion limits body size, batch length, and events per minute per collector. Over-limit requests return 413 or 429.

## Identities, assets, and graph

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | GET | `/api/v1/identities` | `identities.read` | Inventory filters: kind, privilege, dormant, data class; cursor pagination. |
| Planned | GET | `/api/v1/identities/{id}` | `identities.read` | Basic inventory profile, groups, and recent authentication. |
| Implemented | GET | `/api/v1/identities/{id}/risk` | `identities.read` | Phase 7 risk history, indicator breakdown, evidence, and limitations. |
| Implemented | GET | `/api/v1/assets` | `assets.read` | Host inventory with filters and cursor pagination. |
| Planned | GET | `/api/v1/assets/{id}` | `assets.read` | Basic host profile and recent events. |
| Planned | GET | `/api/v1/graph` | `graph.read` | Legacy graph path. Phase 7 serves the implemented graph at `/api/v1/correlations/graph`. |

The graph response has no `exploitable` boolean. Clients must not invent one. Phase 6 implemented only the list endpoints; Phase 7 adds identity risk, investigation, timeline, correlations, asset investigation, and the correlation graph. The basic `/identities/{id}` and `/assets/{id}` inventory profiles and the legacy `/graph` path remain unimplemented.

## Phase 6 integration and lab status

All routes in this section are **Implemented** in Phase 6. Live connector paths are not implemented: fixture-backed operations return `data_class: synthetic_fixture`, and unverified live adapters return 501 `integrations.live_unverified`.

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | GET | `/api/v1/integrations/status` | `integrations.read` | Backend-backed Wazuh/directory connector status. |
| Implemented | POST | `/api/v1/integrations/validate` | `integrations.write` | Validate a connector without mutating inventory. |
| Implemented | POST | `/api/v1/integrations/sync` | `integrations.sync` | Trigger a bounded, synchronous connector operation. |
| Implemented | POST | `/api/v1/integrations/ingest-fixture` | `integrations.sync` | Ingest a labeled fixture through the Wazuh adapter; idempotent by event/day. |
| Implemented | GET | `/api/v1/integrations/windows-endpoints` | `integrations.read` | Endpoints derived from stored `assets`; says “not agent liveness.” |
| Implemented | GET | `/api/v1/lab/status` | `integrations.read` | Current lab authorization and telemetry readiness summary. |
| Implemented | GET | `/api/v1/lab/authorizations` | `integrations.read` | Lab authorization list. |
| Implemented | POST | `/api/v1/lab/authorizations` | `lab.authorize` | Create a scoped lab authorization with no secrets. |
| Implemented | POST | `/api/v1/lab/authorizations/{authorization_id}/revoke` | `lab.authorize` | Revoke an authorization; subsequent `lab_live` intake is rejected. |

## Phase 7 identity intelligence

All routes in this section are **Implemented** in Phase 7. They are bounded, permission-checked, return `data_class` and explicit `limitations`, and read stored PostgreSQL records. Phase 5 detection semantics remain authoritative; these routes do not create alerts or change rules.

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | GET | `/api/v1/analytics/identity-risk` | `identities.read` | Paginated latest risk snapshots with category and status filters. |
| Implemented | GET | `/api/v1/analytics/identity-anomalies` | `identities.read` | Statistical anomaly list with method, sample size, sufficiency, and evidence. |
| Implemented | GET | `/api/v1/analytics/privilege-exposure` | `identities.read` | Privileged exposure list with verified or unknown status. |
| Implemented | POST | `/api/v1/analytics/risk/recalculate` | `analytics.replay` | Audited deterministic risk and statistical baseline recalculation, optionally for one identity. |
| Implemented | POST | `/api/v1/analytics/correlation/replay` | `analytics.replay` | Audited deterministic correlation rebuild over a bounded window. |
| Implemented | GET | `/api/v1/identities/{identity_id}/risk` | `identities.read` | Risk profile with indicators, evidence, history, and limitations. |
| Implemented | GET | `/api/v1/identities/{identity_id}/investigation` | `identities.read` | Bounded identity summary of risk, correlations, timeline, anomalies, and privilege exposure. |
| Implemented | GET | `/api/v1/identities/{identity_id}/timeline` | `identities.read` | Identity-scoped investigation timeline. |
| Implemented | GET | `/api/v1/identities/{identity_id}/correlations` | `identities.read` | Identity-scoped correlation list. |
| Implemented | GET | `/api/v1/assets/{asset_id}/investigation` | `assets.read` | Asset-scoped correlations and timeline without asserting ownership or liveness. |
| Implemented | GET | `/api/v1/correlations` | `graph.read` | Paginated correlation list with identity, asset, basis, rule, and window filters. |
| Implemented | GET | `/api/v1/correlations/graph` | `graph.read` | Nodes and edges with basis `observed` or `inferred`, rule and window metadata, and supporting record ids. No `exploitable` field. |
| Implemented | GET | `/api/v1/timeline` | `events.read` | Bounded investigation timeline with cursor pagination, timezone display, severity, and search filters. |

Permissions: `identities.read`, `assets.read`, `events.read`, and `graph.read` are read permissions enforced on every request. `graph.read` is granted to all four roles. `analytics.replay` is granted only to Super Administrator and SOC Administrator; recalculation and replay are audited with actor, target, and bounded context. UI permission checks are not an authorization control.

Phase 7 timeline routes (`/api/v1/timeline` and `/api/v1/identities/{identity_id}/timeline`) are reconstructed investigation sequences built from stored normalized events, alert evidence, and correlations. They are not the case-scoped `/api/v1/incidents/{incident_id}/timeline` implemented in Phase 9. Phase 7 entries require a `source_event_id` and preserve timestamp reliability and clock skew; they never claim a proven attack chain.

## Detections

All routes in this section are **Implemented** in Phase 5.

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| GET | `/api/v1/rules` | `rules.read` | Rule catalog and latest version. |
| POST | `/api/v1/rules/validate` | `rules.write` | Validate a native definition or Sigma subset rule before storage. |
| POST | `/api/v1/rules/import-sigma` | `rules.write` | Import an accepted Sigma subset rule with provenance and hash. |
| POST | `/api/v1/rules` | `rules.write` | Create a disabled rule. |
| GET | `/api/v1/rules/{id}` | `rules.read` | Rule detail with versions, tests, and ATT&CK mappings. |
| POST | `/api/v1/rules/{id}/versions` | `rules.write` | Publish a new immutable version. |
| PATCH | `/api/v1/rules/{id}` | `rules.write` | Enable or disable a rule. |
| GET | `/api/v1/rules/{id}/tests` | `rules.read` | Committed fixture expectations and results. |
| POST | `/api/v1/rules/{id}/tests/run` | `rules.replay` | Run positive, negative, boundary, and malformed fixtures. |
| POST | `/api/v1/rules/{id}/replay` | `rules.replay` | Bounded replay over stored normalized events. |
| GET | `/api/v1/alerts` | `alerts.read` | Filter by severity, status, identity, asset, rule, and cursor. |
| GET | `/api/v1/alerts/{id}` | `alerts.read` | Alert with normalized-event evidence, notes, and feedback. |
| GET | `/api/v1/alerts/{id}/notes` | `alerts.read` | Alert notes. |
| PATCH | `/api/v1/alerts/{id}` | `alerts.feedback` | Update status or assignment. |
| POST | `/api/v1/alerts/{id}/feedback` | `alerts.feedback` | Analyst feedback label with an optional reason. |
| POST | `/api/v1/alerts/{id}/notes` | `alerts.feedback` | Add an investigation note. |
| GET | `/api/v1/coverage` | `rules.read` | Counts and techniques derived from actual rules, versions, fixtures, and mappings. |

## Phase 9 incidents, evidence, and response

All routes in this section are **Implemented** in Phase 9. Reads and writes use `require_audited_permission`, so unauthorized attempts are audited with denial action codes. Incident transitions are limited to `new -> investigating`, `new -> closed`, `investigating -> contained_simulated`, `investigating -> closed`, and `contained_simulated -> closed`; closing requires a closure summary and illegal transitions are rejected and audited.

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | GET | `/api/v1/incidents` | `incidents.read` | List cases with status/severity filters and cursor pagination. |
| Implemented | POST | `/api/v1/incidents` | `incidents.write` | Open a case from stored alert/event ids. |
| Implemented | GET | `/api/v1/incidents/{incident_id}` | `incidents.read` | Case with alert/event links and evidence count. |
| Implemented | GET | `/api/v1/incidents/{incident_id}/notes` | `incidents.read` | Case notes. |
| Implemented | POST | `/api/v1/incidents/{incident_id}/notes` | `incidents.write` | Add a case note. |
| Implemented | GET | `/api/v1/incidents/{incident_id}/events` | `incidents.read` | Linked stored alerts/events. |
| Implemented | POST | `/api/v1/incidents/{incident_id}/events` | `incidents.write` | Link a stored alert or event. |
| Implemented | POST | `/api/v1/incidents/{incident_id}/transitions` | `incidents.write` | Apply an allowed status transition. |
| Implemented | GET | `/api/v1/incidents/{incident_id}/timeline` | `incidents.read` | Case-scoped chronology with source references. |
| Implemented | GET | `/api/v1/incidents/{incident_id}/report` | `incidents.read` | Generated case report. |
| Implemented | GET | `/api/v1/incidents/{incident_id}/evidence` | `evidence.read` | Evidence list for a case. |
| Implemented | POST | `/api/v1/incidents/{incident_id}/evidence/event` | `evidence.write` | Attach evidence from a stored normalized event (canonical event bytes). |
| Implemented | POST | `/api/v1/incidents/{incident_id}/evidence` | `evidence.write` | Attach bounded raw upload or JSON event attachment; validates extension/MIME/size. |
| Implemented | GET | `/api/v1/incidents/{incident_id}/investigations` | `incidents.read` + `ai.read` | List thin AI links for the case. |
| Implemented | POST | `/api/v1/incidents/{incident_id}/investigations` | `incidents.read` + `ai.invoke` | Run an incident-linked but still subject-scoped AI investigation. |
| Implemented | GET | `/api/v1/evidence/{evidence_id}` | `evidence.read` | Evidence metadata. |
| Implemented | POST | `/api/v1/evidence/{evidence_id}/verify` | `evidence.write` | Recompute SHA-256 and append custody match state. |
| Implemented | GET | `/api/v1/evidence/{evidence_id}/download` | `evidence.read` | Attachment-only download from outside the web root. |
| Implemented | GET | `/api/v1/evidence/{evidence_id}/custody` | `evidence.read` | Custody history. |
| Implemented | GET | `/api/v1/playbooks` | `response.read` | Enabled simulation playbooks; the reserved live playbook is disabled. |
| Implemented | GET | `/api/v1/response/requests` | `response.read` | Approval queue with optional `incident_id` filter and pagination. |
| Implemented | POST | `/api/v1/response/requests` | `response.request` | Create an approval request; never executes. |
| Implemented | GET | `/api/v1/response/requests/{approval_id}` | `response.read` | One approval request. |
| Implemented | POST | `/api/v1/response/requests/{approval_id}/decision` | `response.approve` | Approve or reject; the requester cannot approve. |
| Implemented | POST | `/api/v1/response/requests/{approval_id}/execute` | `response.execute` | Execute once from an approved, non-expired request; requester and approver cannot execute. |
| Implemented | GET | `/api/v1/response/executions/{execution_id}` | `response.read` | Simulation execution result and limitations. |

Permissions: read permissions go to all four roles; `incidents.write`, `evidence.write`, and `response.request` go to Super Administrator, SOC Administrator, and SOC Analyst; `response.approve` and `response.execute` go only to Super Administrator and SOC Administrator. No live-response permission is seeded. Only enabled simulation playbooks can be requested or executed; replayed, expired, rejected, live, disabled, and unauthorized attempts are rejected with stable codes and audited. The simulation result explicitly states that no external change was made. `GET /api/v1/investigations` also gained an optional `incident_id` filter while keeping `ai.read`; AI output never creates or executes a response.

## Phase 8 AI investigations

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | POST | `/api/v1/investigations` | `ai.invoke` | Create a subject-scoped AI run for an identity or asset. |
| Implemented | GET | `/api/v1/investigations` | `ai.read` | List persisted runs with bounded subject filters. |
| Implemented | GET | `/api/v1/investigations/{run_id}` | `ai.read` | Read one persisted run. |
| Implemented | GET | `/api/v1/model-configurations` | `ai.read` | Read non-secret model settings. |
| Implemented | PUT | `/api/v1/model-configurations/{configuration_id}` | `ai.configure` | Update model, private base URL, enabled state, or secret reference. |

`POST /investigations` accepts `subject_type: identity | asset`, a UUID `subject_id`, and optional `focus`. Disabled AI returns HTTP 409 `ai_disabled`; rate limiting returns HTTP 429 `ai.rate_limited` with `Retry-After`; provider failure returns HTTP 503 `ai.unavailable`. Invalid output is stored with status `invalid_output` and returned with no response object. Provider bodies, prompts, tokens, and secret values are never returned. Phase 9 adds an optional `incident_id` filter to `GET /investigations` while keeping `ai.read`; the run remains subject-scoped. See [AI_INVESTIGATION.md](AI_INVESTIGATION.md) and [PHASE_8_REPORT.md](PHASE_8_REPORT.md).

## Phase 10 threat intelligence, workbench, and quality checks

All routes in this section are **Implemented** in Phase 10. New reads and writes use `require_audited_permission`, so unauthorized attempts are audited with denial action codes. No route accepts a provider URL, API key, or secret from a request body. See [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | GET | `/api/v1/intel/status` | `intel.read` | Non-secret provider state, cache TTL, maximum indicators, and limitations. |
| Implemented | POST | `/api/v1/intel/enrich` | `intel.write` | Validate indicators, call the configured provider, and persist only bounded validated attribution data. |
| Implemented | GET | `/api/v1/intel/indicators` | `intel.read` | List stored indicators with cursor pagination. |
| Implemented | GET | `/api/v1/intel/indicators/{indicator_id}` | `intel.read` | Indicator with only unexpired `active` enrichments. |
| Implemented, extended | GET | `/api/v1/coverage` | `rules.read` | Counts plus `covered`, `partial`, `untested`, and `missing_telemetry` rule-level reasons. |
| Existing, unchanged semantics | GET | `/api/v1/telemetry/gaps` | `telemetry.read` | Source-level gaps and limitations used by the workbench join. |
| Implemented | GET | `/api/v1/detection-workbench` | `rules.read` + `telemetry.read` | Combined coverage categories, affected-rule telemetry gaps, and feedback reviews. |
| Implemented | GET | `/api/v1/detection-feedback/reviews` | `rules.read` | Feedback review queue with cursor pagination. |
| Implemented | POST | `/api/v1/detection-feedback/{feedback_id}/review` | `rules.write` | Record `reviewed`, `rule_change_proposed`, or `closed_no_change` without rule mutation. |
| Implemented, extended | GET | `/api/v1/identities/{identity_id}/risk` | `identities.read` | Risk history with per-snapshot factors, calculation version, and config hash. |
| Implemented | POST | `/api/v1/investigations/{run_id}/quality-checks` | `ai.invoke` | Run deterministic `phase10-quality-v1` checks for a stored AI run. |
| Implemented | GET | `/api/v1/investigations/{run_id}/quality-checks` | `ai.read` | List stored quality-check results with cursor pagination. |

With no provider configured, enrichment returns HTTP 200 with status `not_configured`, stores no indicator/enrichment, and lists explicit limitations. Invalid indicator types return a validation error; provider failure, timeout, malformed output, redirects, and oversized responses produce explicit `unavailable` or `invalid_output` states rather than synthesized reputation. Raw provider bodies, API keys, secret values, prompts, and tokens are never returned. Quality checks do not invoke an AI provider and never create downstream records.

The following deception routes remain **Planned** and were not implemented in Phase 10:

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| GET | `/api/v1/deception/identities` | `deception.read` | Lab decoys. Empty when no lab authorization exists. |
| POST | `/api/v1/deception/identities` | `deception.write` | Register a decoy that already exists in the authorized lab directory. The API does not create production directory accounts. |

## Phase 11 MFA and security behavior

All MFA rows below are **Implemented**. Self-service MFA routes require an authenticated operator session and add no new permission. Admin enforcement/reset uses the existing `users.write` permission.

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | GET | `/api/v1/auth/mfa/status` | authenticated | Report `enabled`, `required`, `pending`, and remaining recovery-code count without secret material. |
| Implemented | POST | `/api/v1/auth/mfa/enroll` | authenticated | Start enrollment and return the one-time TOTP secret/URI and recovery codes. Rejected while MFA is active. |
| Implemented | POST | `/api/v1/auth/mfa/activate` | authenticated | Activate a pending credential with a valid TOTP code. |
| Implemented | POST | `/api/v1/auth/mfa/challenge` | short-lived MFA challenge token | Exchange a TOTP code or unused recovery code for the normal token/session response. |
| Implemented | POST | `/api/v1/auth/mfa/disable` | authenticated | Disable active MFA after code and password confirmation; clears credentials and recovery codes. |
| Implemented | POST | `/api/v1/auth/mfa/recovery-codes/regenerate` | authenticated with active MFA | Replace recovery codes after confirmation and return them once. |
| Implemented | POST | `/api/v1/admin/users/{user_id}/mfa/reset` | `users.write` | Reset another operator's MFA with a reason; self-reset is rejected. |

When MFA is required, `POST /api/v1/auth/login` returns HTTP 200 with `mfa_required: true`, a bounded single-purpose `challenge_token`, `expires_at`, and allowed methods. It does not issue an access token, CSRF token, or refresh cookie. Protected routes reject the challenge token. Invalid, expired, replayed, or rate-limited attempts return stable codes with no token material.

Phase 11 security contracts:

| Code | Meaning |
| --- | --- |
| `authz.function_denied` | Authenticated caller lacks the required permission. |
| `authz.object_denied` | Caller has permission but fails a meaningful object relationship check. |
| `authz.not_found` | Resource does not exist or must not be enumerated. |
| `auth.rate_limited` / `ratelimit.exceeded` | Rate limit reached; `Retry-After` is authoritative. |
| `security.control_unavailable` | Required limiter/security dependency is unavailable; protected operation fails closed. |
| `response.conflict` | Concurrent or replayed execution conflict; approval is not reused. |

Audit records use stable actions for authentication, MFA change/failure/recovery/reset events, authorization denials, rate-limit events, and response conflicts. No response or audit record includes passwords, TOTP secrets after enrollment, recovery codes after the one-time response, JWT signing keys, tokens, provider API keys, raw provider bodies, or stack traces.

## Collector authentication

Collector requests use a separate credential. Phase 4 implements the hashed shared secret option from [DECISIONS.md](DECISIONS.md); mutual TLS remains future work. Operator JWTs are not accepted on `/ingestion/events`. Collector credentials are not accepted on operator routes.

## Rate limits

Login limiting is implemented in Phase 2, ingestion limiting in Phase 4, AI investigation/quality invocation in Phase 8/10, and threat-intelligence enrichment in Phase 10, with the in-memory backend by default and an optional Redis backend. Other rows are planned defaults, enforced in the API process with Redis when Redis is up:

| Route group | Limit |
| --- | --- |
| Login | 10 attempts per 15 minutes per source IP and per email |
| MFA challenge, verification, recovery, enrollment, and regeneration | Dedicated bounded limits with stable `429` and `Retry-After` |
| Refresh | 60 per hour per session |
| Ingestion | Configured per collector |
| AI investigation and Phase 10 quality check | 10 per hour per operator |
| Threat-intelligence enrichment | 30 per hour per operator |
| Other authenticated reads | 600 per minute per operator |

If Redis is down, login, MFA, and ingestion fail closed with `503 security.control_unavailable`. Ordinary authenticated reads continue with an in-process limit and a degraded health flag, so a cache outage does not become an authentication bypass.

## Compatibility

The API is versioned at `/api/v1`. Breaking changes require `/api/v2` or a documented migration window. Phase 1 has no consumers, so the plan can still change before Phase 2 implements the first route.

## Phase 12 deployed origin

In the Compose deployment, the browser calls the API through the same origin served by nginx: `/api/v1/...` on the published loopback origin, with `VITE_API_BASE_URL` empty. The Vite dev proxy is used only for local frontend development and is not part of the deployed path. The image healthcheck and deployment smoke use `/api/v1/health` and `/api/v1/ready`.

`TRUSTED_HOSTS` must contain hostnames only, without ports, because Starlette `TrustedHostMiddleware` compares the parsed host. The container healthcheck sends the first configured trusted hostname as its Host header. With the optional TLS proxy profile, the edge must overwrite forwarded headers because the API trusts proxy headers. No API contract, status code, authorization rule, or response semantics changed in Phase 12; see [PHASE_12_REPORT.md](PHASE_12_REPORT.md) for smoke evidence and untested items.
