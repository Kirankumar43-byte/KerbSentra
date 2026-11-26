# Phase 11 plan — Security hardening and full QA

**Status:** Implemented and locally verified on 26 November 2026. Evidence is in [PHASE_11_REPORT.md](PHASE_11_REPORT.md).

This plan prepared Phase 11 from the implemented Phase 1–10 baseline. The roadmap section in [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) defines the acceptance baseline; [THREAT_MODEL.md](THREAT_MODEL.md) supplies the OWASP-oriented checklist. This document records the approved architecture, exact scope, exclusions, conflicts, verification strategy, and risks. Implementation evidence is in [PHASE_11_REPORT.md](PHASE_11_REPORT.md); Phase 12, CI, commit, push, and deployment remain out of scope.

## Decision

Implement Phase 11 as a verification-first security-hardening slice over the built system, with one narrow runtime feature: optional TOTP MFA because the roadmap explicitly requires it and the current UI only displays an `mfa_enabled` field. Everything else in Phase 11 must produce evidence or fix a concrete control gap that blocks the roadmap acceptance criteria. Do not turn Phase 11 into a new product-feature phase.

Phase 11 follows Phase 10 because Phases 1–10 have now built all functional surfaces that must be exercised: authentication/sessions/admin, ingestion/telemetry, deterministic detections/alerts/coverage, identity analytics/correlation/timeline, fixture integrations/lab authorization, optional AI investigations, incidents/evidence/simulation-only response, and threat intelligence/workbench/quality checks. The remaining roadmap gate is not another analyst capability; it is proof that the security requirements hold across those surfaces, that failures are explicit, that MFA closes the password-only residual risk, and that known vulnerabilities are enumerated honestly before Phase 12 deployment work.

## Verified Phase 1–10 baseline

- Alembic head is `0010_phase10_workbench`; the migration chain creates 44 physical tables. No Phase 11 revision exists.
- Backend has 27 router objects and 99 route decorators under `/api/v1`, including unauthenticated health/auth routes and authenticated groups for admin, events, telemetry, rules, alerts, coverage, integrations, lab, identities/assets, analytics, correlations, timeline, AI, model configuration, incidents, evidence, playbooks, response, intel, detection workbench, and detection feedback.
- `backend/app/core/permissions.py` defines four roles and 34 permissions. `require_permission` emits no denial audit; `require_audited_permission` emits a denial audit. Some route groups use the audited dependency and some do not.
- Admin session list/revoke and user role patch exist in `backend/app/api/v1/admin.py`; the Phase 11 roadmap item “Session administration UI” already exists in the frontend Administration screen and must be verified, not rebuilt.
- MFA is display-only. `users.mfa_enabled`, user/admin schemas, dashboard/profile copy, and admin table fields exist, but no enrollment, challenge, recovery, disable, reset, or TOTP route exists in backend or frontend.
- Ingestion, login, AI/quality, and intel rate limits are enforced in-process by default. Redis is an optional backend but no Redis service, container, CI, OpenSearch, Celery worker, Playwright, or Compose setup is present.
- Verified batch/limit settings include ingestion body `2_000_000` bytes, batch `500` events, event `100_000` bytes, clock skew `86_400` seconds, and rate `600/60s`; detection replay `5_000` events, `50` rules, `168` hours, and rate `120/60s`; login `10/900s`; AI/quality `10/3600s`; intel `30/3600s` with `65_536` byte responses and `20` indicators.
- Backend has 18 test modules and the Phase 10 report records `170 passed`; frontend has 26 test files / 53 tests under Vitest + jsdom. No browser E2E suite exists.
- Frontend has 28 total app routes and 23 sidebar links. Sidebar links are unconditional; UI permission checks are page-local and advisory. Backend remains authoritative.
- Phase 10 and Phase 9 reports explicitly preserve no live provider, live telemetry, live directory/Wazuh, live response, OpenSearch/Redis/Celery/Compose, CI verification, commit, push, or deployment claims.

## Why this is the logical next phase

