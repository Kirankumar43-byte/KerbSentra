# Database design

PostgreSQL is the system of record. Primary keys are UUIDs. Relationships use foreign keys. Schema changes use Alembic migrations. Phase 2 created migration `0001_phase2_authentication` for the identity and access subset; Phase 7 added migration `0007_phase7_identity_intel` for identity intelligence; Phase 8 added migration `0008_phase8_ai_investigations` for AI investigation runs and model configuration; Phase 9 added migration `backend/migrations/versions/0009_phase9_incidents_evidence_response.py` (revision `0009_phase9_incidents_response`, down revision `0008_phase8_ai_investigations`) for incidents, evidence, custody, and controlled simulation response; Phase 10 added migration `backend/migrations/versions/0010_phase10_workbench.py` (revision `0010_phase10_workbench`, down revision `0009_phase9_incidents_response`) for threat-intelligence records, detection feedback reviews, investigation quality reviews, and `intel.read`/`intel.write` permissions; Phase 11 added migration `backend/migrations/versions/0011_phase11_security_hardening.py` (revision `0011_phase11_security_hardening`, down revision `0010_phase10_workbench`) for optional TOTP MFA and anonymous audit actors. Other later tables remain planned.

Platform operators and monitored directory principals are different entities. See ADR-005.

## Conventions

- Timestamps are `timestamptz` in UTC.
- Text that analysts search frequently has a btree or GIN index only when a query in the API design needs it. Phase 2 creates indexes for the tables it introduces. Later phases add indexes with the query that justifies them.
- JSON payloads use `jsonb` for raw event bodies and provider responses. Fields used in filters are also extracted into columns.
- Soft delete is not the default. Retention jobs delete or archive by policy. Audit and custody tables are append-only at the application layer, and the database role for the API should not have unrestricted `UPDATE` or `DELETE` on them once roles are split in deployment.
- Secrets, passwords, refresh tokens, API keys, and NT hashes are not columns. Token columns store hashes. Integration rows store secret reference names.

## Domain overview

```mermaid
erDiagram
  users ||--o{ user_roles : has
  roles ||--o{ user_roles : grants
  roles ||--o{ role_permissions : has
  permissions ||--o{ role_permissions : includes
  users ||--o{ sessions : opens
  users ||--o{ audit_logs : performs

  identities ||--o{ identity_memberships : member
  identity_groups ||--o{ identity_memberships : contains
  identities ||--o{ identity_risk_history : scored
  assets ||--o{ normalized_events : host
  identities ||--o{ normalized_events : principal

  event_sources ||--o{ raw_events : receives
  raw_events ||--o| normalized_events : normalizes
  normalized_events ||--o{ alerts : triggers
  detection_rules ||--o{ detection_versions : versions
  detection_versions ||--o{ detection_tests : tested_by
  detection_versions ||--o{ alerts : produces

  incidents ||--o{ incident_events : includes
  incidents ||--o{ incident_notes : records
  incidents ||--o{ evidence : attaches
  evidence ||--o{ evidence_custody : records
  alerts ||--o{ incident_events : cited
  incidents ||--o{ response_approvals : requests
  playbooks ||--o{ response_approvals : guides
  response_approvals ||--o| response_executions : authorizes
  incidents |o--o{ investigation_runs : links
  threat_indicators ||--o{ threat_enrichments : enriched
```

Supporting tables that are not in the diagram are listed below. They exist so ingestion, baselines, custody, and AI runs have a place to live without overloading the required tables.

## Identity and access

### `users`

KERBSENTRA operators.

| Column | Notes |
| --- | --- |
| `id` | UUID primary key |
| `email` | Unique, stored in a canonical case |
| `display_name` | |
| `password_hash` | Argon2id encoding, not a password |
| `mfa_enabled` | Derived from an active `mfa_credentials` row; default false |
| `mfa_required` | Administrator-controlled enforcement flag; default false |
| `mfa_disabled_at` | Nullable timestamp preserving when MFA was last turned off |
| `disabled_at` | Null when the operator can authenticate |
| `created_at`, `updated_at` | |

