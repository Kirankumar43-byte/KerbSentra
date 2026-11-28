# MASTER ENGINEERING PROMPT — KERBSENTRA

This file preserves the engineering prompt that defines KERBSENTRA. It is a requirements source, not a statement of implemented functionality. The official product name is **KERBSENTRA**; the repository slug and Python package are `kerbsentra`. The owner confirmed this naming in Phase 2, and [docs/DECISIONS.md](docs/DECISIONS.md) records the correction.

Implementation follows [docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md). Phase 1 stops at documentation.

## Product identity

- **Product name:** KERBSENTRA
- **Category:** Identity Threat Intelligence and AI-Assisted Security Operations Platform
- **Tagline:** Detect. Correlate. Investigate. Respond.
- **Mission:** Build an advanced, modular, identity-centric cybersecurity platform for detecting, correlating, investigating, and safely responding to Active Directory and Windows security threats.

The work is to design and implement a real, testable security product. A static dashboard or a collection of disconnected demonstrations does not meet the mission.

## 1. Product vision

Build an original identity-centric security platform integrating:

- Active Directory security monitoring
- Windows Event Log and Sysmon telemetry
- Wazuh security alerts
- Identity Threat Detection and Response (ITDR)
- Security Information and Event Management (SIEM) capabilities
- Explainable deterministic detection
- Cross-source event correlation
- AI-assisted SOC investigations
- Threat intelligence enrichment
- Incident and evidence management
- Human-approved incident response
- Detection engineering and security analytics

The product must have its own architecture, data model, detection engine, investigation workflow, and user experience. Do not reproduce the interface or architecture of Wazuh, Splunk, or Microsoft Sentinel. Do not claim superiority over existing commercial platforms without measurable comparative testing.

### Core differentiator

The product must understand security incidents through the relationship between identities, endpoints, privileges, authentication events, and attack paths. It must be able to answer:

1. Which identity was compromised or targeted?
2. What happened before and after the suspicious event?
3. Which endpoints and accounts are connected?
4. What privileges could be abused?
5. What evidence supports the detection?
6. What MITRE ATT&CK techniques are involved?
7. What is the confidence of the investigation?
8. What should the analyst investigate next?
9. What actions require human approval?

## 2. Engineering rules

1. Inspect the existing repository before modifying anything.
2. Preserve existing working code unless a documented change is necessary.
3. Never overwrite files without inspecting their contents.
4. Never generate the complete application in one step.
5. Implement one milestone at a time.
6. Never claim unimplemented functionality.
7. Never use fake production telemetry.
8. Clearly separate demo data, synthetic fixtures, and real telemetry.
9. Never create nonfunctional navigation or buttons.
10. Never leave TODOs in completed milestones.
11. Never hardcode passwords, tokens, API keys, or private keys.
12. Pin dependencies and maintain lockfiles.
13. Use database migrations for schema changes.
14. Use structured logging and meaningful error handling.
15. Run tests after every meaningful implementation.
16. Fix root causes instead of hiding errors.
17. Document architectural decisions.
18. Do not silently skip failed tests.
19. Never disable security checks to make tests pass.
20. Never claim the application is fully secure or bug-free.

When a feature cannot be implemented safely or completely, document the limitation.

## 3. Technology architecture

### Frontend

React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts, React Router, TanStack Query, React Hook Form, Zod, Vitest, and Playwright.

### Backend

Python, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, Redis, Celery, and OpenSearch.

### Security telemetry

Windows Event Logs, Sysmon, Wazuh, Windows Server Active Directory, Sigma-compatible detection rules, and MITRE ATT&CK.

### AI

Ollama, a configurable Qwen 2.5 7B model, a provider abstraction layer, Pydantic response validation, and structured investigation output.

### Infrastructure

Docker, Docker Compose, GitHub Actions, TLS, environment-based configuration, Vercel for the public frontend, and a secured private VM or managed infrastructure for backend services.

Do not expose PostgreSQL, Redis, OpenSearch, Windows Server, or internal telemetry ingestion services directly to the public internet.

## 4. Advanced product modules

Each module below requires real backend integration when its phase is implemented. None of these modules exist yet.

### Module 1: SOC Command Center

Security overview, active incident count, critical and high severity alerts, identity risk overview, endpoint health, authentication anomaly trends, detection coverage, MTTD and MTTR, telemetry ingestion health, and recent security investigations. Every metric must be derived from actual database records or explicitly labeled demo data.

### Module 2: Identity Intelligence

Active Directory user inventory, privileged account inventory, service account inventory, group membership tracking, account lifecycle monitoring, authentication history, privilege change tracking, dormant account detection, suspicious identity activity, and identity risk scoring.

### Module 3: Identity Attack Graph

A graph connecting users, groups, privileged accounts, computers, domain controllers, service accounts, authentication sessions, and observed relationships. Display suspicious relationships and potential lateral movement paths. Do not claim an attack path is exploitable unless the necessary evidence exists.

