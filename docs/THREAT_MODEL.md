# Threat model

This is the Phase 1 threat model for KERBSENTRA. It guides later implementation. It is not a penetration test, and it is not evidence that controls exist. Controls land in the phase named in [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md). Residual risks stay even after those phases.

The model covers authentication, ingestion, event processing, AI, administration, and response. Those are the workflows the engineering prompt requires to be threat-modeled.

## Assets

| Asset | Why it matters |
| --- | --- |
| Operator credentials and sessions | Control the product and its response actions. |
| Directory identities and privilege data | Reveal who can administer the lab domain. |
| Raw security events | Contain account names, addresses, process details, and sometimes secrets that should never have been logged. |
| Alerts, incidents, and evidence | Investigation integrity and confidentiality. |
| Detection rules | Knowledge of what the lab can and cannot see. |
| Integration and model configuration | Reach adjacent systems if secrets leak. |
| Audit and custody logs | Accountability. A privileged writer can still alter a database they control. |
| Lab Active Directory | Out of band, but a bad response action can damage it. |

## Actors

| Actor | Position |
| --- | --- |
| External attacker | No account. Reaches only intentionally published TLS endpoints. |
| Malicious or careless operator | Authenticated, limited by role. |
| Compromised collector | Can submit events as that collector. |
| Compromised model host | Can return hostile text and, if network policy is loose, call other services. |
| Privileged infrastructure operator | Can read or modify the database, backups, or host. Outside what the application can fully resist. |

## Trust boundaries

The boundaries in [ARCHITECTURE.md](ARCHITECTURE.md) apply here. In particular, the browser, the collector, and the model are outside the API's trust. PostgreSQL is inside the deployment trust boundary but is not protected from whoever holds its credentials.

## Authentication and session threats

| Threat | Effect | Mitigation in the design | Phase |
| --- | --- | --- | --- |
| Password guessing | Account takeover | Rate limits, generic login errors, Argon2id | 2 |
| Stolen access token | Short-lived API misuse | 15-minute access tokens, bearer only from memory, TLS | 2 |
| Stolen refresh token | Persistent access | HttpOnly cookie, rotation, reuse detection that revokes the family | 2 |
| Refresh reuse after theft | Hidden persistent access | Reuse marks the family and writes an audit event | 2 |
| CSRF on cookie refresh | Session riding | Same-site deployment preferred. CSRF token when a cookie is sent | 2 |
| Session fixation or unfinished logout | Continued access | Logout revokes the server-side session. Refresh hash changes on rotation | 2 |
| JWT `alg` confusion or `none` | Forged tokens | Algorithm allowlist, reject `none`, key from the environment | 2 |
| IDOR on operator or incident ids | Cross-user data access | Server-side permission checks. UUID ids are not an authorization control | 2 onward |
| Disabled operator still refreshing | Lingering access | Refresh checks `disabled_at` and `revoked_at` | 2 |

MFA is optional and was implemented in Phase 11. Until an administrator enforces it with `mfa_required`, password theft remains a residual risk for operator accounts.

## Ingestion threats

| Threat | Effect | Mitigation in the design | Phase |
| --- | --- | --- | --- |
| Unauthenticated event injection | False incidents or hidden noise | Collector authentication distinct from operator login | 4 |
| Replay of a captured batch | Duplicate or confusing timelines | Idempotency key and payload hash. Same key and payload is a no-op. Same key and different payload is 409 | 4 |
| Oversized or high-rate intake | Database or parser outage | Body limits, batch limits, per-collector rate limit, fail closed if the limiter store is down | 4 |
| Malformed logs | Parser crash or bad normalization | Store as `malformed`, skip normalization, test fixtures for broken input | 4 |
| Secret material inside an event | Secret leak through the UI or logs | Redact known sensitive attributes on display and in logs. Do not assume Windows logs are free of secrets | 4 |
| Clock skew and delayed events | Wrong detection windows | Store source time, ingest time, and skew. Show them on the event | 4 |
| Public exposure of the intake port | Direct attack on the pipeline | Bind ingestion to a private interface. Document this in deployment | 12 |
| Cross-source spoofing | One collector writes another source's identity | Bind the event source id to the authenticated collector | 4 |