1. [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) places Phase 11 immediately after Phase 10 and before Phase 12 deployment/CI work.
2. [THREAT_MODEL.md](THREAT_MODEL.md) says Phase 11 uses its OWASP mapping as a test checklist; those checks have never been recorded as pass/fail/N-A.
3. [ARCHITECTURE.md](ARCHITECTURE.md) assigns OWASP ASVS and API Security Top 10 testing to Phase 11, while later-phase controls such as DB role separation and detached backups remain deployment work.
4. Phase 10 preserved known residuals: in-process rate limits, unverified live providers, no independent security assessment, and no E2E/browser coverage.
5. Source inspection found concrete gaps that fit this phase: inconsistent denial auditing, no systematic object-level authorization tests, no Redis-down test, no browser E2E harness, MFA display without MFA flow, and unstated/unbounded evidence response behavior.

## Conflict resolutions

1. **Session administration UI:** already implemented in Phases 2–3. Phase 11 verifies list/revoke, audit, and UI behavior; it does not add a second UI.
2. **MFA:** dashboard/profile/admin copy and `mfa_enabled` fields exist without an auth flow. Phase 11 proposes a minimal optional TOTP implementation or an explicitly approved removal of the claim; the default plan implements it because the roadmap lists it.
3. **CI:** some earlier plan language says “in CI,” but no CI exists before Phase 12. All Phase 11 results must be local and reported as local.
4. **Redis/OpenSearch down:** no live Redis or OpenSearch service is deployed. These tests must be fault-injection/configuration-path tests or recorded N/A with reason; they are not live infrastructure tests.
5. **Phase 12 Compose:** the roadmap names a worker and OpenSearch that do not exist. Phase 11 must not create them; it records the conflict as a Phase 12 handoff.
6. **Role/secret handling:** role changes and `secret_ref` behavior are already partly implemented. Phase 11 tests them rather than rebuilding role CRUD or integration settings.
7. **Audit hardening:** application append-only behavior can be tested in Phase 11; database role separation and backup tamper resistance remain Phase 12/deployment residuals.
8. **Identity risk table naming:** older design text says `identity_risk_history`, while migrations use `identity_risk_snapshots` and `identity_risk_indicators`. Documentation must be reconciled after approval; no schema rename is planned.
9. **Live response:** requirements mention Phase 11 response hardening, but current ADRs and Phase 9 permit only `RESPONSE_MODE=simulation`. Phase 11 must verify simulation controls and must not enable live response.
10. **General settings/admin routes:** `/admin/model`, `/admin/integrations`, and `/admin/retention` remain planned or intentionally absent. Phase 11 does not implement them.

## Proposed decisions — not ADRs

These are proposals for approval, not accepted decisions. Do not add them to [DECISIONS.md](DECISIONS.md) as ADRs until the owner accepts the plan and implementation confirms the design.

- **PD-001 — Verification-first:** Phase 11 is a security/QA slice. Only MFA is a new runtime capability; all other changes close measured gaps or produce evidence.
- **PD-002 — MFA shape:** optional per-user TOTP with single-use recovery codes, a short-lived signed login challenge, and an admin-set `mfa_required` flag. Prefer standard-library HMAC TOTP unless security review selects an audited package; adding a runtime dependency requires explicit approval.
- **PD-003 — No new MFA permission:** self-service MFA routes require an authenticated session only; admin reset/enforcement uses existing `users.write`.
- **PD-004 — Object-level authorization meaning:** the product is single-organization with no `tenant_id`; object-level tests verify resource existence, actor permission, and meaningful case/subject/assignment relationships. They must not claim multi-tenant isolation.
- **PD-005 — Audited denials:** all authenticated routes should use audited permission/object denial paths, including admin and AI/model-configuration routes; unauthenticated auth failures should produce non-sensitive audit events.
- **PD-006 — Outage simulation:** Redis, model, provider, and DB failures use local fakes/monkeypatching or configured-unreachable clients; OpenSearch-down is N/A unless a service is deliberately added in a later phase.
- **PD-007 — E2E runner:** Playwright is the proposed browser runner because it was named in earlier decisions. Adding its dev dependency, config, scripts, and lockfile entries is implementation work requiring approval; no E2E claim is made during planning.
- **PD-008 — Stated large-batch limit:** use existing settings as the primary boundary: ingestion batch `500` events and body `2_000_000` bytes; detection replay `5_000` events / `50` rules / `168` hours. Tests cover below, at, and above each boundary.
- **PD-009 — No test-only production endpoints:** failure injection stays in test fixtures, in-process fakes, and configuration; do not ship routes that bypass controls.
- **PD-010 — Documentation evidence:** `docs/PHASE_11_REPORT.md` will hold OWASP pass/fail/N-A results, large-batch evidence, dependency/container review notes, and the residual-vulnerability register. It must not be created until tests actually run.

