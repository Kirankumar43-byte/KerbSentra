# Attack timeline

**Status:** Implemented for Phase 7 as a reconstructed investigation timeline over stored records. It is explicitly not a Phase 9 incident timeline.

The timeline is a read-only ordering of evidence already stored by Phases 5–7. Detection evidence rules are in [DETECTION_ENGINE.md](DETECTION_ENGINE.md), API conventions are in [API_DESIGN.md](API_DESIGN.md), evidence trust boundaries are in [THREAT_MODEL.md](THREAT_MODEL.md), and verification results are in [PHASE_7_REPORT.md](PHASE_7_REPORT.md). No incident entity, incident report, or response action is part of this feature.

## 1. Scope and naming boundary

"Attack timeline" is the Phase 7 UI and API name for a **reconstructed investigation sequence**. It must not be described as a proven attack chain, a confirmed compromise path, or a Phase 9 incident timeline.

Phase 9 incident timelines attach entries to an incident case with authored notes and evidence attachments. This Phase 7 feature has no incidents, case notes, or authored sequence. Every entry here is derived from a stored record and is labeled with its data class.

## 2. Source records

- Stored `normalized_events` provide the primary entry and its event time, provider, event code, action, outcome, identity, and asset fields.
- Stored `alerts` provide severity and detection references when they cite an event through `alert_evidence`.
- Stored correlation rows and their `correlation_evidence` provide related correlation IDs for an event.
- The identity and asset inventory provides optional display context; it never creates an entry by itself.

There is no timeline table. Entries are generated on request from the stored records above, so event provenance is not duplicated. No event, alert, or correlation is deleted or rewritten to build a timeline.

## 3. Entry construction

- One entry is built per loaded normalized event. An event without an ID cannot become an entry and is skipped.
- `source_event_id` is mandatory on every entry and equals the normalized event ID.
- `method_version` is `phase7-timeline-v1` from `backend/app/analytics/timeline.py`.
- Related alert IDs come from alert evidence joined to the same normalized event; severity is the highest stored severity among those alerts.
- Related correlation IDs are collected from correlation evidence of type `event` that references the same normalized event.
- `evidence_summary`, `detection_reference`, identity and asset fields, and `data_class` come from the stored records without invented values.
- Entries are sorted by stored UTC `occurred_at`, with the event ID as a stable tie-breaker. Records without a timestamp sort last and remain visible with `timestamp_reliability: missing`.

The API response sets `reconstructed_sequence_not_proven_attack_chain: bool = true` and includes a limitations list that repeats the naming boundary.

## 4. Time handling and reliability

- Stored event time is UTC. `display_occurred_at` is only a rendering of that time in the requested timezone; `display_timezone` is returned with it.
- `timestamp_reliability` is `reliable`, `clock_skew`, or `missing`.
- An absolute clock skew greater than 60 seconds marks the entry as `clock_skew`. The stored `clock_skew_seconds` value is preserved rather than corrected.
- A missing or non-datetime source time produces `missing`; no inferred or current time is substituted.
- Cursor pagination uses the stored event time and event ID, so ordering remains stable across pages.
- Time filtering, identity/asset filtering, severity filtering, search, and result caps are applied to stored records, not to generated or invented entries.

## 5. Correlation and alert grouping

- Alerts are grouped onto an event only through stored alert-evidence links. A timestamp coincidence alone never creates an alert association.
- Correlations are grouped onto an event only through stored correlation-evidence references to that event ID.
- An event may have multiple alert IDs and correlation IDs; they are listed as IDs rather than merged into a new claim.
- Correlation basis remains `observed` or `inferred` in the correlation source. The timeline does not upgrade an inferred relationship to observed.
- Deterministic detection rules create the alerts described in [DETECTION_ENGINE.md](DETECTION_ENGINE.md); no model or statistical baseline creates a timeline alert grouping.

## 6. API surface

All routes are under `/api/v1` and follow the conventions in [API_DESIGN.md](API_DESIGN.md).

| Route | Permission | Purpose |
| --- | --- | --- |
| `GET /api/v1/timeline` | `events.read` | Bounded reconstructed timeline with filters and cursor pagination. |
| `GET /api/v1/identities/{identity_id}/timeline` | `identities.read` | Timeline scoped to one stored identity. |
| `GET /api/v1/identities/{identity_id}/investigation` | `identities.read` | Combined identity view that includes the timeline summary with the same boundary. |

UUID, timezone, enum, cursor, search, and pagination values are validated server-side. Permissions are enforced by the API; UI state is not authoritative.

## 7. UI wording

The Attack Timeline and Identity Investigation screens must show the exact wording:

`reconstructed investigation sequence, not proven attack chain`

The UI preserves `timestamp_reliability`, shows clock skew and missing timestamps as returned, labels `data_class`, and shows loading, empty, error, and permission states from the API. It does not render arrows that claim a proven path between unrelated entries or add decorative event types.

## 8. Limitations

- No live lab, production telemetry, real identity directory, or Wazuh manager was available. All verification uses labeled synthetic records.
- No AI or Ollama integration is used or claimed.
- This feature adds no incidents, case notes, incident reports, or response actions; it is not the Phase 9 incident timeline.
- A reconstructed sequence is not proof of an attack chain. Ordering by time does not establish causation or intent.
- Clock skew is labeled, not corrected. Missing timestamps are not estimated.
- Only stored normalized events can start an entry; alerts, correlations, and inventory alone do not create entries.
- Loads are bounded by configured event and alert caps, so an over-limit or out-of-window record is not represented.
- Verification is local only. No CI pipeline or public deployment was exercised.

## 9. Verification

Backend checks from `backend/`:

```powershell
python -m alembic upgrade head
python -m alembic current
python -m alembic check
python -m ruff format --check app tests migrations
python -m ruff check .
node node_modules/pyright/index.js
python -m pytest -q
```

Frontend checks from `frontend/`:

```powershell
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
```

Phase 7 tests cover ordering, UTC and timezone display, clock-skew and missing timestamp handling, mandatory `source_event_id`, alert-evidence and correlation-evidence grouping, pagination, the response boundary flag, RBAC, and the required UI wording. Exact commands, outputs, and any non-failing warnings are recorded in [PHASE_7_REPORT.md](PHASE_7_REPORT.md).