## Event processing and detection threats

| Threat | Effect | Mitigation in the design | Phase |
| --- | --- | --- | --- |
| Rule treated as proof when telemetry is missing | False confidence | `not_evaluable` result, required-source metadata, UI copy | 5 |
| Statistical anomaly shown as a deterministic detection | Wrong response | Separate result types and labels | 7 |
| Inferred attack path shown as exploitable | Wrong containment | Edge basis `observed` or `inferred` only | 7 |
| Alert without source events | Unreviewable accusation | `alert_evidence` required for a match; Phase 5 stores normalized-event links | 5 |
| Unbounded replay or rule-test flood | API exhaustion | Bounded time/event/rule limits plus per-user rate limiting before queries | 5 |
| Hostile Sigma YAML or code-like structures | Arbitrary parsing or evaluation behavior | YAML is parsed as data only; unsupported fields, modifiers, conditions, and structures are rejected | 5 |
| Rule metadata tampering | Silent detection drift | Immutable versions, provenance hash for Sigma imports, and audit records | 5 |
| OpenSearch or Redis outage dropping events | Silent data loss | PostgreSQL write happens before index or queue side effects. Health shows degradation | 4 |
| Analyst feedback used as ground truth without review | Poisoned rule quality metrics | Feedback is a label with an author, not an automatic rule edit | 10 |

## AI threats

| Threat | Effect | Mitigation in the design | Phase |
| --- | --- | --- | --- |
| Prompt injection in event fields | Model ignores instructions or emits hostile recommendations | Events are data in a constrained prompt. Output must match the schema. Recommendations are not executed | 8 |
| Sensitive data sent to the model | Broader exposure of identities and events | Minimum context. No secrets, raw credential fields, or response credentials | 8 |
| Model unavailable or slow | Investigation delay interpreted as a detection failure | Detection does not call the model. The run is marked `unavailable` | 8 |
| Invalid JSON or invented evidence | Analyst trusts a fabricated fact | Pydantic validation. The UI presents model text as untrusted. Evidence lists must reference known ids or be dropped | 8 |
| Model host reaches the API or directory | Pivot | Private network. The model host has no database, directory, or response credentials | 8 and 12 |
| Automatic response from model text | Unauthorized change | No code path from an investigation run to execution | 8 and 9 |

## Administration threats

| Threat | Effect | Mitigation in the design | Phase |
| --- | --- | --- | --- |
| Privilege escalation through role edit | Full control of the product | `users.write` is limited to administrators. Role changes are audited | 11 |
| Secret pasted into integration settings | Secret in the database and backups | Settings schema rejects known secret keys. Only `secret_ref` is stored | 11 |
| Audit log tampering by the API role | Lost accountability | Append-only application behavior and a database role without update or delete on audit tables | 12 |
| CORS wildcard with credentials | Token theft from another origin | Explicit origins. Wildcard plus credentials is invalid configuration | 2 |
| Verbose errors | Information leak | Stable error codes. No SQL or trace in responses | 2 |
| Unsafe file upload | Malware stored or parsed | Type and size allowlist, stored outside the web root, no execution permission; Phase 9 adds extension/MIME/size validation, opaque storage names, and attachment-only download | 9, implemented locally |

## Response threats

| Threat | Effect | Mitigation in the design | Phase |
| --- | --- | --- | --- |
| Analyst disables a real account by mistake | Lab or production outage | Default mode is simulation. Live mode needs allowlist, authorization, confirmation of the exact target, and a second person; Phase 9 accepts only `simulation` and disables the reserved live playbook | 9, simulation implemented locally |
| Requester approves their own action | Control bypass | `approved_by` must differ from `requested_by`; Phase 9 enforces this in the service and a database constraint, and also bars the requester and approver from execution | 9, implemented locally |
| AI or compromised analyst triggers live response | Unauthorized directory change | AI cannot call execute. Execute checks permission, approval state, mode, and environment; Phase 9 rejects live/disabled playbooks and unauthorized execution with audited denial codes | 9, implemented locally |
| Replay of an approval | Repeated action | Approval is single-use and expires; Phase 9 marks an approval consumed after one execution, rechecks expiry, and audits replay attempts | 9, implemented locally |
| Wrong host or account targeted | Action hits the wrong object | Target identifier is verified against the stored identity or asset immediately before execution; Phase 9 checks target type compatibility and environment allowlist, but no live target lookup exists | 9, simulation implemented locally |
| Partial failure | Directory changed and the product thinks it failed, or the reverse | Execution status and target response are stored. Rollback only when the connector supports it, and the result says whether rollback happened | 9 |
| Decoy created in a production directory | Intentionally misleading production identity | Future decoy registration must require a current lab authorization and must not create directory objects itself. Phase 6 provides the reusable authorization gate but no decoy API | 6 and 9 |

