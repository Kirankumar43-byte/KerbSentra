# Development roadmap

Work proceeds in order. A phase starts only after the previous phase's mandatory acceptance checks have actually passed, and, for Phase 2, only after explicit approval. Each phase begins by re-reading the repository and this roadmap.

No phase is complete because its section exists in this file.

## Phase workflow

Before coding:

1. Review the repository.
2. Identify dependencies.
3. Review the architecture and the decisions that apply.
4. List files to create or change.
5. Write down the security impact.
6. Restate the acceptance checks for the slice being built.

During coding:

1. One feature at a time.
2. Keep the backend contexts separated.
3. Use typed models at the boundary.
4. Validate input on the server.
5. Connect the UI only to a real API.
6. Add tests for the behavior, including the failure case that would hide a security bug.
7. Update the decision record if the design changes.

After coding:

1. Run the formatter.
2. Run the linter.
3. Run the type checker.
4. Run unit tests.
5. Run integration tests that the phase requires.
6. Review the threat-model rows for that phase.
7. Fix failures. Do not skip or disable a failing security check.
8. Report the commands and the real results.

## Phase 1 — Repository inspection, architecture, and engineering plan

**Goal:** Inspect the workspace and write the plan. Do not build the application.

**Acceptance:**

- Existing workspace contents were inspected and the findings are in the README.
- Installed tool versions and the dependency compatibility review are documented.
- Architecture, module boundaries, and configuration rules are documented.
- Database entities, relationships, ownership, indexes, and retention are defined.
- API endpoints are planned and marked unimplemented.
- Threats and mitigations are documented, including residual risk.
- The folder structure is proposed without empty product modules.
- Phases 1 through 12 each have acceptance checks.
- Secret handling is defined, and `.env.example` contains no secrets.
- Documentation does not claim a working product.
- The documents agree on product name, data classes, response mode, and what Phase 2 will migrate.
- No test suite exists, so no test is reported as passed.

## Phase 2 — Backend foundation, PostgreSQL, migrations, and authentication

**Goal:** A runnable API that authenticates operators and enforces the first permissions. No telemetry and no frontend product.

**Build:**

