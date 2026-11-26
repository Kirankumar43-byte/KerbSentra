# Correlation engine

**Status:** Implemented for Phase 7 as deterministic evidence-backed correlation and graph projection. No AI.

The engine projects evidence already stored by Phases 5 and 6 into bounded relationships. Detection evidence semantics are in [DETECTION_ENGINE.md](DETECTION_ENGINE.md), API conventions are in [API_DESIGN.md](API_DESIGN.md), trust boundaries are in [THREAT_MODEL.md](THREAT_MODEL.md), and verification results are in [PHASE_7_REPORT.md](PHASE_7_REPORT.md).

## 1. Scope

Phase 7 adds six deterministic correlation rules, persisted correlation rows with typed evidence, and read-only graph/list projections. It correlates stored normalized events, alerts, and privilege observations. It does not collect telemetry, create alerts, open incidents, execute response, or call a model.

A correlation is a relationship between records, not a confirmed incident. No response action follows from a correlation, and no field claims exploitability.

## 2. Evidence model

Every correlation carries typed evidence references with a record ID and a role. Analytics evidence reference types are `event|alert|identity|asset|correlation|privilege_observation`. The `correlation_evidence` table constrains persisted rows to `event`, `alert`, `identity`, `asset`, and `privilege_observation`; a `correlation` reference is an analytics-level reference used by downstream explanation, not a persisted evidence row.

- Event evidence comes from `normalized_events` IDs, including additive identity/asset links.
- Alert evidence comes from stored alert IDs that already cite normalized events.
- Privilege observation evidence comes from `identity_privilege_observations`, derived from stored events or alerts.
- Identity and asset nodes come from Phase 6 inventory rows.
- Every projected node and edge is traceable to stored record IDs. A correlation with no usable evidence is not created.

## 3. Correlation rules

Rule version is `v1` (`CORRELATION_RULE_VERSION`), and rule IDs are `KS-COR-001` through `KS-COR-006` in `backend/app/analytics/correlation.py`.

| Rule | Relationship |
| --- | --- |
| `KS-COR-001` | Repeated authentication failures followed by a success for one identity. |
| `KS-COR-002` | Multiple alerts for one identity inside a bounded window. |
| `KS-COR-003` | Events linked to the same identity and asset inside a bounded window. |
| `KS-COR-004` | A privilege-change observation followed by activity for the same identity. |
| `KS-COR-005` | Multiple endpoints associated with identity activity inside a bounded window. |
| `KS-COR-006` | Distinct identities observed from the same source address inside a bounded window. |

Rules use equality, membership, counts, ordering, and configured windows. No rule evaluates raw payloads, executes code, or calls a model. Statistical baselines remain separate `statistical` results and are not correlation rules.

## 4. Bounds and deduplication

- Loads are bounded by analytics lookback, event/alert caps, and configured correlation windows before rule evaluation.
- Records without a usable `occurred_at` or `observed_at` cannot seed a window.
- Evidence is sorted by type, ID, and role, then hashed. The stable dedupe key combines rule ID, evidence fingerprint, and window boundaries.
- Correlation IDs are UUIDv5 values derived from the dedupe key, so identical input yields identical IDs.
- Replay writes only dedupe keys that are not already stored; it does not update or delete existing correlations.
- Output is ordered by window start, rule ID, and dedupe key so list and graph responses are reproducible.

## 5. Observed and inferred edges

- `basis` is exactly `observed` or `inferred`. Nothing else is emitted.
- A relationship is `observed` when the participating records carry direct identity/asset links; it is `inferred` when identity or asset is derived from a text field.
- `strength` is `low`, `moderate`, or `high`: observed edges with at least four evidence items are `high`, other observed edges are `moderate`, and inferred edges are `low`.
- There is no `exploitable` field. Clients must not invent one.
- There are no time-proximity-only edges. Every rule also requires a shared identity, asset, source address, alert association, or privilege observation.
- An inferred edge is not proof of an attack path and must not be described as a confirmed incident.

## 6. Persistence

Migration `0007_phase7_identity_intelligence` adds three correlation-related tables.

