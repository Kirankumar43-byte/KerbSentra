# Sysmon setup

**Status:** Guidance only. No live Sysmon collector was available during Phase 6 implementation.

Phase 6 consumes Sysmon-shaped telemetry through the existing Wazuh fixture adapter and normalization layer. It does not install Sysmon, ship a production Sysmon configuration, or claim that a collector is online.

## Event coverage

The shipped detection cases include these event codes. A lab configuration should forward them before claiming coverage:

| Code | Meaning used by detections |
| --- | --- |
| `1` | Sysmon process creation, including command line and parent image |
| `3` | Sysmon network connection |
| `11` | Sysmon file create |
| `13` | Sysmon registry value set |
| `22` | Sysmon DNS query |
| `4624` | Windows logon success |
| `4625` | Windows logon failure |
| `4648` | Explicit credential logon |
| `4672` | Special privileges assigned |
| `4720` | User account created |
| `4725` | User account disabled |
| `4732` / `4756` | Security-enabled local/global group membership change |
| `4740` | Account lockout |
| `4768` / `4769` / `4771` | Kerberos authentication events |

## Lab installation guidance

1. Build the isolated lab described in `docs/WINDOWS_LAB_SETUP.md`.
2. Select or write a reviewed Sysmon configuration that emits the required events and excludes noisy unrelated paths.
3. Install the 64-bit Sysmon binary from the official Microsoft source on each lab Windows host.
4. Install the configuration with a unique GUID and record the config hash in lab notes, not in this repository.
5. Confirm the Sysmon service is running and that events appear in the local Windows event log.
6. Configure the Wazuh agent to forward Security and Microsoft-Windows-Sysmon/Operational channels.
7. Generate only benign test activity in the isolated lab, such as a test process, a local account change, or a failed logon for a synthetic account.
8. Submit or poll events through an authorized lab flow. Any `lab_live` batch requires a current lab authorization.

## Normalization expectations

- Source ID and original event id must be retained.
- UTC time is required. Naive timestamps are assumed UTC and recorded as `assumed_utc`.
- Clock skew is stored when the collector reports it.
- Account, target account, process, parent process, image, command line, source IP, session/logon GUID, and channel are preserved in typed fields or `attributes`.
- Sensitive fields are redacted before storage. Passwords, tokens, and credential material must never be accepted as telemetry attributes.
- Malformed events are retained with `parse_status = malformed` and do not enter detection.

## Non-goals

- No Sysmon binary or configuration file is committed.
- No collector health is inferred from fixture ingestion.
- No live lab test result is claimed in Phase 6.