## Threat-intelligence and workbench threats

| Threat | Effect | Mitigation in the design | Phase |
| --- | --- | --- | --- |
| Malicious or malformed provider output | False reputation, injected text, or unbounded response | Empty provider is the default; HTTP redirects are refused; timeout, content type, response size, and a strict schema are enforced; raw provider bodies are not returned or stored verbatim; output is labeled untrusted | 10, implemented locally with fixture provider |
| Indicator used as an SSRF vector | Provider call redirected to an unintended host or path | Indicator values are validated single tokens; URLs, queries, fragments, credentials, and unsupported characters are rejected; the provider URL comes only from operator settings, never from the request body | 10, implemented locally |
| Leaked API key or secret | Provider credential disclosure | Secrets come from environment or secret reference; URLs reject userinfo/query/fragment; APIs and audit records never return or log secret values | 10, implemented locally |
| Stale enrichment treated as current | Incorrect attribution from expired data | Only unexpired `active` enrichments are returned; expiry is stored per row and cache TTL is bounded | 10, implemented locally |
| Missing telemetry reported as clean coverage | False assurance that a rule was evaluated | `missing_telemetry` has precedence over other categories; telemetry health is joined to affected rules; existing telemetry gap semantics remain unchanged | 10, implemented locally |
| Feedback review silently changes detection | Unreviewed detection change or suppression | Review decisions are advisory records only; actual rule changes require the immutable version workflow; audit permissions are server-enforced | 10, implemented locally |
| Quality assistant invents evidence or triggers action | Fabricated investigation or unauthorized operation | Checks regenerate allowlisted context, reject unsupported references and MITRE ids, use a fixed recommendation catalog, and never create evidence/alerts/incidents/rules/response actions | 10, implemented locally |

## Dependency and supply-chain threats

| Threat | Effect | Mitigation in the design | Phase |
| --- | --- | --- | --- |
| Vulnerable pinned dependency | Known exploitable library | Lockfiles, update review, vulnerability scan in CI | 12 |
| Unsafe container defaults | Exposed data services or root processes | Compose review, no public ports for data stores, non-root images where practical | 12 |
| Backup stolen | Full data disclosure | Encrypted backups in a separate location. This does not exist until deployment work | 12 |

## OWASP mapping

Phase 11 used this as a test checklist. The pass/fail/N-A results are recorded in [PHASE_11_REPORT.md](PHASE_11_REPORT.md).

Application Security Verification Standard areas that apply: authentication, session management, access control, validation, cryptography, error handling, data protection, communication, configuration, and logging.

API Security Top 10 items that apply: broken object level authorization, broken authentication, broken object property level authorization, unrestricted resource consumption, broken function level authorization, sensitive business flows (response approval), server-side request forgery against enrichment and directory connectors, security misconfiguration, and improper inventory management of collector and integration endpoints.

Unsafe consumption of third-party APIs applies to threat intelligence and, if used, directory LDAP. The model is treated as an untrusted API even when it is local.

## Residual risks

These remain true after the planned controls, and the product copy must not deny them:

