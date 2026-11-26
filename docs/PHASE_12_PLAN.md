# Phase 12 plan — Docker, CI/CD, deployment, and documentation

**Status:** Approved and implemented; locally verified on 26 November 2026. See [PHASE_12_REPORT.md](PHASE_12_REPORT.md). PD-001 was applied: no worker or OpenSearch component was invented. No commit, push, tag, or public deployment was performed.

## Purpose

Phase 12 is the next logical phase after completed Phase 11. It must turn the implemented Phase 1–11 system into a documented, repeatable local/private deployment with CI that runs the same checks used locally. It is an infrastructure and evidence phase, not a new analyst-feature phase.

This plan was prepared from [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md), the Phase 1–11 reports, [PROJECT_MASTER_PROMPT.md](../PROJECT_MASTER_PROMPT.md), [ARCHITECTURE.md](ARCHITECTURE.md), [API_DESIGN.md](API_DESIGN.md), [DATABASE_DESIGN.md](DATABASE_DESIGN.md), [THREAT_MODEL.md](THREAT_MODEL.md), [DECISIONS.md](DECISIONS.md), [README.md](../README.md), and direct inspection of the current backend, frontend, configuration, and repository artifacts.

## Verified baseline

### Completed before Phase 11 planning

- Phase 11 is complete and locally verified. Evidence is in [PHASE_11_REPORT.md](PHASE_11_REPORT.md).
- Backend verification recorded: `249 passed, 1 warning in 209.40s`, formatting/lint/Pyright clean, Alembic head `0011_phase11_security_hardening`, and `alembic check` with no drift.
- Frontend verification recorded: `77` unit tests in `30` files, `21` Playwright E2E tests, formatting/lint/typecheck/build clean, and `npm audit` with zero high vulnerabilities.
- Live integrations, live telemetry, live response, Redis service, OpenSearch, Celery, Compose, CI, TLS, backup/restore, commit, push, and deployment were not implemented or claimed.

### Current source facts

- `backend/app/main.py:31-65` builds the FastAPI app, conditionally enables docs, adds security/request-ID/trusted-host/CORS middleware, registers error handlers, and includes the router.
- `backend/app/api/v1/router.py:29-57` contains the implemented API router set under `/api/v1`; there is no worker or OpenSearch route/component.
- `backend/app/core/config.py:264-326` validates production settings. Production forbids wildcard CORS, requires `AUTH_COOKIE_SECURE=true` and `INGESTION_SHARED_SECRET`, and forbids `WAZUH_INTEGRATION_MODE=fixture` and `DIRECTORY_INTEGRATION_MODE=fixture`.
- `backend/app/services/integrations/wazuh.py:92-110` and `backend/app/services/integrations/directory.py:47-62` make live adapters fail closed with HTTP 501 `integrations.live_unverified`.
- `backend/app/services/telemetry.py:26-30` explicitly states that OpenSearch is not deployed and search is served from PostgreSQL.
- `backend/app/api/v1/health.py:19-31` readiness checks PostgreSQL and Redis when Redis is enabled.
- `backend/app/core/rate_limit.py` supports memory or Redis rate limiting; Phase 11 made the Redis path atomic and fail-closed.
- `frontend/src/config.ts:1-10` uses `VITE_API_BASE_URL`, a 10-second default timeout fallback, `X-CSRF-Token`, and `kerbsentra_csrf`.
- `frontend/vite.config.ts:16-25` provides a dev-only `/api` proxy to `http://127.0.0.1:8000` by default.
- `frontend/playwright.config.ts:20-25` builds and previews the app at `http://127.0.0.1:4173` for local mocked E2E.
- No `Dockerfile`, Compose file, `.github/workflows` artifact, `infrastructure/` tree, `scripts/` tree, TLS material, backup/restore guide, or operator deployment guide exists.
- `.gitignore` ignores `.env`, `.env.*` except `.env.example`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `secrets/`, `frontend/dist/`, Playwright output, logs, and `backend/var/`.

## Roadmap conflict and required decision

The roadmap Phase 12 build list asks for “Compose for the API, worker, PostgreSQL, Redis, and OpenSearch on private ports.” The implemented system has no worker/Celery component and no OpenSearch-backed component. Phase 11 explicitly recorded OpenSearch-down as N/A because no OpenSearch component exists.

**Proposed decision PD-001:** Phase 12 must not invent a worker or OpenSearch service. Compose will include only services that the current application actually uses: API, PostgreSQL, Redis, and the built frontend/static origin, plus an optional TLS-terminating reverse proxy if needed for the documented topology. Worker and OpenSearch must be recorded as N/A/unimplemented and require either a roadmap amendment or a separate future feature phase. Explicit owner approval is required before implementation.