## Exact scope

- Add optional TOTP MFA: enrollment, activation, status, challenge during login, verification, disable, recovery codes, single-use recovery enforcement, and admin reset/enforcement.
- Preserve existing password-only login behavior for users without MFA; MFA must be opt-in unless an administrator sets `mfa_required`.
- Add an authorization/audit hardening layer so object-level and function-level denials are consistent, audited, and stable-coded.
- Add systematic backend API tests for object-level and function-level authorization across every implemented route group.
- Add browser E2E coverage for login, unauthenticated redirect, session restore, logout, ingestion, alert triage, investigation, evidence, AI failure, incident closure, unauthorized response, missing telemetry, and no-provider/unavailable intel.
- Add failure-path tests for malformed logs, timezone differences, clock skew, missing telemetry, invalid permissions, model down, Redis down (simulated), OpenSearch down (N/A with reason), and database down (simulated).
- Add large-batch boundary tests around the settings limits listed in PD-008.
- Review dependency pins, lockfiles, and container/deployment artifacts; record absence of Compose/CI and any known vulnerabilities with impact and fix/accepted reason.
- Produce `docs/PHASE_11_REPORT.md` after verification with the OWASP checklist and residual-vulnerability register.
- Add local test commands/scripts only; no CI pipeline, deploy script, container definition, TLS setup, backup test, or live service integration.

## Explicit exclusions

- No Phase 12 work: Docker Compose, CI/CD, GitHub Actions, TLS, deployment origins, backup/restore procedures, operator deployment documentation, or final acceptance sign-off.
- No live Redis, OpenSearch, Celery, Playwright browser service, Wazuh, Sysmon, Windows endpoint, LDAP/directory, Ollama, or threat-intelligence provider call during verification; local fakes/fixtures only.
- No live response mode, live playbook enablement, directory/network/session changes, or bypass of second-person approval.
- No deception API, general role CRUD, general settings API, `/admin/model`, `/admin/integrations`, `/admin/retention`, full Sigma compatibility, or new analyst pages beyond MFA/security UI required by this plan.
- No schema rename for `identity_risk_snapshots` / `identity_risk_indicators`; documentation reconciliation only.
- No commit, push, tag, deployment, data migration on a shared system, container deletion, database deletion, evidence deletion, or CI claim.
- No change to deterministic detection/risk scoring, alert semantics, incident transitions, simulation-only response semantics, AI closed-world output contract, intel provider validation model, or Phase 10 workbench semantics except where a Phase 11 security test proves a concrete defect.
- No new Python runtime dependency unless a proposed MFA package is explicitly accepted. A Playwright dev dependency may be added only with approval as part of implementation.

## Implemented baseline to preserve

- Migration head `0010_phase10_workbench` remains until Phase 11 implementation is approved and verified.
- Existing API response shapes remain compatible for non-MFA users and existing clients; MFA adds a new challenge branch rather than changing password-only login responses.
- Frontend navigation stays limited to implemented destinations. Phase 11 may filter by permission but must not add unimplemented links.
- Backend permission checks remain authoritative; UI controls and route guards are advisory.
- All AI, intel, coverage, risk-history, quality, and response output remains advisory and explicitly labeled.

## Architecture and components

### 1. Security evidence layer

- `backend/tests/test_phase11_authz_matrix.py`: data-driven function/object authorization tests generated from the implemented route inventory.
- `backend/tests/test_phase11_mfa.py`: MFA enrollment, challenge, recovery, disable, reset, rate-limit, and audit tests.
- `backend/tests/test_phase11_failure_paths.py`: malformed logs, timezone/clock skew, missing telemetry, model down, provider down, Redis-down simulation, DB-down simulation, and OpenSearch N/A recording.
- `backend/tests/test_phase11_limits.py`: large-batch boundary tests around configured limits.
- `frontend/e2e/`: Playwright-style specs and fixtures for local browser journeys.
- `docs/PHASE_11_REPORT.md`: OWASP pass/fail/N-A matrix, large-batch evidence, dependency/container notes, and residual-vulnerability register.

### 2. Authorization and audit layer

