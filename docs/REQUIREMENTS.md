# Requirements

This is the Phase 1 breakdown of the KERBSENTRA engineering prompt. IDs are stable references for later phases. A requirement is not implemented because it appears here.

## Product outcome

KERBSENTRA helps an analyst answer, from stored evidence:

1. Which identity was targeted or involved?
2. What happened before and after the suspicious event?
3. Which endpoints and accounts are connected?
4. Which privileges were observed, and which are only possible given group membership?
5. Which source events support the conclusion?
6. Which MITRE ATT&CK techniques are mapped, and by which rule?
7. How confident is the investigation, and what is that confidence based on?
8. What should be checked next?
9. Which response actions need a person to approve them?

## Actors

| Actor | Description |
| --- | --- |
| Analyst | Investigates alerts and incidents within granted permissions. |
| Detection engineer | Authors, versions, replays, and evaluates rules. |
| Administrator | Manages operators, roles, integrations, retention, and model settings. |
| Collector | Authenticated lab component that submits telemetry. |
| Approver | Operator permitted to approve a response simulation or, later, a live action. |
| Model provider | Optional local Ollama process. Untrusted for decisions. |

## Functional requirements

### Platform and access

| ID | Requirement | Phase |
| --- | --- | --- |
| FR-AUTH-01 | Operators authenticate with a password stored as an Argon2id hash. | 2 |
| FR-AUTH-02 | Access tokens expire quickly. Refresh tokens rotate and reuse is detected. | 2 |
| FR-AUTH-03 | Sessions can be revoked and revocation is auditable. | 2 |
| FR-AUTH-04 | Every mutating and sensitive read API checks a permission on the server. | 2 onward |
| FR-AUTH-05 | MFA can be configured for operators. Enforcement is optional per environment until policy says otherwise. | 11 |
| FR-ADM-01 | Administrators manage users, roles, and permissions. | 11 |
| FR-ADM-02 | Login and administration actions are written to the audit log. | 2, expanded later |
| FR-ADM-03 | Model, integration, and retention settings are configurable without code changes. Secret values are references, not stored secrets. | 10 and 11 |

### Telemetry

| ID | Requirement | Phase |
| --- | --- | --- |
| FR-ING-01 | Collectors authenticate before submitting events. | 4 |
| FR-ING-02 | Raw payloads are stored and linked to normalized events. | 4 |
| FR-ING-03 | Windows Event Log, Sysmon, and Wazuh alerts normalize into one event model. | 4 and 6 |
| FR-ING-04 | Duplicate deliveries do not create duplicate normalized events. | 4 |
| FR-ING-05 | Timestamps are stored in UTC with source time, ingest time, and clock-skew metadata. | 4 |
| FR-ING-06 | Analysts can filter and search events, and open the raw source for a normalized event. | 4 |
| FR-ING-07 | Each record is marked `lab_live`, `synthetic_fixture`, or `demo`. | 4 |
| FR-TEL-01 | The telemetry trust view shows gaps, delay, duplicates, volume shifts, clock drift, and disconnected or failing sources when that data exists. | 10 |

### Detection and correlation

| ID | Requirement | Phase |
| --- | --- | --- |
| FR-DET-01 | The engine evaluates the deterministic rule families named in the engineering prompt. | 5 |
| FR-DET-02 | Each rule has an ID, description, severity, required sources, conditions, thresholds, window, entity correlation, ATT&CK mapping, evidence refs, false-positive notes, and positive and negative fixtures. | 5 |
| FR-DET-03 | A rule reports `not_evaluable` when required telemetry is absent. It does not report a successful detection or a clean environment. | 5 |
| FR-DET-04 | Rules are versioned, validated, and replayable over stored events. | 5 and 10 |
| FR-DET-05 | Sigma-compatible rule text can be stored and validated. Native execution of every Sigma feature is limited to the subset the engine documents. | 5 and 10 |
| FR-BEH-01 | Baselines use a documented statistical method and separate their findings from deterministic alerts. | 7 |
| FR-COR-01 | Timelines cite the source event for each entry. | 7 |
| FR-COR-02 | The identity graph shows observed and inferred relationships separately and does not call an inferred path exploitable. | 7 |
| FR-ID-01 | The identity inventory covers users, privileged accounts, service accounts, groups, lifecycle, authentication, privilege changes, dormant accounts, and suspicious activity derived from stored data. | 6 and 7 |
| FR-RISK-01 | Identity risk is an explainable function of severity, evidence, privilege, criticality, recency, repetition, and verified remediation. The score is not presented as a probability of compromise. | 10 |

