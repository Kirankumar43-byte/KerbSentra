# Phase 5 report

**Status:** Complete for the approved Phase 5 slice on 25 November 2026. Phase 6 was not started.

## Scope

Phase 5 adds deterministic, replayable detection over stored Phase 4 telemetry. It does not add AI investigation, response execution, incidents, identity/asset tables, live Wazuh integration, OpenSearch, full Sigma compatibility, or deployment Compose files.

Implemented work:

- Deterministic native rule engine with positive, negative, boundary, duplicate, out-of-order, missing-field, malformed, timezone, and clock-skew fixtures.
- Narrow Sigma-compatible subset with explicit field mappings, condition grammar, provenance, SHA-256 capture, and stable rejection errors.
- Rule, version, test, alert, evidence, note, feedback, and evaluation persistence via forward migrations `0004_phase5_detections` and `0005_alert_assignment`.
- Rule validation, native creation, Sigma import, immutable version publication, enable/disable, fixture execution, and bounded replay APIs.
- Alert listing/detail, filtering, status/assignment, analyst feedback, notes, and coverage APIs.
- Phase 5 permissions (`rules.read`, `rules.write`, `rules.replay`, `alerts.read`, `alerts.feedback`) and role assignments.
- API-backed Detection Rules, Alerts, and Coverage frontend screens using Zod-validated client methods.
- Updated design, decision, API, database, threat-model, roadmap, architecture, and README documentation.

## Backend verification

Commands were run from `backend/` on 25 November 2026.

| Command | Result |
| --- | --- |
| `python -m ruff format --check app tests` | `62 files already formatted` |
| `python -m ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m alembic current` | `0005_alert_assignment (head)` |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `python -m pytest -q tests/test_detections_api.py` | `6 passed, 1 warning in 12.91s` |
| `python -m pytest -q` | `122 passed, 1 warning in 51.72s` |

The pytest warning is an upstream anyio deprecation about `CallSpec2`; it is not produced by Phase 5 code. `python -m pyright --version` is unavailable in this workstation environment, so the pinned Node runner above is the supported type-check command.

## Frontend verification

Commands were run from `frontend/` on 25 November 2026.

| Command | Result |
| --- | --- |
| `npm run format:check` | Pass; all matched files use Prettier style |
| `npm run lint` | Pass |
| `npm run typecheck` | Pass |
| `npm test` | `10` files passed, `20` tests passed |
| `npm run build` | Pass; production build emitted with a chunk-size warning |

The Vite build warning reports the main JavaScript chunk above 500 kB. It is a performance warning, not a failed build.

## Acceptance evidence

- Shipped rules have stable keys, versions, severities, windows, thresholds, ATT&CK mappings, false-positive notes, and committed fixture cases.
- Missing or malformed telemetry yields `not_evaluable` or a failed fixture result; it does not become an alert.
- Every alert stores one or more `alert_evidence` rows pointing at retained `normalized_events`.
- Detection and replay paths never call a model, response action, or external service.
- Replay is bounded by request limits and rate limiting before database work begins.
- RBAC tests cover rule read/write/replay and alert read/feedback separation.
- Frontend controls reflect permissions; the API remains authoritative.

## Limitations

- Fixtures pass locally under pytest. There is no CI/CD pipeline before Phase 12, so CI execution is not claimed.
- The Sigma implementation is a narrow subset only; unsupported modifiers, aggregations, nested selections, correlation rules, and arbitrary code are rejected.
- Wazuh support remains synthetic-fixture only. No live manager or agent was connected.
- Alerts use text references for identities and assets until Phases 6/7 create real entity tables.
- Coverage describes implemented local rules, versions, fixtures, and mappings. It is not a claim of production threat coverage.
- OpenSearch remains a planned derived index. Phase 5 reads and writes PostgreSQL only.
- No authenticated browser smoke test was run; frontend verification is by Vitest, typecheck, lint, formatting, and production build.

## Risks

- Rule authoring and replay consume API resources. Bounds and rate limits reduce but do not eliminate the need for deployment-level resource controls.
- A user with write access can create weak or noisy rules. Immutable versions, provenance, audit records, and analyst feedback make changes reviewable but do not replace governance.
- Alert text references can become stale without identity/asset resolution. The UI labels this limitation and evidence remains tied to normalized event ids.
- The frontend bundle is large. Code splitting can be addressed in a later performance-focused phase.
- A privileged database or application-code compromise can forge detections and audit records. Independent audit storage and deployment hardening remain later-phase concerns.

## Conclusion

Phase 5 is implemented and locally verified. The repository now has deterministic detections, narrow Sigma import, bounded replay, alert handling, and coverage reporting without adding AI, response, live integration, or unsupported compatibility claims. Do not begin Phase 6 without explicit approval.
