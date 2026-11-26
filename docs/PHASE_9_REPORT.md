# Phase 9 report — Incident management, evidence, and controlled response

**Status:** Implemented and locally verified on 26 November 2026. Prior phase limitations are preserved.

## Scope

Phase 9 adds case-scoped incident management, evidence collection/custody, a thin link to Phase 8 AI runs, and simulation-only response with second-person approval over stored Phase 4–8 records. It does not claim live response, live telemetry or directory/Wazuh integration, OpenSearch/Redis/Celery/Compose claims, CI verification, or Phase 10 implementation. The approved plan is in [PHASE_9_PLAN.md](PHASE_9_PLAN.md).

## Deliverables

- Migration `backend/migrations/versions/0009_phase9_incidents_evidence_response.py`; Alembic revision `0009_phase9_incidents_response`, down revision `0008_phase8_ai_investigations`. The local database is at Alembic head and `alembic check` reported no new upgrade operations.
- Backend: incidents, notes, event links, timeline, report, audited transitions, evidence with SHA-256 verification/custody, playbooks, approvals, and simulation executions. Routes and permissions are in [API_DESIGN.md](API_DESIGN.md); tables are in [DATABASE_DESIGN.md](DATABASE_DESIGN.md).
- Permissions `incidents.read`, `incidents.write`, `evidence.read`, `evidence.write`, `response.read`, `response.request`, `response.approve`, and `response.execute`. All roles read; Super Administrator/SOC Administrator/SOC Analyst get write/request; only Super Administrator/SOC Administrator get approve/execute. No live-response permission is seeded. Unauthorized incident/evidence/response reads and writes are audited with denial action codes through `require_audited_permission`.
- Frontend: `/incidents` IncidentsPage, `/incidents/:incidentId` IncidentDetailPage, and `/response` ResponsePage, with navigation entries. Incident detail exposes workflow actions, timeline, notes, linked sources, evidence custody/verify/download, and response request/approve/execute; the response page shows playbooks and the approval queue. Simulation-only wording is explicit.
- Tests: seven Phase 9 backend tests in `backend/tests/test_phase9_incidents_evidence_response.py`, frontend `tests/Phase9Api.test.ts` and `tests/Phase9Incidents.test.tsx`, an updated Sidebar test, and updates to existing schema/auth/admin/conftest tests.

## Verification

Backend from `backend/`:

| Check | Result |
| --- | --- |
| `python -m ruff format --check app tests migrations` | 120 files already formatted |
| `python -m ruff check .` | All checks passed |
| `node node_modules/pyright/index.js` | 0 errors, 0 warnings, 0 informations |
| `python -m pytest -q` | 158 passed, 1 warning in 99.45s |

Frontend from `frontend/`:

| Check | Result |
| --- | --- |
| `npm run format:check` | All files formatted |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | 21 test files, 44 tests passed |
| `npm run build` | Succeeded with only the Vite large-chunk warning |

## Security controls and limitations

- Incident transitions are `new -> investigating`, `new -> closed`, `investigating -> contained_simulated`, `investigating -> closed`, and `contained_simulated -> closed`. Closing requires a closure summary; illegal transitions are rejected and audited.
- Evidence comes from canonical event bytes or a raw/JSON upload path with extension/MIME/size validation, SHA-256 verification, and custody records. Files are stored outside the web root under `backend/var/evidence` (tests use `backend/var/evidence-test`) and gitignored. Hash/custody is integrity metadata only, not tamper-proof against privileged database or backup writers.
- Response is simulation only: enabled simulation playbooks, second-person approval (requester cannot approve; requester and approver cannot execute), replay/expired/live/disabled target checks, and single-use approvals. Four enabled simulation playbooks and one disabled reserved live playbook are seeded. No live directory, network, or session change is made.
- `investigation_runs` now has a nullable `incident_id`; AI remains subject-scoped, incident investigation routes require `incidents.read` plus `ai.invoke` or `ai.read`, and AI output never triggers response.

## Known warnings/residual risks

- The single pytest warning is anyio/PytestRemovedIn10Warning from installed dependencies, not project code. `npm run build` emitted only the Vite large-chunk warning.
- Hash/custody and audit records depend on database and backup access controls that remain future deployment work; a privileged writer can alter them.
- Upload validation narrows accepted content but is not malware scanning or a content sandbox.
- No live connector exists to verify target identity, rollback, or partial failure. Prior limitations remain: no live Wazuh/indexer/forwarder/Sysmon/directory integration, no live response, and no OpenSearch/Redis/Celery/Compose claims. See [THREAT_MODEL.md](THREAT_MODEL.md).

## No commit/CI statement

All results are local. No CI pipeline was run or claimed. No commit, push, or deployment was made. Phase 10 was out of scope for this report and is reported separately in [PHASE_10_REPORT.md](PHASE_10_REPORT.md).
