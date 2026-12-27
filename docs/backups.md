# Cultinex production backup setup

**Deferred** — Cloudflare R2 setup and scheduled exports remain on hold. Keep BACKUPS_ENABLED unset.

This is an independent export of the production database. It does not back up Render secrets, Firebase, or the local Docker database. Preserve production MFA encryption keys separately. Never copy staging records to production. No cloud export runs until you configure credentials and run it manually or enable its schedule.

## 1. Protect the recovery key

Keep the private file `~/.config/kultiva/neon-backup.key` in a password manager and a second secure location. The older Compose file `backup.key` cannot decrypt these archives. Keep the private key off GitHub, Render and R2.

To display the public recipient on the original Mac, run the following in the backend directory using a separate Python environment with `pyrage==1.4.0`. Stop and recover the original key if it is missing.

```sh
test -s ~/.config/kultiva/neon-backup.key && python -m scripts.neon_archive keygen
```

## 2. Set up storage

1. In [Cloudflare R2](https://dash.cloudflare.com/), review pricing before activation. Create the private bucket `kultiva-private-backups`. Leave public access, custom domains and public development URLs disabled.
2. Under Settings add a [bucket lock](https://developers.cloudflare.com/r2/buckets/bucket-locks/) for prefix `production/`. A suggested starting point is 7 days locked and a lifecycle rule deleting objects after 30 days. Review retention and storage costs before enabling. Use a separate credential for recovery.
3. Create [R2 S3 credentials](https://developers.cloudflare.com/r2/api/tokens/) with Object Read & Write for this bucket only. The workflow needs read access to verify the upload. Use a standard R2 bucket with the global S3 endpoint.

## 3. Connect GitHub

In [repository environments](https://github.com/Yhvram/Kultiva_1/settings/environments), create `production-backup`. Restrict deployments to `main`. Protect main and require review for workflow changes before providing credentials. This repository is public. Never put secrets in issues, Actions inputs, logs or artifacts.

Set the following **environment secrets**. Take the database values from the production Neon project's Connect dialog after selecting the production branch, neondb database, kultiva_backup role and disabling pooling.

| Secret | Value |
|---|---|
| NEON_BACKUP_HOST | Direct Neon hostname only, without scheme or port |
| NEON_BACKUP_PASSWORD | Password for the read-only backup role |
| R2_ACCOUNT_ID | Cloudflare account ID |
| R2_ACCESS_KEY_ID | Bucket-scoped access key ID |
| R2_SECRET_ACCESS_KEY | Its secret key |

Set the **environment variable** `AGE_RECIPIENT` to the public `age1…` value. Keep the repository variable `BACKUPS_ENABLED` unset for now. Use the project owner for migrations so default grants apply to tables and sequences. Only the restricted app role belongs in Render.

## 4. Prove recovery before accepting customer data

After the empty production schema is initialized, run **Actions → Encrypted Neon backup → Run workflow** from main. The job requires users and alembic_version, streams pg_dump through age, uploads only ciphertext and downloads it for byte comparison. It exports public tables and sequences. Revisit this scope if introducing custom types, functions, policies or additional schemas.

Download one encrypted object with trusted storage credentials. On an encrypted recovery workstation run the following from backend with PostgreSQL 16 tools, Docker and pyrage installed. Use a temporary offline instance only. Verify the archive source before restoring. Treat all restored data as private. This Linux/macOS bash example never connects to your existing database.

```bash
set -euo pipefail
umask 077
: "${ARCHIVE:?Set ARCHIVE to the downloaded .dump.age path}"
tmp=$(mktemp -d)
db=$(docker run -d --rm --network none -e POSTGRES_PASSWORD="$(openssl rand -hex 32)" postgres:16)
trap 'docker stop "$db" >/dev/null; rm -f "$tmp/verified.dump"; rmdir "$tmp"' EXIT
python -m scripts.neon_archive decrypt < "$ARCHIVE" > "$tmp/verified.dump"
for n in {1..60}; do
  docker exec "$db" pg_isready -q -h 127.0.0.1 -U postgres && break
  sleep 1
done
docker exec -i "$db" pg_restore -U postgres -d postgres --single-transaction --exit-on-error --no-owner --no-acl < "$tmp/verified.dump"
docker exec "$db" psql -U postgres -v ON_ERROR_STOP=1 -c 'SELECT version_num FROM alembic_version; SELECT count(*) FROM users; SELECT count(*) FROM farms; SELECT count(*) FROM farm_memberships;'
```

Compare counts with the source at backup time and verify the expected Alembic revision. For an actual recovery, revoke sessions and pending codes on the restored destination before opening traffic. See [production cutover](cloud-deployment.md).

After a successful rehearsal, set the **repository** variable `BACKUPS_ENABLED=true` under Settings → Secrets and variables → Actions → Variables. The daily target is 20:17 UTC (01:47 India time the following day). Enable Actions failure notifications, check object timestamps independently and investigate gaps over 26 hours. Scheduled jobs can be delayed or disabled. Repeat a restore monthly. Monitor Neon transfer and R2 storage quotas.

For the local synthetic migration and encrypted round-trip test, install pyrage alongside the backend dependencies in a test environment and run `CHECK_ARCHIVE=1 sh scripts/check_migrations.sh` from backend. This test requires Docker and the historical Phase 2 Git commit.
