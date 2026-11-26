# Phase 10 plan — Threat intelligence, analytics, and detection workbench

**Status:** Implemented and locally verified on 26 November 2026. See [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

This file records the approved Phase 10 plan and its implemented outcome. The roadmap section in [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) defines the acceptance baseline; this plan resolves conflicts found in the implemented Phase 1–9 code. Completion results are in [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

## Decision

Implement a read-mostly analyst workbench that turns already stored telemetry, detections, identity analytics, AI runs, incidents, and alert feedback into provider-backed enrichment, coverage explanation, risk-history explanation, telemetry-gap context, feedback review, and investigation-quality recommendations.

Phase 10 was the next logical phase because Phases 4–9 provided the real inputs the roadmap requires: authenticated telemetry, deterministic rules/alerts/replay, immutable identity-risk snapshots, correlation/timeline/privilege evidence, optional validated AI investigations, and incident/evidence/response records. The workbench can therefore add analyst value without new live collectors, directory writes, response execution, or invented provider results. Threat intelligence is introduced behind a no-provider-by-default adapter so deterministic and local operation remains unchanged when no provider is configured.

## Baseline before implementation

- Local migration head was `0009_phase9_incidents_response`; no Phase 10 migration existed yet.
- Backend had 90 API v1 routes and no implemented threat-intelligence or deception routes.
- `coverage`, `telemetry/health`, `telemetry/gaps`, risk overview/profile/history, alert status/feedback/notes, and immutable risk snapshots already existed.
- Alert feedback existed, but there was no detection-feedback review workflow and no path that changes a rule.
- AI investigations were subject-scoped, optional, closed-world validated, and never triggered response.
- Incidents and evidence existed, but AI output was never promoted to evidence.
- `.env.example` mentioned `THREAT_INTEL_PROVIDER` and `THREAT_INTEL_API_KEY`, but `backend/app/core/config.py` did not read them.
- `docs/DATABASE_DESIGN.md` described `threat_indicators` and `threat_enrichments`, but no migration created them.
- `docs/API_DESIGN.md` listed threat-intelligence and deception routes, but none were implemented.
- Frontend had 21 static navigation destinations and no threat-intelligence or workbench page.
- Phase 9 verification was clean locally: backend 158 tests passed, frontend 44 tests passed, formatting/lint/typecheck clean, and build succeeded with only the Vite large-chunk warning.

Phase 10 completion raised the local migration head to `0010_phase10_workbench`, implemented the intel subset, added the workbench/quality routes and frontend screens, and preserved the prior deterministic baseline.

## Implemented architecture

### Backend

- A provider abstraction under `backend/app/integrations/intel/` has a strict protocol and three implementations:
  - `NoProvider` when no provider is configured; `build_provider(settings) -> None` produces an explicit empty result and writes no indicator or reputation row.
  - `FixtureProvider` for deterministic tests and local synthetic fixtures only.
  - `HttpProvider` using the already installed `httpx==0.28.1`; no new Python dependency.
- `backend/app/services/intel.py` owns indicator validation, provider calls, cache writes, expiry checks, audit events, and bounded error handling.
- `backend/app/services/workbench.py` owns derived coverage categories, rule-to-telemetry mapping, gap context, and feedback review records.
- `backend/app/services/quality.py` owns deterministic investigation-quality checks over stored AI runs and a regenerated allowlisted Phase 7 context projection.
- `backend/app/services/analytics.py` risk-profile projection now includes stored indicator factors, calculation version, and config hash for each history snapshot; scoring logic is unchanged.
- All new mutation routes use `require_audited_permission` with stable denial action codes.

### Data model

One Alembic migration was added at `backend/migrations/versions/0010_phase10_workbench.py`, revision `0010_phase10_workbench`, with down revision `0009_phase9_incidents_response`.

The migration adds:

- `threat_indicators`: UUID primary key; `indicator_type` limited to `ip`, `domain`, `sha256`; normalized `value`; uniqueness on `(indicator_type, value)`; `first_seen_at`; `data_class`.
- `threat_enrichments`: UUID primary key; indicator foreign key; `provider`; `provider_ref`; `fetched_at`; `expires_at`; `confidence`; `attribution`; validated attribution JSON subset in `raw`; bounded provider status; index on `(indicator_id, fetched_at)`. The raw provider body is not returned or stored verbatim. Expired rows remain for audit but are not returned as active reputation.
- `detection_feedback_reviews`: UUID primary key; alert feedback foreign key; rule key/version snapshot; `status` (`open`, `reviewed`, `rule_change_proposed`, `closed_no_change`); reviewer; decision reason; timestamps. A review never edits a detection rule or version.
- `investigation_quality_reviews`: UUID primary key; AI run foreign key; `method_version`; strict JSON check result; recommendation codes; created timestamp; uniqueness on `(run_id, method_version)`.

No new table is added for coverage, telemetry gaps, or risk history. Coverage stays derived from rules, immutable versions, committed tests, and telemetry health. Risk history stays derived from immutable snapshots and indicators already created by Phase 7.

### Configuration and provider safety

- Settings include `THREAT_INTEL_PROVIDER`, `THREAT_INTEL_BASE_URL`, `THREAT_INTEL_API_KEY`, `THREAT_INTEL_SECRET_REF`, timeout, max response bytes, enrichment rate limits, maximum batch size, and fallback cache TTL.
- Empty `THREAT_INTEL_PROVIDER` means `not_configured`. Enrichment returns an empty result and creates no indicator or reputation row.
- Provider URLs are operator-configured only. Indicator values never become URLs, headers, query strings, or free-form request paths.
- Production requires HTTPS, certificate verification, bounded response size, bounded timeout, and no redirects outside the configured origin. Local non-production fixture providers are explicitly labeled.
- Provider payloads are validated as untrusted input. Failure, timeout, malformed JSON, or unsupported values return explicit limitations and never synthesize reputation.
- Secrets are read from environment or secret reference; provider bodies, API keys, and secret values are never returned by an API or written to audit records.

## Exact scope

- Provider-backed enrichment for `ip`, `domain`, and `sha256` indicators with confidence, provider, fetched time, expiry, and deterministic empty behavior when no provider is configured.
- A derived coverage report with categories `covered`, `partial`, `untested`, and `missing_telemetry`, reproducible from seeded fixtures and stored telemetry-health records.
- A detection workbench view that joins coverage categories, telemetry gaps, and false-positive feedback review state without changing detection rules.
- A false-positive review workflow that records decisions and proposed follow-up but never silently edits a rule.
- Explainable identity-risk history that shows prior factors and method version from stored snapshots.
- A deterministic investigation-quality assistant that recommends missing checks, identifies unsupported references, and never creates events, evidence, alerts, incidents, or response actions.
- API-backed frontend screens and tests, with permission-aware controls and explicit limitations.

## Explicit exclusions

- Implementation started only after explicit approval.
- No Phase 11 hardening or full-QA implementation.
- No live threat-intelligence provider call in tests or claims about a real provider.
- No deception API implementation or live decoy creation; decoy identities remain governed by the existing lab authorization model.
- No live Wazuh, Windows endpoint, Sysmon, directory, LDAP, OpenSearch, Redis, Celery, Compose, or public deployment work.
- No live response, new response mode, directory change, firewall change, proxy change, or session revocation.
- No automatic rule mutation, suppression, alerts, incidents, or response from enrichment or quality output.
- No AI-generated evidence and no AI-to-response path.
- No change to deterministic detection scoring or Phase 7 risk calculation.
- No new Python or npm dependency.
- No commit, push, deployment, data migration execution on a shared system, or CI claim.
- No deletion of data, containers, evidence, audit records, or database objects.

## Conflict resolutions

1. `.env.example` has threat-intelligence keys that `config.py` does not load. Phase 10 implements the settings; it does not treat the placeholders as a configured provider.
2. `API_DESIGN.md` lists unimplemented intel and deception routes. Phase 10 implements only the intel subset it can verify; deception stays an explicit non-goal.
3. `DATABASE_DESIGN.md` describes threat-intelligence tables with no migration. Phase 10 creates those tables as designed.
4. `integration_configurations` is described in the database design but is not implemented. Phase 10 uses environment settings and secret references only; it does not claim a configuration table or secret-writing API.
5. `GET /api/v1/coverage` currently returns counts but not the `covered`, `partial`, `untested`, and `missing_telemetry` categories required by FR-UX-04. Phase 10 extends the derived report.
6. `GET /api/v1/identities/{id}/risk` returns history snapshots but not per-snapshot factor detail. Phase 10 extends the projection without recomputing scores.
7. `GET /api/v1/telemetry/gaps` reports source-level gaps but not their effect on rule evaluability. Phase 10 adds a workbench join while preserving existing health semantics.
8. Alert feedback exists but has no review outcome record. Phase 10 adds review records that do not mutate rules.
9. FR-QA-01 calls for an investigation quality assistant, but no such route exists. Phase 10 implements a deterministic, closed-world checker instead of adding a second model dependency or trusting generated prose.

## Permissions

| Permission or reuse | Roles |
| --- | --- |
| `intel.read` | all four roles |
| `intel.write` | Super Administrator, SOC Administrator, SOC Analyst |
| `rules.read`, `telemetry.read`, `identities.read` | existing role matrix |
| `alerts.feedback` | Super Administrator, SOC Administrator, SOC Analyst |
| `rules.write` for feedback review decisions | Super Administrator, SOC Administrator |
| `ai.read`, `ai.invoke` for quality checks | existing role matrix |

No `intel.configure` route is planned because provider settings remain environment/secret-reference based. All new reads and writes use audited permission dependencies. UI controls reflect permissions but are never the authorization boundary.

## Coverage category rules

Categories are derived deterministically and sorted before serialization:

- `covered`: active enabled rule version has committed positive and negative fixture expectations, latest fixture results pass, and required source types have active health.
- `partial`: some fixture or MITRE evidence exists, but one required fixture class, latest result, or source-health condition is missing.
- `untested`: no committed test rows or no test result exists for the active version.
- `missing_telemetry`: a required source type is absent or its latest health is `no_data`, `degraded`, or stale; the rule is not evaluated as clean.

Precedence is `missing_telemetry` > `untested` > `partial` > `covered`. Every category carries a stable reason code and references to stored rule/test/health records. No category is inferred from a provider.

## False-positive review rules

- Analysts continue to submit feedback through `POST /api/v1/alerts/{alert_id}/feedback`.
- Review records snapshot the alert feedback, rule key, and rule version at review time.
- Review decisions are limited to `reviewed`, `rule_change_proposed`, and `closed_no_change`.
- A proposed rule change only creates a recommendation. Any actual rule change must use the existing immutable version publishing workflow.
- Feedback never changes rule enablement, thresholds, severity, MITRE mapping, alert status, risk score, or incident state by itself.

## Investigation quality rules

- Checks read a stored AI run and a regenerated allowlisted Phase 7 context projection.
- Check codes cover required output fields, valid evidence references, valid MITRE ids, confidence versus sufficiency, explicit missing evidence, limitations, and non-executing recommendations.
- Recommendations are selected from a fixed catalog and may reference only stored record ids present in the generated context.
- If evidence is missing, the check says so and recommends further collection or review; it never supplies an event, identifier, or narrative.
- Invalid AI output, disabled AI, and provider failure produce explicit quality status values rather than generated prose.
- Quality output is untrusted and is never promoted to evidence, alert, incident, rule, or response input.

## API surface

Implemented routes and refinements:

| Status | Method | Path | Permission | Purpose |
| --- | --- | --- | --- | --- |
| Implemented | GET | `/api/v1/intel/status` | `intel.read` | Non-secret provider configuration state and limitations. |
| Implemented | POST | `/api/v1/intel/enrich` | `intel.write` | Validate indicators, call configured provider, and persist only validated provider results. |
| Implemented | GET | `/api/v1/intel/indicators` | `intel.read` | List stored indicators with cursor pagination. |
| Implemented | GET | `/api/v1/intel/indicators/{indicator_id}` | `intel.read` | Indicator with only unexpired `active` enrichments. |
| Existing, extended | GET | `/api/v1/coverage` | `rules.read` | Counts plus category counts and rule-level reasons. |
| Existing, unchanged semantics | GET | `/api/v1/telemetry/gaps` | `telemetry.read` | Source-level gaps and limitations. |
| Implemented | GET | `/api/v1/detection-workbench` | `rules.read` + `telemetry.read` | Combined coverage, telemetry gap, and feedback review view. |
| Implemented | GET | `/api/v1/detection-feedback/reviews` | `rules.read` | Feedback review queue. |
| Implemented | POST | `/api/v1/detection-feedback/{feedback_id}/review` | `rules.write` | Record a review decision without rule mutation. |
| Existing, extended | GET | `/api/v1/identities/{identity_id}/risk` | `identities.read` | Risk profile history with per-snapshot factors and method version. |
| Implemented | POST | `/api/v1/investigations/{run_id}/quality-checks` | `ai.invoke` | Run a deterministic quality check for a stored AI run. |
| Implemented | GET | `/api/v1/investigations/{run_id}/quality-checks` | `ai.read` | Read stored quality-check results. |

All new routes return explicit limitations and stable error codes. No route accepts a provider URL or secret from a request body.

## Frontend

- Added API-backed `ThreatIntelPage` at `/threat-intel` with provider status, enrichment form, indicator list, expiry/confidence display, and no-provider empty state.
- Added API-backed `DetectionWorkbenchPage` at `/detection-workbench` with coverage categories, telemetry-gap context, and false-positive review queue.
- Extended `IdentityRiskProfilePage` history with expandable factor details, calculation version, and config hash.
- Extended the AI investigations area with a quality-check panel that shows check codes and recommendations without presenting generated evidence.
- Added Zod schemas and API client methods in `frontend/src/services/api.ts` and `frontend/src/types/api.ts`.
- Updated navigation and `AppShell` titles only for working destinations.
- Included loading, empty, error, permission-denied, and explicit limitation states.
- Added no new npm dependency.

## Tests and verification

Backend tests added:

- `backend/tests/test_phase10_intel.py`: no provider returns empty result and creates no indicator/reputation row; fixture provider succeeds; expiry hides stale enrichment; invalid indicator types are rejected; provider failure is explicit; no secret or provider body leaks; SSRF-style inputs are rejected.
- `backend/tests/test_phase10_workbench.py`: coverage categories derive from seeded positive/negative fixtures; missing telemetry is not a clean pass; workbench joins are deterministic; feedback review never mutates a rule.
- `backend/tests/test_phase10_risk_history.py`: history rows include factors, calculation version, config hash, and evidence references; no score recomputation occurs on read.
- `backend/tests/test_phase10_quality.py`: missing-evidence case produces recommendations but no invented event; unsupported references are rejected; invalid output and disabled AI have explicit status.
- Authorization tests for every new route group, including audited denials.

Frontend tests added:

- API schema/client tests for all new payloads.
- Component tests for no-provider enrichment, coverage category display, telemetry-gap context, feedback review controls, risk-history factor display, and quality-check recommendations.
- Navigation/title update tests.

Commands run locally after implementation:

Backend from `backend/`:

| Check | Result |
| --- | --- |
| `python -m ruff format --check app tests migrations` | 138 files already formatted |
| `python -m ruff check .` | All checks passed! |
| `node node_modules/pyright/index.js` | 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | 170 passed, 1 dependency warning |
| `python -m alembic current` | `0010_phase10_workbench (head)` |
| `python -m alembic check` | No new upgrade operations detected. |

Frontend from `frontend/`:

| Check | Result |
| --- | --- |
| `npm run format:check` | All files formatted |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | 26 test files, 53 tests passed |
| `npm run build` | Succeeded |

No CI execution is claimed. All results are local checks; see [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

## Acceptance criteria

All acceptance criteria below were verified locally; see [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

- With no provider configured, `POST /api/v1/intel/enrich` returns an empty result with a `not_configured` limitation and leaves `threat_indicators` and `threat_enrichments` unchanged.
- Coverage categories are exactly `covered`, `partial`, `untested`, and `missing_telemetry`, match the database design's fixture/result model, and are reproducible from committed fixtures.
- Risk history shows stable indicator factors, contribution, reason, evidence references, and a method version for each stored snapshot.
- The quality-assistant test includes a case with missing evidence and proves that no event is invented and no evidence, alert, incident, rule, or response object is created.
- New denied requests are audited with stable denial action codes.
- Deterministic detection, risk calculation, incidents, and simulation-only response remain unchanged.
- Frontend destinations appear only for working API-backed screens.

## Implementation sequence followed

1. Add settings, migration, models, and permissions.
2. Implement provider abstraction and intel service/routes with no-provider-first behavior.
3. Implement workbench coverage, telemetry-gap join, and feedback-review workflow.
4. Extend risk history projection and add quality-check service/routes.
5. Add backend tests and run backend checks.
6. Add frontend schemas/client methods/pages/tests and run frontend checks.
7. Create `docs/PHASE_10_REPORT.md`, update architecture/API/database/decision/threat-model documentation, then update roadmap status to complete only after verification.

## Files changed during implementation

Backend:

- `backend/app/core/config.py`
- `backend/app/core/permissions.py`
- `backend/app/models/`
- `backend/app/schemas/`
- `backend/app/api/v1/router.py`
- new `backend/app/api/v1/intel.py`
- new `backend/app/api/v1/workbench.py`
- new `backend/app/integrations/intel/`
- new `backend/app/services/intel.py`
- new `backend/app/services/workbench.py`
- new `backend/app/services/quality.py`
- `backend/app/services/analytics.py`
- new `backend/migrations/versions/0010_phase10_workbench.py`
- `backend/tests/test_phase10_*.py`

Frontend:

- `frontend/src/App.tsx`
- `frontend/src/layouts/AppShell.tsx`
- `frontend/src/config/navigation.ts`
- `frontend/src/services/api.ts`
- `frontend/src/types/api.ts`
- new `frontend/src/features/intel/ThreatIntelPage.tsx`
- new `frontend/src/features/detections/DetectionWorkbenchPage.tsx`
- `frontend/src/features/identity/IdentityRiskProfilePage.tsx`
- `frontend/src/features/ai/AIInvestigationPage.tsx`
- `frontend/tests/Phase10*.test.ts` and `frontend/tests/Phase10*.test.tsx`

Documentation after implementation:

- `docs/PHASE_10_REPORT.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/ARCHITECTURE.md`
- `docs/API_DESIGN.md`
- `docs/DATABASE_DESIGN.md`
- `docs/DECISIONS.md`
- `docs/THREAT_MODEL.md`
- `README.md`

## Documentation changed after implementation

- `docs/PHASE_10_REPORT.md` created.
- `docs/PHASE_10_PLAN.md`, `docs/DEVELOPMENT_ROADMAP.md`, `docs/ARCHITECTURE.md`, `docs/API_DESIGN.md`, `docs/DATABASE_DESIGN.md`, `docs/DECISIONS.md`, `docs/THREAT_MODEL.md`, `docs/AI_INVESTIGATION.md`, and `README.md` updated to implemented status.

No Phase 11 application source, migration, frontend file, backend file, dependency lockfile, test file, or data was changed.