### `roles`, `permissions`, `user_roles`, `role_permissions`

- Role names are unique. Permission names are unique and stable (`incidents.read`, `response.approve`, and similar).
- `user_roles` is unique on `(user_id, role_id)`.
- `role_permissions` is unique on `(role_id, permission_id)`.
- A permission check is a join through these tables. Superuser bypasses are not implicit.

Initial roles, seeded by the Phase 2 migration rather than hidden in code (ADR-017):

| Role | Intent |
| --- | --- |
| `Super Administrator` | All seeded permissions; bootstrap operator role |
| `SOC Administrator` | Operator and session administration, audit read |
| `SOC Analyst` | Investigate and comment once investigation permissions exist; no Phase 2 administration rights |
| `SOC Viewer` | Read-only access once read permissions exist; no Phase 2 administration rights |

Phase 2 seeds only `users.read`, `users.write`, `sessions.read`, `sessions.revoke`, and `audit.read`. Specialist roles for detection engineering, approval, and audit-only access can be added when those features and their authorization tests exist. Unused permissions are not seeded early just to look complete.

### `sessions`

| Column | Notes |
| --- | --- |
| `id` | UUID |
| `user_id` | Foreign key |
| `refresh_token_hash` | Hash of the current refresh token |
| `csrf_token_hash` | Hash of the refresh CSRF token |
| `family_id` | UUID shared by rotated tokens from one login |
| `replaced_by_session_id` | Rotation chain. Nullable foreign key to `sessions.id`; a new session is inserted before the predecessor points at it |
| `user_agent`, `ip_address` | Recorded for audit, not for authorization by themselves |
| `expires_at`, `revoked_at`, `reuse_detected_at`, `last_used_at` | Reuse sets `reuse_detected_at` and revokes the family |
| `created_at` | |

Unique index on `refresh_token_hash`. Composite indexes exist on `(family_id, revoked_at)` and `(user_id, revoked_at)`, plus single-column indexes on `user_id`, `family_id`, `refresh_token_hash`, and `expires_at`.

### `audit_logs`

Append-only. `actor_user_id` nullable for collector or system actions, with `actor_type` constrained to `user`, `collector`, or `system`. Includes `action`, `target_type`, `target_id`, `source_ip`, `request_id`, and a `jsonb` context that must already be redacted. Indexed on `action`, `actor_user_id`, and `created_at`. No update path in the application.

## Directory and assets

### `identities`

Monitored principals. Not login accounts for KERBSENTRA.

| Column | Notes |
| --- | --- |
| `id` | UUID |
| `source` | `active_directory` or another documented connector |
| `object_guid` | Directory identifier when known. Unique with `source` |
| `sam_account_name`, `user_principal_name`, `sid` | Nullable depending on object type |
| `kind` | `user`, `privileged_user`, `service_account`, `computer`, `decoy` |
| `enabled` | Last known directory state |
| `privilege_tier` | Explainable label such as `standard`, `server_admin`, `domain_admin`. Not a risk probability |
| `last_logon_at`, `password_last_set_at`, `when_created` | Nullable |
| `data_class` | `lab_live`, `synthetic_fixture`, or `demo` |
| `lab_authorization_id` | Required when `kind` is `decoy` |
| `created_at`, `updated_at` | |

Decoy rows are rejected by a check constraint unless a lab authorization record exists. Production directory sync must not set `kind` to `decoy`.

### `identity_groups`

Directory groups. Unique on `(source, object_guid)` when the GUID is present.

### `identity_memberships`

Unique on `(identity_id, group_id, observed_on)`. Closing a membership sets `removed_at` rather than deleting history. This is membership history, so the unique key includes the observation start.

### `assets`