- A person who can change application code or database rows can forge alerts, audit entries, and hashes.
- A hash chain does not stop a privileged database or backup administrator.
- Lab telemetry is only as complete as the lab's auditing and Sysmon configuration. Missing logs look like `not_evaluable` or a telemetry gap, not like a healthy domain.
- Optional MFA leaves password-only operator access as the default until an administrator turns it on.
- Simulation mode can still mislead an analyst if the interface does not say the action did not touch the directory. The execution record and the UI both have to say `simulation`.
- Local Ollama output can be wrong, biased, or prompt-injected. Validation reduces malformed output. It does not make the summary true.
- This document is a design-time model by one engineering pass. It is not an independent security assessment.

## Phase 6 implementation status

Phase 6 added the following controls and residual risks:

| Threat | Effect | Implemented mitigation | Residual risk |
| --- | --- | --- | --- |
| Unauthorized lab-live ingestion | Events accepted outside an approved lab | `lab_live` requires a current, unrevoked lab authorization and returns 409 `lab.authorization_required`; create/revoke require `lab.authorize` and are audited | Authorization fields are operator-supplied; a compromised Super Administrator can authorize an unintended scope |
| Live connector claimed without connectivity | False assurance about Windows/AD/Wazuh coverage | Live adapters fail closed with 501 `integrations.live_unverified`; UI and status rows report fixture mode and data class | Operators must read labels; no external health probe proves the lab is absent |
| Secret value stored in integration row | Credential disclosure | `integration_statuses` stores `secret_ref` only; connector config uses environment-backed secret reference names | Secret store and live credentials are future deployment work |
| Fixture data mistaken for live telemetry | False confidence or fabricated incident evidence | Fixtures are labeled `synthetic_fixture`; Windows endpoint view says “not agent liveness”; telemetry health says there is no agent liveness signal | Downstream consumers must preserve the data-class label |
| Privilege creep through new integration permissions | Unauthorized sync, inventory access, or lab authorization | API-level RBAC separates read/write/sync/lab authority; only Super Administrator receives `lab.authorize` | UI permission checks are convenience only; server checks remain authoritative |
| Repeated fixture sync duplication | Inflated inventory or alert counts | Directory sync upserts by source/GUID; Wazuh fixture uses stable event/day idempotency keys | Simulated clocks or changed fixture payloads can still create new observations |
| Missing directory objects silently deleted | Unintended inventory loss | Reconciliation never deletes objects absent from the fixture snapshot | Stale records remain until an explicit future retention policy is implemented |
| Over-broad event or inventory reads | Sensitive identity/host detail exposed to low-privilege roles | Cursor pagination, typed filters, `identities.read`/`assets.read`, and permission-gated routes | Text fields and raw payloads remain accessible to their existing higher privileges |
| Unverified live adapter called accidentally | Network call or false connection claim | No network client is wired into adapter execution; unsupported live mode returns a stable error | Future live work must add allowlisted endpoints, timeouts, TLS validation, and SSRF controls before enabling it |

No decoy registration, live response, live directory write, live Wazuh connection, OpenSearch, secret store, or public deployment exists in Phase 6. The authorization guard is available for future decoy work, but calling it a decoy implementation would be false.

## Phase 7 implementation status

Phase 7 adds deterministic identity intelligence over stored evidence. Route and permission details are in [API_DESIGN.md](API_DESIGN.md); the evidence flow is in [ARCHITECTURE.md](ARCHITECTURE.md).

