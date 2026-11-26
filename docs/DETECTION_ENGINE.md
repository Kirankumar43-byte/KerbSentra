# Detection engine design and Phase 5 implementation

**Status:** Phase 5 design and implementation complete. Phase 6 added inventory tables and additive entity links. Phase 7 consumes stored Phase 5 and Phase 6 evidence for identity intelligence without changing detection semantics. Verification history is in [PHASE_5_REPORT.md](PHASE_5_REPORT.md) and [PHASE_6_REPORT.md](PHASE_6_REPORT.md). Phase 7 details are in [PHASE_7_REPORT.md](PHASE_7_REPORT.md), [IDENTITY_RISK_ENGINE.md](IDENTITY_RISK_ENGINE.md), [CORRELATION_ENGINE.md](CORRELATION_ENGINE.md), and [ATTACK_TIMELINE.md](ATTACK_TIMELINE.md).

## 1. Scope

Phase 5 adds deterministic, replayable detection over `normalized_events` from Phase 4. It does not add detection response, live lab collection, identities, assets, graph views, statistical baselines, AI analysis, OpenSearch, or CI/CD deployment work.

The engine is independent of the frontend and AI providers. A model is never consulted to decide whether a rule fires.

## 2. Inputs and boundaries

- The only evaluation input is stored `normalized_events`. Malformed raw events remain traceable but never enter detection.
- Available normalized fields are `occurred_at`, `provider`, `event_code`, `action`, `outcome`, `identity_name`, `target_identity_name`, `asset_name`, `source_ip`, `session_ref`, `mitre_technique`, `attributes`, and `data_class`.
- Detection inputs and alerts use `identity_name`, `target_identity_name`, `asset_name`, and `source_ip` copies. Phase 6 added real identity/asset tables and nullable links on events and alerts. Phase 7 consumes those links only as additive correlation and investigation metadata; the rule engine still does not read them, and Phase 5 text fields remain authoritative for detection semantics.
- Windows Security event IDs are limited to the Phase 4 normalizer map. Sysmon and Wazuh support is limited to the documented normalized subset.
- Missing required telemetry produces `not_evaluable`. It is neither a match nor a clean result.
- `normalized_events.mitre_technique` is a source hint only. Authoritative rule mappings live on detection rules and alerts.

## 3. Architecture

### Packages

- `backend/app/detections/` — native rule model, bounded selector, window/correlation logic, rule registry, replay orchestration, alert construction.
- `backend/app/services/detections.py` — database-facing rule/version/test/replay services.
- `backend/app/services/alerts.py` — alert persistence, status, assignment, notes, feedback, and evidence reads.
- `backend/app/services/sigma.py` — safe Sigma subset parser, validator, converter, and evaluator.
- `backend/app/api/v1/rules.py`, `backend/app/api/v1/alerts.py`, `backend/app/api/v1/coverage.py` — HTTP boundary.

### Execution model

- Evaluation is synchronous and request-scoped. No Celery, queue, OpenSearch, Redis, or AI service is required.
- Every replay has a bounded time range, maximum event count, and maximum rule count. Limits are enforced before loading events.
- Events are loaded from `normalized_events` ordered by `occurred_at, id` so out-of-order arrival does not change result order.
- Each rule version declares required sources and fields; missing data yields `not_evaluable` with a reason.
- Windows use `occurred_at` as the detection timestamp. The stored value is UTC and is recorded in evaluation/alert windows.
- Evidence always contains the normalized event IDs that satisfied the rule. A match without evidence is discarded.
- Alert deduplication uses a stable key derived from rule version, correlation entity, window bucket, and evidence fingerprint. Grouping uses the same rule/entity/window identity with a lower-resolution bucket.
- Suppression is time-based per rule version and correlation entity; suppressed matches persist as evaluations but do not create new alerts.
- Feedback is stored as attributed analyst labels and audit events. It never edits or disables a rule automatically.

### Rule format

A native rule version is a declarative JSONB document with:

- rule key, title, description, version, severity, rationale;
- supported sources and required normalized fields;
- conditions based only on equality, inequality, membership, count, distinct count, and presence/absence;
- thresholds and a time window;
- entity correlation key such as `identity_name`, `asset_name`, `source_ip`, or global;
- MITRE ATT&CK technique identifiers and descriptions;
- evidence references and false-positive considerations;
- optional Sigma source text and provenance.

No condition can call Python, import modules, execute templates, or access arbitrary attributes.

## 4. Initial catalog plan

Twelve rules will be seeded with immutable versions and positive/negative synthetic tests:

1. `KS-WIN-001` repeated authentication failures.
2. `KS-WIN-002` password spray.
3. `KS-WIN-003` account lockout.
4. `KS-WIN-004` suspicious account creation.
5. `KS-WIN-005` privileged group membership change.
6. `KS-WIN-006` privilege escalation indicators.
7. `KS-WIN-007` Kerberos anomalies.
8. `KS-WIN-008` suspicious PowerShell.
9. `KS-WIN-009` lateral movement indicators.
10. `KS-WIN-010` suspicious logon patterns.
11. `KS-WIN-011` disabled account authentication attempt.
12. `KS-WIN-012` security configuration change.

