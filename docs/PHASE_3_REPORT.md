# Phase 3 Report — Frontend Design System, Navigation, and Dashboard

**Date:** 25 November 2026  
**Status:** Complete and verified.  
**Repository:** `C:\Users\Kiran Kumar\KerbSentra`  
**Branch:** `master`, no commits made during Phase 3.

## 1. Scope

Phase 3 added a browser console under `frontend/` and connected it to the implemented Phase 2 API. No backend source file, schema, migration, or API contract was changed.

The work followed the accepted Phase 3 roadmap, architecture, requirements, API design, decisions, and threat model. The console renders only working destinations and uses real API records for every displayed count.

## 2. Files added and changed

### Added

- `frontend/package.json` and `frontend/package-lock.json` with exact-pinned dependencies.
- `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/eslint.config.js`, `frontend/.prettierrc.json`, `frontend/components.json`, `frontend/.env.example`, `frontend/index.html`, and `frontend/vitest.setup.ts`.
- `frontend/public/favicon.svg` with an original KERBSENTRA mark.
- `frontend/src/index.css` with Tailwind 4 theme tokens for the dark navy SOC workspace.
- `frontend/src/config.ts`, `frontend/src/config/navigation.ts`, `frontend/src/lib/utils.ts`, and `frontend/src/lib/session.ts`.
- `frontend/src/types/api.ts` and `frontend/src/services/api.ts` with Zod-validated API schemas and typed requests.
- `frontend/src/features/auth/` with `AuthProvider.tsx`, `authContext.ts`, `LoginForm.tsx`, and `RequireAuth.tsx`.
- `frontend/src/components/ui/` with shadcn-style Button, Card, Input, Label, Badge, Alert, Skeleton, Table, Dialog, and DropdownMenu primitives.
- `frontend/src/components/brand/`, `frontend/src/components/common/`, and `frontend/src/components/layout/` with the brand mark, loading/error/unavailable states, page header, and sidebar.
- `frontend/src/layouts/AppShell.tsx` with responsive shell, header, operator menu, and sign-out.
- `frontend/src/features/dashboard/DashboardPage.tsx`, `frontend/src/features/dashboard/AdministrationPage.tsx`, `frontend/src/features/health/SystemHealthPage.tsx`, and `frontend/src/features/profile/ProfilePage.tsx`.
- `frontend/src/App.tsx` and `frontend/src/main.tsx` with routing, React Query, auth provider, and root rendering.
- `frontend/tests/` with five Vitest files and ten tests.

### Changed

- `README.md`: Phase 3 status, capabilities, verification results, frontend run commands, and next step.
- `docs/DEVELOPMENT_ROADMAP.md`: Phase 2 and Phase 3 status lines updated.
- `docs/DECISIONS.md`: ADR-019 through ADR-022 added.
- `docs/PHASE_3_REPORT.md`: this report.

## 3. Architecture and behavior

- Vite 8.3.8 serves React 19.3.1 with TypeScript 5.9.3.
- Tailwind 4.3.5 is integrated through `@tailwindcss/vite`.
- shadcn-style components are placed directly in source and built on Radix UI, class-variance-authority, `clsx`, and `tailwind-merge`; the shadcn CLI was not added as a runtime dependency.
- `React Query` owns server state and refetching. Auth user and token state live in a React context.
- The Vite dev server proxies `/api` to `http://127.0.0.1:8000` and preserves the request host. `VITE_API_PROXY_TARGET` can override the target. `VITE_API_BASE_URL` defaults to an empty string so requests stay relative.
- All API responses are validated with Zod. Non-2xx responses are converted into `ApiError` with status, code, message, request ID, and optional details. The UI never renders raw tokens.

## 4. Session and CSRF handling

- Access token: React state only; no `localStorage` or `sessionStorage` write.
- Refresh token: remains in the backend-set HttpOnly cookie and is sent with `credentials: 'include'`.
- CSRF token: returned in `TokenResponse`, copied to readable same-site cookie `kerbsentra_csrf`, and supplied in `X-CSRF-Token` for refresh and authenticated requests.
- On reload, the provider reads `kerbsentra_csrf`, calls `POST /api/v1/auth/refresh`, and restores the in-memory access token.
- Logout clears React state and the CSRF cookie in a `finally` block so local session material is removed even when the API call fails.
- Secure cookie flag is applied when the browser is on HTTPS.

