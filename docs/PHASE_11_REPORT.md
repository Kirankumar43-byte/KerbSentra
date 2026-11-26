# Phase 11 report — Security hardening and full QA

**Status:** Implemented and locally verified on 26 November 2026. Prior phase limitations are preserved.

## Scope

Phase 11 adds optional TOTP MFA, audited authorization hardening, systematic authorization/security tests, configured-limit boundary evidence, local browser E2E coverage, and this evidence report. It builds on the implemented Phase 1–10 baseline and does not start Phase 12. The approved plan is in [PHASE_11_PLAN.md](PHASE_11_PLAN.md).

No live provider, live telemetry, live directory/Wazuh connection, live response, OpenSearch, Redis service, Celery worker, Compose stack, CI pipeline, commit, push, deployment, or independent security assessment was added or claimed.

## Deliverables

- Migration `backend/migrations/versions/0011_phase11_security_hardening.py`; Alembic revision `0011_phase11_security_hardening`, down revision `0010_phase10_workbench`. It adds `users.mfa_required`, `users.mfa_disabled_at`, `mfa_credentials`, and `mfa_recovery_codes`. The `ck_audit_logs_actor_type` constraint is recreated to permit `anonymous` denials.
- Optional TOTP MFA with enrollment, activation, status, challenge during login, TOTP/recovery verification, disable, recovery-code regeneration, single-use recovery codes, expiration, rate limits, no secret leakage, and admin reset with reason. Password-only login remains unchanged for users without active/required MFA.
- MFA APIs: `GET /api/v1/auth/mfa/status`, `POST /api/v1/auth/mfa/enroll`, `POST /api/v1/auth/mfa/activate`, `POST /api/v1/auth/mfa/challenge`, `POST /api/v1/auth/mfa/disable`, `POST /api/v1/auth/mfa/recovery-codes/regenerate`, and `POST /api/v1/admin/users/{user_id}/mfa/reset`. No new `mfa.*` permission was added; admin reset uses `users.write`.
- Authorization hardening in `backend/app/core/authorization.py` and `backend/app/api/deps.py`: audited function denials, audited unauthenticated denials, stable object not-found/denied codes, UUID-safe audit context serialization, and no secret values in denial records.
- Redis limiter hardening for atomic increments and fail-closed `503 security.control_unavailable` behavior. Response execution now returns stable `409 response.conflict` for uniqueness races rather than an unhandled 503.
- Backend evidence: `test_phase11_authz_matrix.py`, `test_phase11_mfa.py`, `test_phase11_failure_paths.py`, and `test_phase11_limits.py`.
- Frontend implementation: MFA challenge/enrollment/recovery UI, permission-filtered navigation, `RequirePermission`, global auth failure handling, stable denied states, session state, advisory labels, and quality-check error surfacing.
- Playwright dev dependency, config, fixtures, and 21 local E2E tests under `frontend/e2e/`.

## Verification

Backend from `backend/`:

| Check | Result |
| --- | --- |
| `python -m ruff format --check app tests migrations` | `147 files already formatted` |
| `python -m ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m alembic upgrade head` | Applied; local database at Phase 11 head |
| `python -m alembic current` | `0011_phase11_security_hardening (head)` |
| `python -m alembic check` | `No new upgrade operations detected.` |
| `python -m pytest -q` | `249 passed, 1 warning in 209.40s (0:03:29)` |
| Targeted Phase 11 backend suite | `79 passed, 1 warning in 95.54s (0:01:35)` |

Frontend from `frontend/`:

| Check | Result |
| --- | --- |
| `npm run format:check` | `All matched files use Prettier code style!` |
| `npm run lint` | Clean |
| `npm run typecheck` | Clean |
| `npm test` | `30 passed` test files; `77 passed` tests |
| `npm run build` | Succeeded; hashed JS/CSS assets emitted |
| `npx playwright test --reporter=dot` | `21 passed (3.1m)` |
| `npm audit --audit-level=high` | `found 0 vulnerabilities` |
| `npm audit --omit=dev --audit-level=high` | `found 0 vulnerabilities` |