Computers, domain controllers, and other monitored hosts. `asset_type` includes `workstation`, `server`, and `domain_controller`. `criticality` is an analyst-or-sync label (`low` through `critical`), stored separately from risk score. Unique on `(source, object_guid)` when known.

### `identity_risk_history`

Append-only score explanations.

| Column | Notes |
| --- | --- |
| `identity_id` | Foreign key |
| `score` | Numeric value of the documented formula |
| `factors` | `jsonb` list of factor name, weight, and contributing record ids |
| `method_version` | Formula version |
| `calculated_at` | |

The current score is the latest row, not a hidden column that can drift from its explanation.

### `lab_authorizations`

Supporting table. Named lab, approver, scope, `valid_from`, `valid_until`, and a reference to the approval record outside the database (ticket or change id). Decoys and live response targets point here.

## Telemetry

### `event_sources`

A collector or forwarded source. `source_type` is `windows_event_log`, `sysmon`, `wazuh`, or a later documented type. `data_class` uses the same three labels as identities. Authentication material is not stored; `credential_ref` is an environment-secret name.

### `telemetry_health`

One row per source check: `checked_at`, `status`, `last_event_at`, `lag_seconds`, `clock_skew_seconds`, `events_received`, and `detail`. This is how the trust monitor avoids inventing health.

### `raw_events`

| Column | Notes |
| --- | --- |
| `id` | UUID |
| `event_source_id` | Foreign key |
| `received_at` | Server clock |
| `source_timestamp` | Timestamp claimed by the source, nullable if unparsable |
| `payload` | Original `jsonb` |
| `payload_sha256` | Hex SHA-256 of the canonical raw bytes |
| `idempotency_key` | Collector-supplied or derived key |
| `data_class` | |
| `parse_status` | `accepted`, `duplicate`, `malformed` |

Unique on `(event_source_id, idempotency_key)`. Malformed payloads are retained with `parse_status = malformed` so test and audit reviews can see them. They do not become normalized events.

### `normalized_events`

| Column | Notes |
| --- | --- |
| `id` | UUID |
| `raw_event_id` | Foreign key, unique. One normalized event per accepted raw event |
| `event_source_id` | Denormalized for query cost, must match the raw event's source |
| `occurred_at` | UTC timestamp used by detection |
| `ingested_at` | |
| `clock_skew_seconds` | Nullable |
| `provider` | `security`, `sysmon`, `wazuh`, or other |
| `event_code` | Windows event ID or vendor code, as text |
| `action` | Short canonical verb |
| `outcome` | `success`, `failure`, `unknown` |
| `identity_id`, `target_identity_id`, `asset_id` | Nullable foreign keys |
| `source_ip` | `inet`, nullable |
| `session_ref` | Logon or session identifier from the event, not a KERBSENTRA `sessions.id` |
| `mitre_technique` | Nullable hint from the source. Detection mappings live with rules and alerts |
| `attributes` | Remaining normalized fields |
| `data_class` | Copied from the raw event |

Indexes: `(occurred_at)`, `(identity_id, occurred_at)`, `(asset_id, occurred_at)`, `(source_ip, occurred_at)`, `(event_code, occurred_at)`.

### `event_entities`

Supporting link table when one event references several principals or hosts. Unique on `(normalized_event_id, entity_type, entity_id, role)`.

## Detection

The tables below are implemented by migrations `0004_phase5_detections` and `0005_alert_assignment`. Phase 5 keeps alerts linked to normalized events by id and identity/asset fields as text. Migration `0006_phase6_integrations` later adds nullable entity foreign keys. Phase 7 deterministically consumes those links as additive metadata for correlation and investigation; Phase 5 text fields remain authoritative for detection semantics.

### `detection_rules`

Stable identity of a rule: `rule_key` unique (`KS-WIN-0001` style), `title`, `description`, `severity`, `required_sources`, `mitre_techniques`, `false_positive_notes`, and `enabled`.

### `detection_versions`

