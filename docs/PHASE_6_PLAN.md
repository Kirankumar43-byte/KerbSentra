# Phase 6 implementation plan

**Status:** Plan accepted and implementation completed on 25 November 2026 as the documented blocker path. This document preserves the pre-implementation analysis and scope decision; final commands, results, limitations, and risks are in [PHASE_6_REPORT.md](PHASE_6_REPORT.md).

## Verified starting state

Phase 5 was rechecked from the repository, not inferred from documentation only.

- Backend from `backend/`:
  - `python -m ruff format --check app tests`: `62 files already formatted`
  - `python -m ruff check .`: `All checks passed!`
  - `node node_modules/pyright/index.js`: `0 errors, 0 warnings, 0 informations`
  - `python -m alembic check`: `No new upgrade operations detected.`
  - `python -m pytest -q`: `122 passed, 1 warning in 52.45s`
- Frontend from `frontend/`:
  - `npm run format:check`: pass
  - `npm run lint`: pass
  - `npm run typecheck`: pass
  - `npm test`: `10` files passed, `20` tests passed
  - `npm run build`: pass with the existing Vite chunk-size warning
- `python -m pyright --version` is unavailable in this environment; the pinned Node Pyright runner is the supported check.

## Scope decision

Phase 6 is implemented as an **authorized-lab readiness slice with fixture-backed telemetry**.

There is no live Windows Server, Active Directory, Sysmon collector, Wazuh manager/indexer, deployment Compose stack, lab directory, or lab credential available in this repository or on this workstation. The phase therefore implements the integration contracts, safety gates, normalization coverage, identity/asset synchronization, status APIs, and operator screens that can be verified with committed fixtures. It does **not** claim a live lab connection. `lab_live` data is blocked unless a current lab authorization exists, and live connectors remain disabled/unverified until a lab is explicitly configured.

The final report must state the exact blocker:

> No authorized lab, Wazuh manager/indexer, Windows event forwarder, Sysmon collector, or directory service was available for this implementation. Live integration is not claimed.

## Architectural conflicts and resolutions

1. **Docs say Phase 6 was not started.**
   - Conflict: `docs/PHASE_5_REPORT.md` and `docs/DEVELOPMENT_ROADMAP.md` describe Phase 6 as future work.
   - Resolution: keep historical Phase 5 text intact, add Phase 6 status/report, and update only current status summaries in `README.md`, roadmap, decisions, and design docs.

2. **No live lab exists.**
   - Conflict: roadmap accepts either `lab_live` ingest or an exact blocker.
   - Resolution: implement the blocker path. Fixtures remain labeled `synthetic_fixture`; no endpoint or UI may claim a live manager, agent, or directory is connected.

3. **No infrastructure or lab directories exist.**
   - Conflict: architecture and ADR-003 mention `lab/`, `infrastructure/`, `scripts/`, and `.github/workflows/`.
   - Resolution: create only directories that receive real files. Lab setup is documentation-only in this phase. No Compose file, workflow, placeholder script, or empty package is added.

4. **No OpenSearch deployment exists.**
   - Conflict: architecture describes OpenSearch as a derived index; Wazuh alerts usually require Wazuh indexer access, not only manager API access.
   - Resolution: keep PostgreSQL as system of record and search source. The Wazuh adapter seam distinguishes fixture alerts from an unverified live indexer/manager endpoint. Search health remains explicitly disabled.

5. **No identity or asset tables exist.**
   - Conflict: ADR-026 kept identity/asset references as text until later phases.
   - Resolution: Phase 6 adds real `identities` and `assets` tables with provenance and reconciliation. Existing text fields on events/alerts remain authoritative for detection semantics; new entity links are additive and nullable. A new ADR supersedes the “no tables” part of ADR-026 without changing Phase 5 alert meaning.

6. **No background workers exist.**
   - Conflict: directory sync and Wazuh polling can imply periodic work.
   - Resolution: all Phase 6 work is synchronous, operator-triggered, bounded, and audited. No Celery queue or scheduler is introduced.