Each rule will declare required sources, fields, thresholds, window, ATT&CK mapping, false-positive notes, evidence fields, rationale, enabled status, and both fixture outcomes.

## 5. Database plan

Migrations `0004_phase5_detections` and `0005_alert_assignment` add:

- `detection_rules`, `detection_versions`, `detection_tests`;
- `alerts`, `alert_evidence`, `alert_notes`, `alert_feedback`;
- `detection_evaluations`;
- Phase 5 permissions and role assignments via seeded rows;
- indexes and checks matching the existing migration conventions.

Earlier migrations are not rewritten. Existing data is not deleted or reset.

## 6. RBAC implementation

New permissions:

- `rules.read`, `rules.write`, `rules.replay`, `alerts.read`, `alerts.feedback`.

Role matrix:

| Role | Permissions |
| --- | --- |
| Super Administrator | all permissions |
| SOC Administrator | all permissions |
| SOC Analyst | `events.read`, `telemetry.read`, `rules.read`, `alerts.read`, `alerts.feedback` |
| SOC Viewer | `events.read`, `telemetry.read`, `rules.read`, `alerts.read` |

Rule creation, version publication, enable/disable, replay, and rule test execution require administrative permission. Feedback is available to analysts and administrators. UI controls will reflect permissions, but server-side authorization remains authoritative.

## 7. API implementation

Routes follow `/api/v1` conventions, `AppError` envelopes, bearer tokens, CSRF on writes, explicit response models, and audit logging.

- `GET /api/v1/rules`, `GET /api/v1/rules/{rule_id}`, `POST /api/v1/rules`, `POST /api/v1/rules/{rule_id}/versions`, `PATCH /api/v1/rules/{rule_id}`.
- `GET /api/v1/rules/{rule_id}/tests`, `POST /api/v1/rules/{rule_id}/tests/run`.
- `POST /api/v1/rules/{rule_id}/replay`.
- `GET /api/v1/alerts`, `GET /api/v1/alerts/{alert_id}`, `PATCH /api/v1/alerts/{alert_id}`, `POST /api/v1/alerts/{alert_id}/feedback`, `POST /api/v1/alerts/{alert_id}/notes`; alert detail includes notes and feedback.
- `GET /api/v1/coverage`.

## 8. Frontend implementation

- Add Detection Rules, Alerts, and Coverage routes only after the corresponding APIs exist.
- Add Zod schemas and typed API methods for every endpoint.
- Provide catalog filters, rule details with versions/tests/MITRE mappings, enable/disable, validation/test/replay actions, alert list/detail, evidence, status/assignment, notes, feedback, and coverage summary.
- Label all seeded data as `synthetic_fixture`.
- Use loading, error, empty, and disabled states; no invented counts or fake live detections.

## 9. Security impact

- Imported Sigma YAML is parsed as data only; unsupported fields and conditions are rejected with stable validation errors.
- All replay/test inputs are bounded and rate limited.
- Rule changes, enable/disable, replay, alert status changes, assignment, notes, and feedback are audited.
- Replay never executes response actions and never calls a model.
- Raw payload access remains governed by `events.raw.read`; alerts cite normalized event IDs.

## 10. Verification status

- Phase 5 verification (historical): Alembic head was `0005_alert_assignment`, full backend suite passed with 122 tests, and 20 Vitest tests passed.
- Phase 6 verification (historical): repository head was `0006_phase6_integrations`; `python -m alembic check` reported no drift.
- Phase 6 full backend suite passed with 128 tests and one upstream anyio warning; 26 Vitest tests passed.
- Current head is `0007_phase7_identity_intel`. Recorded results: backend `143 passed, 1 warning`; frontend `17 passed` test files / `35 passed` tests.
- Ruff format/check, Ruff lint, pinned Pyright, frontend format, lint, typecheck, and production build all pass.
- Detection fixtures still pass locally in pytest; CI integration remains a later-phase task because no pipeline exists.
- Phase 6 did not change rule evaluation, alert construction, replay, coverage, or Sigma-subset behavior. No model, response, graph, or Phase 7 implementation was added. This is the historical Phase 6 statement.
- Phase 7 status: identity risk, correlation, privilege exposure, and timeline analytics consume stored Phase 5 and Phase 6 evidence. Rule evaluation, alert construction, replay, coverage, and Sigma-subset behavior are unchanged. No model, response action, live telemetry connection, or proven attack path was added.

Commands, outputs, limitations, and risks are recorded in [PHASE_5_REPORT.md](PHASE_5_REPORT.md), [PHASE_6_REPORT.md](PHASE_6_REPORT.md), and [PHASE_7_REPORT.md](PHASE_7_REPORT.md). Phase 7 mechanics are also documented in [IDENTITY_RISK_ENGINE.md](IDENTITY_RISK_ENGINE.md), [CORRELATION_ENGINE.md](CORRELATION_ENGINE.md), and [ATTACK_TIMELINE.md](ATTACK_TIMELINE.md).