### Module 4: Advanced Event Intelligence

Authenticated event ingestion API, Windows event normalization, Sysmon event normalization, Wazuh alert ingestion, event deduplication, timestamp normalization, clock drift detection, source provenance, event search and filtering, and raw-to-normalized event traceability.

### Module 5: Detection Intelligence

Deterministic detection rules for password spraying, brute-force authentication, suspicious account creation, privilege escalation, Kerberos anomalies, Kerberoasting indicators, Pass-the-Hash indicators, Golden Ticket indicators, lateral movement, suspicious PowerShell, unusual service creation, abnormal logon patterns, suspicious group membership changes, and abnormal service account usage.

Each detection must include a unique rule ID, description, severity, required event sources, conditions, configurable thresholds, time window, entity correlation, MITRE ATT&CK mapping, evidence references, false-positive considerations, and positive and negative test fixtures. Do not claim that a rule reliably detects an attack if the required telemetry is unavailable.

### Module 6: Behavioral Identity Analytics

Identity baselines from observed historical events. Deviations include unusual authentication hours, new endpoints, abnormal source networks, unexpected privileged operations, unusual authentication patterns, and changes in account behavior. Use transparent statistical methods first. Clearly distinguish deterministic detections from statistical anomalies.

### Module 7: Attack Story Reconstruction

Chronological investigation timelines correlating identity, source IP, endpoint, event ID, session, detection rule, alert, incident, and evidence. Show the source event behind each timeline entry. Allow analysts to inspect the evidence supporting each correlation.

### Module 8: AI SOC Investigation

Optional local Ollama provider behind an abstraction that allows other model providers later. AI receives only the minimum sanitized context needed. The validated JSON response contains `summary`, `severity_rationale`, `evidence`, `MITRE_mapping`, `confidence`, `missing_evidence`, `investigation_steps`, `recommended_actions`, and `limitations`.

AI cannot execute commands, modify security configurations, disable accounts independently, or block IP addresses independently. Recommendations require validation. AI must distinguish evidence from assumptions, identify missing telemetry, and remain optional: AI failure must not affect deterministic detection. AI-generated content is untrusted input.

### Module 9: Threat Intelligence

IP reputation enrichment, domain intelligence, file hash enrichment, threat indicator correlation, source attribution, confidence scoring, enrichment timestamps, and cache and expiry policies. Use configurable providers and never invent threat intelligence results.

### Module 10: Identity Deception Lab

Authorized lab-only decoy identities: honey user accounts, decoy privileged identities, decoy service accounts, unauthorized access detection, alert generation, and evidence preservation. Never create deceptive accounts in production Active Directory without explicit authorization and documented approval.

### Module 11: Detection Engineering Workbench

Sigma-compatible rule management, rule versioning, rule validation, historical event replay, positive and negative test scenarios, detection performance, false-positive feedback, and detection coverage measurement.

### Module 12: Incident Management

Incident creation, assignment, investigation notes, evidence collection, evidence hashes, timeline, severity, status transitions, analyst comments, incident closure, and exportable reports.

### Module 13: Controlled Response

Start in simulation-only mode. Support account disable, account lock, IP block, and session revocation simulations. Real response integration requires explicit lab authorization, environment allowlisting, RBAC, human approval, step-up authentication where appropriate, target verification, confirmation, audit history, failure handling, and rollback where supported. No AI-generated response may execute automatically.

### Module 14: Security Administration

User management, role management, permission management, MFA configuration, session management, login audit history, model configuration, integration configuration, retention settings, and system health.

## 5. Additional differentiating capabilities

Implement these as separate modules after the core platform is stable.

- **Identity Risk Decay Engine.** Explainable scoring from detection severity, evidence confidence, privilege level, asset criticality, event recency, repeated suspicious behavior, and verified remediation. An unexplained score is not a factual probability of compromise.
- **Telemetry Trust Monitor.** Missing expected events, ingestion delays, disconnected agents, Sysmon service failures, duplicate event streams, abnormal event volume, clock drift, and unsupported event sources.
- **Evidence Integrity Vault.** Evidence hashes, SHA-256 verification, collection timestamps, source identifiers, evidence ownership, chain-of-custody history, and append-only audit records. A hash chain alone is not proof against a privileged attacker. Protect audit storage with restricted permissions and independent backups.
- **Detection Coverage Intelligence.** Compare available telemetry and tested rules against MITRE ATT&CK. Display covered techniques, partially covered techniques, missing telemetry, untested rules, and detection gaps.
- **Attack Path Risk Analysis.** Potentially dangerous identity relationships and privilege paths from observed directory relationships. Label inferred paths and confirmed activity separately.
- **Investigation Quality Assistant.** Check whether the analyst identified the affected identity, collected sufficient evidence, verified source events, checked relevant endpoints, considered alternative explanations, and documented the conclusion. Recommend additional investigation rather than inventing missing evidence.