Without PD-001 approval, implementation must not proceed as if a worker or OpenSearch deployment claim were true.

## Scope

### In scope after explicit approval

- Add backend containerization using pinned Python 3.12 tooling and the existing `uv.lock`.
- Add frontend containerization or a documented static build artifact served behind the same documented origin.
- Add a Compose topology with PostgreSQL, Redis, API, frontend/static origin, and optional reverse proxy.
- Bind any published host ports to loopback/private interfaces only; do not publish PostgreSQL, Redis, OpenSearch, or ingestion to a public interface.
- Enable Redis-backed rate limiting in the local/private Compose profile so the Phase 11 `RV-001` shared-state residual can be exercised rather than claimed.
- Add Alembic upgrade instructions using the existing head; no new schema migration is planned.
- Add TLS/deployment instructions for a shared private VM or managed infrastructure with TLS at the proxy/edge.
- Add CI workflows for backend and frontend checks, dependency auditing, and Compose configuration/build validation.
- Add a backup and restore procedure for PostgreSQL with one recorded restore test only if a disposable lab database is available.
- Add operator deployment documentation that matches commands that actually work.
- Add a Phase 12 report after implementation with real outputs and remaining untested items.
- Update [README.md](../README.md), [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md), [ARCHITECTURE.md](ARCHITECTURE.md), [THREAT_MODEL.md](THREAT_MODEL.md), [DATABASE_DESIGN.md](DATABASE_DESIGN.md), and [DECISIONS.md](DECISIONS.md) only to reflect verified Phase 12 results.

### Out of scope

- No analyst feature work or new product module.
- No live Wazuh, live directory, live telemetry, live threat-intelligence provider, live response, or Ollama verification.
- No Celery/worker or OpenSearch implementation; no claim that either is deployed or tested.
- No application database schema migration.
- No changes to detection semantics, risk scoring, AI output contracts, response simulation rules, MFA behavior, or authorization rules except where a deployment smoke test proves a concrete configuration defect.
- No hardcoded passwords, tokens, keys, certificates, or private hosts.
- No public internet deployment, production cutover, commit, push, tag, or Phase 13 work.
- No statement that the platform is fully secure or free of bugs.

## Proposed deployment architecture

### Local/private Compose profile

- `postgres`: private network only; no public host port. Persistent named volume.
- `redis`: private network only; no public host port. Used by API readiness and rate limiting.
- `api`: FastAPI via Uvicorn, non-root container, environment-based configuration, application database URL pointing to the Compose PostgreSQL service, Redis enabled with `RATE_LIMIT_BACKEND=redis`.
- `web`: built frontend served as static assets behind the documented origin; no runtime environment secrets embedded in the image.
- `proxy` optional: TLS-terminating reverse proxy using externally supplied certificates or managed-edge instructions; it is the only component allowed to present the public frontend/API origin.
- `alembic upgrade head` runs as a documented one-shot command or job before the API is declared ready.
- Evidence storage remains outside the web root via `EVIDENCE_STORAGE_DIR` and a persistent private volume.

### Shared/production profile

- Keep PostgreSQL, Redis, and ingestion on private networks.
- Use TLS at the reverse proxy or managed edge.
- Set `APP_ENV=production`, `AUTH_COOKIE_SECURE=true`, explicit `CORS_ORIGINS`, explicit `TRUSTED_HOSTS`, and `API_DOCS_ENABLED=false` unless a documented private-access exception exists.
- Because live adapters return 501, use `WAZUH_INTEGRATION_MODE=disabled` and `DIRECTORY_INTEGRATION_MODE=disabled` until real connectors are implemented and verified. Do not use fixture mode in production because configuration forbids it.
- Keep Ollama, model providers, telemetry sources, and Windows lab services private or disabled.
- Do not publish collector ingestion directly to the public internet.

### Frontend/API origin

The deployment guide must choose one documented origin strategy and make the build match it:

1. Same-origin `/api` through the TLS proxy: frontend build uses the default empty `VITE_API_BASE_URL`.
2. Explicit API origin: frontend build sets `VITE_API_BASE_URL` to the documented HTTPS origin and backend `CORS_ORIGINS` allows only that origin.

The current Vite proxy is dev-only and must not be described as the deployed origin.

## Proposed files to create or modify after approval

### New deployment files

