# Phase 1 report

Date: 25 November 2026

Scope: repository inspection, architecture, planning, and documentation only. No application feature, migration, test suite, deployment file, or UI was implemented. This report records what was actually inspected, changed, and checked.

## 1. Repository inspection findings

| Item | Finding |
| --- | --- |
| Open workspace | `C:\Users\Kiran Kumar`, the Windows user home directory. Not a git repository. |
| Product repository | `C:\Users\Kiran Kumar\KerbSentra`. Initialized with git; branch `master`; no commits. |
| Version control state | All repository files are untracked. No baseline commit exists. |
| Repository content | Phase 1 documents, `.env.example`, `.gitignore`, and `PROJECT_MASTER_PROMPT.md`. |
| Application code | None. No source files, packages, manifests, lockfiles, migrations, or tests. |
| `backend/` | Exists in the working copy but is empty. Not tracked by git. |
| `.venv/` | Local Python 3.12.0 virtual environment with `pip` 23.2.1 only. Gitignored. No project dependencies installed. |
| Other target-tree directories | `frontend/`, `detection-rules/`, `lab/`, `infrastructure/`, `scripts/`, and `.github/workflows/` do not exist. |
| Unrelated local material | `CloudSentinel` in the home directory is a separate Python script set and is out of scope. |
| Product naming | Initially unresolved in Phase 1. The owner confirmed **KERBSENTRA** in Phase 2; ADR-002 records the final decision. |

Tools re-checked on the workstation: Python 3.12.0, Node.js v24.12.0, npm 11.6.2, Docker 29.6.2, Git 2.55.0.windows.1.

## 2. Architecture decisions

The full records are in [DECISIONS.md](DECISIONS.md). The decisions that shape Phase 2 and later work are:

| ADR | Decision |
| --- | --- |
| ADR-001 | The product repository was created because the open workspace was not a project repository. |
| ADR-002 | The official product name is KERBSENTRA; the repository slug and Python package are `kerbsentra`. Confirmed by the owner in Phase 2. |
| ADR-003 | Unimplemented product modules are not scaffolded as empty packages or placeholder screens. |
| ADR-004 | PostgreSQL is the system of record. OpenSearch is a derived index. Redis is cache, rate-limit storage, and broker, never the only copy of an event or audit. |
| ADR-005 | KERBSENTRA operators (`users`) and monitored directory principals (`identities`) are separate entities. |
| ADR-006 | One organization per deployment. No speculative `tenant_id`. |
| ADR-007 | Short-lived in-memory JWTs, rotating hashed refresh tokens, reuse detection, HttpOnly refresh cookie in the preferred same-site deployment, Argon2id passwords, server-side RBAC. |
| ADR-008 | Response starts in simulation. Live response requires later-phase allowlisting, approval, target verification, audit, and failure handling. |
| ADR-009 | AI is optional, provider-abstracted, schema-validated, and untrusted. Detection and case storage never depend on it. |
| ADR-010 | Every record carries `lab_live`, `synthetic_fixture`, or `demo`. No silent relabeling. |
| ADR-011 | Initial dependency targets and compatibility constraints are recorded. They are not a lockfile. |
| ADR-012 | Secrets come from the environment or a secret manager, never from committed files or database secret columns. |
| ADR-013 | Events keep source time, ingest time, normalized UTC time, timezone, and measured skew. Deduplication uses a source-scoped idempotency key. |
| ADR-014 | Evidence integrity claims stay narrow. A hash chain is not proof against a privileged database or backup administrator. |
| ADR-015 | No comparative superiority claims and no copying of Wazuh, Splunk, or Sentinel navigation. |
| ADR-016 | The empty `backend/` directory and pip-only `.venv/` are local workspace artifacts, not Phase 2 scaffolding. |

Architecture, module boundaries, request and telemetry flows, trust boundaries, configuration rules, and the proposed folder tree are in [ARCHITECTURE.md](ARCHITECTURE.md). The relational model, ownership, retention, and backup strategy are in [DATABASE_DESIGN.md](DATABASE_DESIGN.md). Planned endpoints and permissions are in [API_DESIGN.md](API_DESIGN.md). Threats and residual risk are in [THREAT_MODEL.md](THREAT_MODEL.md).

