# Phase 7 report — Identity intelligence, correlation, and investigation timeline

**Status:** Complete for the implemented backend and frontend slice on 25 November 2026. The Phase 6 live-lab blocker is still preserved.

**Scope:** Phase 7 was implemented as a deterministic identity-intelligence slice over stored records. It adds evidence-backed identity risk, correlations and a graph view, investigations and timelines, statistical behavior observations, privilege exposure, and API-backed operator screens. It does not claim a live lab connection, a proven attack chain, AI analysis, incidents, or response actions.

The implementation plan and architectural conflict analysis are in [PHASE_7_PLAN.md](PHASE_7_PLAN.md). The authoritative Phase 6 report and preserved live-lab blocker are in [PHASE_6_REPORT.md](PHASE_6_REPORT.md).

The exact preserved blocker is:

> No authorized lab, Wazuh manager/indexer, Windows event forwarder, Sysmon collector, or directory service was available for this implementation. Live integration is not claimed.

## Starting state

Phase 6 was rechecked from its recorded final verification before Phase 7 implementation:

| Check | Result |
| --- | --- |
| `python -m alembic current` | `0006_phase6_integrations (head)` |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `python -m ruff format --check app tests migrations` | `84 files already formatted` |
| `python -m ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m pytest -q` | `128 passed, 1 warning in 72.68s (0:01:12)` |
| `npm run format:check`, `npm run lint`, `npm run typecheck` | Pass |
| `npm test` | `13` files passed, `26` tests passed |
| `npm run build` | Pass with the existing Vite chunk-size warning |

## Implemented behavior

Phase 7 adds deterministic analytics over stored normalized events, alerts, alert evidence, identities, assets, correlations, risk snapshots, privilege observations, baselines, and anomalies. No event or alert is rewritten, and no result is presented as a confirmed incident.

Migration `0007_phase7_identity_intel` adds:

- `identity_risk_snapshots`
- `identity_risk_indicators`
- `correlations`
- `correlation_evidence`
- `identity_privilege_observations`
- `identity_baselines`
- `identity_anomalies`

Analytics modules added:

- `backend/app/analytics/risk.py`
- `backend/app/analytics/correlation.py`
- `backend/app/analytics/timeline.py`
- `backend/app/analytics/behavior.py`
- `backend/app/analytics/privilege.py`
- `backend/app/analytics/config.py`

Orchestration and API modules added:

- `backend/app/services/analytics.py`
- `backend/app/api/v1/analytics.py`
- `backend/app/api/v1/identity_investigation.py`
- `backend/app/api/v1/correlations.py`
- `backend/app/api/v1/timeline.py`

New permissions:

- `graph.read` for correlation list and graph access.
- `analytics.replay` for deterministic recalculation and replay.

### Deterministic identity risk

- Risk calculation is deterministic, evidence-backed, versioned, and tied to a stored configuration hash.
- Each persisted snapshot records the identity, score, category, status, sufficiency, calculation version, config hash, window, evidence count, calculation time, and data class.
- Risk indicators carry stable keys, contributions, reasons, and typed evidence references. Duplicate evidence and repeated indicators are deduplicated.
- Insufficient evidence produces an explicit sufficiency/status result rather than a confident score.
- Risk profiles expose the latest persisted snapshot, indicator breakdown, evidence, and snapshot history. When no snapshot exists, the profile is a read-only deterministic calculation and says so.
- Risk explanations contain record IDs, rule codes, reasons, and counts only. No raw payloads, credentials, tokens, or secret fields are returned.

### Correlation and graph

- Correlation replay rebuilds deterministic edges from stored events, alerts, and privilege observations using bounded windows and configurable limits.
- Every persisted correlation has a rule id, rule version, basis, strength, time window, identifiers, summary, dedupe key, and data class.
- `basis` is only `observed` or `inferred`. Graph edges never emit an `exploitable` field.
- Correlation evidence rows are typed and deduplicated by correlation, record type, and record id. Evidence may reference events, alerts, identities, assets, or privilege observations.
- Shared identifiers and explicit rules are required. Time proximity alone does not create an edge.
- The graph returns nodes and edges with labels, basis, strength, rule id, correlation id, evidence count, window, and explicit limitations.

### Investigation timeline