- `backend/` project, pinned dependencies, and a lockfile.
- Settings, structured logging, and request ids.
- SQLAlchemy 2 async session and Alembic.
- First migration limited to `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `sessions`, and `audit_logs`.
- Login, refresh, logout, and current-operator endpoints.
- Argon2id passwords, short-lived access tokens, rotating refresh tokens, reuse detection.
- Permission dependency used by at least one admin read and one forbidden call.
- Rate limiting on login.
- Security headers and an explicit CORS list.
- Tests for login success and failure, refresh rotation, refresh reuse, disabled user, and a caller without permission.

**Acceptance:**

- `alembic upgrade head` works against a clean PostgreSQL database.
- The four authentication routes behave as [API_DESIGN.md](API_DESIGN.md) describes.
- A revoked or reused refresh token cannot obtain an access token.
- A user without the permission receives 403 on a protected route.
- Secrets are read from the environment. The test suite does not print them.
- Formatter, linter, type checker, and tests have been run, and failures are fixed or explicitly recorded as blocking.
- README says what can and cannot be called.

**Does not include:** event tables, React, detection, Ollama, Docker Compose for the full platform, or a public deployment.

**Status:** Complete and verified on 25 November 2026. See [PHASE_2_REPORT.md](PHASE_2_REPORT.md). PostgreSQL 17 migrations passed upgrade, downgrade, and re-upgrade; 27 tests passed; Ruff and strict Pyright passed; a real Uvicorn process returned HTTP 200 from `/api/v1/health` and `/api/v1/ready`.

## Phase 3 — Frontend design system, navigation, and dashboard

**Goal:** A SOC shell whose visible navigation matches working screens.

**Build:**

- Vite, React, TypeScript, Tailwind, and shadcn/ui, pinned from the verified template versions.
- Login, session refresh, and logout against the Phase 2 API.
- Overview route that calls `GET /api/v1/overview` once that endpoint exists, or an empty state if the endpoint is not part of this phase.
- Shared table, severity, empty, loading, and error components.
- Component tests for the login form and an API error state.
- Accessibility checks for the login and shell.

**Acceptance:**

- An operator can log in and reach only routes that render real data or an explicit empty state.
- No destination from the 16-item navigation is shown unless its screen works.
- No counter is hardcoded.
- Failed login and API failure are visible and do not dump tokens.
- Frontend lint, typecheck, and Vitest results are reported.

The overview endpoint may be added in this phase only as counts of real tables that already exist, which at this point are operators, sessions, and audit events. It must not invent incident or alert numbers.

**Status:** Complete and verified on 25 November 2026. See [PHASE_3_REPORT.md](PHASE_3_REPORT.md). No `/api/v1/overview` endpoint was added; the overview screen derives counts from the existing operators, sessions, and audit APIs. Frontend lint, typecheck, formatting, Vitest, and production build passed. Only implemented destinations appear in navigation.

## Phase 4 — Secure event ingestion, normalization, and Wazuh integration

**Goal:** Authenticated intake that stores raw and normalized events and degrades clearly when search is down.

**Build:**

- Migration for sources, raw events, normalized events, and telemetry health.
- Collector authentication and idempotent batch intake.
- Normalizers for a documented subset of Windows Security events and a documented Wazuh alert shape.
- Deduplication tests, malformed payload tests, timezone tests, and clock-skew fields.
- Event list and raw-event trace API.
- PostgreSQL-backed search with OpenSearch reported as disabled because no search deployment exists. See ADR-025.

**Acceptance:**

- A duplicate batch does not create a second normalized event.
- A malformed event is retained as malformed and does not enter detection.
- Every normalized event points at one raw event.
- Data class is required and returned.
- Wazuh support is limited to the documented alert fields, and the documentation says so.
- Integration tests cover collector auth failure and payload replay.

**Status:** Complete and verified on 25 November 2026. See [PHASE_4_REPORT.md](PHASE_4_REPORT.md). The API, database, and frontend use PostgreSQL-backed search with explicit search-disabled health; no OpenSearch service was added. Wazuh support is fixture-only and is reported as `IMPLEMENTED BUT NOT LIVE-INTEGRATION TESTED`. Backend checks passed with 42 tests, Alembic head `0003_constraint_alignment`, and no drift; frontend checks passed with 13 tests and a production build. Phase 5 was not started.

## Phase 5 — Detection engine and Sigma integration

**Goal:** Deterministic, replayable detections with fixtures.

**Build:**

- Rule, version, test, alert, alert-evidence, and evaluation tables.
- A native rule runner for the rule families in the engineering prompt, each with required sources.
- Positive and negative synthetic fixtures.
- Sigma import limited to a documented subset, with validation errors for unsupported constructs.
- Replay over stored normalized events.

**Acceptance:**

- Each shipped rule has an id, severity, window, thresholds, ATT&CK mapping, false-positive notes, and both fixture outcomes.
- Fixtures pass in CI.
- Missing telemetry produces `not_evaluable`, not an alert and not a healthy result.
- Every alert used in tests links to source events.
- The runner does not call a model.

**Status:** Complete and verified on 25 November 2026. See [PHASE_5_REPORT.md](PHASE_5_REPORT.md). Deterministic rule evaluation, bounded replay, alerts with normalized-event evidence, narrowly scoped Sigma import, RBAC, and API-backed Detection Rules/Alerts/Coverage screens are implemented. Fixtures pass locally in pytest; no CI pipeline exists before Phase 12, so CI execution is not claimed. No model, response, Phase 6, or Phase 7 functionality was added.

## Phase 6 — Windows Server, Active Directory, and Sysmon lab integration

**Goal:** Connect an authorized lab, or document why the lab is not connected and keep the feature behind that limitation.

**Build:**

- Lab notes for Windows event forwarding, Sysmon, and directory read scope.
- Identity and asset sync for the lab directory.
- Sysmon normalization for the event IDs the detections require.
- A lab authorization record before any decoy is registered.
- No production directory writes.

**Acceptance:**

- Either a documented lab ingest produces `lab_live` events, or the phase records the exact blocker and does not mark the integration complete.
- Directory credentials are secret references.
- Decoy registration fails without a current lab authorization.
- Synthetic fixtures remain usable when the lab is offline.

**Status:** Complete as the documented blocker path on 25 November 2026. See [PHASE_6_REPORT.md](PHASE_6_REPORT.md). No authorized lab, Wazuh manager/indexer, Windows event forwarder, Sysmon collector, or directory service was available, so live integration is not claimed. Migration `0006_phase6_integrations`, lab authorization gate, fixture adapters, inventory APIs, integration status APIs, and API-backed frontend screens are implemented and locally verified. Decoy registration remains unimplemented and out of scope. No Phase 7 functionality was added.

## Phase 7 — Identity intelligence, attack graphs, and correlation

**Goal:** Answer the identity questions from stored lab or fixture data.

**Build:**

- Membership history, dormant-account query, privilege-change view.
- Timeline assembly with source event ids.
- Graph API with `observed` and `inferred` edges.
- A first statistical baseline with method name and sample size, stored separately from deterministic alerts.

**Acceptance:**

- A timeline entry without a source is rejected by the test suite.
- The graph fixture includes both edge types and has no exploitable flag.
- Baseline output is labeled statistical.
- Identity screens use the API. They do not ship with a fixed inventory.

**Status:** Complete and verified locally on 25 November 2026. See [PHASE_7_REPORT.md](PHASE_7_REPORT.md). Deterministic identity intelligence is complete through versioned risk snapshots and explanations, observed/inferred correlations and a read-only graph, a source-event-backed investigation timeline, statistical behavior anomalies kept separate from alerts, evidence-backed privilege exposure, and six API-backed frontend pages/routes. AI investigation, incidents, response, live telemetry, OpenSearch indexing, and deployment Compose files remained out of scope in Phase 7 and are not claimed for that phase.

## Phase 8 — AI investigation assistant and Ollama integration

**Goal:** Optional structured investigations that fail safely.

**Build:**

- Provider interface, Ollama adapter, and model configuration.
- Context builder with an allowlist of fields.
- Pydantic validation of the required JSON fields.
- Investigation run persistence.
- Tests for invalid JSON, unavailable provider, and a detection run while AI is disabled.

**Acceptance:**

- A validated response contains only the schema fields.
- Evidence references that are not known ids are rejected.
- Disabling Ollama does not change alert generation.
- No AI path calls response execution.
- The UI marks the output as model-generated.

**Status:** Complete and verified locally on 26 November 2026. See [PHASE_8_REPORT.md](PHASE_8_REPORT.md) and [AI_INVESTIGATION.md](AI_INVESTIGATION.md). Subject-scoped AI investigations are implemented with a private Ollama adapter, allowlisted context, strict output validation, persisted run history, permissions, rate limiting, audit records, and a model-generated UI workspace. AI is disabled by default and deterministic detection is unchanged when it is off. Incidents and response execution were out of scope in Phase 8; live model verification, live telemetry, OpenSearch indexing, and deployment Compose files also remain unclaimed.

## Phase 9 — Incident management, evidence, and controlled response

**Goal:** Cases and simulation-only response with a second-person approval.

**Build:**

- Incidents, notes, evidence, custody, playbooks, approvals, and executions.
- Status transition rules.
- Evidence SHA-256 on collect and verify.
- Simulation executors for account disable, account lock, IP block, and session revocation.
- Tests that an unauthorized caller, a self-approval, and a live playbook are rejected.

**Acceptance:**

- An incident can be opened, noted, evidenced, and closed through the API.
- Simulation results say they did not change a directory.
- Live execution is unreachable while response mode is `simulation`.
- Rejected response attempts are audited.
- Upload size and type limits are tested.

**Status:** Complete and verified locally on 26 November 2026. See [PHASE_9_REPORT.md](PHASE_9_REPORT.md). Migration `0009_phase9_incidents_evidence_response` (revision `0009_phase9_incidents_response`, down revision `0008_phase8_ai_investigations`) adds incidents, evidence and custody, playbooks, approvals, executions, and a nullable `investigation_runs.incident_id`; the local DB was at Alembic head and `alembic check` reported no new upgrade operations. Incidents, evidence, and simulation-only response with second-person approval are implemented and API/UI-backed; backend checks reported 158 passed and frontend checks reported 44 tests passed, with formatting, lint, typecheck, and build clean. No live response, live telemetry/directory/Wazuh integration, OpenSearch/Redis/Celery/Compose claims, CI verification, commit/push/deploy, or Phase 11 work was added.

## Phase 10 — Threat intelligence, analytics, and detection workbench

**Goal:** Enrichment, coverage, risk explanation, and the remaining analyst aids that have real inputs.

**Build:**

- Provider-backed enrichment with expiry.
- Coverage report from rules, fixtures, and telemetry health.
- Explainable identity risk history.
- False-positive feedback that does not silently edit a rule.
- Telemetry gap view.
- Investigation quality checks that only recommend further work.

**Acceptance:**

- With no provider configured, enrichment returns an empty result and creates no indicator reputation.
- Coverage categories match the database design and are reproducible from fixtures.
- Risk history shows factors and a method version.
- The quality assistant test includes a case with missing evidence and checks that the assistant does not invent an event.

**Status:** Complete and verified locally on 26 November 2026. See [PHASE_10_PLAN.md](PHASE_10_PLAN.md) and [PHASE_10_REPORT.md](PHASE_10_REPORT.md). Migration `0010_phase10_workbench` (down revision `0009_phase9_incidents_response`) adds no-provider-first threat-intelligence records, detection feedback reviews, and investigation quality reviews; the local DB is at Alembic head and `alembic check` reported no new upgrade operations. Provider-backed enrichment, derived coverage categories, workbench joins, risk-history explanation, feedback review without rule mutation, and deterministic quality checks are implemented and API/UI-backed; backend checks reported 170 passed and frontend checks reported 53 tests passed, with formatting, lint, typecheck, and build clean. No live threat-intelligence provider call, live telemetry/directory/Wazuh integration, OpenSearch/Redis/Celery/Compose claims, CI verification, commit/push/deploy, or Phase 11 work was added.

## Phase 11 — Security hardening and full QA

**Goal:** Exercise the security requirements against the built system.

**Build:**

- Optional MFA.
- Session administration UI.
- Dependency and container review notes.
- API tests for object-level and function-level authorization on every route group.
- End-to-end tests for login, ingestion, alert, investigation, evidence, AI failure, incident closure, and unauthorized response.
- Failure tests for malformed logs, timezone differences, clock skew, missing telemetry, invalid permissions, model down, Redis down, OpenSearch down, and database down.

**Acceptance:**

- The OWASP-oriented checks in the threat model have results recorded as pass, fail, or not applicable, with the reason.
- No failing security test is waived by turning the control off.
- Large-batch behavior has a stated limit and a test around that limit.
- Known vulnerabilities that remain are listed with impact and a planned fix or an accepted reason.

**Status:** Complete and verified locally on 26 November 2026. See [PHASE_11_PLAN.md](PHASE_11_PLAN.md) and [PHASE_11_REPORT.md](PHASE_11_REPORT.md). Migration `0011_phase11_security_hardening` (down revision `0010_phase10_workbench`) adds optional TOTP MFA and audit/actor-type hardening; the local DB is at Alembic head and `alembic check` reported no new upgrade operations. Authorization matrix, MFA, failure-path, configured-limit, frontend, and 21 local browser E2E tests passed; backend checks reported 249 passed and frontend checks reported 77 unit tests plus 21 E2E tests. No live integration, Compose/CI, commit/push/deploy, or Phase 12 work was added.

## Phase 12 — Docker, CI/CD, deployment, and documentation

**Goal:** A documented way to start the lab stack and a pipeline that runs the tests.

**Build:**

- Compose for the implemented API, PostgreSQL, Redis, static frontend origin, and optional TLS proxy on private/loopback ports; worker and OpenSearch are N/A under PD-001.
- TLS instructions for the shared deployment.
- GitHub Actions for backend and frontend checks.
- Backup and restore procedure, plus one recorded restore test if a lab database is available.
- Operator documentation that matches the commands that actually work.

**Acceptance:**

- A clean environment can start with the documented commands and apply migrations.
- Frontend and API talk over the documented origin.
- Data services are not published to a public interface in the Compose file.
- CI runs the same test commands the roadmap requires.
- The final acceptance list in the engineering prompt is checked item by item. Untested items stay listed as untested.
- The README does not say the platform is fully secure.

**Status:** Complete and verified locally on 26 November 2026. See [PHASE_12_PLAN.md](PHASE_12_PLAN.md) and [PHASE_12_REPORT.md](PHASE_12_REPORT.md). Approved PD-001 was applied: Compose contains only implemented components and records worker/OpenSearch as N/A. Container images, private/loopback Compose topology, CI workflows, deployment/backup docs, and artifact tests were added; backend, frontend, Compose config/build, smoke/restore checks passed locally. TLS proxy with operator certificates, hosted CI, container scanning, live integrations, public deployment, commit, push, and Phase 13 remain untested or out of scope.

## Phase 13 — Complete enterprise SOC theme system

**Goal:** Finish the global dark/light theme system and apply a consistent, responsive, accessible UI pass without changing backend contracts.

**Build:**

- Complete `ThemeModeProvider`, the accessibility-labelled `ThemeToggle`, pre-paint theme bootstrap, and shared semantic design tokens.
- Replace remaining theme-incompatible colors and arbitrary shadows with tokens; align `theme-color` metadata with the active canvas token.
- Upgrade shared primitives, public pages, login, console shell, dashboard, and animation/loading states while preserving every registered route.
- Keep demo data frontend-only, clearly labeled, and safely switchable.
- Add theme, reduced-motion, responsive-navigation, and demo-mode tests.

**Acceptance:**

- Theme persists across refresh and navigation with no wrong-theme flash.
- All registered routes and shared primitives flip together; reduced-motion is honored.
- Formatting, lint, type checking, unit tests, E2E tests, production build, and audits pass locally.
- Browser verification covers desktop, tablet, mobile, theme switching, demo labeling, and critical console flows.

**Status:** Complete and verified locally on 28 November 2026. See [PHASE_13_REPORT.md](PHASE_13_REPORT.md) and [THEME_SYSTEM.md](THEME_SYSTEM.md). Backend, migrations, API contracts, RBAC rules, detection logic, live integrations, hosted CI, public deployment, visual regression baselines, and independent accessibility audit remain out of scope.

## Suggested Phase 2 starting instructions

When Phase 2 is approved, do this and nothing from later phases:

1. Re-read `docs/DECISIONS.md`, `docs/DATABASE_DESIGN.md`, `docs/API_DESIGN.md`, and `docs/THREAT_MODEL.md`.
2. Confirm Python 3.12.0 can import the chosen FastAPI, SQLAlchemy 2.0, Alembic, and Celery pins. Record the exact pins in the lockfile and, if Celery 5.7 does not import, choose a release that does and note it in `docs/DECISIONS.md`.
3. Create `backend/` with a package layout, `pyproject.toml`, and a lockfile.
4. Add settings and logging before routes.
5. Add the Phase 2 migration only.
6. Implement authentication and the first authorization tests.
7. Run format, lint, type check, and pytest. Report the output.
8. Stop. Do not start the frontend, ingestion, or detection in the same change.
