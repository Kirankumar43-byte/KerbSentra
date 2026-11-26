# Phase 8 implementation plan

**Status:** Implemented and complete on 26 November 2026. See [PHASE_8_REPORT.md](PHASE_8_REPORT.md). The analysis below records the approved pre-implementation plan and decisions.

## Verified current architecture

Phase 7 is complete as the deterministic identity-intelligence baseline: [PHASE_7_REPORT.md](PHASE_7_REPORT.md) is the authoritative historical report. The verified Phase 7 starting state was head `0007_phase7_identity_intel`, 21 permissions, 61 role-permission grants, 12 detection rules, 12 detection versions, 31 detection fixtures, 143 backend tests, 17 frontend test files, and 35 frontend tests. The current head after Phase 8 is `0008_phase8_ai_investigations`.

Relevant implemented subsystems:

- FastAPI app with `/api/v1` routers and stable error envelopes.
- PostgreSQL persistence through SQLAlchemy 2.0 and Alembic.
- Deterministic Phase 5 detection and alerting; Phase 7 risk, correlation, graph, privilege, anomaly, and timeline reads.
- Typed React frontend using React Query, Zod-validated responses, cookie refresh with CSRF, and permission-aware screens.
- Optional local Ollama was not previously wired into any route; no provider SDK or AI dependency existed.

Conflicts and gaps resolved by this plan:

- The roadmap describes case-based investigations, while the approved Phase 8 interface is subject-scoped over `identity` or `asset`; incidents remained Phase 9 work and were implemented there.
- AI output is explanatory only. It never creates deterministic evidence, alert state, incidents, or response execution.
- The model host is outside the trust boundary. Stored data is untrusted input, not instruction text, and evidence references are closed-world against the generated context.
- Ollama is optional and disabled by default. Detection and all Phase 5–7 deterministic paths must work with AI disabled.
- The base URL accepts only private/loopback IP literals so an administrator cannot easily point the backend at an arbitrary public host.
- Provider responses are not stored verbatim; only the validated output object and a canonical context hash are persisted.

## Scope decision

Phase 8 adds an optional AI investigation assistant that explains stored Phase 7 investigation context. It uses an Ollama-compatible provider through a narrow interface and validates every response against a strict closed schema.

Out of scope: incidents, notes, custody, playbooks, response execution, live directory/Wazuh connections, secret stores, OpenSearch, schedulers, public model endpoints, Compose, CI/CD, deployment, and any claim that a model result is deterministic evidence. No live Ollama server or generated live model output is claimed.

## Schema changes

Implemented migration `0008_phase8_ai_investigations` with down revision `0007_phase7_identity_intel`.

New tables:

- `model_configurations`: provider, model name, private base URL, enabled state, secret reference, and timestamps. One configuration row is created on first read with defaults from the environment.
- `investigation_runs`: subject type/id, status, provider, model name, canonical request hash, validated JSON response, error, actor, and timestamps. Indexed by creation time, actor/creation time, subject, and status.

New permissions and grants:

- `ai.invoke`: SOC Administrator and SOC Analyst.
- `ai.read`: Super Administrator, SOC Administrator, SOC Analyst, and SOC Viewer.
- `ai.configure`: Super Administrator and SOC Administrator.

## Backend design

Configuration in `app/core/config.py` adds `AI_ENABLED` defaulting to false, Ollama URL/model/timeout settings, context and response limits, rate-limit settings, and context/output schema versions. Private URL validation rejects hostnames and public addresses.

New modules:

- `app/ai/provider.py`: provider protocol, request type, and JSON serialization helper.
- `app/ai/ollama.py`: bounded `POST /api/generate` adapter with timeouts and size checks.
- `app/ai/schemas.py`: strict Pydantic models for the required output fields.
- `app/ai/validation.py`: JSON parsing, strict schema validation, evidence closed-world checks, local MITRE allowlist checks, and response-action rejection.
- `app/ai/context.py`: allowlisted, truncated, SHA-256-hashed context built from Phase 7 `identity_investigation` or `asset_investigation`.

