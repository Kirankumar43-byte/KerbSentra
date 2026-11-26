# Windows lab setup

**Status:** Guidance only. No live lab was available during Phase 6 implementation.

This document describes how to build an isolated Windows/Active Directory lab for future live verification. It is not a record of a connected system.

## Isolation requirements

- Use a host-only or internal virtual switch. Do not bridge the lab to a production network.
- Do not assign a public IP, port-forward, VPN route, or reverse-proxy path to any lab host or service.
- Use a new forest and a private DNS suffix such as `lab.example`. Do not create trusts with production domains.
- Use unique local credentials. Never reuse production passwords, tokens, or service accounts.
- Keep PostgreSQL, Wazuh, and the ingestion API on private interfaces only.
- Take a VM snapshot before installing software or changing directory schema.
- Use only synthetic accounts, hosts, and events created for the lab.

## Components

| Component | Purpose | Access |
| --- | --- | --- |
| Windows Server VM | Domain controller and event source | Private lab network only |
| Windows client VM | Workstation telemetry source | Private lab network only |
| Active Directory | Directory inventory source | Read-only service account |
| Sysmon | Process, network, and file-event telemetry | Forwarded to Wazuh |
| Wazuh manager/indexer | Event collection and alerting | Private lab network only |
| KERBSENTRA backend | Ingestion, normalization, detection, inventory | Loopback or private network |

## Build order

1. Create an internal virtual network and two Windows VMs.
2. Install AD DS on the server VM and create a new forest. Do not connect it to any existing domain.
3. Create benign test users such as `lab\alice`, `lab\bob`, and `lab\admin`, plus a small set of test groups and workstations.
4. Create a dedicated read-only directory account for KERBSENTRA. Grant only read access to the chosen OU.
5. Install Sysmon on each Windows source with a reviewed configuration. Use a unique configuration GUID and keep the config file under version control in the lab, not in this repository.
6. Install the Wazuh agent and forward Security, Sysmon, and relevant application channels to an isolated Wazuh manager.
7. Create a Wazuh API user with read-only permissions. Store credentials only in the environment or a secret store.
8. Record an explicit lab authorization in KERBSENTRA before submitting any `lab_live` batch.
9. Use the Integrations page to review status. Live connectors remain unverified until an authorized lab is configured and tested.

## Environment references

Use `.env.example` as the template. Secrets stay empty in the repository.

```text
LAB_AUTHORIZATION_REQUIRED=true
WAZUH_INTEGRATION_MODE=live
WAZUH_API_BASE_URL=https://<private-wazuh-host>
WAZUH_API_SECRET_REF=<secret-store-reference>
DIRECTORY_INTEGRATION_MODE=live
DIRECTORY_HOST=<private-domain-controller>
DIRECTORY_BASE_DN=OU=Lab,DC=lab,DC=example
DIRECTORY_BIND_DN=<read-only-bind-dn>
DIRECTORY_SECRET_REF=<secret-store-reference>
DIRECTORY_READ_ONLY=true
```

Production configuration rejects fixture modes and requires HTTPS for live Wazuh endpoints. `DIRECTORY_READ_ONLY=false` is rejected in every environment.

## Stop conditions

Stop and keep fixture mode if any of the following is true:

- The lab is reachable from the internet or a production network.
- Credentials are shared with production.
- A directory account can write, reset passwords, disable accounts, or modify groups.
- Wazuh TLS cannot be verified.
- The lab authorization is expired, revoked, missing, or out of scope.
- Telemetry contains real user data not explicitly approved for the lab.

## Verification

Phase 6 verification in this repository uses `synthetic_fixture` data only. Live verification remains a separate task and must be reported with its own commands, source IDs, authorization record, timestamps, and limitations.
