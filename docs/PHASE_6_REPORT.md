# Phase 6 report — Windows/AD/Sysmon lab integration readiness

**Status:** Complete as the documented blocker path on 25 November 2026.

**Scope:** Phase 6 was implemented as a fixture-backed authorized-lab readiness slice. It adds lab authorization, integration status, directory fixture reconciliation, identity/asset inventory, Windows endpoint views, and API-backed operator screens. It does not claim a live lab connection.

The exact blocker is:

> No authorized lab, Wazuh manager/indexer, Windows event forwarder, Sysmon collector, or directory service was available for this implementation. Live integration is not claimed.

The implementation plan and architectural conflict analysis are in [PHASE_6_PLAN.md](PHASE_6_PLAN.md).

## Starting state

Phase 5 was rechecked from code before implementation:

| Check | Result |
| --- | --- |
| `python -m ruff format --check app tests` | `62 files already formatted` |
| `python -m ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `python -m pytest -q` | `122 passed, 1 warning in 52.45s` |
| `npm run format:check`, `npm run lint`, `npm run typecheck` | Pass |
| `npm test` | `10` files passed, `20` tests passed |
| `npm run build` | Pass with the existing Vite chunk-size warning |

`python -m pyright --version` is unavailable on this workstation; the supported type check is the pinned Node runner from `backend/`.

## Implemented behavior

### Safety and authorization

- `lab_live` ingestion requires a current, unrevoked lab authorization covering the requested scope. Missing or revoked authorization returns HTTP 409 `lab.authorization_required`.
- Authorization create and revoke require `lab.authorize`; the permission is granted only to Super Administrator.
- Authorization records contain no secrets. Create and revoke actions are audited.
- The same authorization guard is available for future decoy work. No decoy API or directory object creation is implemented.
- Live connector modes fail closed with HTTP 501 `integrations.live_unverified`. No live network connector is enabled.

### Persistence and schema

Migration `0006_phase6_integrations` adds:

- `lab_authorizations`
- `integration_statuses`
- `identities`
- `assets`
- Nullable `identity_id`, `target_identity_id`, and `asset_id` on `normalized_events` and `alerts`
- Six permissions and their role mappings

Phase 5 text fields remain authoritative for detection semantics. The new entity links are additive inventory/correlation metadata.

### Services

- `backend/app/services/lab.py` owns authorization state and lab-live gating.
- `backend/app/services/integrations_service.py` owns status, validation, sync orchestration, bounded fixture polling, and sanitized error recording.
- `backend/app/services/entities.py` owns identity/asset reconciliation, list views, Windows endpoint views, and event-derived observation.
- `backend/app/services/integrations/wazuh.py` ingests a labeled fixture with stable event/day idempotency keys.
- `backend/app/services/integrations/directory.py` performs read-only fixture reconciliation with upserts by `(source, object_guid)`; absent objects are not deleted.
- `backend/app/services/ingestion.py` calls the lab gate and records additive entity observations after accepted events.

### APIs

All routes are under `/api/v1`.

| Route | Permission | Status |
| --- | --- | --- |
| `GET /integrations/status` | `integrations.read` | Implemented |
| `POST /integrations/validate` | `integrations.write` | Implemented |
| `POST /integrations/sync` | `integrations.sync` | Implemented |
| `POST /integrations/ingest-fixture` | `integrations.sync` | Implemented |
| `GET /integrations/windows-endpoints` | `integrations.read` | Implemented |
| `GET /identities` | `identities.read` | Implemented list endpoint |
| `GET /assets` | `assets.read` | Implemented list endpoint |
| `GET /lab/status` | `integrations.read` | Implemented |
| `GET /lab/authorizations` | `integrations.read` | Implemented |
| `POST /lab/authorizations` | `lab.authorize` | Implemented |
| `POST /lab/authorizations/{authorization_id}/revoke` | `lab.authorize` | Implemented |

Role additions:

| Role | Phase 6 permissions |
| --- | --- |
| Super Administrator | All Phase 6 permissions, including `lab.authorize` |
| SOC Administrator | `integrations.read`, `integrations.write`, `integrations.sync`, `identities.read`, `assets.read` |
| SOC Analyst | `integrations.read`, `identities.read`, `assets.read` |
| SOC Viewer | `integrations.read`, `identities.read`, `assets.read` |

### Frontend

Added backend-backed screens and routes for:

- Integrations
- Directory Sync
- Identity Inventory
- Asset Inventory
- Windows Endpoints
- Lab Authorization

All visible actions are permission-aware, but the API remains authoritative. Zod schemas and typed API client methods validate every Phase 6 response. No frontend state is used to invent connector health or live status.

The Dashboard copy now says no live lab is connected and that Phase 6 provides labeled fixture-backed integration. The Windows endpoint view says the records are not agent liveness.

### Documentation

Added:

- [WINDOWS_LAB_SETUP.md](WINDOWS_LAB_SETUP.md)
- [WAZUH_INTEGRATION.md](WAZUH_INTEGRATION.md)
- [SYSMON_SETUP.md](SYSMON_SETUP.md)
- [AD_INTEGRATION.md](AD_INTEGRATION.md)
- [TELEMETRY_MAPPING.md](TELEMETRY_MAPPING.md)
- [PHASE_6_REPORT.md](PHASE_6_REPORT.md)

Updated current-status guidance in `README.md`, the roadmap, decision records, architecture, database design, API design, threat model, detection engine notes, and the Phase 6 plan. Historical Phase 1–5 reports were preserved as historical records.

## Verification

Final checks were run on 25 November 2026.

### Backend

Commands from `backend/`:

```powershell
python -m alembic upgrade head
python -m alembic current
python -m alembic check
python -m ruff format --check app tests migrations
python -m ruff check .
node node_modules/pyright/index.js
python -m pytest -q
```

Results:

| Check | Result |
| --- | --- |
| `python -m alembic upgrade head` | Pass |
| `python -m alembic current` | `0006_phase6_integrations (head)` |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `python -m ruff format --check app tests migrations` | `84 files already formatted` |
| `python -m ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m pytest -q` | `128 passed, 1 warning in 72.68s (0:01:12)` |

The single pytest warning is upstream: `anyio.pytest_plugin.py:14: PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.`

Phase 6 backend tests cover:

- Integration status, validation, sync, and permission enforcement
- Lab authorization status and authorization list behavior
- Lab authorization create/revoke permission separation
- Rejection of `lab_live` ingestion without current authorization
- Acceptance of `lab_live` ingestion with current authorization
- Idempotent directory fixture sync
- Wazuh fixture ingest, normalized event creation, and additive entity links
- Stable Wazuh fixture idempotency
- Windows endpoint records backed by `assets`
- Updated Phase 5 admin, auth, and schema expectations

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
| `npm run format:check` | `All matched files use Prettier code style!` |
| `npm run lint` | Pass |
| `npm run typecheck` | Pass |
| `npm test` | `13` files passed, `26` tests passed |
| `npm run build` | Pass; `dist/assets/index-Ow428PUO.js` emitted at `1,088.46 kB` / `318.58 kB` gzip |

The Vite chunk-size warning remains a non-failing build warning. Vitest also reports a non-failing environment-setup performance hint.

## Acceptance mapping

| Phase 6 acceptance item | Status |
| --- | --- |
| Windows/AD/Sysmon/Wazuh integration readiness without live claims | Complete through contracts, fixtures, docs, and safety gates |
| Exact blocker recorded when no authorized lab exists | Complete |
| Lab authorization gate before `lab_live` ingestion | Complete and tested |
| Authorization create/revoke restricted to Super Administrator and audited | Complete |
| Backend-backed integration status with data class and timestamps | Complete |
| Directory identity/asset sync is read-only, bounded, and idempotent | Complete and tested |
| Identity and asset inventory stored in PostgreSQL | Complete |
| Wazuh fixture ingest creates normalized events and entity observations | Complete and tested |
| Windows endpoints are derived from stored assets and do not claim agent liveness | Complete and tested |
| Frontend screens use only implemented APIs | Complete |
| Permissions enforced by API, not only UI | Complete and tested |
| Phase 6 docs added and design/status docs updated | Complete |
| Locally verified backend and frontend checks pass | Complete |
| Live `lab_live` result from an authorized lab | Not achieved; blocked by the exact blocker above |
| CI execution | Not performed; no pipeline exists before Phase 12 |
| Public deployment | Not performed; explicitly out of scope |

## Limitations

- No live Windows Server, Active Directory, Sysmon collector, Wazuh manager/indexer, event forwarder, lab credentials, or authorized lab was available.
- No live connector is enabled or verified. Live adapter seams return `integrations.live_unverified`.
- No OpenSearch, Redis, Celery worker, scheduler, secret store, deployment Compose stack, or public endpoint was added.
- No agent liveness is claimed. The Windows endpoint view and telemetry health copy state this explicitly.
- No decoy is registered or created. Only the reusable authorization guard exists.
- No graph, risk scoring, AI investigation, incidents, live response, full Sigma compatibility, or Phase 7 behavior was added.
- No CI pipeline exists; all results are local and CI-compatible, not CI-verified.
- No authenticated browser/live operator smoke test was performed. Frontend verification is Vitest, format, lint, typecheck, and production build only.
- No database was deleted or reset, no containers were removed, and no secrets were committed.
- No commit was made. The repository remains uncommitted on branch `master`.

## Risks

- A compromised Super Administrator could authorize an unintended lab scope; authorization records are operator-supplied and are not independently validated against external infrastructure.
- Fixture labels must be preserved by all downstream consumers; if stripped, synthetic data could be mistaken for live telemetry.
- Stale identity/asset records remain when absent from a directory snapshot because reconciliation does not delete missing objects automatically.
- Future live adapters must add allowlisted endpoints, timeouts, TLS validation, response-size limits, SSRF defenses, and secret-store integration before they are enabled.
- The current identity/asset list endpoints do not provide individual profiles, risk history, or graph edges; those remain later-phase work.
- The production bundle exceeds Vite's default chunk-size warning threshold; this is a performance/maintainability concern, not a correctness failure.

## Conclusion

Phase 6 is complete for the approved readiness slice. It provides a safe, labeled, backend-backed integration foundation and records the live-lab blocker instead of fabricating a connection. Phase 7 must not be started without explicit approval, and the Phase 5 and Phase 6 reports must be read before any later phase begins.