| Control area | Status | Implemented mitigation | Residual risk |
| --- | --- | --- | --- |
| Deterministic risk | Implemented | Risk snapshots record score, category, status, sufficiency, calculation version, config hash, window, and typed evidence references. Missing telemetry yields `insufficient_telemetry` or `unknown`, never a clean pass. | A risk score is a derived prioritization, not proof of compromise or of a successful attack path. |
| Graph RBAC | Implemented | `/api/v1/correlations` and `/api/v1/correlations/graph` require `graph.read` on every request. Edges expose only `observed` or `inferred` basis and supporting record ids; there is no `exploitable` flag. | Any role with `graph.read` can view stored correlations. Clients can still misread inferred relationships as traversal paths. |
| Source-event timeline | Implemented | Timeline entries are assembled from stored normalized events, alerts, alert evidence, and correlations. Every entry has a mandatory `source_event_id`, timestamp reliability, clock skew, severity, and data class. | A reconstructed sequence is not a proven attack chain; delayed or missing events can distort ordering. |
| Statistical anomaly labeling | Implemented | Baselines and anomalies include method, method version, sample size, sufficiency, comparison, and evidence. Anomalies are labeled `statistical` and are never written as alerts or deterministic detections. | Statistical methods can produce false positives or false negatives even when labeled correctly. |
| Replay authorization | Implemented | `analytics.replay` is limited to Super Administrator and SOC Administrator. Risk recalculation and correlation replay are bounded, idempotent, and audited with actor, target, and request context. | Administrators can run replay over stale or incomplete inputs; no scheduler keeps results fresh automatically. |
| Evidence traceability | Implemented | Risk indicators and correlation evidence reference event, alert, identity, asset, or privilege-observation ids. Phase 5 text fields remain authoritative for detection semantics; Phase 6 entity links are additive correlation metadata. | Inferred evidence without a UUID is summarized but not stored as a typed edge, and deleted source records degrade later review. |

Phase 7 adds no AI analysis, response execution, live directory or Wazuh connection, live telemetry claim, or proven attack path.

Additional Phase 7 residual risks:

- Risk snapshots and correlations are point-in-time records. Without a scheduler or live intake, they become stale until an authorized recalculation or replay runs.
- Inferred edges describe shared identifiers, directory, or session relationships. They do not prove exploitability, lateral movement, or operator intent.
- Statistical baselines can produce false positives and false negatives; small samples are marked insufficient and must not be promoted to detections.
- Missing telemetry produces `not_evaluable`, `insufficient_telemetry`, `unknown`, or an explicit limitation. A quiet graph or timeline is not a healthy domain.
- Graph and timeline views can be misinterpreted as a proven attack path. The UI and API limitations must keep saying that edges are stored correlation evidence and timelines are reconstructed investigation sequences.

## Phase 8 implementation status

Phase 8 adds an optional AI investigation assistant over stored Phase 7 context. Route and permission details are in [API_DESIGN.md](API_DESIGN.md); the context boundary and output contract are in [AI_INVESTIGATION.md](AI_INVESTIGATION.md).

| Control area | Status | Implemented mitigation | Residual risk |
| --- | --- | --- | --- |
| Optional AI | Implemented | `AI_ENABLED=false` by default; disabled invoke returns 409 `ai_disabled` without constructing a provider; deterministic paths never call the AI path. | An administrator can enable AI; operators must still review output. |
| Model host boundary | Implemented | Private/loopback IP literal base URL, no userinfo/query/fragment/path traversal, timeout, response-size limit, and narrow provider interface. | A compromised private model host can still return hostile text; live provider behavior is unverified. |
| Prompt/data injection | Implemented | Allowlisted context fields, control-character cleaning, truncation, typed evidence catalog, and explicit untrusted-data instruction boundary. Stored records are data, not instructions. | A model may still misinterpret allowed text; validation limits IDs and fields, not reasoning quality. |
| Output integrity | Implemented | Strict JSON schema with exact fields, extra-field rejection, closed-world evidence refs, local MITRE allowlist, and non-executing action types. Invalid output is persisted without a response object. | Valid IDs do not prove that the explanation or mapping is correct. |
| AI RBAC and audit | Implemented | `ai.read`, `ai.invoke`, and `ai.configure` enforced server-side; invoke/configure actions audited; UI controls are permission-aware only. | Any role with invoke can consume provider capacity; rate limiting is per process until deployment adds shared state. |
| No response execution | Implemented | AI service has no import or call path to incidents, playbooks, approvals, directory writes, IP blocks, or session revocation; UI provides no response controls. | Recommended actions are human review prompts and can still be misread as instructions to act. |

Phase 8 adds no live provider verification, incident management, response execution, live directory or Wazuh connection, live telemetry claim, or proven attack path.

Additional Phase 8 residual risks:

- In-memory per-operator rate limiting is per API process; a multi-replica deployment needs shared rate-limit state.
- No live Ollama server was available during verification, so model availability, latency, and behavior remain unverified.
- The MITRE allowlist is local and versioned by configuration, not a live catalog.
- Model explanations can be confidently wrong even when every evidence reference is valid.
- A privileged operator can retarget the model to another private host; network policy remains a deployment control.