- Add a small authorization policy helper, proposed as `backend/app/core/authorization.py`, that resolves a resource id, verifies existence, applies role/permission rules, and applies meaningful relationship checks for incidents, evidence, response approvals, AI runs, and intel/workbench resources.
- Use stable not-found/forbidden semantics that avoid resource enumeration where practical.
- Move or wrap remaining plain permission dependencies on audited denial paths, especially admin, AI investigation, and model-configuration routes.
- Add audited 401/403 handling without logging credentials, tokens, codes, provider bodies, or request secrets.

### 3. MFA component

- `backend/app/schemas/mfa.py`: strict request/response schemas.
- `backend/app/services/mfa.py`: enrollment secret generation, TOTP verification, recovery-code hashing/use, enable/disable/reset state, and audit events.
- `backend/app/api/v1/mfa.py`: self-service and challenge routes.
- `backend/app/services/auth.py`: login branch that returns a short-lived MFA challenge when required, then issues the normal session only after successful verification.
- `frontend/src/features/auth/MfaChallenge.tsx`, `MfaEnrollment.tsx`, `MfaRecovery.tsx`, and profile/admin additions.
- `mfa_required` and `mfa_enabled` semantics must be reconciled: `mfa_enabled` should reflect an active credential, and `mfa_required` should be an administrator-controlled enforcement flag.

### 4. Failure-injection and E2E layer

- Test-only fakes for Redis limiter failures, AI provider unavailability, intel provider failure, malformed ingestion events, stale telemetry, and DB session failure.
- Playwright fixtures for seeded local operators with role sets, fixture event ingestion, stored AI runs, incidents/evidence, and simulation playbooks.
- No production test backdoor or control-disabling route.

## Backend changes proposed for implementation after approval

- Add migration `backend/migrations/versions/0011_phase11_security_hardening.py` with down revision `0010_phase10_workbench`.
- Add `users.mfa_required` and `users.mfa_disabled_at` or equivalent enforcement/audit metadata only if the approved MFA design requires them.
- Add `mfa_credentials` with user id, method (`totp`), secret material reference/encrypted secret, status (`pending`, `active`, `disabled`), algorithm/digits/period metadata, timestamps, and last-used timestamp. Audit records and API responses must never expose secret material except the one-time enrollment response over an authenticated session.
- Add `mfa_recovery_codes` with user id, code hash, created/used timestamps, and single-use enforcement. Store hashes only.
- Update auth/session service so non-MFA users keep current behavior and MFA users receive `mfa_required` plus a bounded challenge token; successful MFA verification creates the same session/token response as normal login.
- Add rate limiting for MFA challenge/verification/recovery/enrollment attempts using a dedicated key and explicit `Retry-After`.
- Harden Redis limiter atomicity and key behavior; verify trusted-proxy IP handling; document which rate-limit groups are enforced.
- Harden evidence upload/download handling: exact body cap, cleanup on DB failure, no path traversal, and either bounded streaming or explicit documented response-size limit.
- Harden response decision/execution concurrency with row locking or equivalent idempotent handling and graceful conflict codes instead of 503 on unique-constraint races.
- Harden threat-intel URL validation against private/reserved/link-local addresses and DNS rebinding, while preserving operator-configured public provider use.
- Apply audited permission/object denial semantics consistently across route groups; preserve existing successful response shapes.
- Add Phase 11 backend tests listed above and update `backend/tests/conftest.py` only with deterministic fixtures/fakes needed for those tests.
- Fix stale API description copy in `backend/app/main.py` and version/string drift only as documentation-quality cleanup, not as a breaking API change.

## Frontend changes proposed for implementation after approval

- Add MFA challenge UI to login, enrollment/status/disable/recovery controls to profile/security settings, and admin display/reset controls using existing `users.write`.
- Add centralized `RequirePermission` route wrapper and permission-filtered sidebar; keep backend authoritative.
- Add global 401/403 handling: refresh-on-401 where safe, otherwise clear session and show stable denied/unauthenticated states; do not retry unsafe mutations automatically.
- Replace the static `Session active` badge with a state derived from successful authenticated APIvalidation or session status.
- Add explicit “untrusted provider attribution” labeling to threat-intel reputation/attribution; label response result JSON as diagnostic output or render structured fields.
- Remove or qualify stale `Phase 3` / `Phase 5` console copy and the raw readiness link if it exposes unnecessary detail.
- Add Playwright-style E2E harness, scripts, fixtures, and specs; update `frontend/package.json` and lockfile only after approval.
- Lazy-load heavy route bundles where practical to reduce the single large JS chunk; preserve route behavior and tests.
- Add frontend tests for MFA flows, permission-filtered navigation, global auth failure handling, and E2E fixture states.

