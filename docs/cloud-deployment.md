# Cultinex cloud deployment

**Deferred before production** — Cloudflare R2 is on hold. No remote backup bucket or scheduled export is active. Verify an independent cloud restore and general email delivery before cutover.

Use one Render web service per environment. Each serves the HTML, JavaScript and API from the same HTTPS origin. Give each service an independent Neon PostgreSQL database. Keep the repository root as the build directory. The frontend lives outside backend. GitHub Pages alone cannot run this application.

See [production backups](backups.md) for the independent encrypted archive and recovery procedure.

## Prepare staging

1. In [Neon](https://console.neon.tech), create a new PostgreSQL 16 project for staging. Choose a region close to the Render service. Pick Singapore on Render or edit the Blueprint region before provisioning. Use synthetic data only.
2. In Neon select **Connect** and turn connection pooling off. Copy the direct connection string with its TLS parameters into a password manager. The backend understands postgresql:// URLs and requires sslmode=require or stronger in production. Use the direct URL for Alembic and restores. The current single service limits its SQLAlchemy pool to five connections per process.
3. Generate an independent staging MFA key in a private terminal from backend. Save the output securely. Never post credentials in issues, chat or logs.

   ```sh
   .venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
   ```

4. In [Render](https://dashboard.render.com), choose **New → Blueprint**. Connect Yhvram/Kultiva_1, branch `develop`, path `render.yaml`. Check the preview for one free web service and no extra resources. Adjust the service name if taken. If the staging service already exists, do not create another. Leave automatic Blueprint sync and Render auto-deploy off. Deploy updates through [Cultinex delivery](https://github.com/Yhvram/Kultiva_1/actions/workflows/delivery.yml) using the exact CI-tested `develop` commit, as described in [the staging guide](releases.md#staging). Do not use Render's **Deploy latest commit** while the service is linked to `main`.
5. Enter DATABASE_URL and MFA_ENCRYPTION_KEY when prompted. Render generates JWT_SECRET_KEY. Save the keys securely and keep them stable. The staging service uses production security settings and one instance. Its start command runs Uvicorn only; it does not run Alembic. Review any required schema changes and apply them separately as the database owner to the intended staging database before deploying a compatible build. Verify the database hostname and Alembic revision first. Staging has a public URL, not a private staging network. The empty CORS list permits normal same-origin use. Do not override the repository's Python 3.13 selection.
6. After deploy, open the assigned HTTPS URL, /health, /health/ready and /health/build. Expect HTTP 200, status ready from /health/ready, and the exact tested commit from /health/build. Check signup, login, pricing inquiry, languages, sign-out and restricted admin access. Use fake data. Use Resend over HTTPS on free staging. STAGING_MODE=true permits the owner-only test sender while retaining production cookie and TLS checks. Avoid adding sensitive farm data to staging.
7. To create an administrator from a trusted terminal with the backend environment activated, set DATABASE_URL temporarily to the correct direct URL using a secret manager or hidden prompt. Verify the hostname before creating an account. Use the direct account-creation command below with your own address and name. Never pass a password argument. Sign in and enroll MFA in that environment.

   ```sh
   python -m scripts.create_admin --email admin@example.org --name "Platform Admin"
   ```

## Staging sign-in providers

Apply Alembic through revision `20261225_07` before deploying. In Render, open
**kultiva-staging → Environment**. Keep existing secrets and use staging credentials.

1. For Google (including Gmail), register a web app in [Firebase](https://console.firebase.google.com/).
   Enable Google in Authentication, set the support email and add
   `kultiva-staging.onrender.com` to authorized domains. Copy the web app's
   projectId, apiKey and appId into the corresponding FIREBASE settings in
   [Google and phone sign-in](accounts-and-testing.md#google-and-phone-sign-in). Enable Google independently.
2. For phone login, enable Phone in Firebase, choose allowed SMS regions and
   configure fictional test numbers. Set FIREBASE_PHONE_ENABLED=true only once
   configured. [Real SMS requires billing](https://firebase.google.com/docs/auth/limits).
   Use a separate test identity for each method. Sign up before signing in.
3. [Render free services block standard SMTP ports](https://render.com/docs/free).
   Verify a sending domain in [Resend](https://resend.com/domains), set
   RESEND_API_KEY privately, SMTP_SENDER to a verified address, and PUBLIC_ORIGIN
   to `https://kultiva-staging.onrender.com`. Leave SMTP_HOST empty.
   For owner-only staging tests before domain verification, set SMTP_SENDER to
   `onboarding@resend.dev` and MAIL_TEST_RECIPIENT to the Resend account owner's
   email. Other addresses keep immediate password signup and cannot request mail.
   Remove MAIL_TEST_RECIPIENT when switching to a verified sender. Never use this
   test setup for production.
4. Redeploy and test with a controlled inbox. Confirm the email code arrives,
   sign-in is blocked before verification, and the code cannot be reused.
   Test Google and phone sign-up, logout and sign-in separately.

## Rehearse and transfer data

Keep production offline during import. Review the local records for personal data and test accounts before deciding what to transfer. For a clean installation, skip the restore. Run Alembic separately as the database owner after verifying the project, branch and empty schema. Check the revision and permissions before starting the app.

1. In Neon create a **separate, empty production project**, PostgreSQL 16. Use its direct URL for transfer. Configure the restore window and alerts appropriate to the selected plan. Do not create staging as a copy of sensitive production data.
2. Before the final transfer stop local writes, keep the database running and take a fresh snapshot. From backend on this Mac run `.venv/bin/python -m scripts.cloud_backup`. This uses Docker to export the local Compose database and tests recovery in a temporary network-isolated instance. It compares table counts and Alembic version. This helper loads the archive in memory and is for the current small local database. It is not a scheduled backup of Neon.
3. Keep the encrypted file from ~/KultivaBackups off the laptop as well. Store ~/.config/kultiva/backup.key separately in a password manager. Protect the original MFA encryption key independently. If the database contains enrolled administrators, preserve the original MFA key when moving them. A new key cannot decrypt existing MFA secrets.
4. Use a trusted terminal with PostgreSQL 16 or newer client tools installed. Set PGHOST, PGDATABASE, PGUSER, PGPORT, PGSSLMODE and PGPASSFILE for the empty Neon destination. Use the direct hostname, verified TLS and a private password file with mode 0600. Avoid placing secrets in command history. Check the destination against the Neon console. Stop if there are existing application tables. Set SNAPSHOT to the full encrypted file path. Run from backend.

   ```sh
   (
     set -eu
     set -o pipefail
     : "${PGHOST:?}" "${PGUSER:?}" "${PGDATABASE:?}" "${PGPASSFILE:?}" "${SNAPSHOT:?}"
     case "$PGHOST" in *-pooler.*) exit 1 ;; *.neon.tech) ;; *) exit 1 ;; esac
     export PGSSLMODE=verify-full PGSSLROOTCERT=system
     test "$(psql -XAt -v ON_ERROR_STOP=1 -c "select count(*) from pg_tables where schemaname='public'")" = 0
     .venv/bin/python -m scripts.cloud_backup --decrypt-to-pipe "$SNAPSHOT" |
       pg_restore --dbname="$PGDATABASE" --single-transaction --exit-on-error --no-owner --no-acl
   )
   ```

5. On the **new, offline destination only**, invalidate imported sessions and outstanding email links before any users connect. Keep the original local copy unchanged.

   ```sql
   BEGIN;
   UPDATE auth_sessions SET revoked_at = now() WHERE revoked_at IS NULL;
   UPDATE account_links SET digest = NULL, purpose = NULL WHERE digest IS NOT NULL;
   COMMIT;
   ```

6. Compare row counts for users, farms, farm_memberships, pricing_inquiries, audit_logs, auth_sessions, account_links and alembic_version with the frozen source. Check the Alembic revision and test a new insert, permissions and login before cutover. Never run a second restore over populated tables.

## Production release gate

1. Review costs first. In Render choose a **separate Blueprint** from the same repository with path `deploy/production.yaml`. The Cultinex pilot uses a Free web service in Singapore. Allow for cold starts and check the workspace’s shared free hours before launch. Run migrations separately as neondb_owner and use only kultiva_app for runtime access. Verify the Free plan in the preview before applying. The free staging configuration and production configuration target different services.
2. Enter the production DATABASE_URL, MFA_ENCRYPTION_KEY, PUBLIC_ORIGIN (the exact trusted HTTPS website origin), RESEND_API_KEY and verified SMTP_SENDER. Keep STAGING_MODE=false and MAIL_TEST_RECIPIENT unset. Confirm delivery and reset links. Configure Firebase separately in the [account guide](accounts-and-testing.md#google-and-phone-sign-in) for Google and phone authentication. Do not copy local .env files wholesale.
3. The app limits public writes per client and globally in one process. Validate client IP attribution through the hosting proxy before rollout. Never trust arbitrary forwarded headers. Use a shared limiter before adding workers or instances. Review the 429 response rate and authentication audit records. Set up independent alerts for readiness failures, failed mail and missing backups.
4. Check /health/ready, account confirmation, password reset, MFA, farm assignment, isolation and pricing inquiries. Configure monitoring, rate limits, logging, recovery tests and an independent encrypted backup schedule. Do not open public registration for real customers before the security review. The old Compose password in Git history must be retired and never reused.
5. When approved, open Render **Settings → Custom Domains**. Add only a domain you control. Use the DNS records Render displays, verify the certificate, update PUBLIC_ORIGIN and Firebase authorized domains, and retest sign-in. No CNAME file in Git is required. Leave GitHub Pages DNS untouched until ready to switch.
6. Monitor errors after traffic moves. Keep the old database read-only until verification is complete. If a deployment fails, revert the service to a compatible build. After new writes begin, reconcile them before any database rollback. Never downgrade a populated schema blindly.

Both Blueprints default to manual code deploys. See [delivery and rollback](releases.md) for CI-gated delivery. The app currently needs no durable Render disk for user data. Brain JSON files are local inputs. R2 or another private object store needs a separate adapter and access policy before hosted model output can be enabled.

References: [Render Blueprints](https://render.com/docs/blueprint-spec), [Render free limits](https://render.com/docs/free), [Neon connection strings](https://neon.com/docs/connect/connect-from-any-app), [Neon imports](https://neon.com/docs/import/migrate-from-postgres), [custom domains](https://render.com/docs/custom-domains).