## Phase 9 implementation status

Phase 9 adds incident, evidence, and simulation-only response controls over stored records. Route and permission details are in [API_DESIGN.md](API_DESIGN.md); the schema is in [DATABASE_DESIGN.md](DATABASE_DESIGN.md).

| Control area | Status | Implemented mitigation | Residual risk |
| --- | --- | --- | --- |
| Incident authorization | Implemented | `incidents.read` and `incidents.write` are server-enforced; unauthorized reads/writes are audited with denial action codes through `require_audited_permission`; only Super Administrator, SOC Administrator, and SOC Analyst receive write. | Any role with read can view cases; UI permission controls are convenience only. |
| Workflow integrity | Implemented | Transitions are limited to `new -> investigating`, `new -> closed`, `investigating -> contained_simulated`, `investigating -> closed`, and `contained_simulated -> closed`; closing requires a closure summary; illegal transitions are rejected and audited. | No reopen path exists; a privileged database writer can still change stored status. |
| Evidence upload and storage | Implemented | Event evidence uses canonical event bytes; uploads enforce extension/MIME/size validation with opaque names; files are outside the web root under `backend/var/evidence` (tests use `backend/var/evidence-test`) and gitignored; download is attachment-only. | No malware scanning or content sandbox is present; validation narrows accepted inputs but does not prove a file is safe. |
| Hash and custody | Implemented | SHA-256 on collection, explicit verification that recomputes the hash, and append-at-the-application-layer custody entries with match state. | Integrity metadata only: it is not tamper-proof against privileged database or backup writers, and no detached backup protection exists. |
| Response simulation | Implemented | Only enabled simulation playbooks are listed/requested/executed; `RESPONSE_MODE` accepts only `simulation`; results state that no external change was made; no live-response permission is seeded. | Simulation records can still be misread as real containment unless the explicit UI/API wording is read. |
| Second-person approval | Implemented | Requester cannot approve or execute, approver cannot execute, expiry is checked, approvals are single-use via `consumed_at`, and replay/self-approval/self-execution attempts are audited. | Administrators who collude can still approve one another; approval identity rests on operator accounts. |
| AI-to-response boundary | Implemented | `investigation_runs.incident_id` is nullable; AI remains subject-scoped; incident investigation routes require `incidents.read` plus `ai.invoke` or `ai.read`; AI output never triggers response. | An analyst can misread model recommendations as instructions; the thin link adds no new model context. |

Additional Phase 9 residual risks:

- No live directory, firewall, proxy, network, or session endpoint is connected, so target existence, exact object identity, rollback, and partial failure cannot be verified in this build.
- Hash/custody records and audit rows depend on database and backup access controls that are future deployment work.
- Prior phase limitations are preserved: no live Wazuh/indexer/forwarder/Sysmon/directory integration, no OpenSearch/Redis/Celery/Compose claims, and no independent security assessment.

## Phase 10 implementation status

Phase 10 adds no-provider-first threat intelligence, coverage/workbench derivation, feedback review, risk-history explanation, and deterministic quality checks. Route and permission details are in [API_DESIGN.md](API_DESIGN.md); the schema is in [DATABASE_DESIGN.md](DATABASE_DESIGN.md). Verification results are in [PHASE_10_REPORT.md](PHASE_10_REPORT.md).

