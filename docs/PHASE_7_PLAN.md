# Phase 7 implementation plan

**Status:** Implemented and complete on 25 November 2026. See [PHASE_7_REPORT.md](PHASE_7_REPORT.md). The analysis below records the verified pre-implementation plan and decisions.

## Verified current architecture

Phase 6 is complete as a fixture-backed readiness slice: [PHASE_6_REPORT.md](PHASE_6_REPORT.md) is the authoritative historical report. The verified Phase 6 starting state was head `0006_phase6_integrations` with 19 seeded permissions, 4 roles, 52 role-permission rows, 12 seeded detection rules, 12 versions, 31 detection fixtures, 128 backend tests, 13 frontend test files, and 26 frontend tests. The current head after Phase 7 is `0007_phase7_identity_intel` (see [PHASE_7_REPORT.md](PHASE_7_REPORT.md)).

Relevant implemented subsystems:

- FastAPI app with `/api/v1` router modules: health, auth, admin, ingestion, events, telemetry, rules, alerts, coverage, integrations, lab, identities, assets.
- SQLAlchemy models with nullable `identity_id`, `target_identity_id`, and `asset_id` links on `normalized_events` and `alerts`; `AlertEvidence` links alerts to normalized events.
- PostgreSQL-only persistence; no Redis/OpenSearch worker dependency in the analyzed paths.
- Deterministic Phase 5 detection engine and alert construction; risk and correlation are not implemented.
- Phase 6 directory/Wazuh fixture adapters and inventory reconciliation; live adapters fail closed with 501 `integrations.live_unverified`.
- Typed React frontend using React Query, Zod-validated API responses, in-memory access tokens, cookie refresh, and existing dark-navy UI primitives.
- Recharts exists for bar charts; there is no graph/network library. A custom SVG graph avoids adding a large dependency.

Conflicts/gaps resolved by this plan:

- Phase 7 adds identity risk/scoring even though roadmap text placed full risk history later; this phase implements only deterministic, evidence-backed risk snapshots and explanation history, not AI explanation or analyst feedback.
- Phase 7 provides an investigation timeline, not a Phase 9 incident timeline. Incident entities remain out of scope.
- The planned `graph.read` permission is absent from the seeded matrix; Phase 7 adds it.
- Expensive recalculation/replay needs a dedicated admin permission; Phase 7 adds `analytics.replay` rather than reusing detection replay permissions.
- Current fixtures contain identities, assets, failed logon, PowerShell, and privilege-change events, but no graph/timeline/baseline fixtures. Phase 7 generates deterministic persisted chains in tests from synthetic records instead of committing a fake production incident.

## Scope decision

Phase 7 implements a deterministic identity-intelligence layer over stored events, alerts, identities, assets, correlations, risk snapshots, and privilege observations. All results are traceable to record IDs and configuration versions. Statistical behavior analytics are labeled statistical and are never treated as deterministic detections.

Out of scope: Phase 8 AI/Ollama, incidents, response actions, account disabling, IP blocking, live AD/Wazuh connections, secret stores, OpenSearch, schedulers, deployment, and full Sigma compatibility. No live lab, real identity, production telemetry, or fake live connection is claimed.

## Schema changes

Implemented migration `0007_phase7_identity_intel` with down revision `0006_phase6_integrations`.

New tables:

- `identity_risk_snapshots`: immutable calculation snapshots with identity FK, score, category, status, sufficiency, method/calculation version, config hash, window metadata, calculated timestamp, and data class.
- `identity_risk_indicators`: indicator rows belonging to a snapshot, with stable indicator key, contribution, evidence references, and reason.
- `correlations`: persisted entity correlations with rule id/version, direct/inferred basis, strength, identity/asset FKs, time window, shared identifiers, deterministic dedupe key, and data class.
- `correlation_evidence`: typed evidence rows referencing events, alerts, identities, assets, or privilege observations; unique by correlation, record type, and record id.
- `identity_privilege_observations`: evidence-backed privilege/group-change observations derived from stored events or alerts; no directory writes and no invented memberships.
- `identity_baselines`: deterministic statistical baselines with feature, method, method version, period, sample size, parameters, sufficiency, and data class.
- `identity_anomalies`: stored statistical anomaly observations linked to a baseline with observed values, comparison, reason, and evidence references.

