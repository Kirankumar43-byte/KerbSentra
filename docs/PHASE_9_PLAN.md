# Phase 9 plan — incident management, evidence, and controlled response

**Status:** Implemented and locally verified on 26 November 2026.

This file records the approved Phase 9 plan and its implemented outcome. The roadmap section at [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) defines the acceptance baseline; this plan resolves conflicts found in the implemented Phase 8 code. Completion results are in [PHASE_9_REPORT.md](PHASE_9_REPORT.md).

## Decision

Implement case-scoped incident management with evidence custody and a controlled simulation-only response workflow.

Incident management is the most valuable next capability because Phases 5–8 produce alerts, deterministic risk, reconstructed timelines, correlations, and optional AI explanations, but no durable case object connects that evidence to analyst decisions. Evidence handling without a case has no workflow context. Response without evidence and approval is unsafe. Investigation workflows already exist in Phases 7–8 and are integrated rather than duplicated.

## Implemented outcome

- Incidents opened from existing alert IDs.
- Incident notes, stored event/alert links, audited status transitions, case timeline, and generated case report.
- Evidence from stored normalized events and bounded raw-body uploads.
- SHA-256 on evidence collection and explicit verification.
- Append-only evidence custody metadata.
- Simulation-only playbooks for account disable, account lock, IP block, and session revocation.
- Response requests with expiry, second-person approval, rejection, replay prevention, and audited denials.
- Thin links from incidents to existing Phase 8 AI runs.
- Frontend incident list/detail, evidence, notes, and response workflow pages.
- Tests, migration, and documentation.

## Explicit non-goals

- No live response mode and no live executor.
- No directory, firewall, proxy, or session changes.
- No live Wazuh, Windows, LDAP, OpenSearch, Redis, Celery, Compose, or public deployment work.
- No new Python or npm dependency.
- No AI autonomy and no AI-to-response call path.
- No new AI context from incident notes or uploaded evidence.
- No Phase 10 threat intelligence, analytics workbench, or deception work.

## Conflict resolutions

1. `docs/DATABASE_DESIGN.md` anticipated `investigation_runs.incident_id`, but Phase 8 created no such column. Migration `0009` adds a nullable `incident_id` foreign key while preserving subject-scoped Phase 8 semantics.
2. `docs/API_DESIGN.md` planned incident investigation routes with `ai.read`; Phase 8 implemented subject-scoped routes with `ai.invoke`/`ai.read`. Phase 9 keeps both existing permissions and adds incident-scoped routes that require both incident read and AI permission.
3. The design calls for bounded uploads, but the backend has no multipart dependency. To avoid adding a dependency, Phase 9 accepts raw upload bodies on `POST /api/v1/incidents/{incident_id}/evidence` with MIME type supplied by `Content-Type` and metadata supplied by headers/query. JSON bodies attach stored events. This preserves route count and security controls without changing the lockfile.
4. `RESPONSE_MODE` was documented but not implemented. Phase 9 adds it as a setting whose only accepted value is `simulation`.
5. Upload files are stored outside the web root under a configured directory and are gitignored.

## Permissions

| Permission | Roles |
| --- | --- |
| `incidents.read` | all four roles |
| `incidents.write` | Super Administrator, SOC Administrator, SOC Analyst |
| `evidence.read` | all four roles |
| `evidence.write` | Super Administrator, SOC Administrator, SOC Analyst |
| `response.read` | all four roles |
| `response.request` | Super Administrator, SOC Administrator, SOC Analyst |
| `response.approve` | Super Administrator, SOC Administrator |
| `response.execute` | Super Administrator, SOC Administrator |

Self-approval is rejected in the service and constrained in the database. Live execution permissions are not seeded.

## Incident rules

Allowed transitions:

- `new -> investigating`
- `new -> closed`
- `investigating -> contained_simulated`
- `investigating -> closed`
- `contained_simulated -> closed`

Closing requires a non-empty closure summary. `contained_simulated` requires a successful simulation execution. No reopen is implemented. Illegal transitions are rejected and audited.

## Evidence rules

- Event evidence hashes a canonical projection of the stored normalized event.
- Upload evidence hashes raw bytes.
- Uploads enforce byte size, MIME/extension allowlists, textual UTF-8/magic-byte checks, opaque generated storage names, and attachment-only download.
- Verification recomputes the hash and appends custody metadata with match state.
- Hash and custody records are integrity metadata only, not tamper-proof guarantees.

## Response rules

- Only enabled simulation playbooks can be requested, approved, or executed.
- Request creation never executes.
- Approval requires an approver different from the requester and a non-expired pending request.
- Execution requires an approved, unconsumed request, revalidated target, simulation mode, and `response.execute`.
- Replayed, expired, rejected, unauthorized, self-approved, and live attempts are rejected with stable codes and audited.
- Simulation result explicitly says it did not change a directory.

## API surface

Phase 9 implements the incident, evidence, playbook, response, and thin AI-link routes described in [API_DESIGN.md](API_DESIGN.md), with these refinements:

- `POST /incidents/{id}/evidence` accepts either a JSON event attachment body or a raw upload body.
- Incident investigation routes require both `incidents.read` and the applicable AI permission.
- `GET /investigations` gains an optional `incident_id` filter but keeps `ai.read`.

## Frontend

Add API-backed Incidents and Response Playbooks screens with permission-aware controls, loading/error/empty states, simulation warnings, evidence hash/custody display, notes, status transitions, and approval/execution panels. Navigation lists only working destinations.

## Tests and verification

Implemented and locally verified on 26 November 2026. The local database is at Alembic head and `alembic check` reported `No new upgrade operations detected.` No CI execution is claimed.

Backend checks, run from `backend/`:

| Check | Result |
| --- | --- |
| `python -m ruff format --check app tests migrations` | `120 files already formatted` |
| `python -m ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m pytest -q` | `158 passed, 1 warning in 99.45s`; the single warning is an anyio/PytestRemovedIn10Warning from installed dependencies, not project code |

Frontend checks, run from `frontend/`:

| Check | Result |
| --- | --- |
| `npm run format:check` | All files formatted |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | 21 test files, 44 tests passed |
| `npm run build` | Succeeded with only the Vite large-chunk warning |

Acceptance was met locally: an incident can be opened, noted, evidenced, transitioned, and closed through the API; upload size and type limits are tested; rejected response attempts are audited; live execution is unreachable; and execution results and UI copy state that the action was a simulation.