## 3. Files created or modified

This phase pass reviewed every existing Phase 1 file before changing anything.

Reviewed and retained without content changes:

- `PROJECT_MASTER_PROMPT.md`
- `.env.example`
- `.gitignore`
- `docs/REQUIREMENTS.md`
- `docs/ARCHITECTURE.md`
- `docs/DATABASE_DESIGN.md`
- `docs/API_DESIGN.md`
- `docs/THREAT_MODEL.md`
- `docs/DEVELOPMENT_ROADMAP.md`

Modified:

- `README.md` — replaced the stale inspection paragraph with the 25 November 2026 re-inspection, documented the empty `backend/` and `.venv/` artifacts, and replaced the unsupported test section with the documentation checks that were actually run.
- `docs/DECISIONS.md` — added ADR-016 for local workspace artifacts so the empty `backend/` directory does not contradict ADR-003.

Created:

- `docs/PHASE_1_REPORT.md` — this report.

No application file was created or modified. No commit was made because the owner did not request one.

## 4. Commands executed

Inspection and repository state:

- `Get-Location`
- `Get-ChildItem -Force` in the home directory and in the repository
- `Test-Path` for `PROJECT_MASTER_PROMPT.md`, the legacy-name directory, `frontend`, `backend`, and `docs`
- `git status --short`
- `git log --oneline -10`
- `git branch -a`
- `git ls-files`
- Recursive file inventory excluding `.git/` and `.venv/`
- `Get-ChildItem` on `backend/` and `.venv/Lib/site-packages`

Tool versions:

- `python --version`
- `py --version`
- `node --version`
- `npm --version`
- `docker --version`
- `git --version`

Documentation and security checks:

- Internal Markdown link resolution across `docs/*.md`
- Required Phase 1 document existence check
- Roadmap section check for Phases 1 through 12
- Required-table check for the 30 tables named in the engineering prompt
- `.env.example` assignment scan for non-empty password, secret, key, or token values
- `TODO`, `TBD`, `FIXME`, and `XXX` scan across the repository
- Markdown code-fence balance check
- H1 heading check
- Product-claim scan for phrases such as "fully implemented" and "bug-free"
- Application manifest, source, and test file inventory

## 5. Actual results

No application test suite exists. No unit, integration, end-to-end, frontend, or performance test was run, and none is reported as passed. No formatter, linter, type checker, or dependency vulnerability scan applies yet because there is no application code or dependency graph.

The documentation checks below were run and passed:

| Check | Result |
| --- | --- |
| Required Phase 1 planning documents exist | 7 of 7 (plus this report) |
| Internal Markdown links resolve | Pass |
| Roadmap contains all 12 phase sections | Pass |
| All 30 required tables referenced in the database design | Pass |
| `.env.example` contains no non-empty secret values | Pass |
| No actionable TODO, TBD, FIXME, or XXX markers | Pass |
| Markdown code fences balanced | Pass |
| No application manifests, source, or test files | Pass |
| Existing files were inspected before edits | Pass |

`git status` shows all files untracked and `git log` shows no commits. That is the actual state, not a test result.

## 6. Unresolved risks