## Database changes proposed for implementation after approval

Migration: `0011_phase11_security_hardening`, down revision `0010_phase10_workbench`.

| Object | Proposed change | Constraint |
| --- | --- | --- |
| `users.mfa_required` | boolean, default false | Administrator-controlled enforcement; optional globally. |
| `users.mfa_disabled_at` | nullable timestamp | Preserves audit history when MFA is turned off. |
| `mfa_credentials` | one row per user, method/status/secret reference/timestamps | Unique on `user_id`; no secret in audit or API except enrollment. |
| `mfa_recovery_codes` | hashed single-use codes per user | Unique hash; `used_at` set once; no plaintext storage. |

No change is planned for detection, risk, incident, evidence, AI, intel, or workbench tables except relationship indexes required by new authorization helpers. No data deletion is planned.

## API contracts proposed for implementation after approval

Existing behavior to preserve:

- `POST /api/v1/auth/login` for a user without active/required MFA returns the current token/session response.
- Existing session refresh/logout/me, admin, ingestion, detection, incident, AI, response, intel, and workbench routes keep their successful response contracts.

MFA routes:

| Method | Path | Access | Request | Success | Failure codes |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/auth/mfa/status` | authenticated user | none | `enabled`, `required`, `pending`, `recovery_codes_remaining` | `auth.mfa_unavailable` |
| POST | `/api/v1/auth/mfa/enroll` | authenticated user | optional password confirmation | one-time secret/URI, recovery codes, `pending` | `auth.mfa_rate_limited`, `auth.mfa_enroll_denied` |
| POST | `/api/v1/auth/mfa/activate` | authenticated user | TOTP code | `enabled` | `auth.mfa_invalid_code`, `auth.mfa_challenge_expired` |
| POST | `/api/v1/auth/mfa/challenge` | short-lived login challenge token | TOTP code or recovery code | normal token/session response | `auth.mfa_required`, `auth.mfa_invalid_code`, `auth.mfa_recovery_invalid`, `auth.mfa_rate_limited` |
| POST | `/api/v1/auth/mfa/disable` | authenticated user | TOTP/recovery code and password confirmation | `disabled` | `auth.mfa_invalid_code`, `auth.mfa_disable_denied` |
| POST | `/api/v1/auth/mfa/recovery-codes/regenerate` | authenticated user with active MFA | TOTP/code confirmation | new one-time recovery codes | `auth.mfa_invalid_code`, `auth.mfa_rate_limited` |
| POST | `/api/v1/admin/users/{user_id}/mfa/reset` | `users.write` | reason | reset status | `auth.mfa_reset_denied`, `authz.object_denied` |

Login extension:

- When MFA is required, login returns HTTP 200 with a bounded challenge response containing `mfa_required: true`, `challenge_token`, `expires_at`, and allowed methods; it must not issue an access token or refresh cookie yet.
- Challenge tokens are short-lived, single-purpose JWTs with a distinct `typ` claim and must not be accepted by normal protected routes.

Security/error contract:

- `authz.function_denied`, `authz.object_denied`, `authz.not_found`, `ratelimit.exceeded`, `response.conflict`, and `security.control_unavailable` are proposed stable codes.
- `Retry-After` remains authoritative for rate limits. `X-RateLimit-*` headers are optional and must not be added unless approved.
- No response may include passwords, TOTP secrets, recovery codes after enrollment, JWT signing keys, provider API keys, raw provider bodies, or stack traces.

## Security and threat analysis

| OWASP area / API risk | Phase 11 check | Current baseline / planned mitigation |
| --- | --- | --- |
| ASVS authentication | Password policy, login rate limit, MFA challenge, recovery code single use | Argon2 and login limits exist; MFA is proposed; tests must prove password-only path unchanged. |
| ASVS session management | Refresh rotation, reuse detection, logout, admin revoke, session listing | Implemented; E2E and API tests must verify audit and denial behavior. |
| ASVS access control | Function-level matrix for every route group and object-level tests for resource routes | Current RBAC exists but systematic tests and object checks are incomplete. |
| ASVS validation | Malformed logs, oversized bodies/batches, indicator/AI/intel schema validation | Existing limits and schemas; boundary tests around configured limits. |
| ASVS cryptography / secret handling | Secret refs, no secret logging, TOTP secret handling, recovery-code hashing | Existing secret-ref pattern; MFA must follow it and avoid plaintext recovery codes. |
| ASVS error handling | Generic 500/503, stable codes, no stack traces/secrets | Existing middleware; Phase 11 tests failure paths and audit safety. |
| ASVS data protection | Evidence bytes outside web root, provider output labeling, download authorization | Implemented but needs upload/download hardening and UI labeling. |
| ASVS communication | Private model URLs, production HTTPS for intel, trusted proxy behavior | Validators exist; SSRF hardening and proxy-trust tests proposed. |
| ASVS configuration | Docs enabled by default, stale version/copy, optional services absent | Review notes required; no deployment changes in Phase 11. |
| ASVS logging | Audited denials, MFA events, no secret leakage | Inconsistent today; audited denial and MFA audit requirements close the gap. |
| API1 broken object level authorization | Cross-role/cross-object tests | Single-org model; verify existence/relationship/permission, not tenancy. |
| API2 broken authentication | MFA, login limits, token/session lifecycle | Add MFA and verify existing rotation/reuse. |
| API3 broken object property authorization | User role patch, admin reset, response approval, feedback review | Verify server-side property restrictions and audit. |
| API4 unrestricted resource consumption | Large batch and rate-limit boundary tests | Use settings limits in PD-008. |
| API5 broken function level authorization | Every route group permission matrix | Implement systematic matrix tests. |
| API6 sensitive business flows | Response approval/execution and MFA reset | Test second-person approval, replay, unauthorized execution, reset authorization. |
| API7 SSRF | Threat-intel provider URL and directory connector boundary | Harden host/IP validation; no live connector calls. |
| API8 security misconfiguration | Default docs, trusted hosts/proxy, optional Redis/OpenSearch absence | Record findings and N/A reasons; no Compose/CI. |
| API9 improper inventory management | Collector/integration/provider inventory endpoints | Verify status routes and fixture labels. |
| Unsafe third-party APIs | Intel provider and model output | Strict schemas, no raw bodies, no autonomous actions; tests for malformed/unavailable output. |

## Permission and audit requirements

- Self-service MFA routes require an authenticated session; no new `mfa.*` permission is added.
- Admin MFA reset/enforcement requires existing `users.write`; role patch remains server-validated and audited.
- All authenticated route groups must have function-level authorization tests; denial paths must use audited dependencies or equivalent audit writes.
- Object-level denials must produce stable codes and audit records where security-relevant; no audit record may contain secrets, codes, tokens, request bodies, or provider payloads.
- Required audit actions include `auth.mfa_enroll_started`, `auth.mfa_activated`, `auth.mfa_challenge_failed`, `auth.mfa_recovery_used`, `auth.mfa_disabled`, `auth.mfa_reset`, `authz.denied`, `ratelimit.exceeded`, `response.unauthorized_denied`, and `evidence.download_denied`.
- UI permission gates remain advisory; tests must prove server denial even when UI controls are hidden or bypassed.
- Unauthenticated failures should be audited with source IP and stable code, subject to trusted-proxy validation.

## Test strategy

### Backend API and security tests

- Enumerate all implemented routes and assert expected permission dependency, denial code, unauthenticated status, and audit behavior.
- For each resource route group, test missing id, other-role id, valid id, revoked session, invalid permission, and malformed payload.
- Test admin user patch and MFA reset cannot escalate roles or bypass MFA.
- Test login/refresh/logout/session revoke/MFA lifecycle with role variants.
- Test rate-limit keys and `Retry-After` for login, ingestion, AI/quality, intel, and MFA; simulate Redis failure with a fake client.
- Test large-batch boundaries: ingestion `499/500/501` events, body at `2_000_000` and `2_000_001`, event at `100_000` and `100_001`, replay `4_999/5_000/5_001`, rules `50/51`, and hours `168/169`.
- Test malformed logs, timezone differences, and clock skew around `86_400` seconds using stored/fixture events.
- Test missing telemetry does not become clean coverage or a detection pass.
- Test model down, invalid AI output, quality-check unavailable, intel unavailable/invalid output, DB down simulation, and OpenSearch N/A recording.
- Test response approval replay, self-approval, self-execution, expired approval, concurrent execution, and unauthorized execution.
- Test evidence upload exact size cap, MIME/extension rejection, path traversal rejection, verify/custody, and download authorization.

### Frontend component tests

- MFA challenge/enrollment/recovery/disable states, validation errors, and rate-limit messages.
- Permission-filtered navigation and `RequirePermission` behavior.
- Global 401/403 handling and session clearing.
- Explicit untrusted labels for AI/intel/response output.
- Existing Phase 1–10 component suites remain green.

### Browser E2E tests

- Login success, unauthenticated redirect, MFA challenge success/failure, session restore, logout.
- Fixture ingestion -> live event -> telemetry health.
- Detection rule view/replay -> alert triage -> coverage/workbench.
- AI investigation success, invalid output, unavailable/model down, and quality-check result.
- Identity risk history, correlation graph, timeline, missing telemetry.
- Incident open/note/evidence attach/verify/custody/download/closure.
- Response request/approve/execute simulation and unauthorized attempt.
- Threat intel no-provider empty state and invalid/unavailable provider result.
- SOC Viewer or unauthorized role attempting write actions.

### OWASP evidence register

- `docs/PHASE_11_REPORT.md` records each applicable ASVS area and API Top 10 item as `pass`, `fail`, or `not applicable` with reason, command/test reference, residual risk, and owner/fix note.
- No control may be marked `pass` because it was disabled or bypassed.
- Any remaining failure must be listed with impact and a planned fix or accepted reason.

### Local verification commands proposed

Backend from `backend/`:

- `python -m ruff format --check app tests migrations`
- `python -m ruff check .`
- `node node_modules/pyright/index.js`
- `python -m alembic upgrade head`
- `python -m alembic current`
- `python -m alembic check`
- `python -m pytest -q`

Frontend from `frontend/`:

- `npm run format:check`
- `npm run lint`
- `npm run typecheck`
- `npm test`
- `npm run build`
- proposed `npm run test:e2e` after Playwright harness approval

No CI execution is claimed. All results must be local and recorded in the Phase 11 report.

## Acceptance criteria

- The OWASP-oriented checks in [THREAT_MODEL.md](THREAT_MODEL.md) are recorded in `docs/PHASE_11_REPORT.md` as pass, fail, or not applicable with a reason for every result.
- No failing security test is waived by turning a control off, disabling a route, or omitting the finding.
- Large-batch behavior has a stated limit, boundary tests around that limit, and a reported result.
- Known vulnerabilities that remain are listed with impact and a planned fix or an accepted reason.
- Optional MFA is implemented and locally verified: non-MFA users keep current login behavior; MFA users complete a challenge; recovery codes are single-use; admin reset requires `users.write`; no secret leaks to APIs, audit, or logs.
- Session administration is verified end to end and is not rebuilt.
- Every implemented route group has function-level authorization tests; resource routes have object-level tests appropriate to the single-organization model.
- Unauthorized 401/403 paths are audited with stable codes and no secret leakage.
- Redis-down, model-down, provider-failure, malformed-log, clock-skew, missing-telemetry, invalid-permission, and DB-down paths are verified locally or marked N/A with a precise reason. OpenSearch-down remains N/A unless a service is added outside this phase.
- Browser E2E flows listed above pass locally with seeded fixture data.
- Alembic head is `0011_phase11_security_hardening`; `alembic check` reports no drift.
- Frontend formatting, lint, typecheck, unit tests, E2E tests, and production build pass locally; the build warning must be addressed or explicitly accepted with a reason.
- No live provider, live telemetry/directory/Wazuh, live response, Redis/OpenSearch/Celery/Compose, CI verification, commit, push, deployment, or Phase 12 implementation is claimed.
- Phase 11 is not marked complete until a Phase 11 report exists and the roadmap status is updated from planning to complete only after verification.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| MFA changes login flow | Existing users locked out | Optional by default; preserve non-MFA response; recovery codes; admin reset; staged tests. |
| TOTP secret/recovery-code leakage | Account takeover | One-time enrollment display, hashed recovery codes, no audit/log bodies, strict schemas, permission checks. |
| Authorization matrix too broad | Missed route or flaky test | Generate inventory from router source; review manually; keep stable codes and dedicated denial audits. |
| Object-level checks imply multi-tenancy | False security claim | State single-organization scope; test resource existence/relationship/permission only. |
| Playwright dependency/browser binaries | New dependency and local setup burden | Approval required; dev-only dependency; local fixtures; no CI claim; document install limitation. |
| Redis/OpenSearch absence | Outage tests are simulated | Use fakes; mark OpenSearch N/A with reason; no live-service claims. |
| Rate-limit changes break clients | 429 behavior changes | Preserve `Retry-After`; add tests; optional headers only if approved. |
| Evidence upload streaming changes | File lifecycle regressions | Keep API shape; exact cap; cleanup on DB failure; verify custody/download tests. |
| Response concurrency fix changes errors | Clients see 409 instead of 503 | Define stable conflict code before implementation; test replay and concurrent execution. |
| Intel SSRF hardening blocks providers | Enrichment unavailable | Validate at config and request time; document allowed provider forms; fixture tests remain source of truth. |
| Bundle splitting changes behavior | Route regressions | Lazy-load only after E2E baseline; preserve route contracts; rerun full frontend suite. |
| Phase 12 scope creep | Unplanned deployment work | Keep Compose/CI/TLS/backup explicitly excluded; record handoff notes only. |

## Implementation sequence after approval

1. Obtain explicit approval and resolve PD-001 through PD-010 into accepted or rejected decisions; create implementation ADRs only after acceptance.
2. Build the Phase 11 route/permission/OWASP inventory and baseline report skeleton; do not record pass results yet.
3. Add migration `0011_phase11_security_hardening`, models, schemas, and MFA service.
4. Update auth/session flow for MFA challenge, recovery, disable, status, and admin reset.
5. Harden audited authorization, object checks, response concurrency, evidence bounds, rate-limiter atomicity, proxy trust, and intel SSRF validation.
6. Add backend authorization matrix, MFA, limits, failure-path, and large-batch tests; run backend checks.
7. Add frontend MFA UI, permission-aware navigation/guards, global auth handling, labeling fixes, and component tests.
8. Add Playwright-style E2E harness and flows after approval; run locally with seeded fixtures.
9. Perform dependency/container review notes from lockfiles and repository contents; list unresolved vulnerabilities and N/A items.
10. Create `docs/PHASE_11_REPORT.md`, update API/database/threat/decision documentation to reflect verified results, update README, and only then mark Phase 11 complete in the roadmap.
11. Do not start Phase 12; hand off deployment/CI/backup/TLS gaps explicitly.

## Dependencies and blockers

- Explicit owner approval is required before any implementation, dependency change, migration, E2E install, or ADR finalization.
- Local PostgreSQL test database must remain available for migration and API tests.
- Browser binaries for the proposed E2E runner may need local installation; if unavailable, record the exact blocker and do not claim E2E pass.
- Redis/OpenSearch/live model/live intel/live directory services are not available and must remain simulated or N/A.
- Proposed decisions on MFA secret storage, E2E runner, rate-limit headers, and object-level relationship rules must be resolved before implementation.
- No CI pipeline exists before Phase 12; all results are local.
- No live Wazuh, Windows endpoint, Sysmon, directory, provider, or response target is authorized.

## Documentation after implementation

Completed after approval and verification:

- `docs/PHASE_11_REPORT.md`
- `docs/DEVELOPMENT_ROADMAP.md` status changed from planning to complete only after verification
- `docs/DECISIONS.md` new ADRs from accepted PD decisions
- `docs/API_DESIGN.md` MFA/audited-denial route updates marked implemented only after tests
- `docs/DATABASE_DESIGN.md` migration `0011_phase11_security_hardening` and MFA tables
- `docs/THREAT_MODEL.md` OWASP pass/fail/N-A results and updated residual risks
- `README.md` Phase 11 capability/verification section and document index

## Planning task record

The planning task created `docs/PHASE_11_PLAN.md` and initially updated `docs/DEVELOPMENT_ROADMAP.md` with a planning-prepared status and link only.

After explicit approval, implementation added the Phase 11 migration, MFA backend/frontend code, authorization hardening, security tests, Playwright E2E harness, and verification documentation. No container, CI, deployment file, commit, push, or Phase 12 work was added. Actual results are in [PHASE_11_REPORT.md](PHASE_11_REPORT.md).