## 6. Security architecture

Treat security as a continuous engineering requirement. Implement secure authentication, short-lived access tokens, refresh-token rotation and reuse detection, secure HttpOnly cookies where applicable, CSRF protection where cookie authentication is used, backend RBAC and permission checks, optional MFA, rate limiting, strict CORS, security headers, input validation, parameterized database queries, safe file uploads, secret management, TLS, audit logging, dependency vulnerability scanning, container security checks, backup and recovery testing, network segmentation, least privilege, secure error responses, and session revocation.

Use threat modeling for authentication, ingestion, event processing, AI, administration, and response workflows. Perform security testing against the OWASP ASVS and relevant OWASP API Security Top 10 requirements. Never claim complete security. Record residual risks.

## 7. Database design

Use PostgreSQL with UUID primary keys, foreign keys, constraints, indexes, and Alembic migrations. The required normalized tables are listed and modeled in [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md). Define data ownership, referential integrity, unique constraints, indexing, retention, secure deletion, backup strategy, and audit retention. Do not store secrets or raw credentials in these tables.

## 8. Frontend design

Enterprise SOC interface: persistent dark navy and light cool-gray themes through one token system, restrained cyan/blue accents, professional typography, consistent spacing, accessible contrast, responsive layout, clear severity indicators, searchable data tables, interactive charts, useful empty states, loading states, error states, and confirmation dialogs.

Navigation, once each destination has a working implementation:

1. Overview
2. Live Events
3. Alerts
4. Identities
5. Assets
6. Identity Attack Graph
7. Attack Timeline
8. Investigations
9. Detection Rules
10. Threat Intelligence
11. Deception Lab
12. Playbooks
13. Reports
14. Telemetry Health
15. System Health
16. Administration

Every visible control must have a working implementation or must not be displayed. Never use fake live counters.

## 9. Testing requirements

Backend tests cover units, API integration, database behavior, authentication, authorization, event ingestion, deduplication, detection replay, AI failure, and response approval.

Frontend tests cover components, form validation, navigation, API errors, and accessibility.

End-to-end tests cover login, event ingestion, alert generation, investigation creation, evidence attachment, AI investigation, incident closure, and unauthorized response rejection.

Also test duplicate events, malformed logs, timezone differences, clock skew, missing telemetry, large event volumes, invalid permissions, model unavailable, Redis unavailable, OpenSearch unavailable, and database connection failure. Use isolated synthetic fixtures for authorized attack simulations.

## 10. Development phases

Never skip phases.

1. Repository inspection, architecture, and engineering plan.
2. Backend foundation, PostgreSQL, migrations, and authentication.
3. Frontend design system, navigation, and dashboard.
4. Secure event ingestion, normalization, and Wazuh integration.
5. Detection engine and Sigma integration.
6. Windows Server, Active Directory, and Sysmon lab integration.
7. Identity intelligence, attack graphs, and correlation.
8. AI investigation assistant and Ollama integration.
9. Incident management, evidence, and controlled response.
10. Threat intelligence, analytics, and detection workbench.
11. Security hardening and full QA.
12. Docker, CI/CD, deployment, and documentation.

## 11. Required workflow for every phase

Before implementing: review the repository, identify dependencies, review the architecture, list files to create or modify, identify security implications, and define acceptance criteria.

During implementation: one logical feature at a time, separate modules, typed interfaces, validated inputs, real API integration, automated tests, and documentation updates.

After implementation: formatter, linter, type checker, unit tests, integration tests, security review, fix failures, and report actual test results. Do not proceed while mandatory acceptance tests fail.

## 12. Phase 1 scope

Phase 1 does not implement the application. It inspects the workspace, writes the architecture and planning documents, and stops. Suggested artifacts are the documents in `docs/`, this file, `.gitignore`, and `.env.example`.

## 13. Phase 1 acceptance

Phase 1 passes only when existing files have been inspected, technology and dependencies have been documented, architecture, database relationships, API plans, threats, folder structure, and all 12 phase acceptance criteria exist, configuration and secret handling are defined, no production functionality is falsely claimed, and the documentation has been reviewed for consistency. Do not report tests as passed if no relevant tests exist.

## 14. Final product acceptance

The finished product must start using documented commands, apply migrations, connect frontend and backend, authenticate and authorize users, ingest real authorized lab telemetry, normalize events, generate reproducible detections, trace alerts to source evidence, reconstruct supported attack timelines, operate without AI, reject unauthorized response actions, preserve auditable investigation history, and pass automated tests and documented deployment smoke tests.

Document all untested functionality, remaining vulnerabilities, operational limitations, and known risks.

**Final engineering principle:** build a real security platform, not a visually impressive simulation.
