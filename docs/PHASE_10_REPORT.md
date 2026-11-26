# Phase 10 report — Threat intelligence, analytics, and detection workbench

**Status:** Implemented and locally verified on 26 November 2026. Prior phase limitations are preserved.

## Scope

Phase 10 adds no-provider-first threat-intelligence enrichment, derived coverage categories, a detection workbench, telemetry-gap context, feedback review records without rule mutation, explainable risk-history detail, and deterministic investigation-quality checks. It uses stored Phase 4–9 records and does not claim live provider, live telemetry, live directory/Wazuh, OpenSearch, Redis, Celery, Compose, CI verification, live response, or Phase 11 work. The approved plan is in [PHASE_10_PLAN.md](PHASE_10_PLAN.md).

## Deliverables

- Migration `backend/migrations/versions/0010_phase10_workbench.py`; Alembic revision `0010_phase10_workbench`, down revision `0009_phase9_incidents_response`. The local database is at Alembic head and `python -m alembic check` reported `No new upgrade operations detected.`
- Settings for `THREAT_INTEL_PROVIDER`, `THREAT_INTEL_BASE_URL`, `THREAT_INTEL_API_KEY`, `THREAT_INTEL_SECRET_REF`, timeout, maximum response size, rate limits, maximum indicator batch size, and cache TTL. Empty provider means `not_configured`; no indicator or enrichment row is written.
- Provider abstraction under `backend/app/integrations/intel/`: `NoProvider` (`build_provider(settings) -> None`), `FixtureProvider` for deterministic local data, and `HttpProvider` using the existing `httpx` dependency. No live provider call was made during verification.
- Backend routes: `GET /api/v1/intel/status`, `POST /api/v1/intel/enrich`, `GET /api/v1/intel/indicators`, `GET /api/v1/intel/indicators/{indicator_id}`, `GET /api/v1/detection-workbench`, `GET /api/v1/detection-feedback/reviews`, `POST /api/v1/detection-feedback/{feedback_id}/review`, and `POST`/`GET /api/v1/investigations/{run_id}/quality-checks`.
- Existing `GET /api/v1/coverage` and `GET /api/v1/identities/{identity_id}/risk` were extended without changing deterministic detection or risk scoring. Coverage categories are exactly `covered`, `partial`, `untested`, and `missing_telemetry`, with precedence `missing_telemetry` > `untested` > `partial` > `covered`.
- Permissions `intel.read` for all four roles and `intel.write` for Super Administrator, SOC Administrator, and SOC Analyst. New reads and writes use `require_audited_permission`. Feedback review decisions reuse `rules.write`; quality checks reuse `ai.invoke` and `ai.read`. No `intel.configure` route or permission was added.
- Frontend: `/threat-intel` ThreatIntelPage and `/detection-workbench` DetectionWorkbenchPage, navigation/title updates, risk-history factor detail, an AI-investigation quality panel, and typed Zod/API client methods. No new npm dependency was added.
- Tests: backend `test_phase10_intel.py`, `test_phase10_workbench.py`, `test_phase10_risk_history.py`, and `test_phase10_quality.py`; frontend `Phase10Api.test.ts`, `Phase10ThreatIntelPage.test.tsx`, `Phase10DetectionWorkbenchPage.test.tsx`, `Phase10RiskHistory.test.tsx`, `Phase10QualityCheck.test.tsx`, and updated `Phase8AIInvestigationPage.test.tsx` and `Sidebar.test.tsx`.

## Verification

Backend from `backend/`:

| Check | Result |
| --- | --- |
| `python -m ruff format --check app tests migrations` | 138 files already formatted |
| `python -m ruff check .` | All checks passed! |
| `node node_modules/pyright/index.js` | 0 errors, 0 warnings, 0 informations |
| `python -m alembic upgrade head` | Applied to `0010_phase10_workbench` |
| `python -m alembic current` | `0010_phase10_workbench (head)` |
| `python -m alembic check` | No new upgrade operations detected. |
| `python -m pytest -q` | 170 passed, 1 dependency warning |

Frontend from `frontend/`:

| Check | Result |
| --- | --- |
| `npm run format:check` | All files formatted |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | 26 test files, 53 tests passed |
| `npm run build` | Succeeded; emitted `dist/assets/index-BW1RARBj.js` and `dist/assets/index-DXDWOJpD.css` |

## Security controls and limitations

- No-provider enrichment returns `not_configured`, creates no indicator or enrichment, and writes an explicit audit event. Fixture output is labeled synthetic; no live provider reputation is claimed.
- Indicator input is strict and bounded: `ip`, `domain`, and `sha256` values are normalized and validated; unsupported characters, URLs, queries, fragments, and SSRF-style indicator inputs are rejected. Provider URLs come only from operator configuration, never from the request body.
- HTTP provider redirects are not followed; responses are timeout-bounded and size-bounded, require JSON content type and a validated schema, and production configuration requires HTTPS. Raw provider bodies, API keys, secret values, prompts, and tokens are not returned by APIs or written to audit records. Only validated attribution fields are persisted in the `raw` JSON column, and only unexpired `active` enrichments are returned as reputation.
- Threat-intelligence output is untrusted attribution data. It never changes a rule, alert, incident, response, identity risk score, or deterministic detection result.
- Coverage is derived from stored rule versions, committed fixtures, fixture results, and telemetry health; it is not inferred from a provider. `missing_telemetry` is never a clean pass.
- Feedback review records snapshot feedback and rule version context. Decisions are limited to `reviewed`, `rule_change_proposed`, and `closed_no_change`; a proposed rule change is advisory and any real change must use the immutable version workflow. `FeedbackReviewView` includes `version_id` from `alert.detection_version_id`.
- Risk-history detail reads immutable stored snapshots and factors. It does not recompute scores on read.
- Quality checks are deterministic (`phase10-quality-v1`) and regenerate an allowlisted Phase 7 context for the stored AI run. Check codes cover required fields, supported evidence references, no invented events, valid MITRE ids, confidence versus sufficiency, explicit missing evidence, limitations, and non-executing recommendations. Output is untrusted and never creates evidence, alerts, incidents, rules, or response actions.

## Known warnings/residual risks

- The single pytest warning is `PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.` from installed `anyio` dependencies, not project code. The production build may still emit the existing Vite large-chunk warning.
- Threat intelligence is only verified with the fixture adapter. A live provider’s availability, latency, reputation accuracy, authorization model, and network policy remain unverified.
- Local in-process rate limits need shared state in a multi-replica deployment. The HTTP adapter does not follow redirects, but the configured provider origin itself remains operator-trusted.
- Enrichment confidence and attribution are model/provider assertions, not proof. Risk history and coverage explain stored records; they do not prove absence of activity when telemetry is missing.
- Quality checks validate closed-world references and conservative output shape; they do not prove that an AI explanation is correct and do not replace analyst review.
- Prior limitations remain: no live Wazuh/indexer/forwarder/Sysmon/directory integration, no live response, no OpenSearch/Redis/Celery/Compose claims, and no independent security assessment. See [THREAT_MODEL.md](THREAT_MODEL.md).

## No commit/CI statement

All results are local. No CI pipeline was run or claimed. No commit, push, or deployment was made, and Phase 11 was not started.