Immutable published body. `version` unique per rule. `conditions`, `thresholds`, `window_seconds`, `correlation`, and `sigma_yaml` nullable when the rule is native rather than Sigma. `content_sha256` of the canonical version body. `published_at` and `published_by`.

### `detection_tests`

`version_id`, `name`, `expectation` (`positive` or `negative`), `fixture_ref` pointing at a committed synthetic fixture, and `last_result` (`pass`, `fail`, `not_run`) with `last_run_at`. A rule is not described as tested when every row is `not_run`.

### `alerts`

| Column | Notes |
| --- | --- |
| `id` | UUID |
| `rule_id`, `detection_version_id` | Foreign keys; the API also exposes immutable `rule_key` and `rule_version` |
| `status` | `new`, `investigating`, `resolved`, `false_positive` |
| `assigned_to` | Nullable reviewer reference |
| `severity` | Copied from the version at creation time |
| `identity_name`, `target_identity_name`, `asset_name`, `source_ip` | Text references retained until identity and asset phases |
| `dedupe_key`, `group_key` | Deterministic suppression and grouping keys |
| `occurred_at`, `detected_at`, `created_at`, `updated_at` | UTC timestamps |
| `detail`, `mitre_techniques` | Stored detection output and mapped techniques |

### `alert_evidence`

Supporting table. Unique on `(alert_id, normalized_event_id)`. This is the trace from an alert back to events.

`alert_notes` and `alert_feedback` store analyst notes and labeled feedback with author references and timestamps. Feedback is an analyst label and never silently edits a rule.

### `detection_evaluations`

Supporting table for `not_evaluable` and clean replays: `detection_version_id`, `window_start`, `window_end`, `result` (`match`, `no_match`, `not_evaluable`), `reason`, and `created_at`.

### `identity_baselines` and `identity_anomalies`

Phase 7 implements statistical behavior analytics. `identity_baselines` stores `identity_id`, `feature`, `method`, `method_version`, `baseline_start`, `baseline_end`, `sample_size`, `parameters`, `sufficiency`, `data_class`, and `built_at`. `identity_anomalies` stores a nullable `baseline_id`, feature, method and method version, analysis window, `observed`, `comparison`, `reason`, `sufficiency`, evidence references, `data_class`, and `detected_at`.

These rows are statistical only. They are never alerts or deterministic detections, and they are never given `confidence = deterministic`.

## Incidents, evidence, and response

These tables are **implemented** by Phase 9 migration `0009_phase9_incidents_response` (down revision `0008_phase8_ai_investigations`). They are local case and simulation records; no live response target is connected.

