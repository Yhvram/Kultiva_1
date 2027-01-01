# Cultinex capacity and Firebase consolidation

Use the existing sign-in flow as a baseline. In staging, seed synthetic accounts and exercise concurrent password login, Google token exchange, staff MFA, session refresh and an authenticated farm read. Keep external identity exchanges on dedicated test accounts within provider quotas. Record latency percentiles, successful sessions per second, unexpected errors, CPU, memory, database connections, email queue time and provider throttles. Measure requests with distinct accounts separately from intentional per-account lockout tests.

Start with 10 concurrent logins and double the load per five-minute step. Follow with a 30-minute soak at forecast peak and a short burst at twice peak. Proposed acceptance targets are p95 below two seconds for server-side session creation, under 1% unexpected errors and database connections below 70% of the configured limit. Track external-provider delays separately. These targets require measurement before making capacity claims.

## Consolidation sequence

1. Establish production-like staging in a dedicated Firebase/Google Cloud project. Configure least-privilege service identities, Secret Manager, billing alerts, log retention and restore drills. Use separate staging and production credentials.
2. Pilot Firebase Hosting with same-origin rewrites to the FastAPI application on Cloud Run. Set a maximum instance count and size per-instance connection pools so maximum instances times connections per instance leaves headroom for migrations and background tasks. Load-test cookie, CSRF, session refresh and cold-start behavior.
3. Preserve relational farm membership and permission checks. Rehearse Neon to Cloud SQL for PostgreSQL with a consistent snapshot, a delta catch-up, sequence verification, row counts and restore tests. Evaluate Firebase Data Connect only for deliberate API changes. Keep one database authoritative for writes.
4. Evaluate Firebase Authentication with Identity Platform for Google, password and authenticator MFA. Prove account linking, role revocation, recovery, lockout, email verification and session invalidation in staging. Preserve existing password sessions or plan a communicated reauthentication window. Never promote privileges solely from an email claim.
5. Test Firebase authentication email templates and delivery for verification and reset. Keep a transactional mail provider for custom messages until a tested replacement exists. Move Sheets reconciliation to a scheduled, idempotent Cloud Run job with a narrowly shared service account, private-sheet checks and failure alerts.
6. Review forecast monthly Cloud Run, SQL, storage, identity, logs and email charges against an approved budget before moving traffic. Alert at 50%, 80% and 100% of that budget. Rehearse cutover with a short write freeze, verify counts and end-to-end sign-in, then observe errors and cost. Before new writes, rollback can restore routing to the previous stack. After new writes, reconcile changes back before restoring the old database.

Firebase Hosting, Cloud Run and Cloud SQL can be managed in one Google Cloud project. Domain registration and any external mail provider retain separate accounts.

References: [Hosting with Cloud Run](https://firebase.google.com/docs/hosting/cloud-run), [Firebase Data Connect](https://firebase.google.com/docs/data-connect), [Authenticator MFA](https://firebase.google.com/docs/auth/web/totp-mfa).