7. **Phase 7 boundaries must remain clean.**
   - Conflict: graph, timeline, intelligence, AI, incidents, and response are later phases.
   - Resolution: Phase 6 stores only inventory, sync status, lab authorization, and normalized telemetry. No risk score, graph edge, investigation, incident, response, or enrichment endpoint is added.

8. **Decoy registration does not exist yet.**
   - Conflict: roadmap requires lab authorization before decoy registration.
    - Resolution: Phase 6 creates a reusable lab-authorization guard and applies it to `lab_live` ingestion and any future decoy path. No decoy is created or registered in this phase; documentation states that decoy APIs remain later response/decoy work.

9. **API version drift exists.**
   - Conflict: `.env.example:11` has `API_VERSION=0.4.0`; backend config/tests use `0.5.0`.
   - Resolution: fix the template to `0.5.0` as part of this phase and document the correction.

10. **Telemetry limitations are stale.**
    - Conflict: `backend/app/services/telemetry.py` still says detection rules are not implemented until Phase 5.
    - Resolution: replace obsolete copy with Phase 6-accurate limitations without claiming agent liveness.

11. **No CI exists.**
    - Conflict: roadmap uses “fixtures pass in CI” language.
    - Resolution: report local pytest/Vitest results only; state that CI execution remains Phase 12 work.

12. **`httpx` is dev-only.**
    - Conflict: a live Wazuh adapter must not add an untracked production dependency.
    - Resolution: do not add a production HTTP dependency. The live seam uses standard-library HTTP primitives, is disabled by default, and is not claimed as verified. Fixture tests drive behavior.

## Security impact

- New integration and sync endpoints can expose identity inventory and lab configuration; they require server-side permissions and audited mutations.
- Directory and Wazuh credentials must remain environment/secret-store references. Database rows and UI responses store only reference names, never secret values.
- Live connectors are default-disabled. SSRF is bounded by explicit endpoint allowlisting, private-network configuration documentation, timeout, response-size limits, TLS verification by default, and sanitized errors.
- Directory synchronization is read-only in code and documentation. No AD object is created, disabled, reset, moved, or deleted.
- `lab_live` ingestion is rejected unless a current, unrevoked lab authorization covers the requested data class and scope. Synthetic fixtures remain usable offline.
- Identity/asset data is minimized: SID/GUID/UPN/samAccountName/hostname and sync metadata only where needed; no password hashes, tokens, or raw credential material.
- Lab authorization records contain scope and approval metadata, not secrets.
- All new write/sync/authorize routes create audit records with actor attribution.

## Files to create

Backend:

- `backend/app/api/v1/integrations.py`
- `backend/app/api/v1/identities.py`
- `backend/app/api/v1/assets.py`
- `backend/app/api/v1/lab.py`
- `backend/app/schemas/integrations.py`
- `backend/app/schemas/entities.py`
- `backend/app/schemas/lab.py`
- `backend/app/services/integrations/__init__.py`
- `backend/app/services/integrations/base.py`
- `backend/app/services/integrations/wazuh.py`
- `backend/app/services/integrations/directory.py`
- `backend/app/services/entities.py`
- `backend/app/services/lab.py`
- `backend/app/fixtures/integrations/wazuh_alerts.json`
- `backend/app/fixtures/integrations/directory_snapshot.json`
- `backend/migrations/versions/0006_phase6_integrations.py`
- `backend/tests/test_phase6_integrations.py`
- `backend/tests/test_phase6_entities.py`
- `backend/tests/test_phase6_lab.py`

Frontend:

- `frontend/src/features/integrations/IntegrationsPage.tsx`
- `frontend/src/features/integrations/IdentityInventoryPage.tsx`
- `frontend/src/features/integrations/AssetInventoryPage.tsx`
- `frontend/src/features/integrations/DirectorySyncPage.tsx`
- `frontend/src/features/integrations/WindowsEndpointsPage.tsx`
- `frontend/src/features/integrations/LabAuthorizationPage.tsx`
- `frontend/tests/IntegrationsPage.test.tsx`
- `frontend/tests/IdentityInventoryPage.test.tsx`
- `frontend/tests/AssetInventoryPage.test.tsx`
- `frontend/tests/DirectorySyncPage.test.tsx`
- `frontend/tests/WindowsEndpointsPage.test.tsx`
- `frontend/tests/LabAuthorizationPage.test.tsx`

Documentation:

- `docs/PHASE_6_REPORT.md`
- `docs/WINDOWS_LAB_SETUP.md`
- `docs/WAZUH_INTEGRATION.md`
- `docs/SYSMON_SETUP.md`
- `docs/AD_INTEGRATION.md`
- `docs/TELEMETRY_MAPPING.md`
- `docs/PHASE_6_PLAN.md` (this file)

## Files to change

Backend:

- `backend/app/core/config.py`
- `backend/app/core/permissions.py`
- `backend/app/api/v1/router.py`
- `backend/app/api/deps.py` only if a shared lab-authorization dependency is added
- `backend/app/models/entities.py`
- `backend/app/models/__init__.py`
- `backend/app/schemas/telemetry.py`
- `backend/app/services/ingestion.py`
- `backend/app/services/telemetry.py`
- `backend/app/services/normalization.py`
- `backend/tests/conftest.py`
- `.env.example`

Frontend:

- `frontend/src/App.tsx`
- `frontend/src/config/navigation.ts`
- `frontend/src/layouts/AppShell.tsx`
- `frontend/src/services/api.ts`
- `frontend/src/types/api.ts`
- `frontend/src/features/dashboard/DashboardPage.tsx`
- `frontend/src/features/telemetry/TelemetryHealthPage.tsx`
- `frontend/tests/api.test.ts`

Documentation:

- `README.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/DECISIONS.md`
- `docs/ARCHITECTURE.md`
- `docs/DATABASE_DESIGN.md`
- `docs/API_DESIGN.md`
- `docs/THREAT_MODEL.md`
- `docs/DETECTION_ENGINE.md`
- `docs/PHASE_5_REPORT.md` only if a short supersession note is required

## Implementation slices

### Slice 1 — configuration, permissions, models, and migration

- Add Phase 6 settings for integration mode, endpoint, secret reference, TLS verification, timeout, poll/page limits, directory host/base DN/bind DN/secret reference, and stale thresholds.
- Add permissions:
  - `integrations.read`
  - `integrations.write`
  - `integrations.sync`
  - `identities.read`
  - `assets.read`
  - `lab.authorize`
- Role mapping:
  - Super Administrator: all Phase 6 permissions.
  - SOC Administrator: read/write/sync/read-inventory permissions; no `lab.authorize`.
  - SOC Analyst: `integrations.read`, `identities.read`, `assets.read`.
  - SOC Viewer: `integrations.read`, `identities.read`, `assets.read`.
- Add `lab_authorizations`, `integration_statuses`, `identities`, and `assets` tables.
- Add nullable resolved-entity columns to `normalized_events` and `alerts` without changing existing detection behavior.
- Seed Phase 6 permissions in migration `0006_phase6_integrations`.
- Verify Alembic upgrade/downgrade/check and model/schema parity.

### Slice 2 — lab authorization and ingestion gate

- Add APIs to create, list, revoke, and evaluate lab authorizations.
- Authorization request includes lab name, approved scope, host/domain allowlist, source types, operator approval actor, starts/expires timestamps, and notes.
- `lab_live` ingestion fails with `lab.authorization_required` when no current authorization covers the source/type.
- Synthetic fixture ingestion remains available without authorization.
- Write audit records for authorization create/revoke and blocked `lab_live` attempts.
- No decoy is registered; the guard is reusable for future decoy code.