| Table | Key contents and constraints |
| --- | --- |
| `incidents` | UUID id; `title`; severity `low`/`medium`/`high`/`critical`; status `new`, `investigating`, `contained_simulated`, `closed`; `assigned_to` and `opened_by` user foreign keys; `closed_at`, `closure_summary`, and timestamps. Indexed by status/created, severity/created, and assignee/created. Allowed transitions are `new -> investigating`, `new -> closed`, `investigating -> contained_simulated`, `investigating -> closed`, and `contained_simulated -> closed`; closing requires a summary and illegal transitions are rejected and audited. No reopen or live containment state. |
| `incident_events` | Case links to exactly one stored alert or normalized event, with `relation` `trigger`, `context`, or `analyst_added`, `added_by`, and timestamps. Unique on `(incident_id, normalized_event_id, relation)` and `(incident_id, alert_id, relation)`. |
| `incident_notes` | `incident_id`, `author_user_id`, `body`, and `created_at`. Notes are case commentary, not evidence. |
| `evidence` | `incident_id`, nullable `normalized_event_id`, 64-character hex `sha256`, `source_type` (`event`, `upload`, `export`), `source_identifier`, `collected_at`, `collected_by`, `storage_ref`, `data_class`, `mime_type`, `byte_size`, and `original_filename`. Unique on `(incident_id, normalized_event_id)`. Event evidence hashes canonical event bytes; upload evidence hashes raw bytes. Uploaded bytes are stored under `backend/var/evidence` (tests use `backend/var/evidence-test`), outside the web root and gitignored. |
| `evidence_custody` | `evidence_id`, `action` (`collected`, `transferred`, `verified`, `exported`), `actor_user_id`, `at`, `detail` JSONB, computed `sha256`, and `matched`. Append-only in the application; verification recomputes the hash and appends match state. This is integrity metadata, not resistance to a privileged database or backup writer. |
| `playbooks` | Unique `key`, `title`, `description`, `mode` (`simulation` or `live`), `action_type` (`disable_account`, `lock_account`, `block_ip`, `revoke_sessions`), `enabled`, and timestamps. Four enabled simulation playbooks and one disabled reserved live playbook are seeded. |
| `response_approvals` | `playbook_id`, `incident_id`, `requested_by`, `approved_by`, typed target and `target_identifier`, `environment_name`, `status` (`pending`, `approved`, `rejected`, `expired`, `consumed`), `reason`, `decided_at`, `expires_at`, and `consumed_at`. A check constraint requires `approved_by <> requested_by`; execution requires a different operator again and consumes the approval once. |
| `response_executions` | One row per approval (unique `approval_id`), with incident/playbook foreign keys, `mode`, `status` (`queued`, `succeeded`, `failed`, `rolled_back`), timestamps, `result`, `rollback_detail`, and `actor_user_id`. Live rows require `lab_authorization_id`; Phase 9 creates only simulation rows whose result states that no external change was made. |

New permissions are `incidents.read`, `incidents.write`, `evidence.read`, `evidence.write`, `response.read`, `response.request`, `response.approve`, and `response.execute`. Reads are granted to all four roles; write/request to Super Administrator, SOC Administrator, and SOC Analyst; approve/execute only to Super Administrator and SOC Administrator. No live-response permission is seeded. Reads and writes use audited permission dependencies so denials produce action codes.

## Threat intelligence and AI

### `threat_indicators`

Implemented by Phase 10. `indicator_type` is limited to `ip`, `domain`, and `sha256`; normalized `value` is unique with type; `first_seen_at` defaults to now; `data_class` is limited to `lab_live`, `synthetic_fixture`, and `demo`.

### `threat_enrichments`

Implemented by Phase 10. `indicator_id` foreign key with cascade delete, `provider` limited to `fixture` or `http`, `provider_ref`, `fetched_at`, `expires_at`, `confidence`, `attribution`, and `status` limited to `active`, `invalid_output`, and `unavailable`. The `raw` `jsonb` column stores only a validated attribution subset; the raw provider body is not returned or stored verbatim. Unique on `(indicator_id, provider, provider_ref, fetched_at)` and indexed on `(indicator_id, fetched_at)`. Absence of an active unexpired row means the indicator has no current reputation. The application must not synthesize a provider payload.

### `detection_feedback_reviews`

Implemented by Phase 10. `feedback_id` foreign key to `alert_feedback` with cascade delete, unique per feedback row, `rule_key`, nullable `rule_version`, `status` limited to `open`, `reviewed`, `rule_change_proposed`, and `closed_no_change`, nullable `reason`, nullable `reviewed_by`, and timestamps. Indexed on `(status, created_at)`. Reviews are advisory snapshots and never edit a rule or version.

### `investigation_quality_reviews`

Implemented by Phase 10. `run_id` foreign key to `investigation_runs` with cascade delete, `method_version` (`phase10-quality-v1`), `status` limited to `passed`, `needs_review`, `invalid_output`, and `unavailable`, strict `result` and `recommendations` `jsonb`, and `created_at`. Unique on `(run_id, method_version)` and indexed on `(run_id, created_at)`.

### `model_configurations`

`provider` (`ollama` or a later provider), `model_name`, `base_url`, `enabled`, and `secret_ref` nullable. Only one row may be enabled. The base URL for local Ollama stays on a private address.