- `backend/Dockerfile`
- `backend/.dockerignore`
- `backend/docker-entrypoint.sh` only if a non-root migration/startup wrapper is needed
- `frontend/Dockerfile`
- `frontend/.dockerignore`
- `docker-compose.yml` or `compose.yml`
- `docs/DEPLOYMENT.md`
- `docs/BACKUP_RESTORE.md`
- `.github/workflows/backend.yml`
- `.github/workflows/frontend.yml`
- `.github/workflows/containers.yml`
- `docs/PHASE_12_REPORT.md` after verification

### Existing files likely to modify

- `.env.example`: add Compose-specific names, private-origin settings, production-safe defaults, and no secret values.
- `backend/pyproject.toml` and `backend/uv.lock`: only if a pinned Python audit tool is added.
- `backend/package.json` and `backend/package-lock.json`: only if CI typecheck tooling needs a pinned runner adjustment.
- `README.md`: Phase 12 capability/verification summary, document index, and explicit non-claims.
- `docs/ARCHITECTURE.md`: Phase 12 deployment architecture and operational limits.
- `docs/THREAT_MODEL.md`: deployment residual risks and Phase 12 evidence status.
- `docs/DATABASE_DESIGN.md`: backup/restore and role-separation status if verified.
- `docs/DECISIONS.md`: new ADRs for Compose topology, CI commands, worker/OpenSearch conflict disposition, and backup procedure.
- `docs/DEVELOPMENT_ROADMAP.md`: Phase 12 status only after implementation and verification.

No application source file should change unless a deployment smoke test proves a concrete defect and the change is documented in the Phase 12 report.

## Configuration and security decisions

- Secrets are supplied by environment variables or mounted secret files; no secrets are committed.
- CI uses short-lived generated values for database, Redis, JWT, and collector secrets; these values are test-only and never documented as production values.
- Production images must not include `.env`, lab captures, evidence, certificates, private keys, or local databases.
- Containers run as non-root where practical.
- Compose healthchecks should use `/health` and `/ready` only; readiness requires PostgreSQL and Redis when Redis is enabled.
- `TRUST_PROXY_HEADERS=true` is allowed only behind a trusted proxy that overwrites forwarded headers.
- Keep `DIRECTORY_READ_ONLY=true` and `RESPONSE_MODE=simulation`.
- Keep API docs disabled in shared/production profiles unless explicitly approved for a private network.
- Audit append-only remains application-level unless separate database roles and backup protection are actually verified and documented.

## CI plan

### Backend workflow

Run from `backend/` with Python 3.12, `uv`, PostgreSQL service container, Node for the pinned Pyright runner, and test-only environment values:

```text
uv sync --extra dev
python -m ruff format --check app tests migrations
python -m ruff check .
npm ci
npm run typecheck
python -m alembic upgrade head
python -m alembic current
python -m alembic check
python -m pytest -q
python -m pip_audit
```

`pip-audit` must be pinned and added to `uv.lock` before CI claims a clean Python dependency scan. If it cannot be installed or run in CI, record the gap instead of weakening the gate.

### Frontend workflow

Run from `frontend/` with the pinned Node/npm toolchain:

```text
npm ci
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
npm audit --audit-level=high
npm audit --omit=dev --audit-level=high
npx playwright install --with-deps chromium
npx playwright test --reporter=dot
```

The Playwright suite remains local/mocked; CI success does not prove live backend or integration behavior.

### Container workflow

Run:

```text
docker compose config
docker compose build
```

Container vulnerability scanning may be added only with a pinned scanner and documented result. If no scanner is available, the Phase 12 report must state that container scanning is untested.

## Backup and restore plan

- Document PostgreSQL logical backup with `pg_dump` and restore into a disposable database with `pg_restore` or equivalent.
- Use environment-provided credentials; do not put DSNs with passwords in docs, Compose, or CI logs.
- Store backups separately from the database host and restrict access.
- Run one restore test only if a disposable lab database is available; otherwise record it as untested.
- Evidence files under `backend/var/` need a separate filesystem/volume backup procedure because `pg_dump` does not include them.
- Do not describe backups as tamper-proof against privileged operators.

## Acceptance criteria

Phase 12 implementation is complete only when all of the following are true:

- `docker compose config` passes and the Compose file contains no public PostgreSQL, Redis, or ingestion publication.
- A clean environment can start the documented services with documented commands.
- Existing migrations apply from the documented command and Alembic reports head `0011_phase11_security_hardening` with no drift.
- `/api/v1/health` and `/api/v1/ready` pass through the documented API origin with PostgreSQL and Redis reachable.
- The built frontend loads through the documented origin and reaches the API without a dev-only proxy.
- The CI workflows run the same format, lint, typecheck, unit/integration, E2E, migration, and audit commands listed in this plan.
- Backend and frontend checks pass with real outputs recorded in a Phase 12 report.
- A documented administrative bootstrap/login smoke test succeeds without hardcoded credentials.
- The backup procedure is documented; a restore test is recorded if a disposable lab database is available, otherwise explicitly listed as untested.
- The final acceptance matrix below is checked item by item.
- README does not claim the platform is fully secure, fully compliant, publicly deployed, or live-integrated.
- No commit, push, tag, deployment, Phase 13 work, worker, or OpenSearch implementation is performed.