| Control area | Status | Implemented mitigation | Residual risk |
| --- | --- | --- | --- |
| Provider selection and no-provider default | Implemented | Empty `THREAT_INTEL_PROVIDER` returns `not_configured`, writes no indicator/enrichment, and audits the empty result; fixture output is labeled synthetic; no live call was made in verification. | A configured HTTP provider is operator-trusted; real availability and reputation accuracy remain unverified. |
| Indicator and SSRF boundary | Implemented | Strict `ip`/`domain`/`sha256` validation, single-token normalization, rejected URL/query/fragment/userinfo characters, and provider URLs from settings only. | A malicious authorized operator can still configure an unsuitable provider endpoint; network policy remains a deployment control. |
| Provider output handling | Implemented | Redirects refused; production HTTPS required; content type, timeout, and response size bounded; strict schema validation; raw provider bodies, keys, and tokens are not returned or logged. | Validated reputation and attribution can still be wrong or biased; the adapter is not a reputation authority. |
| Expiry and cache | Implemented | Per-row `expires_at`, bounded TTL settings, and only unexpired `active` enrichments returned as reputation. | Expired rows remain in the database for audit and require future retention policy. |
| Coverage and telemetry context | Implemented | Coverage derives from stored rule versions, fixtures, results, and telemetry health; `missing_telemetry` wins precedence; existing telemetry gap semantics are unchanged. | Coverage explains stored evidence only; it cannot prove that unmonitored behavior did not occur. |
| Feedback review integrity | Implemented | Decisions are limited to `reviewed`, `rule_change_proposed`, and `closed_no_change`; review records snapshot rule context; immutable version publishing remains the only rule change path. | An analyst can still misread a proposal as an applied change; UI wording and workflow discipline matter. |
| Quality-check boundary | Implemented | `phase10-quality-v1` does not invoke AI, regenerates allowlisted context, rejects unsupported references and MITRE ids, uses fixed recommendations, and creates no downstream objects. | Closed-world validation does not prove an explanation is correct; human review remains required. |
| Permissions | Implemented | `intel.read` for all roles and `intel.write` for administrators/analysts; new routes use audited denials; review reuses `rules.write`; quality reuses `ai.invoke`/`ai.read`. | UI controls are advisory; server permissions and deployment access controls remain authoritative. |

Additional Phase 10 residual risks:

- In-process rate limits need shared state in a multi-replica deployment.
- Only fixture-backed enrichment was verified locally; no live provider, live telemetry, live directory/Wazuh, OpenSearch, Redis, Celery, or Compose claim is made.
- Threat-intelligence attribution and quality recommendations are advisory and must not be treated as proof or instructions.

## Phase 11 implementation status

Phase 11 exercises the accumulated controls with local backend security tests, configured-limit boundary tests, fault injection, and mocked browser E2E journeys. Full pass/fail/N-A evidence is in [PHASE_11_REPORT.md](PHASE_11_REPORT.md).

| Control area | Status | Implemented mitigation | Residual risk |
| --- | --- | --- | --- |
| Optional MFA | Implemented | TOTP enrollment/activation/status, signed single-purpose challenge, TOTP/recovery verification, single-use hashed recovery codes, expiry, disable, regeneration, MFA rate limits, and audited admin reset with reason. | Password-only access remains the default until an administrator sets `mfa_required`; code correctness was verified locally, not by independent review. |
| Authentication and sessions | Pass locally | Password-only response remains unchanged, challenge tokens are rejected by protected routes, session restore/logout/admin revoke are covered, and revoked-session denials are audited. | TLS, trusted-proxy topology, and cookie deployment settings remain Phase 12 deployment controls. |
| Function and object authorization | Pass locally | Implemented route groups are covered by audited function denials; object routes return stable not-found/relationship denials and avoid secret leakage. UI gates are advisory only. | Single-organization tests do not prove multi-tenant isolation; a privileged operator still has their granted permissions. |
| Validation and resource limits | Pass locally | Malformed logs, timezone/skew handling, strict MFA/AI/intel schemas, exact login/batch/body/event/replay/evidence boundaries, and `Retry-After` behavior are tested. | Per-process fallback limits need shared Redis state in a multi-replica deployment. |
| Secret handling and logging | Pass locally | No secret, code, token, raw provider body, or stack trace is returned or audited; MFA, denial, rate-limit, and response-conflict events are audited; UUID audit context is JSON-safe. | Audit rows remain application-append-only; database role separation and backup tamper resistance are deployment work. |
| Failure behavior | Pass locally / N/A where no component exists | Redis-down, DB-down, model-down, quality-unavailable, provider-unavailable, evidence-abuse, and response-race paths use fakes or configuration. OpenSearch-down is N/A because no OpenSearch component exists. | Simulated failures do not prove live infrastructure behavior; live providers and connectors remain unverified. |
| Browser E2E | Pass locally | 21 Chromium tests cover auth/MFA, navigation permissions, major analyst journeys, AI/intel/response failure and denial states, read-only controls, and admin reset reason capture. | Mocked APIs prove UI behavior, not backend liveness or deployed integration behavior. |
| Dependency and configuration review | Partial | Frontend `npm audit` reported zero vulnerabilities; exact Python/frontend pins and lockfiles were reviewed; no Compose/Dockerfile/CI artifacts exist. | Python CVE scanning was unavailable locally; Phase 12 CI must add and run it. |