### `investigation_runs`

Supporting table. `model_configuration_id` nullable, `status` (`completed`, `invalid_output`, `unavailable`), `request_sha256`, `response` validated `jsonb` nullable, `error`, `created_by`, `created_at`. Phase 9 adds a nullable `incident_id` foreign key with an `(incident_id, created_at)` index; AI remains subject-scoped to an identity or asset and gains no incident-note or upload context. The request hash lets analysts see what class of context was sent without storing a second full copy of secrets. The sanitized request body may be stored only if a redaction test covers it.

### `integration_configurations`

`kind` (`wazuh`, `active_directory`, `threat_intel`, or later), `name`, `settings` `jsonb` with non-secret fields, `secret_ref`, `enabled`. Unique on `(kind, name)`. This table remains unimplemented; Phase 10 uses environment settings and secret references only and does not claim a configuration-writing API.

## Ownership and deletion

| Data | Owner | Retention default | Deletion |
| --- | --- | --- | --- |
| Operators and roles | Administrator | Life of the deployment | Disable first. Hard delete only when audit policy allows, and audit rows keep the actor id |
| Sessions | The operator and the authentication service | Refresh lifetime, then 30 days of revoked rows | Delete expired revoked sessions except those with `reuse_detected_at`, which follow audit retention |
| Audit logs | Security administration | 365 days | Archive then delete by the retention job. No analyst edit |
| Raw and normalized events | Ingestion service | 90 days for lab, configurable | Delete in source-and-time batches. Alerts that still reference an event block deletion or snapshot the cited fields into evidence first |
| Alerts, incidents, evidence metadata | Incident process | 365 days after closure | Evidence bytes and metadata follow the incident. Hash and custody history follow audit retention |
| Detection content | Detection engineering | Kept while the rule exists | Versions are not edited. A rule can be disabled |
| Threat indicators and enrichments | Integration service | Provider expiry for enrichments, then 30 days; indicators follow the newest retained enrichment | Delete expired cache rows and orphaned indicators by retention job |
| Detection feedback reviews | Detection engineering | Same as the source alert feedback | Delete with the source feedback row; reviews do not edit rule versions |
| Investigation quality reviews | Investigation feature | Same as the AI run | Delete with the stored AI run; quality output never becomes evidence |
| AI runs | Investigation feature | Same as the incident | Delete with the incident. Provider logs are out of band and must be covered by the Ollama host policy |
| Identity risk snapshots and indicators | Phase 7 analytics | 90 days for lab-derived rows, configurable | Delete in identity-and-time batches by the retention job. Snapshots are immutable while retained; indicators cascade with their snapshot |
| Correlations and correlation evidence | Phase 7 analytics | 90 days for lab-derived rows, configurable | Delete when the source event or alert retention window closes. Evidence rows cascade with the correlation; no source record is rewritten |
| Identity privilege observations | Phase 7 analytics | Same as the source event or alert, 90 days for lab by default | Delete with the source event or alert. No directory write is performed when observations age out |
| Identity baselines and anomalies | Phase 7 analytics | 90 days for lab-derived rows, configurable | Delete by feature and analysis window. Anomalies are statistical observations and never become alerts during retention |

Backup strategy, documented in [BACKUP_RESTORE.md](BACKUP_RESTORE.md) and locally verified in [PHASE_12_REPORT.md](PHASE_12_REPORT.md):

- PostgreSQL logical backup with `pg_dump`; operators must store dumps encrypted in an access-controlled location separate from the database host and schedule backups according to their retention policy.
- One disposable restore test passed using an equivalent plain-SQL `pg_dump | psql` stream into `restore_test`; public table counts matched `47`/`47` and the database was dropped. This is not full disaster-recovery evidence.
- Evidence bytes live outside PostgreSQL in the private `evidence_data` volume and require a separate coordinated volume backup. Restoring only PostgreSQL does not restore evidence bytes.
- OpenSearch is N/A under PD-001 and is not a backup source. Redis is not backed up except for operational convenience; losing Redis must not lose events or audits.
- Database role separation, backup tamper resistance, off-host restore, and evidence volume restore remain unimplemented or untested. A privileged database or backup writer can still alter records.