`app/services/ai_investigation.py` checks enabled state, rate limit, configuration, context construction, provider invocation, validation, persistence, auditing, and commit. Invalid output is persisted with `invalid_output` and returned as a successful run with no response object. Provider failure is persisted with `unavailable`, then returned as HTTP 503 `ai.unavailable`; the run id is available in error details.

## API changes

Implemented routes under `/api/v1`:

- `POST /investigations` — create a subject-scoped run (`ai.invoke`).
- `GET /investigations` — paginated run history with subject filters (`ai.read`).
- `GET /investigations/{run_id}` — one stored run (`ai.read`).
- `GET /model-configurations` — read non-secret model settings (`ai.read`).
- `PUT /model-configurations/{configuration_id}` — update enabled state, model, private base URL, or secret reference (`ai.configure`).

Disabled AI returns HTTP 409 `ai_disabled`. Rate limiting returns HTTP 429 `ai.rate_limited` with `Retry-After`. No route exposes a raw prompt, raw provider body, secret value, or response-execution operation.

## Frontend changes

Add typed Zod schemas and API client methods for every Phase 8 route. Add `src/features/ai/AIInvestigationPage.tsx`, register `/ai-investigations`, add a sidebar destination, and add the shell title. The screen includes:

- subject type, subject UUID, and optional focus form;
- recent-run status table with request hashes;
- selected-run explanation with evidence, MITRE mapping, confidence, steps, recommended review actions, missing evidence, and limitations;
- model configuration read and administrator update controls;
- explicit "Model-generated analysis" wording and no response-action controls.

Permission-aware states use existing `ErrorState`, `UnavailableState`, skeleton, badge, card, table, button, input, and label primitives. No new frontend dependency is added.

## Security considerations

- Authentication and permission checks are enforced server-side on every route.
- AI rate limiting is per operator and fails closed with HTTP 429.
- Model output is untrusted data: extra fields, unknown evidence IDs, unknown MITRE IDs, response-style actions, invalid JSON, and oversized responses are rejected.
- Context is allowlisted, truncated, cleaned of control characters, and explicitly labeled as untrusted stored data.
- Base URL validation permits only private or loopback IP literals without userinfo, query, fragment, or path traversal.
- No raw payloads, credentials, tokens, secret values, or provider bodies are returned or stored.
- AI failure never changes detection, alert, risk, correlation, or timeline behavior.
- All invoke/configure actions are audited with actor and request context.

## Testing plan

Backend tests:

- AI disabled returns 409 while a detection replay still succeeds.
- Valid output is persisted, evidence-backed, and returned with exactly the schema fields.
- Invalid JSON, extra fields, unknown evidence IDs, forbidden action types, and unknown MITRE IDs produce `invalid_output`.
- Provider unavailable produces persisted `unavailable` and HTTP 503 `ai.unavailable`.
- RBAC permits analyst invoke/viewer read and denies viewer invoke/analyst configure.
- Public model URL is rejected.
- Context labels untrusted data and cleans control characters.
- Migration/schema expectations and auth permission sets include Phase 8 rows.

Frontend tests:

- API methods send bearer/CSRF headers and correct bodies.
- Workspace renders model-generated output, runs an investigation, and toggles configuration under permission-aware UI.
- Sidebar exposes the AI destination.

Verification commands:

Backend from `backend/`: `python -m ruff format --check app tests migrations`, `python -m ruff check .`, `node node_modules/pyright/index.js`, `python -m alembic upgrade head`, `python -m alembic current`, `python -m alembic check`, `python -m pytest -q`.

Frontend from `frontend/`: `npm run format:check`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`.

## Dependencies

`httpx==0.28.1` moved from a development-only dependency to backend runtime dependencies because the Ollama adapter uses it. No new frontend dependency is introduced. Provider tests use an in-process stub; no live Ollama server is required.

## Documentation

Phase 8 documentation consists of [PHASE_8_PLAN.md](PHASE_8_PLAN.md), [PHASE_8_REPORT.md](PHASE_8_REPORT.md), and [AI_INVESTIGATION.md](AI_INVESTIGATION.md). README, roadmap, decisions, architecture, API, database, and threat-model documents were updated after verification. Historical Phase 1–7 reports remain historical records.
