# Backup and restore — Phase 12

## Scope

PostgreSQL is the system of record. Evidence uploads are stored outside PostgreSQL in the Compose `evidence_data` volume at `/app/var/evidence`. A PostgreSQL logical backup does not include those files. Backups are not tamper-proof against a privileged operator who can write to the database, backup storage, or host.

Do not put DSNs with passwords in documentation, Compose files, CI logs, or scripts. Use environment variables from the repository-root `.env` or a secret manager.

## PostgreSQL logical backup

From the repository root with the Compose stack running:

```powershell
$stamp = Get-Date -Format "yyyyMMddTHHmmssZ"
$backup = "kerbsentra-$stamp.dump"
docker compose exec -T postgres sh -lc 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "/tmp/$1"' sh "$backup"
docker compose cp "postgres:/tmp/$backup" "./$backup"
```

Store the resulting custom-format dump in an access-controlled location separate from the database host. Restrict read access and encrypt it at rest.

## Evidence volume backup

Stop writes during a coordinated maintenance window where practical, then archive the volume contents with an operator-controlled backup tool. Do not expose the archive through the web root. Record the archive time, source volume, hash, and retention owner outside the database.

## Restore into a disposable database

Restore into a disposable database first. Never overwrite the live database during a procedure test.

```powershell
$backup = "kerbsentra-20261126T000000Z.dump"
docker compose cp "./$backup" "postgres:/tmp/$backup"
docker compose exec -T postgres sh -lc 'PGPASSWORD="$POSTGRES_PASSWORD" createdb -U "$POSTGRES_USER" kerbsentra_restore_test'
docker compose exec -T postgres sh -lc 'PGPASSWORD="$POSTGRES_PASSWORD" pg_restore -U "$POSTGRES_USER" -d kerbsentra_restore_test --exit-on-error "/tmp/$1"' sh "$backup"
docker compose exec -T postgres sh -lc 'PGPASSWORD="$POSTGRES_PASSWORD" psql -U "$POSTGRES_USER" -d kerbsentra_restore_test -Atc "select count(*) from users"'
docker compose exec -T postgres sh -lc 'PGPASSWORD="$POSTGRES_PASSWORD" dropdb -U "$POSTGRES_USER" kerbsentra_restore_test'
```

The Phase 12 smoke test used an equivalent plain-SQL `pg_dump | psql` stream into a disposable `restore_test` database, compared public table counts (`47` source, `47` restored), and dropped the test database. This verifies a local logical restore path only; it is not full disaster-recovery or evidence-volume restore evidence. The full result is recorded in [PHASE_12_REPORT.md](PHASE_12_REPORT.md). A missing disposable database or backup binary is reported as untested rather than implied to pass.

Restoring into the real database requires a separate approved change window, an application stop or maintenance mode, a fresh verified backup, and a documented rollback owner. Those operational controls are not claimed by this document.