- No investigation timeline table is added. Timeline entries are assembled from stored normalized events, alerts, alert evidence, and correlations so provenance is not duplicated.
- Every timeline entry requires a source event ID. Entries without a source event are rejected by construction and tested.
- Timeline entries are ordered in UTC and can be rendered in a requested display timezone with clock-skew details and missing-timestamp handling preserved from stored records.
- Timeline responses are bounded and paginated, with severity and search filters.
- Responses state that the result is a reconstructed investigation sequence, not a proven attack chain.

### Statistical behavior and privilege exposure

- `identity_baselines` stores deterministic per-day statistical baselines with feature, method, method version, period, sample size, parameters, sufficiency, and data class.
- `identity_anomalies` stores observations linked to a baseline with observed values, comparison values, reason, sufficiency, evidence references, and data class.
- Anomalies are labeled statistical, require minimum sample data, and are never written as alerts or presented as deterministic detections.
- Privilege observations are derived from stored events or alerts and stored as evidence-backed records. No directory write, membership invention, or account action occurs.
- Privilege exposure reports `verified` only when stored inventory or evidence supports it; otherwise status is `unknown`.

### Persistence and schema

Migration `0007_phase7_identity_intel` has down revision `0006_phase6_integrations` and adds the seven Phase 7 tables listed above. It also adds the new permissions and role grants.

| Role | Phase 7 permissions |
| --- | --- |
| Super Administrator | `graph.read`, `analytics.replay` |
| SOC Administrator | `graph.read`, `analytics.replay` |
| SOC Analyst | `graph.read` |
| SOC Viewer | `graph.read` |

Phase 6 entity links, detection semantics, and historical reports remain authoritative for their respective phases. Phase 7 adds analytics persistence without deleting or rewriting stored source records.

### APIs

All routes are under `/api/v1`.

| Route | Permission | Status |
| --- | --- | --- |
| `GET /api/v1/analytics/identity-risk` | `identities.read` | Implemented |
| `GET /api/v1/analytics/identity-anomalies` | `identities.read` | Implemented |
| `GET /api/v1/analytics/privilege-exposure` | `identities.read` | Implemented |
| `POST /api/v1/analytics/risk/recalculate` | `analytics.replay` | Implemented |
| `POST /api/v1/analytics/correlation/replay` | `analytics.replay` | Implemented |
| `GET /api/v1/identities/{identity_id}/risk` | `identities.read` | Implemented |
| `GET /api/v1/identities/{identity_id}/investigation` | `identities.read` | Implemented |
| `GET /api/v1/identities/{identity_id}/timeline` | `identities.read` | Implemented |
| `GET /api/v1/identities/{identity_id}/correlations` | `identities.read` | Implemented |
| `GET /api/v1/assets/{asset_id}/investigation` | `assets.read` | Implemented |
| `GET /api/v1/correlations` | `graph.read` | Implemented |
| `GET /api/v1/correlations/graph` | `graph.read` | Implemented |
| `GET /api/v1/timeline` | `events.read` | Implemented |

All routes enforce permissions server-side, validate UUIDs and query bounds, return typed Pydantic schemas, and use stable error envelopes. Recalculation and replay are audited with actor, target, request context, and bounded counts.

### Frontend

Added backend-backed screens and routes for:

- Identity Risk Overview
- Identity Risk Profile
- Identity Investigation
- Correlation Graph
- Attack Timeline
- Privileged Identity Exposure

Four sidebar entries were registered for Identity Risk, Correlation Graph, Attack Timeline, and Privileged Exposure. Detail pages use dynamic titles for Identity Risk Profile and Identity Investigation.

The Correlation Graph uses a custom SVG implementation with no new dependency. Recalculation and replay actions are permission-aware through `analytics.replay`, and graph nodes/edges are gated by `graph.read`. The API remains authoritative. Zod schemas and typed API client methods validate Phase 7 responses.

All six pages follow existing loading, empty, error, retry, pagination, and unavailable states. The Attack Timeline explicitly says it is a reconstructed investigation sequence, not a proven attack chain. All `35` frontend tests pass.

### Documentation

The accepted scope decisions, schema contract, API contract, security considerations, and verification plan are recorded in [PHASE_7_PLAN.md](PHASE_7_PLAN.md). This report records the implemented slice and preserves the Phase 6 blocker. Historical Phase 1–6 reports remain historical records.

## Verification

Final checks were run on 25 November 2026.

### Backend

Commands from `backend/`:

```powershell
python -m alembic current
python -m alembic check
python -m ruff format app tests migrations
python -m ruff check .
node node_modules/pyright/index.js
python -m pytest -q
python -m pytest -q tests/test_phase7_analytics.py
```

Results:

| Check | Result |
| --- | --- |
| `python -m alembic current` | `0007_phase7_identity_intel (head)` |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `python -m ruff format app tests migrations` | `99 files left unchanged` |
| `python -m ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m pytest -q` | `143 passed, 1 warning in 72.64s` |
| `python -m pytest -q tests/test_phase7_analytics.py` | `15 passed, 1 warning in 14.94s` |

The single pytest warning is upstream: `anyio.pytest_plugin.py:14 PytestRemovedIn10Warning`.

### Frontend

Commands from `frontend/`:

```powershell
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
```

Results:

| Check | Result |
| --- | --- |
| `npm run format:check` | Pass; all matched files use Prettier code style |
| `npm run lint` | Pass |
| `npm run typecheck` | Pass |
| `npm test` | `17` files passed, `35` tests passed in about 39 seconds |
| `npm run build` | Built successfully with a non-failing chunk-size warning |

The production bundle is about `1,140.34 kB` JS / `326.86 kB` gzip and `33.22 kB` CSS / `6.73 kB` gzip. The Vite chunk-size warning is non-failing.

## Acceptance mapping

| Phase 7 acceptance item | Status |
| --- | --- |
| Deterministic identity-intelligence slice implemented from stored records | Complete |
| Migration `0007_phase7_identity_intel` and seven new tables | Complete |
| Risk snapshots, indicators, explanations, and history are evidence-backed and versioned | Complete and tested |
| Timeline entries require source event IDs | Complete and tested |
| Graph edges use `observed` or `inferred` basis and emit no `exploitable` flag | Complete and tested |
| Statistical anomalies are labeled and are not alerts or deterministic detections | Complete and tested |
| Privilege exposure is evidence-based and reports unknown status when unsupported | Complete and tested |
| Identity and investigation screens use implemented Phase 7 APIs | Complete |
| Recalculation and replay authorization enforced by `analytics.replay` | Complete and tested |
| Graph list/graph access enforced by `graph.read` | Complete and tested |
| Migration and schema verification | Complete |
| Local backend and frontend checks pass | Complete |
| Phase 7 docs and preserved Phase 6 blocker recorded | Complete |
| Live lab/Wazuh/AD/Sysmon result | Not achieved; Phase 6 blocker preserved |
| CI execution | Not performed; no pipeline exists before Phase 12 |
| Public deployment | Not performed; explicitly out of scope |

## Limitations

- No live Windows Server, Active Directory, Sysmon collector, Wazuh manager/indexer, event forwarder, lab credentials, or authorized lab was available.
- No production telemetry was used. Results are derived only from stored records and synthetic/demo-lab fixtures.
- No live connector is enabled or verified, and the Phase 6 live-lab blocker remains preserved.
- No AI, Ollama, model inference, or generated narrative explanation was added.
- No incidents, response actions, account disabling, IP blocking, or other enforcement was added.
- No proven attack chain is claimed; timelines are reconstructed investigation sequences.
- No CI pipeline exists; all results are local and CI-compatible, not CI-verified.
- No database was deleted or reset, no containers were removed, and no secrets were committed.
- No commit was made. The repository remains uncommitted on branch `master`.

## Risks

- Risk snapshots can become stale when stored evidence changes; consumers must check calculation time, config hash, window, and sufficiency.
- Inferred graph edges can be misread as confirmed relationships; edge basis and supporting evidence must remain visible.
- Statistical anomalies can be misread as detections; they are observations and are not alerts.
- Graph and timeline views can be misinterpreted as a proven attack chain or exploitation path; the UI and API limitations must not be stripped by downstream consumers.
- Missing telemetry, unreliable timestamps, or clock skew can weaken conclusions; source IDs and timestamp reliability must be preserved.
- The production bundle exceeds Vite's default chunk-size warning threshold; this is a performance/maintainability concern, not a correctness failure.

## Conclusion

Phase 7 is complete for the approved deterministic identity-intelligence slice. It provides versioned risk explanations, evidence-backed correlations and graph views, source-linked investigation timelines, labeled statistical observations, and API-backed operator screens without claiming live telemetry, AI, incidents, or response actions. Phase 8 must not start without explicit approval, and the Phase 6 and Phase 7 reports must be read before any later phase begins.