The single pytest warning is `PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.` from installed `anyio` dependencies; it is not project code. No security test was skipped or disabled. The final frontend build output did not emit a Vite chunk-size warning.

## Failure and outage evidence

| Scenario | Result | Evidence |
| --- | --- | --- |
| Malformed logs and clock skew | Pass | Malformed records remain explicit; timezone offsets normalize without being treated as clock skew; stale events retain skew detail. |
| Missing telemetry | Pass | Missing telemetry never becomes clean coverage or a detection pass. |
| Model down / quality unavailable | Pass | Failed AI runs persist without model output; quality-check failures surface in the UI without changing model output. |
| Redis down | Pass (simulated) | Limiter failure fails closed with stable `security.control_unavailable`; no production Redis service was added. |
| Database down | Pass (simulated) | Generic 503 returned without leaking SQL or stack traces. |
| OpenSearch down | N/A | No OpenSearch component or index exists in this build; PostgreSQL-backed search remains the system of record. |
| Threat-intel provider unavailable | Pass | Failure is labeled and normalized; raw provider bodies are not exposed. No live provider was called. |
| Response approval race | Pass | Expired, replayed, self-approved, self-executed, unauthorized, and concurrent-execution paths return stable codes and audits. |
| Evidence abuse | Pass | Disallowed MIME, path traversal, oversized upload, and unauthorized download are rejected. |
| Object-level authorization | Pass | Missing ids and relationship denials return stable codes and audits without resource enumeration or secret leakage. |

## Configured-limit evidence

| Limit | Tested boundary | Result |
| --- | --- | --- |
| Login | Configured attempts, then one more | `401` through the limit, then `429 auth.rate_limited` with `Retry-After` |
| Ingestion batch events | `499 / 500 / 501` | `201 / 201 / 413 ingestion.batch_too_large` |
| Ingestion body bytes | `1,999,999 / 2,000,000 / 2,000,001` | `201 / 201 / 413 ingestion.body_too_large` |
| Ingestion event bytes | Below / at / above `100,000` | `accepted / accepted / malformed` |
| Detection replay events | `4,999 / 5,000 / 5,001` | accepted / accepted / `detection.limit_too_large` |
| Detection replay hours | `167 / 168 / 169` | accepted / accepted / `detection.range_too_large` |
| Detection replay rules | `rule_count + 1 / rule_count / rule_count - 1` | accepted / accepted / `detection.too_many_rules` |
| Evidence upload | `1,024 / 1,025` bytes | `201 / 413 evidence.too_large` |

## OWASP-oriented checklist