## 5. Navigation and screens

Navigation contains only destinations backed by implemented APIs:

| Destination | API backing |
| --- | --- |
| Overview | `/api/v1/admin/users`, `/api/v1/admin/sessions`, `/api/v1/admin/audit` |
| System Health | `/api/v1/health`, `/api/v1/ready` |
| Administration | `/api/v1/admin/users`, `/api/v1/admin/sessions`, `/api/v1/admin/audit`, session revoke |
| Profile, from operator menu | `/api/v1/auth/me` |

The remaining prompt modules are intentionally absent from navigation: Live Events, Alerts, Identities, Assets, Identity Attack Graph, Attack Timeline, Investigations, Detection Rules, Threat Intelligence, Deception Lab, Playbooks, and Reports.

### Overview

- Counts are computed from API responses: operators, MFA-enabled operators, unrevoked sessions, and audit events shown.
- A Recharts bar chart displays daily audit-event counts derived only from returned audit records.
- Recent audit activity lists returned records; operator IDs are resolved to display names when available.
- Alerts, critical alerts, identity risk, assets, telemetry health, detection status, and recent alerts show explicit unavailable states naming the missing API contract.

### System Health

- Shows liveness status, service name, and version from `/health`.
- Shows readiness status and dependency checks from `/ready`.
- Refetches every 30 seconds and provides a manual refresh.
- Links to the raw readiness response.

### Administration

- Searchable operators, sessions, and audit tables.
- Session revocation uses a destructive-action confirmation dialog and invalidates affected queries after success.
- All visible rows come from the Phase 2 API; there are no demo or fixture records.

### Profile

- Shows identity, roles, permissions, and MFA state from `/auth/me`.
- States the in-memory token / HttpOnly refresh cookie design without revealing token values.

## 6. Verification commands and actual results

All commands were run on 25 November 2026 with Node 24.12.0 and npm 11.6.2 in `frontend/`.

| Command | Actual result |
| --- | --- |
| `npm install --no-audit --no-fund` | Pass; `frontend/package-lock.json` created. Initial jsdom 31 engine warning was resolved by pinning jsdom 27.4.0. |
| `npm run format:check` | Pass; `All matched files use Prettier code style!` |
| `npm run lint` | Pass; no ESLint findings. |
| `npm run typecheck` | Pass; no TypeScript findings. |
| `npm test` | `Test Files 5 passed (5)`; `Tests 10 passed (10)`; final run 38.76s. |
| `npm run build` | Pass; `✓ built in 4.41s`; 2,988 modules transformed; `dist/assets/index-BmcduT32.css` 30.24 kB and `dist/assets/index-CCjfYHxh.js` 1,008.19 kB (gzip 303.88 kB). Vite reported a chunk-size warning above 500 kB. |

### Unit and component tests

- `tests/LoginForm.test.tsx`: accessible labels, empty-field validation, generic credential-failure message, and valid submission.
- `tests/api.test.ts`: API error envelope handling, bearer/CSRF headers, `credentials: 'include'`, anonymous requests, and malformed response handling.
- `tests/Sidebar.test.tsx`: accessible navigation landmark and only three implemented links.
- `tests/AuthProvider.test.tsx`: refresh-cookie restoration, in-memory token presence, no browser token storage, and unauthenticated fallback.
- `tests/DashboardPage.test.tsx`: API error is visible and no invented metrics are rendered.

### Live proxy verification

A real Uvicorn process and a real Vite dev server were started, then checked through the Vite origin:

| Request | Result |
| --- | --- |
| `GET http://localhost:5173/api/v1/health` | HTTP 200; `{"status":"ok","service":"KERBSENTRA","version":"0.2.0"}` |
| `GET http://localhost:5173/api/v1/ready` | HTTP 200; `{"status":"ready","checks":{"database":"up","redis":"disabled"}}` |
| `GET http://localhost:5173/` | HTTP 200; `<title>KERBSENTRA</title>` |

