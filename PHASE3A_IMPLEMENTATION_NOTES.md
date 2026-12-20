# TerraTwin Phase 3A — Authentication hardening patch

This is an overlay patch for the existing Terra-Twin repository. It does not contain an independent copy of the unchanged frontend or Phase 2 files.

## Included
- Short-lived access JWTs (10 minutes by default).
- Database-backed refresh sessions with rotation and revocation.
- HttpOnly access and refresh cookies plus a readable CSRF cookie/header pair.
- Bearer-token compatibility for existing API clients during migration.
- TOTP administrator MFA, encrypted TOTP secret storage, and one-time recovery codes.
- Persistent failed-login counter and temporary lockout.
- Password-change endpoint that revokes existing sessions.
- Authentication audit events using the existing AuditLog model.
- Security response headers.
- Alembic migration for new columns and the auth_sessions table.
- Updated administrator creation script that prompts for a password instead of requiring it on the command line.

## Apply
1. Back up the PostgreSQL database before applying the migration.
2. Extract this ZIP over a clean copy of your existing repository, preserving the folder paths.
3. Review the changes in Git before committing.
4. In `backend/`, activate your virtual environment and install requirements:
   `pip install -r requirements.txt`
5. Copy `.env.example` to `.env` only if you do not already have a configured `.env`. Preserve your existing database URL and CORS settings.
6. Generate a dedicated Fernet key:
   `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
   Put it in `MFA_ENCRYPTION_KEY`. In production, set `ENVIRONMENT=production`, a strong `JWT_SECRET_KEY`, `COOKIE_SECURE=true`, and HTTPS.
7. For an empty database, verify DATABASE_URL and run from backend (see below for existing databases):
   `alembic upgrade head`
8. Start the API:
   `uvicorn app.main:app --reload`

## Important migration note
Revision `20261220_00` creates the four Phase 2 tables. Revision `20261220_01` adds the authentication columns and session table. Run migrations before starting the API.

For an unversioned database, back up and verify that the entire schema matches Phase 2, including indexes and constraints. Only then run `alembic stamp 20261220_00` followed by `alembic upgrade head`. Stamping records a version without creating tables. Never stamp an empty or partially matching database. If already versioned, check `alembic current` and upgrade normally from a known revision. Downgrading to base drops all application tables.


## First administrator sign-in
- Sign in with the existing admin account.
- The response indicates `mfa_setup_required`.
- While authenticated, call `POST /api/v1/auth/mfa/setup`, scan the returned `otpauth_uri` with an authenticator app, then call `POST /api/v1/auth/mfa/enable` with the current six-digit code.
- Store the returned recovery codes securely; they are displayed only once.
- Subsequent administrator logins require a TOTP or unused recovery code.
- Admin routes reject administrators who have not enabled MFA.

## Browser integration
For cookie-authenticated state-changing requests, send the value of the `tt_csrf` cookie in the `X-CSRF-Token` header. Use `credentials: "include"` in fetch calls. Example:

```js
const csrf = document.cookie
  .split("; ")
  .find((item) => item.startsWith("tt_csrf="))
  ?.split("=")[1];

await fetch(`${API_BASE}/api/v1/auth/logout`, {
  method: "POST",
  credentials: "include",
  headers: { "X-CSRF-Token": decodeURIComponent(csrf || "") }
});
```

Do not store access or refresh tokens in localStorage. The existing frontend has not been automatically rewritten here because its current login form and API wiring need to be reviewed separately.

## Verification
Run:
`pytest -q`

The new tests are additive. They rely on the existing `backend/tests/conftest.py` fixture and test database setup.

## Scope and limitations
This is an implementation patch, not a security certification. Before production, run the full test suite and a security review. In particular:
- Review and test MFA enrollment UX and account recovery.
- Add a distributed login rate limiter if running multiple API workers.
- Configure trusted HTTPS origins and cookie settings for the actual deployment topology.
- Ensure frontend fetch calls use cookie credentials and CSRF headers.
- Review session concurrency and refresh-token reuse policy.
- Add operational monitoring, database backup/restore tests, and alerting.
- Do not connect physical robot control endpoints to this API until the separate robotics gateway and safety controls are implemented.