Additional Phase 11 residual risks:

- No independent security assessment, penetration test, live Redis/OpenSearch/Celery/Compose run, or production topology review was performed.
- MFA is optional by design; operators and administrators must choose enforcement.
- Rate-limit and outage evidence is local/fault-injected; multi-replica and real provider behavior remain unproven.
- Live response remains simulation-only; no directory, firewall, proxy, or session control was connected.
- Application audit controls do not defeat a privileged database or backup writer.

## Phase 12 implementation status

Phase 12 adds private/loopback deployment, container images, CI workflows, and backup/restore procedures around the existing application; it does not change API authorization, detection, or response semantics. Full pass/fail/N-A evidence is in [PHASE_12_REPORT.md](PHASE_12_REPORT.md). The “no Compose/CI artifacts” note above is Phase 11 history and is superseded by this section.

| Control area | Status | Implemented mitigation | Residual risk |
| --- | --- | --- | --- |
| Private deployment topology | Pass locally | PostgreSQL, Redis, and API are private-network only; web/TLS publish to loopback; evidence volume is private; no public port is opened by default. | Operator must preserve loopback binds and network isolation in any real deployment. |
| Same-origin API and trusted hosts | Pass locally | nginx proxies `/api/` to the API; `VITE_API_BASE_URL` is empty; `TRUSTED_HOSTS` uses hostnames without ports; the container healthcheck sends a configured trusted hostname. | `TRUST_PROXY_HEADERS=true` requires the edge to overwrite forwarded headers; misconfiguration can allow header spoofing. |
| Redis-backed rate limits | Pass locally | Compose provides Redis and readiness checks; login limiting uses shared state. | Replica behavior and real adversarial traffic were not exercised. |
| Secret handling | Pass locally | CI/smoke secrets are generated per run; no `.env`, certificate, key, or password is committed; plain Compose config output was suppressed locally. | Hosted CI secret storage and operator secret management remain unverified. |
| Image runtime boundary | Pass locally | Pinned base images, non-root API/web runtimes, frozen non-dev dependency install, `.dockerignore` exclusions, and reviewed ports/healthchecks. | Container CVE scanning was not added; images were not independently hardened. |
| TLS profile | Untested | Optional nginx TLS profile with operator-supplied certificates. | No certificate or key was provided; no TLS smoke was run. |
| Backup and restore | Pass locally for one restore | `pg_dump` into a disposable database restored with matching table counts; documented custom-format procedure added. | Same-instance restore is not full disaster recovery; evidence volume restore and off-host restore remain untested. |
| Dependency and configuration review | Pass locally | `pip-audit` in the project venv, `npm audit`, Ruff, Pyright, Alembic drift, Compose config, and artifact tests passed. | Hosted CI was not run; `pip-audit` run via global Python reports unrelated system packages and is not the CI-equivalent result. |
| Live integrations and response | N/A / untested | Wazuh/directory/provider modes remain disabled or fixture-backed; response remains simulation-only. Worker and OpenSearch remain N/A under PD-001. | No live telemetry, provider, directory, model, or response control is proven. |

Additional Phase 12 residuals:

- Backup rows remain application-append-only; database role separation and tamper-resistant backup storage are not implemented.
- An independent security assessment, penetration test, public deployment, and production topology review were not performed.
- Playwright remains local and mocked; Compose smoke verified origin, health, migrations, login, and one authorized API read only.
- Disposable Compose volumes were removed after smoke; TLS, hosted CI, container scanning, and broader DR evidence are still required before production reliance.