### Investigation, intel, deception, and response

| ID | Requirement | Phase |
| --- | --- | --- |
| FR-CASE-01 | Analysts create incidents, assign them, add notes, attach evidence, change status through defined transitions, and close them. | 9 |
| FR-CASE-02 | Evidence stores SHA-256, source, collector, and custody changes. | 9 |
| FR-CASE-03 | A case report can be exported from stored incident data. | 9 |
| FR-AI-01 | An investigation request returns validated JSON with summary, severity rationale, evidence, ATT&CK mapping, confidence, missing evidence, next steps, recommended actions, and limitations. | 8 |
| FR-AI-02 | The product works when the model is disabled or unreachable. | 8 |
| FR-AI-03 | AI text is untrusted. It cannot execute commands, change configuration, disable accounts, or block addresses. | 8 and 9 |
| FR-TI-01 | IP, domain, and hash enrichment come from a configured provider, with confidence, source, and expiry. Empty provider configuration yields no invented indicator. | 10 |
| FR-DEC-01 | Decoy identities exist only in an authorized lab, and access to them creates an alert and preserves evidence. | 6 and 9 |
| FR-RSP-01 | Account disable, account lock, IP block, and session revocation exist first as simulations. | 9 |
| FR-RSP-02 | A live response requires allowlisting, permission, human approval, target checks, confirmation, audit, failure handling, and rollback where the target supports it. | 9 and 11 |
| FR-RSP-03 | Unauthorized response calls are rejected and audited. | 9 |

### Analyst experience

| ID | Requirement | Phase |
| --- | --- | --- |
| FR-UX-01 | The command center shows counts and trends from the database, or it labels demo data. | 3, with live metrics as data exists |
| FR-UX-02 | Navigation matches the engineering prompt, and a destination appears only after it works. | 3 onward |
| FR-UX-03 | Tables search and filter. Screens have empty, loading, and error states. Destructive actions confirm. | 3 onward |
| FR-UX-04 | Coverage views distinguish covered, partial, untested, and missing-telemetry techniques. | 10 |
| FR-QA-01 | The investigation quality assistant recommends missing checks and does not fill in evidence. | 10 |

## Non-functional requirements

| ID | Requirement |
| --- | --- |
| NFR-SEC-01 | Authorization, validation, and secret handling are server-side. |
| NFR-SEC-02 | Security headers, strict CORS, rate limits, and parameterized queries are part of the API foundation and are extended as features appear. |
| NFR-SEC-03 | The project never claims to be fully secure or bug-free. Residual risk stays documented. |
| NFR-REL-01 | Detection remains available when Redis, OpenSearch, or Ollama is unavailable, with an explicit degraded behavior for the feature that depends on that service. |
| NFR-DATA-01 | Schema changes ship as Alembic migrations. |
| NFR-DATA-02 | Primary keys are UUIDs. Foreign keys, uniqueness, and indexes match the database design. |
| NFR-OBS-01 | Logs are structured and avoid secrets. |
| NFR-DEP-01 | Dependencies are pinned and lockfiles are committed in the phase that introduces them. |
| NFR-TEST-01 | A completed phase runs its formatter, linter, type checker, and tests, and reports the real results. |
| NFR-A11Y-01 | The interface targets accessible contrast, keyboard use, and labeled controls. Automated checks begin with the frontend phase. |
| NFR-OPS-01 | Backend data services are not exposed to the public internet. |
| NFR-LAB-01 | Attack simulations use isolated synthetic or authorized lab data. The repository does not contain live production captures. |

## Data classes

| Class | Meaning | Allowed use |
| --- | --- | --- |
| `lab_live` | Events from an authorized lab the operator controls | Investigation features once ingestion exists |
| `synthetic_fixture` | Hand-built positive and negative detection cases | Tests and replay |
| `demo` | Clearly fake records for an empty-product walkthrough | Screens that display a demo label |

There is no silent fallback from one class to another.

## Out of scope for the current phase

Phase 1 does not deliver login, a database, event ingestion, detections, a UI, Docker Compose, CI, lab integration, AI calls, or response actions.

The following stay out of scope until their own design is accepted:

- Multi-tenant SaaS
- Autonomous response
- A claim of ATT&CK coverage beyond rules that have fixtures and available telemetry
- Production Active Directory decoys
- Mobile clients
- Customer-managed production telemetry from networks the project does not operate

## Acceptance mapping

Phase acceptance criteria for all 12 phases are in [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md). Final product acceptance from the engineering prompt is the gate after Phase 12, not a Phase 1 claim.
