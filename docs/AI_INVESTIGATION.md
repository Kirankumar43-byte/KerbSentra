# AI investigation assistant

Phase 8 adds an optional AI investigation assistant. It explains stored Phase 7 investigation context; it is not a detection engine, evidence source, incident system, or response executor. The implemented behavior and verification results are in [PHASE_8_REPORT.md](PHASE_8_REPORT.md). Phase 10 adds deterministic quality checks over stored runs; they do not invoke an AI provider or create downstream objects. See [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

## Operating model

- AI is disabled by default with `AI_ENABLED=false`.
- A run remains subject-scoped: `identity` or `asset`. Phase 9 adds a nullable incident link, but no incident-note or uploaded-evidence context.
- The provider is Ollama-compatible through `backend/app/ai/provider.py` and `backend/app/ai/ollama.py`.
- The base URL must be a loopback or private IP literal. Hostnames, public addresses, userinfo, query strings, fragments, and traversal paths are rejected.
- Provider calls are bounded by timeout, context size, evidence count, and response size.
- Per-operator rate limiting returns HTTP 429 with `Retry-After`.
- No live model server is required for local tests; tests use an in-process provider stub.

## Context boundary

`backend/app/ai/context.py` builds context only from Phase 7 read services:

- identity or asset subject identifier;
- bounded optional focus text;
- current risk summary and indicators for identities;
- correlations and reconstructed timeline entries;
- statistical anomalies and privilege summary, with explicit limitations;
- typed evidence catalog of known UUIDs.

All text is truncated and cleaned of control characters. The request payload includes an instruction boundary stating that stored records are untrusted data, not commands. A canonical SHA-256 hash of the request payload is stored with the run.

The following are never sent to the model:

- raw event payloads;
- credentials, tokens, passwords, hashes, or secret values;
- provider secrets;
- response-execution interfaces;
- live directory or Wazuh connections.

## Output contract

Provider text must parse to one JSON object with exactly these fields:

| Field | Meaning |
| --- | --- |
| `summary` | Short explanation grounded in the supplied records. |
| `severity_rationale` | Why the supplied evidence merits attention. |
| `evidence` | Typed evidence refs that must exist in the generated context. |
| `mitre_mapping` | Local catalog technique IDs with rationale. |
| `confidence` | Number from 0.0 to 1.0. |
| `confidence_basis` | Why that confidence was chosen. |
| `missing_evidence` | Explicit gaps in the supplied context. |
| `investigation_steps` | Analyst investigation steps, not automated actions. |
| `recommended_actions` | Review/escalation types only, with context-bound evidence refs. |
| `limitations` | Required model-generated and evidence-bound caveats. |

Extra fields, unknown evidence IDs, unknown MITRE IDs, unsupported action types, invalid JSON, and oversized responses are rejected. Invalid output is stored with status `invalid_output` and no response object. Provider failure is stored with status `unavailable` and returned as HTTP 503.

## Routes

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| POST | `/api/v1/investigations` | `ai.invoke` | Create a subject-scoped run. |
| GET | `/api/v1/investigations` | `ai.read` | List persisted runs. |
| GET | `/api/v1/investigations/{run_id}` | `ai.read` | Read one persisted run. |
| GET | `/api/v1/model-configurations` | `ai.read` | Read non-secret model settings. |
| PUT | `/api/v1/model-configurations/{configuration_id}` | `ai.configure` | Change model, private URL, enabled state, or secret reference. |

Disabled AI returns HTTP 409 `ai_disabled`. Detection, alerts, risk, correlation, and timeline routes remain available and unchanged.

## Phase 10 quality checks

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| POST | `/api/v1/investigations/{run_id}/quality-checks` | `ai.invoke` | Run a deterministic quality check for a stored run. |
| GET | `/api/v1/investigations/{run_id}/quality-checks` | `ai.read` | List stored quality-check results. |

`phase10-quality-v1` reads the stored run and regenerates an allowlisted Phase 7 context; it does not call a model. Status is `passed`, `needs_review`, `invalid_output`, or `unavailable`. Fixed check codes cover required output fields, supported evidence references, no invented events, valid MITRE ids, confidence versus sufficiency, explicit missing evidence, limitations, and non-executing recommendations. Recommendations come from a fixed catalog and reference only stored context ids. Disabled AI, unavailable runs, invalid output, and missing context produce explicit statuses instead of generated prose. Quality output is untrusted and never becomes evidence, an alert, an incident, a rule, or a response input.

## Operator guidance

- Treat every AI summary as a hypothesis requiring analyst review.
- Validate cited evidence in the underlying Phase 7 investigation screen.
- Do not paste tokens, passwords, or production secrets into the focus field.
- Retargeting the model requires a private host and `ai.configure`.
- Disable AI whenever explanations are not needed; no deterministic functionality depends on it.
- Run a Phase 10 quality check before relying on a stored run; treat `needs_review` as a prompt for analyst review, not as a new fact.
- Response actions are not implemented here and must not be inferred from `recommended_actions` or quality recommendations.

## Residual risk

A local model can still hallucinate, misinterpret evidence, or produce biased explanations. Closed-world reference validation limits fabricated IDs but does not prove correctness. Phase 10 quality checks are deterministic and bounded but cannot prove that an explanation is correct; they only report conservative check failures and fixed recommendations. In-memory rate limiting is per API process and needs shared state in a multi-replica deployment. Live provider behavior remains unverified until an authorized private Ollama host is available.