- `correlations` stores rule ID and version, basis, strength, nullable identity/target/asset FKs, time window, shared identifiers, summary, evidence count, data class, and dedupe key. Constraints validate basis and strength.
- `correlation_evidence` stores correlation FK, record type, record ID, role, and a JSONB summary. It is unique by `(correlation_id, record_type, record_id)`.
- `identity_privilege_observations` stores identity FK, optional target identity FK, observation type, source type (`event` or `alert`), source ID, observed time, detail, and data class. It is unique by source and observation type. It never writes to a directory and never invents membership.

`POST /api/v1/analytics/correlation/replay` rebuilds deterministically from stored records and is audited with actor, source IP, and bounded counts.

## 7. Graph API

All routes are under `/api/v1` and follow the conventions in [API_DESIGN.md](API_DESIGN.md).

| Route | Permission | Purpose |
| --- | --- | --- |
| `GET /api/v1/correlations` | `graph.read` | Paginated correlation list with identity, asset, rule, basis, and time filters. |
| `GET /api/v1/correlations/graph` | `graph.read` | Bounded node/edge projection with edge basis and supporting record IDs. |
| `GET /api/v1/identities/{identity_id}/correlations` | `identities.read` | Correlations involving one identity. |
| `GET /api/v1/assets/{asset_id}/investigation` | `assets.read` | Asset-centered investigation view. |
| `POST /api/v1/analytics/correlation/replay` | `analytics.replay` | Deterministic rebuild from stored records; audited. |

Graph responses carry a `limitations` list alongside nodes and edges. Identifiers, windows, enums, and pagination are validated server-side. The graph is a read-only projection; it does not add an incident timeline.

## 8. RBAC

| Role | Correlation read | Replay |
| --- | --- | --- |
| Super Administrator | `graph.read` | `analytics.replay` |
| SOC Administrator | `graph.read` | `analytics.replay` |
| SOC Analyst | `graph.read` | Not granted |
| SOC Viewer | `graph.read` | Not granted |

`graph.read` is granted to Super Administrator, SOC Administrator, SOC Analyst, and SOC Viewer. `analytics.replay` is granted only to Super Administrator and SOC Administrator. Identity- and asset-scoped views use the existing `identities.read` and `assets.read` permissions. Server-side checks are authoritative; disabled UI actions are only a convenience.

## 9. Security impact

- Correlation rules read only stored, already-authorized records and introduce no new data source.
- Basis and strength are explicit so inferred relationships cannot be mistaken for verified facts.
- Explanations expose record IDs, rule IDs, windows, and summaries; no raw payload, credential, or model text is returned.
- Queries and replay are bounded by configured windows and caps, with validation before execution.
- Replay and recalculation write audit records; ordinary reads do not mutate records.
- Applying a correlation to a risk score is described in [IDENTITY_RISK_ENGINE.md](IDENTITY_RISK_ENGINE.md); only `observed` correlations feed that indicator.

## 10. Limitations

- No live lab, production telemetry, real identity directory, or Wazuh manager was available. Verification uses labeled synthetic records.
- No AI, Ollama, incident, case management, or response action is implemented.
- No confirmed-incident claim is made. An edge is a relationship backed by evidence, not a verdict.
- No time-proximity-only edges are produced, but bounded windows and shared identifiers can still join unrelated routine activity; analyst review remains required.
- Name-derived entity keys are weaker than stored identity/asset links and are labeled `inferred` accordingly.
- Replay does not refresh existing dedupe keys; changed configuration or evidence creates new rows rather than rewriting history.
- Verification is local only. No CI pipeline or public deployment was exercised.

## 11. Verification

Backend checks from `backend/`:

```powershell
python -m alembic upgrade head
python -m alembic current
python -m alembic check
python -m ruff format --check app tests migrations
python -m ruff check .
node node_modules/pyright/index.js
python -m pytest -q
```

Frontend checks from `frontend/`:

```powershell
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
```

Phase 7 tests cover each rule, window boundaries, shared-identifier requirements, invalid references, evidence traceability, idempotent replay, basis and strength values, absence of time-proximity-only edges, graph/list RBAC, validation, and audit records. Exact commands, outputs, and any non-failing warnings are recorded in [PHASE_7_REPORT.md](PHASE_7_REPORT.md).