| Area | Result | Evidence and boundary |
| --- | --- | --- |
| ASVS authentication | Pass | Password policy, login limits, MFA challenge, invalid/reused recovery code, expiration, enrollment/activation, disable, and admin reset tests. |
| ASVS session management | Pass | Refresh/session behavior, logout, admin revoke, revoked-session denial, session restore, and E2E logout tests. |
| ASVS access control | Pass | Route/function matrix, object not-found/relationship denial tests, and permission-filtered UI tests. Backend remains authoritative. |
| ASVS validation | Pass | Malformed logs, typed request validation, strict MFA/AI/intel schemas, and configured-limit boundary tests. |
| ASVS cryptography / secret handling | Pass | Argon2id passwords, hashed recovery codes and refresh tokens, signed MFA challenge token, and explicit no-leak tests for secrets, codes, tokens, and provider bodies. |
| ASVS error handling | Pass | Stable codes, generic 503 for dependency failure, no stack traces, and explicit denial codes. |
| ASVS data protection | Pass | Evidence upload/download hardening, attachment-only download, outside-web-root storage, untrusted provider labeling, and advisory response output labels. |
| ASVS communication | Pass (local) | Private/loopback model and provider URL rules from earlier phases remain enforced; deployment TLS/proxy hardening is Phase 12 and is not claimed. |
| ASVS configuration | N/A (deployment) | No Compose, Dockerfile, CI, TLS, backup, or shared deployment artifacts exist; local docs/config were reviewed without making deployment claims. |
| ASVS logging | Pass | Audited denials, MFA events, rate-limit events, response conflicts, and no secret values in audit records. |
| API1 broken object level authorization | Pass | Missing/other-object tests verify existence, permission, and meaningful relationships in the single-organization model; no multi-tenant claim is made. |
| API2 broken authentication | Pass | MFA lifecycle, challenge-token isolation, rate limits, and session lifecycle tests. |
| API3 broken object property authorization | Pass | Role patch, admin MFA reset, response approval, and feedback review server-side restrictions. |
| API4 unrestricted resource consumption | Pass | Configured limits and exact below/at/above boundary tests listed above. |
| API5 broken function level authorization | Pass | Systematic route inventory and function-denial tests across implemented route groups. |
| API6 sensitive business flows | Pass | Second-person approval, replay, expiration, self-approval/self-execution, unauthorized execution, and admin reset tests. |
| API7 SSRF | Pass (local) | Provider URL and indicator validation from Phase 10 plus Phase 11 unavailable-provider path; no live connector or provider call was made. |
| API8 security misconfiguration | Pass (local) / N/A (deployment) | Local configuration and dependency review are recorded; Compose, TLS, database roles, backup protection, and CI remain Phase 12. |
| API9 improper inventory management | Pass | Integration, source, model, and provider status behavior remains explicit; fixture/live labels are preserved in API and UI. |
| Unsafe third-party APIs | Pass (local) | Strict schemas, bounded responses, no raw bodies, no autonomous actions, and unavailable/malformed provider tests with fixtures/fakes only. |

## Dependency and container review

- Python runtime dependencies remain exact pins in `backend/pyproject.toml` and `backend/uv.lock`; no new Python runtime dependency was added for MFA.
- Frontend runtime dependencies remain exact pins; `@playwright/test` is the only Phase 11 dev dependency added, and `frontend/package-lock.json` was updated.
- `npm audit --audit-level=high` and `npm audit --omit=dev --audit-level=high` both report zero vulnerabilities.
- `python -m pip_audit` is not installed in this workstation environment, so no Python CVE scan was run; this is recorded as a residual verification gap rather than a clean claim.
- A repository-wide search found no Dockerfile, Compose file, or `.github/workflows` artifacts. Phase 12 remains responsible for container and CI implementation.
- No live Redis, OpenSearch, Celery, model, directory, telemetry, or threat-intelligence service was contacted during verification.

## Residual vulnerability and risk register

| ID | Risk | Impact | Disposition |
| --- | --- | --- | --- |
| RV-001 | In-process rate-limit fallback remains per API process | A multi-replica deployment could exceed local limits unless Redis is configured and shared | Planned Phase 12 shared Redis/Compose work; Redis-down path fails closed |
| RV-002 | MFA is optional by default | Password-only access remains possible when no administrator sets `mfa_required` | Accepted product requirement; administrators must enforce MFA where needed |
| RV-003 | No Python dependency CVE scanner was available locally | Unknown Python package advisories could remain | `pip-audit` unavailable; record as an open verification gap for Phase 12 CI |
| RV-004 | No independent security assessment was performed | Design-time and local test evidence can miss real-world flaws | Accepted for this phase; not described as a penetration test |
| RV-005 | Audit append-only behavior is application-level | A privileged database or backup writer can alter records | Database roles and backup tamper resistance remain Phase 12/deployment work |
| RV-006 | Live integrations remain unverified | Real provider, directory, collector, model, and response behavior is unproven | Out of scope; fixture/fake evidence only |
| RV-007 | Upload validation does not include malware scanning | A permitted file could still be malicious | Accepted for lab use; external scanning/sandbox is future deployment work |
| RV-008 | OpenSearch is not deployed | No index-outage test or derived-index availability claim exists | Recorded N/A; PostgreSQL remains system of record |

## No commit/CI statement

All results are local. No CI pipeline was run or claimed. No commit, push, tag, deployment, shared-system migration, container deletion, database deletion, or evidence deletion was made. Phase 12 remains unstarted.
