# Phase 8 report — Optional AI investigation assistant

**Status:** Complete for the implemented backend and frontend slice on 26 November 2026. The Phase 6 live-lab blocker is still preserved.

**Scope:** Phase 8 adds an optional, fail-safe, subject-scoped AI investigation assistant over stored Phase 7 identity or asset investigation context. It does not claim a live Ollama server, a live lab connection, deterministic AI evidence, incidents, response execution, or public deployment.

The implementation plan and architectural conflict analysis are in [PHASE_8_PLAN.md](PHASE_8_PLAN.md). The authoritative Phase 7 report and deterministic baseline are in [PHASE_7_REPORT.md](PHASE_7_REPORT.md). The preserved Phase 6 blocker is in [PHASE_6_REPORT.md](PHASE_6_REPORT.md).

The exact preserved blocker is:

> No authorized lab, Wazuh manager/indexer, Windows event forwarder, Sysmon collector, or directory service was available for this implementation. Live integration is not claimed.

## Starting state

Phase 7 was rechecked from its recorded final verification before Phase 8 implementation:

| Check | Result |
| --- | --- |
| `python -m alembic current` | `0007_phase7_identity_intel (head)` |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `python -m ruff format --check app tests migrations` | Pass |
| `python -m ruff check .` | Pass |
| `node node_modules/pyright/index.js` | Pass; 0 errors |
| `python -m pytest -q` | `143 passed, 1 warning` |
| `npm run format:check`, `npm run lint`, `npm run typecheck` | Pass |
| `npm test` | 17 files passed, 35 tests passed |
| `npm run build` | Pass with the existing Vite chunk-size warning |

## Implemented behavior

Phase 8 adds AI explanation runs that are disabled by default, scoped to a stored identity or asset, bounded, validated, audited, and explicitly labeled model-generated. The deterministic detection and analytics paths are unchanged when AI is disabled.

Migration `0008_phase8_ai_investigations` adds:

- `model_configurations`: provider, model, private base URL, enabled state, secret reference, and timestamps.
- `investigation_runs`: subject type/id, status, provider, model, request hash, validated response, error, actor, and timestamps.

New permissions:

- `ai.read` for Super Administrator, SOC Administrator, SOC Analyst, and SOC Viewer.
- `ai.invoke` for SOC Administrator and SOC Analyst.
- `ai.configure` for Super Administrator and SOC Administrator.

Backend modules added:

- `backend/app/ai/provider.py`
- `backend/app/ai/ollama.py`
- `backend/app/ai/schemas.py`
- `backend/app/ai/validation.py`
- `backend/app/ai/context.py`
- `backend/app/schemas/ai.py`
- `backend/app/services/ai_investigation.py`
- `backend/app/api/v1/ai_investigation.py`

Frontend additions:

- `frontend/src/features/ai/AIInvestigationPage.tsx`
- typed Phase 8 API schemas and client methods
- `/ai-investigations` route, sidebar destination, and shell title
- Phase 8 API and workspace tests

### Fail-safe operation

- `AI_ENABLED=false` is the default. With AI disabled, `POST /api/v1/investigations` returns HTTP 409 `ai_disabled` and no provider is constructed.
- A detection replay succeeds while AI is disabled and does not create an AI run.
- Provider failure is persisted with status `unavailable` and returned as HTTP 503 `ai.unavailable`.
- Invalid or hostile output is persisted with status `invalid_output` and returned with no response object; the run itself remains inspectable.
- Per-operator rate limiting returns HTTP 429 `ai.rate_limited` with `Retry-After`.

### Context and validation