### Slice 3 — integration adapters and status APIs

- Define an adapter interface with fixture and disabled/live seam implementations.
- Wazuh fixture adapter loads bounded, committed alert records and converts them into the existing ingestion envelope shape.
- Directory fixture adapter loads a bounded committed identity/asset snapshot.
- Live adapters are disabled by default, read-only, bounded, and never tested as live here.
- Store status in `integration_statuses`: mode, configured endpoint/reference, last validation, last sync, last success/error, sanitized error code, counts, and limitations.
- Add `GET /api/v1/integrations/status`, `POST /api/v1/integrations/validate`, `POST /api/v1/integrations/sync`, and `POST /api/v1/integrations/ingest-fixture`.

### Slice 4 — identity and asset reconciliation

- Upsert directory-synchronized identities/assets using stable source identifiers.
- Mark provenance as `active_directory`, `windows_event`, `sysmon`, `wazuh`, or `event_observation`.
- Prefer directory records over event-derived records when names/SIDs/GUIDs match.
- Do not create duplicates for repeated events; preserve last-seen and observation counts.
- Reject decoy-kind identities unless a current lab authorization exists.
- Add inventory APIs with filters and cursor pagination.
- Add `GET /api/v1/integrations/windows-endpoints` backed by assets/telemetry sources, not a hardcoded list.

### Slice 5 — normalization coverage and telemetry status

- Extend the documented Sysmon map only where current detection rules require additional IDs; preserve malformed retention for unsupported IDs.
- Keep Wazuh alert normalization limited to documented fields.
- Add Phase 6 telemetry limitations: fixture mode, no live agent proof, no OpenSearch, disabled live connectors, and stale thresholds.
- Remove stale “detection rules are not implemented” copy.
- Expose integration state in telemetry health without claiming liveness.

### Slice 6 — frontend

- Add typed API methods and Zod schemas for integration status, lab authorizations, validation/sync results, identities, assets, and Windows endpoints.
- Add six screens: Integrations Status, Identity Inventory, Asset Inventory, Directory Sync, Windows Endpoints, Lab Authorization.
- Add navigation/titles only for implemented routes.
- Show backend-backed states: disconnected/blocked, fixture mode, live disabled, loading, empty, error, stale, last sync, and last error.
- Every rendered action calls a real API; mutation buttons use confirmation and display actual results.
- Add component tests for fixture-mode status, blocked lab authorization, empty inventory, validation failure, and successful sync result rendering.

### Slice 7 — documentation and verification

- Create the six required Phase 6 documents with exact fixture/non-claim language.
- Update roadmap/decisions/design docs/README to reflect implemented Phase 6 readiness and live-integration blocker.
- Add ADRs:
  - Phase 6 fixture-backed integration and live blocker.
  - Identity/asset tables supersede ADR-026’s no-table state.
  - Lab authorization gate for `lab_live` and future decoys.
  - Synchronous bounded sync with no worker.
  - Secret-reference-only integration credentials.
- Run all formatter/linter/typecheck/test/build/migration checks.
- Create `docs/PHASE_6_REPORT.md` with exact commands and real results.

## Acceptance checks for this plan

- No live integration is claimed while the lab blocker exists.
- `lab_live` ingestion fails without current lab authorization; synthetic fixtures still pass.
- Directory credentials and Wazuh credentials are secret references in configuration/database/UI, never values.
- Identity and asset sync is idempotent and read-only; repeated syncs do not duplicate records.
- Sysmon normalization covers documented rule-required IDs and retains unsupported events as malformed.
- Detection, alerting, and evidence semantics from Phase 5 are unchanged.
- Every new frontend route and button is backed by a real API response.
- No AI, graph, incident, response, decoy registration, OpenSearch, Compose, CI, or public deployment is added.
- All documented checks are run locally with exact results; CI execution is not claimed.
- No commit is created unless explicitly requested.