## Phase 2 subset

The first migration creates only what authentication and audit need:

- `users`
- `roles`
- `permissions`
- `user_roles`
- `role_permissions`
- `sessions`
- `audit_logs`

Later migrations add the rest in the phase that writes to those tables. Adding every table in Phase 2 would leave a schema nothing uses.

Migration `0001_phase2_authentication` was applied, rolled back, and reapplied against PostgreSQL 17 on 25 November 2026. Verification found 8 public tables including `alembic_version`, and seed counts of 4 roles, 5 permissions, and 10 role-permission links. No Phase 3+ table was created.

## Phase 6 subset

Migration `0006_phase6_integrations` adds:

- `lab_authorizations`: lab name, scope JSON, authorizer, approving operator, start/expiry/revocation times, notes, and status. No secrets are stored.
- `integration_statuses`: one row per Wazuh/directory connector, with mode, status, endpoint, secret reference name, API version, validation/sync/success/error timestamps, counts, and detail. Secret values are never stored.
- `identities`: monitored directory or event-derived principals, with source, kind, GUID/SID/UPN/SAM metadata, data class, sync flag, and observation metadata.
- `assets`: monitored hosts, with source, type, GUID, hostname/FQDN/IP metadata, criticality, data class, sync flag, and observation metadata.
- Nullable `identity_id`, `target_identity_id`, and `asset_id` on `normalized_events` and `alerts`.
- Six new permission rows and their role mappings.

Authority for events/alerts remains: Phase 5 text fields for detection semantics, raw-event references for traceability, and entity links that Phase 6 introduced for inventory. Phase 7 now consumes those links as additive metadata for deterministic correlation; it does not change Phase 5 detection semantics. Directory sync upserts by `(source, object_guid)` and does not delete missing objects automatically.

## Phase 7 subset

Migration `0007_phase7_identity_intel` adds seven tables. They are analytics results derived from stored records; PostgreSQL remains the system of record and no source event or alert is rewritten.

| Table | Key contents and constraints |
| --- | --- |
| `identity_risk_snapshots` | Identity foreign key, unique `dedupe_key`, bounded score, `category`, `status`, `sufficiency`, `calculation_version`, `config_hash`, optional window, `evidence_count`, `data_class`, and `calculated_at`. Indexed by identity/calculation time and category/calculation time. |
| `identity_risk_indicators` | Snapshot foreign key, stable indicator `key`, label, contribution, reason, `jsonb` evidence references, and `observation_kind`. Unique on `(snapshot_id, key)`. |
| `correlations` | Unique `dedupe_key`, `rule_id`, `rule_version`, basis `observed` or `inferred`, `strength`, nullable identity/target-identity/asset foreign keys, window, `identifiers`, summary, `evidence_count`, and `data_class`. |
| `correlation_evidence` | Correlation foreign key, `record_type` limited to event, alert, identity, asset, or privilege observation, `record_id`, role, and `jsonb` summary. Unique on `(correlation_id, record_type, record_id)`. |
| `identity_privilege_observations` | Identity and optional target foreign keys, observation type, source type limited to event or alert, `source_id`, `observed_at`, `detail`, and `data_class`. Unique on `(source_type, source_id, observation_type)`. |
| `identity_baselines` | Identity foreign key, feature, method, `method_version`, baseline window, `sample_size`, `parameters`, `sufficiency`, and `data_class`. Unique on identity, feature, method version, and baseline window. Statistical only. |
| `identity_anomalies` | Identity foreign key, nullable baseline foreign key, feature, method, `method_version`, analysis window, `observed`, `comparison`, reason, `sufficiency`, evidence references, and `data_class`. Unique on identity, feature, method version, and analysis window. Statistical only. |