- Context is built from the Phase 7 `identity_investigation` or `asset_investigation` service, not from raw payloads or live integrations.
- Only allowlisted fields are sent: subject identity, bounded focus, risk summary, correlations, reconstructed timeline, anomalies, privilege summary, evidence catalog, and limitations.
- Text is truncated, control characters are removed, schema versions are included, and a canonical SHA-256 request hash is stored.
- The prompt contains an explicit instruction boundary that labels all stored records as untrusted data.
- Output must be one JSON object with exactly the required fields. Extra fields are rejected.
- Evidence IDs must exist in the generated context. MITRE technique IDs must exist in the local MITRE catalog. Recommended-action evidence references must exist in the generated context.
- Only six review/investigation action types are accepted. No account disable, IP block, session revoke, incident creation, or other response action can be emitted.

### Persistence and audit

- Only validated output JSON, error text, and the canonical request hash are stored. Raw provider bodies, prompts, tokens, and secret values are not stored.
- Invoke and configure operations are audited with actor and request context.
- `GET /investigations` and `GET /investigations/{run_id}` expose status, model metadata, request hash, validated response, limitations, and timestamps.

### Frontend workspace

- The AI Investigations screen shows model-generated output, evidence references, MITRE mapping, confidence, investigation steps, recommended review actions, limitations, run status, and request hashes.
- The UI explicitly states that output is not evidence and performs no response action.
- Invoke and configuration controls are permission-aware; server-side enforcement remains authoritative.
- Model configuration updates accept only a private base URL through backend validation.

## Final verification

Backend from `backend/`:

| Check | Result |
| --- | --- |
| `python -m ruff format --check app tests migrations` | `110 files already formatted` |
| `python -m ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m alembic upgrade head` | Pass; no new upgrade operations when already at head |
| `python -m alembic current` | `0008_phase8_ai_investigations (head)` |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `python -m pytest -q` | `151 passed, 1 warning in 67.84s (0:01:07)` |

Frontend from `frontend/`:

| Check | Result |
| --- | --- |
| `npm run format:check` | `All matched files use Prettier code style!` |
| `npm run lint` | Pass |
| `npm run typecheck` | Pass |
| `npm test` | 19 files passed, 40 tests passed |
| `npm run build` | Pass in 2.05s with the existing Vite chunk-size warning |

The single pytest warning is upstream: `anyio.pytest_plugin.py:14: PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.` The Vite chunk-size warning is the existing non-blocking production bundle warning; it is not caused by Phase 8. `python -m pyright --version` is unavailable in this workstation environment, so the pinned Node runner above remains the supported type-check command.

## Acceptance review

| Acceptance item | Result |
| --- | --- |
| A validated response contains only the schema fields | Pass; strict schema and test field-set assertion |
| Evidence references that are not known ids are rejected | Pass; closed-world context catalog validation |
| Disabling Ollama does not change alert generation | Pass; AI-disabled detection replay test and fail-closed route behavior |
| No AI path calls response execution | Pass; no response/incident executor import or call exists in the AI path |
| The UI marks the output as model-generated | Pass; visible banner and per-run badge |
| Invalid JSON is handled safely | Pass; persisted `invalid_output` with no response object |
| Unavailable provider is handled safely | Pass; persisted `unavailable` and HTTP 503 |
| Private model URL is enforced | Pass; public literal rejected by request validation |
| Role permissions are enforced server-side | Pass; invoke/configure/readRBAC tests |

## Boundaries and residual risk

- No live Ollama server was available or contacted during verification. The provider adapter is tested with an in-process stub; live model availability remains unverified.
- A local model can still produce incorrect or misleading explanations. All output remains advisory and model-generated.
- Evidence validation proves that IDs existed in the generated context at run time; it does not prove that the interpretation is correct.
- The MITRE allowlist is local and bounded; it is not a live ATT&CK catalog integration.
- Model configuration is environment-backed and permission-gated, but a compromised administrator can disable AI or retarget it to another private host.
- The in-memory rate limiter is per API process. A multi-replica deployment needs shared rate-limit state, which remains deployment work.
- No scheduler refreshes context automatically. Operators must rerun investigations after stored evidence changes.
- Incidents, response simulation, approvals, and two-person authorization were Phase 9 work and are reported separately in [PHASE_9_REPORT.md](PHASE_9_REPORT.md).

No git commit was made for Phase 8.