## Final product acceptance matrix

The final acceptance list is from [PROJECT_MASTER_PROMPT.md](../PROJECT_MASTER_PROMPT.md) §14. The Phase 12 result column must be filled only from verified evidence.

| Final acceptance item | Phase 12 disposition |
| --- | --- |
| Start using documented commands | To verify with clean-environment Compose smoke test. |
| Apply migrations | To verify with existing Alembic head and no drift. |
| Connect frontend and backend | To verify through documented origin; dev proxy must not be used. |
| Authenticate and authorize users | Covered by Phase 11 tests; Phase 12 smoke test must exercise at least login and an authorized route. |
| Ingest real authorized lab telemetry | Untested; no authorized live lab is available. Document the procedure and keep the limitation visible. |
| Normalize events | Covered by local fixture tests; real lab normalization remains untested. |
| Generate reproducible detections | Covered by Phase 5/11 local evidence; no live telemetry claim. |
| Trace alerts to source evidence | Covered by Phase 5/9 local evidence. |
| Reconstruct supported attack timelines | Covered by Phase 7 local evidence; no proven attack-chain claim. |
| Operate without AI | Covered by Phase 8–11 local evidence; AI remains optional and disabled by default. |
| Reject unauthorized response actions | Covered by Phase 9/11 local evidence; response remains simulation-only. |
| Preserve auditable investigation history | Covered locally; database role and backup tamper resistance remain deployment residuals unless separately verified. |
| Pass automated tests | To verify with the exact CI/local commands in this plan. |
| Pass documented deployment smoke tests | To verify with Compose origin, health/readiness, migration, and login smoke checks. |
| Document untested functionality, vulnerabilities, limitations, and risks | Required in the Phase 12 report and README; no item may be silently marked complete. |

## Risks and mitigations

| ID | Risk | Mitigation |
| --- | --- | --- |
| PR-001 | Worker/OpenSearch roadmap conflict | Apply PD-001; record N/A; require owner approval before any scope change. |
| PR-002 | Production config forbids fixture integrations while live adapters return 501 | Use disabled integration modes for production profiles; keep fixture smoke local-only; document live connectors as unimplemented. |
| PR-003 | Redis-backed rate limiting changes deployment behavior | Exercise readiness and rate-limit smoke tests with Redis enabled; fail closed on Redis outage. |
| PR-004 | Backup restore may be unavailable | Record an untested item instead of claiming backup success. |
| PR-005 | CI runner differences may break Playwright or Pyright | Pin tooling, install browser dependencies, and keep failures visible. |
| PR-006 | Python dependency scanning was unavailable in Phase 11 | Add a pinned `pip-audit` gate or report the gap; do not weaken audit level. |
| PR-007 | Compose could accidentally expose private data services | Validate `docker compose config`, bind published ports to loopback/private interfaces, and document network boundaries. |
| PR-008 | Static frontend build could point at the dev proxy or wrong origin | Document one origin strategy and verify browser/API smoke through it. |
| PR-009 | Secret leakage through images or docs | Use `.dockerignore`, `.gitignore`, env injection, and no committed secrets. |
| PR-010 | Deployment success could be mistaken for production readiness | State local/private evidence only; keep live integrations, public deployment, and independent assessment untested. |

## Implementation checklist after approval

1. Obtain explicit approval for this plan and PD-001.
2. Re-read the roadmap, Phase 11 report, threat model residuals, ADRs, and source files immediately before implementation.
3. Add backend and frontend container files with pinned toolchains and no embedded secrets.
4. Add Compose services using only implemented components; keep data services private.
5. Add startup/migration instructions and health/readiness smoke steps.
6. Add CI workflows for backend, frontend, dependency audits, and Compose validation.
7. Add deployment, TLS, and backup/restore documentation with explicit private-network boundaries.
8. Run all local and Compose verification commands; record real outputs.
9. Add `docs/PHASE_12_REPORT.md` with acceptance matrix results, risks, residual vulnerabilities, and untested items.
10. Update README, architecture, threat model, database design, decisions, and roadmap status only to match verified results.
11. Review final changed files and stop; do not commit, push, deploy, or start Phase 13.