Both background processes were stopped after verification; ports 5173 and 8000 were confirmed clear.

### Backend regression checks

No backend source changed. Earlier in the same working session the backend baseline was rechecked:

| Command | Actual result |
| --- | --- |
| `ruff format --check .` | `40 files already formatted` |
| `ruff check .` | `All checks passed!` |
| `node node_modules/pyright/index.js` | `0 errors, 0 warnings, 0 informations` |
| `python -m pytest -q` | `27 passed, 1 warning in 25.14s`; warning is an upstream `anyio` pytest-plugin deprecation notice |

## 7. Environment note

The workstation Python environment did not initially contain the backend's pinned runtime dependencies. `asyncpg==0.32.0`, `fastapi==0.165.0`, `uvicorn[standard]==0.54.0`, the remaining pinned runtime dependencies, and the pinned dev extra (`pytest==9.2.0`, `pytest-asyncio==1.5.0`, `ruff==0.17.6`, `asgi-lifespan==2.1.0`) were installed locally to start Uvicorn and rerun the backend regression checks. This changed the local environment only; no repository file was modified by those installs.

## 8. Limitations and untested paths

- Interactive browser login against the live API was not exercised because no known operator password was present in the workspace. Login behavior is covered by component tests, the API client is covered by unit tests, and unauthenticated live endpoints were verified through the proxy.
- No `GET /api/v1/overview` endpoint was added. Phase 3 uses the three existing administration reads permitted by the roadmap.
- No automated axe scan was added. Accessibility checks are role/name/label assertions for login and shell controls.
- The production JavaScript chunk is larger than Vite's 500 kB warning threshold. Route-level code splitting is deferred, not claimed as done.
- There is no CI/CD pipeline, browser deployment, or end-to-end Playwright suite in Phase 3.
- Missing alert, identity, asset, telemetry, detection, and incident APIs are shown as unavailable and are not represented as working features.

## 9. Residual risks

- The readable CSRF cookie is not secret material, but it must remain same-site and should be served over HTTPS so the `Secure` flag is applied in deployment.
- Session refresh depends on the backend refresh cookie staying scoped to `/api/v1/auth` and on the Vite proxy preserving the browser host.
- React Query query keys intentionally exclude access tokens to avoid caching token material; this relies on `queryClient.clear()` during login and logout.
- Administration permissions are enforced server-side. A low-privilege operator can reach the route but will see the API error state rather than fabricated data.
- Bundle size and the absence of browser E2E tests remain open engineering risks for a later phase.

## 10. Start commands

Backend, from the repository root:

```powershell
cd backend
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Create an operator if needed:

```powershell
$env:KERBSENTRA_BOOTSTRAP_PASSWORD = '<strong-password>'
python -m app.cli create-user `
  --email bootstrap.super@example.com `
  --display-name 'Bootstrap Super Administrator' `
  --role 'Super Administrator' `
  --password-env KERBSENTRA_BOOTSTRAP_PASSWORD
```

Frontend, in a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Do not commit `.env`, `.env.local`, or any generated password.

## 11. Acceptance checklist

- [x] Vite, React, TypeScript, Tailwind, and shadcn-style UI are pinned and locked.
- [x] Login, refresh, and logout are implemented against the Phase 2 API.
- [x] Overview calls real endpoints and states unavailable sources explicitly.
- [x] Shared table, severity/badge, empty, loading, and error components exist.
- [x] Component tests cover login form, API error state, navigation, and session storage behavior.
- [x] Accessibility-oriented checks cover login labels and shell navigation.
- [x] An operator reaches only routes that render real data or an explicit empty/error state.
- [x] No destination from the 16-item navigation is shown without a working screen.
- [x] No counter is hardcoded.
- [x] Failed login and API failures are visible and do not dump tokens.
- [x] Frontend formatting, lint, typecheck, Vitest, and build results are reported.
- [x] Phase 4 was not started.