No investigation timeline table is added. Timeline entries are generated from stored normalized events, alerts, alert evidence, and correlations so event provenance is not duplicated. No event or alert record is deleted or rewritten.

Add permissions and role grants:

- `graph.read`: Super Administrator, SOC Administrator, SOC Analyst, SOC Viewer.
- `analytics.replay`: Super Administrator and SOC Administrator only.

## Backend design

Add configuration to `app/core/config.py` for risk weights, thresholds, windows, correlation windows/limits, and baseline minimum sample size. Store a deterministic config hash with every snapshot/correlation/baseline.

Add pure deterministic modules:

- `app/analytics/risk.py`: evidence collection, indicator evaluation, deduplication, score/category/status/sufficiency calculation, and versioned explanations.
- `app/analytics/correlation.py`: bounded shared-identifier and sequence rules with observed/inferred basis and explicit evidence.
- `app/analytics/timeline.py`: stored-data timeline assembly with mandatory source event IDs, UTC ordering, timestamp reliability, and clock-skew details.
- `app/analytics/behavior.py`: deterministic per-day baselines and conservative statistical comparison with minimum sample requirements.
- `app/analytics/privilege.py`: evidence-based privilege exposure classification; unknown when unsupported.

Add orchestration service `app/services/analytics.py` and API modules:

- `app/api/v1/analytics.py`
- `app/api/v1/identity_investigation.py`
- `app/api/v1/correlations.py`
- `app/api/v1/timeline.py`

All routes use existing `require_permission`, Pydantic response schemas, bounded `Query` parameters, UUID validation, stable error envelopes, and audit writes for privileged recalculation/replay actions.

## API changes

Proposed routes under `/api/v1`:

- `GET /analytics/identity-risk` — paginated risk overview (`identities.read`).
- `GET /identities/{identity_id}/risk` — full risk profile with breakdown, history, evidence (`identities.read`).
- `GET /identities/{identity_id}/investigation` — combined risk, correlations, privilege exposure, and timeline summary (`identities.read`).
- `GET /identities/{identity_id}/timeline` — identity timeline (`identities.read`).
- `GET /identities/{identity_id}/correlations` — identity correlations (`identities.read`).
- `GET /assets/{asset_id}/investigation` — asset-centered investigation (`assets.read`).
- `GET /correlations` — paginated correlation list (`graph.read`).
- `GET /correlations/graph` — node/edge graph (`graph.read`).
- `GET /timeline` — bounded investigation timeline (`events.read`).
- `GET /analytics/identity-anomalies` — statistical anomaly list (`identities.read`).
- `GET /analytics/privilege-exposure` — privileged identity exposure list (`identities.read`).
- `POST /analytics/risk/recalculate` — deterministic risk rebuild (`analytics.replay`).
- `POST /analytics/correlation/replay` — deterministic correlation rebuild (`analytics.replay`).

Graph edges use only `basis: observed | inferred`, include supporting record IDs, rule id, window, and strength. No `exploitable` field is emitted. Timeline entries require `source_event_id`; entries without a source are rejected by construction and tests.

## Frontend changes (completed)

Completed and verified; the six API-backed pages/routes are described in [PHASE_7_REPORT.md](PHASE_7_REPORT.md), with engine notes in [IDENTITY_RISK_ENGINE.md](IDENTITY_RISK_ENGINE.md), [CORRELATION_ENGINE.md](CORRELATION_ENGINE.md), and [ATTACK_TIMELINE.md](ATTACK_TIMELINE.md).

Add typed Zod schemas and API client methods for every Phase 7 route. Add React Query pages under `src/features/identity/`:

1. Identity Risk Overview: searchable, paginated risk list with status/category filters and recalculation action.
2. Identity Risk Profile: score, category, status, sufficiency, indicator breakdown, evidence panels, history.
3. Identity Investigation Details: combined risk, correlations, anomalies, privilege exposure, and timeline links.
4. Correlation Graph: custom SVG node/edge view with search, boundary controls, node details, edge labels, and no decorative buttons.
5. Attack Timeline: chronological entries with filters, pagination, correlation grouping, timestamp reliability, and explicit “reconstructed investigation sequence, not proven attack chain” wording.
6. Privileged Identity Exposure: verified privileged identities, related alerts/assets/events, and unknown-status handling.

Register routes, sidebar items, and header titles. Follow existing states: skeleton loading, `ErrorState` with retry, `UnavailableState` for empty/permission states, cursor load-more, and permission-aware disabled actions. No new dependency is added for graph visualization.

## Security considerations

- Authentication and permission checks are enforced server-side on every route, including graph and recalculation endpoints.
- UUID, date range, cursor, enum, and pagination validation is performed with Pydantic/Query constraints.
- All queries are bounded by configurable maximum windows, limits, and result caps; no arbitrary SQL is constructed.
- IDOR tests verify that manipulated identity/asset UUIDs cannot bypass permission checks or leak another tenant/operator resource. The deployment remains single-organization, so authorization is permission-based plus existence validation.
- Risk explanations contain record IDs, rule codes, reasons, and counts only. No raw payloads, passwords, tokens, secret fields, or credentials are returned.
- Risk calculation and correlation never execute response actions and never call AI or Ollama.
- Statistical anomalies are labeled `statistical`, include method/sample size/sufficiency, and are not written as alerts.
- Mutation endpoints are audited with actor, target, request id, and bounded context.

## Testing plan

Backend tests:

- Pure unit tests for risk weights, thresholds, category boundaries, config hash, deterministic reproducibility, missing evidence, duplicate evidence, event deduplication, status/sufficiency distinctions, unknown privilege, and observed privilege.
- Correlation tests for each rule, time-window boundaries, shared identifier requirements, invalid references, evidence traceability, idempotent replay, observed/inferred basis, and no edges from time proximity alone.
- Timeline tests for ordering, UTC/timezone handling, clock skew, missing timestamps, mandatory source event IDs, alert evidence, correlation references, and pagination.
- Behavior tests for baseline period, minimum sample size, insufficient data, anomaly reason, evidence refs, and statistical labeling.
- API/RBAC tests for all routes, permissions, recalculation authorization, graph authorization, IDOR protection, validation failures, and audit records.
- Migration/schema tests for new tables, constraints, indexes, permissions, role grants, and current head.

Frontend tests:

- Overview, profile, investigation, timeline, graph, privilege exposure.
- Filters, pagination, loading, empty, error, API failure, permission states.
- Risk explanation rendering and graph edge basis rendering.

Verification commands:

Backend from `backend/`: `python -m alembic upgrade head`, `python -m alembic current`, `python -m alembic check`, `python -m ruff format --check app tests migrations`, `python -m ruff check .`, `node node_modules/pyright/index.js`, `python -m pytest -q`.

Frontend from `frontend/`: `npm run format:check`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`.

## Dependencies

No new backend or frontend dependency is introduced. Python standard-library `statistics`, `hashlib`, and `datetime` are sufficient for deterministic calculations. Existing React, React Query, Zod, Tailwind, Lucide, and SVG primitives are sufficient for the graph and investigation screens.

## Documentation (completed)

Phase 7 documentation is complete: [PHASE_7_PLAN.md](PHASE_7_PLAN.md), [PHASE_7_REPORT.md](PHASE_7_REPORT.md), [IDENTITY_RISK_ENGINE.md](IDENTITY_RISK_ENGINE.md), [CORRELATION_ENGINE.md](CORRELATION_ENGINE.md), and [ATTACK_TIMELINE.md](ATTACK_TIMELINE.md). README, roadmap, and decisions link to the report and engine notes after verification. Historical Phase 1–6 reports remain historical records.
