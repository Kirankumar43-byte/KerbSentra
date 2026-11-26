# Wazuh integration

**Status:** Fixture-backed adapter implemented; live connector unverified and disabled by default.

KERBSENTRA Phase 6 separates the Wazuh integration contract from a real manager connection. The committed fixture is labeled `synthetic_fixture` and can be ingested offline. The live adapter seam does not perform network calls in this build and returns `integrations.live_unverified` (HTTP 501). No Wazuh manager, indexer, agent, or API credentials were available during implementation.

## Implemented behavior

- `WazuhFixtureAdapter` reads `backend/app/fixtures/integrations/wazuh_alerts.json`.
- Fixture events are rebased into a recent UTC window but keep stable, date-scoped idempotency keys for repeatable ingestion.
- Fixture ingestion goes through `POST /api/v1/integrations/ingest-fixture` and requires `integrations.sync`.
- The response reports `received`, `accepted`, `duplicate`, `malformed`, and `data_class: synthetic_fixture`.
- Ingestion never claims that an agent or manager is online.
- `POST /api/v1/integrations/validate` and `POST /api/v1/integrations/sync` report fixture status from backend settings.
- `GET /api/v1/integrations/status` returns mode, validation timestamps, last success/error, counts, and detail from `integration_statuses`.

## Configuration

| Setting | Purpose |
| --- | --- |
| `WAZUH_INTEGRATION_MODE` | `fixture`, `live`, or `disabled`; production rejects `fixture`. |
| `WAZUH_API_BASE_URL` | Private HTTPS base URL for a live manager API. Required in live mode. |
| `WAZUH_API_USERNAME` / `WAZUH_API_PASSWORD` | Credentials for non-secret-store deployments. Prefer a secret reference. |
| `WAZUH_API_SECRET_REF` | Name of an environment or secret-store reference. Secret values are never stored in status rows. |
| `WAZUH_API_VERSION` | Documented API version, default `4.7.0`. |
| `WAZUH_VERIFY_TLS` | TLS verification; production requires HTTPS. |
| `WAZUH_TIMEOUT_SECONDS` | Request timeout. |
| `WAZUH_MAX_EVENTS_PER_POLL` | Event count bound per poll. |
| `WAZUH_MAX_PAGES` | Pagination bound. |

## Live adapter requirements

A future live implementation must:

- Use an explicit private base URL with TLS verification and a documented API version.
- Read credentials from a secret reference or environment; never log them.
- Use bounded pagination and event counts from the settings above.
- Preserve Wazuh rule id, level, agent id/name, location, source IP, and original event id in normalized fields or `attributes`.
- Map MITRE metadata when present and record when it is absent.
- Handle validation failures with sanitized error codes and timestamps, not raw responses containing credentials or tokens.
- Respect the current lab authorization for any `lab_live` ingestion.
- Keep PostgreSQL as the system of record. No OpenSearch dependency is added in Phase 6.

## Operational notes

- Do not publish Wazuh manager, indexer, or API ports publicly.
- Use a read-only API user for validation and polling.
- Keep event volume bounded by `WAZUH_MAX_EVENTS_PER_POLL` and `WAZUH_MAX_PAGES`.
- If the manager or indexer is unavailable, report `disconnected`/`degraded` status and keep using fixtures where explicitly labeled.
- Duplicate events must not create a second normalized event. A reused idempotency key with different canonical bytes must be rejected.

## Current limitation

No live Wazuh integration is claimed. The exact blocker is recorded in `docs/PHASE_6_REPORT.md`.
