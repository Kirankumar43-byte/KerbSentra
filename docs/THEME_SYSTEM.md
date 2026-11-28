# KERBSENTRA theme system

Phase 13 completes the global dark/light SOC theme system. The theme is a frontend-only concern: it changes presentation and persistence, never API data, authorization, or demo fixtures.

## Runtime model

- `frontend/index.html` sets `data-theme`, `color-scheme`, and `meta[name="theme-color"]` before React mounts. The default `dark` attribute is present in the markup, so a wrong-theme flash is avoided even if the saved preference is read a moment later.
- `frontend/src/features/theme/themeContext.ts` exposes `ThemeMode`, `useThemeMode`, and the provider value.
- `frontend/src/features/theme/ThemeModeProvider.tsx` reads `localStorage['kerbsentra.theme']`, validates it as `dark` or `light`, applies `data-theme`/`color-scheme`, updates the meta color from the active `--canvas` token, and persists changes.
- `frontend/src/components/common/ThemeToggle.tsx` is the shared accessible switcher. It exposes `Switch to light theme` / `Switch to dark theme`, `aria-pressed`, a title, and a visible focus ring. It is mounted in the public navbar, mobile public dialog, login page, and console header.
- Invalid stored values fall back to dark SOC. Storage failures are ignored without breaking rendering.

## Token architecture

`frontend/src/index.css` is the single source of truth.

- `:root, [data-theme='dark']` defines the dark SOC palette: midnight canvas, layered sidebar/panel/surface colors, cyan/electric-blue accents, severity colors, chart/network/graph colors, shadows, and motion tokens.
- `[data-theme='light']` overrides the same token names with cool-gray/white surfaces and navy text.
- Tailwind 4 `@theme inline` maps those CSS variables to utility colors. Existing `slate`, `amber`, `red`, `emerald`, and `cyan` utilities are intentionally remapped to semantic SOC values, so legacy class names still flip correctly.
- New semantic utilities include `text-foreground`, `text-muted`, `text-subtle`, `border-line`, `bg-canvas`, `bg-panel`, `bg-surface`, and `text-on-accent`. Shared primitives use these rather than ad hoc colors.
- Literal color values outside `index.css` are limited to the unavoidable pre-paint bootstrap in `index.html`; React reads the meta color from `--canvas`.

## Component coverage

The token layer covers all registered routes and shared UI:

- Public homepage, `/demo`, login/MFA, and console shell.
- Dashboard metric cards, sparklines, severity filters, charts, audit timeline, threat network, health panel, and tables.
- Live Events, Telemetry Health, Integrations, Directory Sync, identities, assets, Windows Endpoints, Lab Authorization, Detection Rules, Alerts, Incidents, Response Simulation, Coverage, Detection Workbench, Threat Intelligence, System Health, AI Investigations, administration, and profile routes.
- Buttons, cards, inputs, tables, badges, dialogs, dropdown menus, alerts, skeletons, loading screens, sidebar, navbar, focus rings, selection, and scrollbars.

## Animation and accessibility

- `card-enter`, `page-enter`, network-flow, node-float, pulse-ring, line-flow, live-status pulse, and skeleton shimmer are subtle and token-driven.
- `frontend/src/hooks/usePrefersReducedMotion.ts` listens for runtime preference changes. Animated numbers render final values immediately and the dashboard chart disables Recharts animation when reduced motion is requested.
- CSS reduces animation/transition durations and delays to effectively zero under `prefers-reduced-motion: reduce`.
- Theme state is applied to `<html>` with matching `color-scheme`, and the toggle has accessible labels and pressed state.

## Demo mode boundary

Demo mode remains a separate frontend preference under `localStorage['kerbsentra.demo-mode']`, optionally forced by `VITE_DEMO_MODE=true`. It never writes backend records. `/demo` always renders a `DEMO ENVIRONMENT` banner and synthetic fixtures; when global demo mode is already enabled, the single global banner is shown instead to avoid duplicate labeling. Console demo data is labeled `DEMO DATA`, while health probes remain real and failures are shown as unavailable rather than inferred.

## Verification

- Unit: `tests/ThemeMode.test.tsx`, `tests/DemoModeProvider.test.tsx`, and existing dashboard/demo tests.
- E2E: `e2e/public-ui.spec.ts` checks theme switching, persistence, CSS token values, `theme-color`, body text color, reduced motion, responsive navigation, and demo labeling; `e2e/console-ui.spec.ts` checks console theme persistence, command search, mobile navigation, and dashboard/demo rendering.
- Current local result: 34 Vitest files / 85 tests and 29 Playwright tests passed.

## Limitations

- No visual-regression baselines or automated contrast-ratio audit tool were added.
- E2E currently runs in Chromium only. Desktop, tablet, and mobile widths are covered by viewport changes, not by device emulators for every registered route.
- Theme metadata is duplicated only in the pre-paint inline script because CSS variables are not available before styles load; the provider and CSS agree on `#070b14` dark and `#f4f7fb` light.
