# Telemetry mapping

**Status:** Phase 6 mapping for existing normalization plus fixture integration; Phase 7 consumes the stored entity links for deterministic correlation and investigation.

KERBSENTRA keeps PostgreSQL as the system of record. Phase 6 did not add OpenSearch, a queue, a worker, or a new detection engine. All events still pass through the Phase 4 ingestion/normalization path and the Phase 5 detection path.

## Common envelope

Every event arrives with:

| Field | Use |
| --- | --- |
| `event_id` | Source-scoped original identifier |
| `idempotency_key` | Source-scoped replay key; reused with different bytes returns 409 |
| `recorded_at` | Source timestamp, converted to UTC |
| `payload` | Provider-specific object retained as raw evidence |

Naive timestamps are assumed UTC and recorded in `attributes.recorded_at_timezone = "assumed_utc"`. Clock skew is measured against server time and stored. Events outside `INGESTION_MAX_CLOCK_SKEW_SECONDS` are rejected.

## Normalized fields

| Normalized field | Windows Security | Sysmon | Wazuh fixture |
| --- | --- | --- | --- |
| `provider` | `security` | `sysmon` | `wazuh` |
| `event_code` | `event_id` | `event_id` | `rule.id` |
| `action` | Mapped Windows action | Mapped Sysmon action | `wazuh_alert` |
| `outcome` | Derived from failure code/status | `unknown` | `unknown` |
| `identity_name` | `TargetUserName` or `SubjectUserName` | `User` or `TargetUserName` | `data.dstuser` or `data.user` |
| `target_identity_name` | `SubjectUserName` when different | `TargetUserName` when different | `data.srcuser` |
| `asset_name` | `computer` | `computer` | `agent.name` or `location` |
| `source_ip` | `IpAddress` / `SourceIp` | `SourceIp` | `data.srcip` |
| `session_ref` | `TargetLogonId`, `LogonGuid`, `LogonID` | `ProcessGuid`, `LogonGuid` | `null` |
| `mitre_technique` | Optional envelope value | Optional envelope value | `rule.mitre.id` when present |

Provider-specific fields not promoted to typed columns remain in `attributes`, including channel, provider, keywords, rule level, rule description, location, agent id, image, command line, and parent image.

## Sensitive data

Attribute keys containing `password`, `secret`, `token`, `hash`, or `credential` are dropped. Values are limited to scalar strings, numbers, and booleans with bounded lengths. Raw payloads are still available only through `events.raw.read` for traceability.

## Entity links

After a normalized event is accepted, Phase 6 attempts additive entity observation:

- Identity names match directory-synced identities by normalized name, SAM account name, or UPN.
- Asset names match assets by hostname or normalized name.
- When no inventory row exists, an event-derived row is created with source `event_observation`.
- `normalized_events.identity_id`, `target_identity_id`, and `asset_id` are populated when a match or observation is made.
- Phase 5 `identity_name`, `target_identity_name`, and `asset_name` text fields remain authoritative for existing detections and alerts.
- Phase 7 consumes `identity_id`, `target_identity_id`, and `asset_id` deterministically as additive correlation and investigation metadata. The links do not substitute for the authoritative Phase 5 text fields in rule evaluation.

## Fixtures

- `backend/app/fixtures/integrations/wazuh_alerts.json` contains three synthetic Wazuh alerts: failed logon, Sysmon process creation, and privileged group membership.
- Fixture timestamps are rebased into a recent UTC window and idempotency keys are date-scoped so repeated runs are idempotent.
- `backend/app/fixtures/integrations/directory_snapshot.json` contains synthetic lab identities and assets.
- All fixture rows are `synthetic_fixture` and never reported as lab-live telemetry.

## Detection reuse

Phase 6 did not duplicate detection logic, and Phase 7 does not either. Detection rules continue to evaluate stored `normalized_events` from the Phase 5 engine. Missing telemetry remains `not_evaluable`. Phase 7 deterministically uses the entity foreign keys as additive metadata for correlation and investigation; Phase 5 text fields remain authoritative and rule semantics do not change.