- **Naming correction completed in Phase 2.** The owner confirmed KERBSENTRA, and ADR-002 records the rejection of the legacy name. The physical working directory was not renamed.
- **No version-control baseline.** Every file is untracked and there is no commit. A review and first commit are recommended before Phase 2, but were not performed without explicit instruction.
- **Unprovisioned local artifacts.** Empty `backend/` and pip-only `.venv/` exist locally. They contain no product code and are not tracked, but they could confuse an operator who assumes Phase 2 has started.
- **Dependency versions are not locked.** ADR-011 records observed tools and public releases, not resolved or imported pins. Phase 2 must verify the chosen FastAPI, SQLAlchemy, Alembic, Celery, and driver versions on Python 3.12.0 and commit a lockfile.
- **No lab and no telemetry.** No Active Directory, Windows Server, Sysmon, Wazuh, or collector is connected. No real event exists.
- **Design-time threat model only.** The threat model is a single engineering pass, not an independent assessment or penetration test. Later controls are design intentions until their phase implements and tests them.
- **Documentation checks are textual.** Link, table, marker, and secret scans do not prove semantic accuracy. They reduce, but do not eliminate, documentation drift.
- **Residual security risks already accepted.** Optional MFA leaves password-only access until enabled; a privileged database writer can forge records and hashes; AI output can be wrong or prompt-injected; simulation mode must be labeled clearly.
- **No security testing has been performed** against OWASP ASVS or the OWASP API Security Top 10. Those checks belong to Phase 11.
- **No backup or restore test exists** because no database or deployment exists.

## 7. Phase 1 acceptance checklist

| Acceptance criterion | Evidence | Status |
| --- | --- | --- |
| Existing files inspected | File inventory, contents read, `git` state recorded | Pass |
| Existing technology and dependencies documented | Tool versions and ADR-011 compatibility review | Pass |
| Architecture documented | `ARCHITECTURE.md` | Pass |
| Database entities and relationships defined | `DATABASE_DESIGN.md`, 30 required tables referenced | Pass |
| API endpoints planned | `API_DESIGN.md`, all marked planned | Pass |
| Security threats and mitigations documented | `THREAT_MODEL.md`, residual risks listed | Pass |
| Folder structure proposed | `ARCHITECTURE.md`, created only where a phase adds real files | Pass |
| All 12 phases have acceptance criteria | `DEVELOPMENT_ROADMAP.md`, sections 1 through 12 present | Pass |
| Configuration and secret handling defined | `.env.example`, ADR-012, architecture configuration table | Pass |
| No production functionality falsely claimed | README status, API notice, prompt notice, claim scan | Pass |
| Documentation reviewed for consistency | Stale README inspection corrected; ADR-016 added; link and marker checks passed | Pass |
| Repository checks run | Documentation checks above; no application checks applicable | Pass |
| No tests reported as passed when none exist | Test section states no suite exists | Pass |

Phase 1 is complete only as a documentation and planning phase. It does not demonstrate a running security product.

## 8. Instructions for the next phase

Do not start until the owner explicitly approves Phase 2.

When approved, follow [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) and do only Phase 2:

1. Re-read `docs/DECISIONS.md`, `docs/DATABASE_DESIGN.md`, `docs/API_DESIGN.md`, and `docs/THREAT_MODEL.md`.
2. Confirm Python 3.12.0 can import the chosen FastAPI, SQLAlchemy 2.0 async, Alembic, and Celery pins. Choose and document the lockfile tool. If a pin does not import, select a compatible release and record the change in `docs/DECISIONS.md`.
3. Create the `backend/` package layout with `pyproject.toml` and a committed lockfile. Do not add frontend, detection, ingestion, AI, lab, or deployment files.
4. Add typed settings, structured logging, request ids, and the database session before routes.
5. Add Alembic and one migration limited to `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `sessions`, and `audit_logs`.
6. Implement login, refresh, logout, and current-operator endpoints. Use Argon2id, short-lived access tokens, rotating hashed refresh tokens with reuse detection, security headers, an explicit CORS list, and a login rate limit.
7. Implement server-side permission checks and at least one protected administrative read plus a forbidden-call test.
8. Add tests for login success and failure, refresh rotation, refresh reuse, disabled user, revoked session, and missing permission.
9. Run the formatter, linter, type checker, and pytest. Fix failures. Report the actual commands and results.
10. Stop after Phase 2. Do not start the frontend, ingestion, detection, AI, response, or deployment work in the same change.

Phase 2 is accepted only when `alembic upgrade head` succeeds on a clean PostgreSQL database, the four authentication routes behave as designed, a reused or revoked refresh token cannot obtain an access token, an unauthorized caller receives 403, secrets come from the environment, and the reported checks are real.