The migration also seeds `graph.read` for all four roles and `analytics.replay` for Super Administrator and SOC Administrator. No investigation timeline table is added: timeline entries are generated from stored normalized events, alert evidence, and correlations so source provenance is not duplicated. See [ARCHITECTURE.md](ARCHITECTURE.md) and [API_DESIGN.md](API_DESIGN.md) for the corresponding service and route flow.

## Phase 8 subset

Migration `0008_phase8_ai_investigations` adds two tables and three permissions. AI rows are explanatory metadata; they do not alter detections, alerts, risk snapshots, correlations, or timeline evidence.

| Table | Key contents and constraints |
| --- | --- |
| `model_configurations` | Provider `ollama`, model name, private base URL, enabled state, secret reference, and timestamps. No secret value is stored. One row is created from environment defaults when the settings route is first read. |
| `investigation_runs` | Subject type limited to `identity` or `asset`, subject UUID, status limited to `completed`, `invalid_output`, or `unavailable`, provider, model name, canonical context SHA-256, validated response JSON, error text, actor, and timestamps. Indexed by creation time, actor/creation time, subject, and status. |

New permission rows are `ai.invoke`, `ai.read`, and `ai.configure`. See [AI_INVESTIGATION.md](AI_INVESTIGATION.md) for the context boundary and output contract. Raw provider bodies, prompts, and secret values are not columns.

## Phase 9 subset

Migration `0009_phase9_incidents_evidence_response` was applied locally; `alembic check` reported no new upgrade operations. It adds the eight incident/evidence/response tables listed above, a nullable `investigation_runs.incident_id` foreign key, eight permission rows with role mappings, and the seeded playbooks. Uploaded evidence bytes are file-system data outside the web root, not database columns; metadata and custody stay in PostgreSQL. No live-response permission, live playbook row enabled by default, live execution record, or new Python dependency is added. See [PHASE_9_REPORT.md](PHASE_9_REPORT.md).

## Phase 10 subset

Migration `0010_phase10_workbench` is applied locally at Alembic head; `python -m alembic check` reported `No new upgrade operations detected.` It adds `threat_indicators`, `threat_enrichments`, `detection_feedback_reviews`, and `investigation_quality_reviews`, two permission rows (`intel.read`, `intel.write`) with role mappings, and the indexes/constraints listed above. Coverage categories, telemetry-gap context, and risk-history factor detail are derived from existing tables and add no new coverage/gap/risk table. No provider secret, raw provider body, API key, token, live-response record, or new Python dependency is added. See [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

## Phase 11 subset

Migration `0011_phase11_security_hardening` is applied locally at Alembic head; `python -m alembic check` reported `No new upgrade operations detected.` It adds `users.mfa_required`, `users.mfa_disabled_at`, `mfa_credentials`, and `mfa_recovery_codes`, and recreates `ck_audit_logs_actor_type` to permit `anonymous` audit actors. No detection, risk, incident, evidence, AI, intel, or workbench table is renamed or deleted, and no new permission row is added. See [PHASE_11_REPORT.md](PHASE_11_REPORT.md).

| Table | Key contents and constraints |
| --- | --- |
| `mfa_credentials` | One row per user with method limited to `totp`, status `pending`/`active`/`disabled`, secret material, algorithm/digits/period metadata, activation/last-used/disabled timestamps, and a unique constraint on `user_id`. The enrollment response is the only API response that returns the secret/URI. |
| `mfa_recovery_codes` | One row per recovery code with a unique code hash, user foreign key, creation time, and single-use `used_at`. Plaintext codes are returned only at enrollment/regeneration and are never stored. |

Audit rows for unauthenticated denials can now use `actor_type = 'anonymous'` with no `actor_user_id`. Audit payloads serialize UUID context values as strings and remain subject to the existing no-secret rule.
