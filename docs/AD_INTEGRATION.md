# Active Directory integration

**Status:** Read-only fixture sync implemented; live directory connector unverified.

Phase 6 adds identity and asset inventory tables and a directory fixture sync. It does not connect to a live domain, modify AD objects, reset passwords, disable accounts, or create groups.

## Implemented behavior

- `DirectoryFixtureAdapter` reads `backend/app/fixtures/integrations/directory_snapshot.json`.
- `POST /api/v1/integrations/sync` with `{ "kind": "directory" }` upserts identities and assets by object GUID and source.
- Repeat syncs update existing rows instead of creating duplicates.
- Event-derived identities and assets are created with source `event_observation` when normalized events contain account or host names.
- Directory-synced rows keep `directory_synced = true`; event-derived rows keep it `false`.
- `GET /api/v1/identities`, `GET /api/v1/assets`, and `GET /api/v1/integrations/windows-endpoints` return backend-backed inventory.
- Live directory mode requires host, base DN, bind DN, and a password or secret reference, but the live adapter is not implemented and returns `integrations.live_unverified` (HTTP 501).

## Least-privilege scope

For a future authorized lab:

- Create a dedicated read-only bind account.
- Grant read access only to the OU subtree needed for the lab.
- Do not grant `Write`, `Reset Password`, `Disable`, `Create`, `Delete`, or group-modification rights.
- Keep `DIRECTORY_READ_ONLY=true`. The application rejects `false`.
- Store credentials only in the environment or secret store. Status rows expose `DIRECTORY_SECRET_REF`, never a password.
- Limit entries with `DIRECTORY_MAX_ENTRIES` and timeouts with `DIRECTORY_TIMEOUT_SECONDS`.

## Configuration

| Setting | Purpose |
| --- | --- |
| `DIRECTORY_INTEGRATION_MODE` | `fixture`, `live`, or `disabled`; production rejects `fixture`. |
| `DIRECTORY_HOST` | Private domain controller hostname for live mode. |
| `DIRECTORY_BASE_DN` | Narrow read-only search base. |
| `DIRECTORY_BIND_DN` | Read-only service account. |
| `DIRECTORY_PASSWORD` / `DIRECTORY_SECRET_REF` | Credential or secret reference. Prefer the reference. |
| `DIRECTORY_READ_ONLY` | Must remain `true`. |
| `DIRECTORY_TIMEOUT_SECONDS` | LDAP request timeout. |
| `DIRECTORY_MAX_ENTRIES` | Maximum directory entries per sync. |

## Data minimization

Stored identity fields are limited to object GUID, normalized name, SAM account name, UPN, SID, display name, email, enabled state, privilege tier, and safe timestamps where present. Stored asset fields are limited to object GUID, normalized name, hostname, FQDN, IP addresses, operating system, domain, type, and criticality. Password hashes, credential material, tokens, and unnecessary personal data are not collected.

## Reconciliation

- Upsert key: source plus object GUID.
- Missing fixture objects are not deleted automatically.
- Names are normalized for matching, while original identifiers remain in attributes where applicable.
- Event-derived rows are linked to normalized events through nullable foreign keys without changing Phase 5 alert semantics.

## Current limitation

No live directory is connected. Fixture sync is the only verified directory path in Phase 6.
