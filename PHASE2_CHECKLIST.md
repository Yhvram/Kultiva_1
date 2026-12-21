# Kultiva · Phase 2 checklist

Reviewed 21 December 2026. Local verification and isolated tests are recorded separately.
See [login data and account storage](backend/README.md#login-data).

## Local setup

- [x] Python environment passes pip check. PostgreSQL 16 is healthy.
- [x] Set a unique local JWT signing secret and separate MFA encryption key in the ignored backend/.env.
- [ ] Create the first local platform administrator and finish MFA enrollment. The database has zero admin accounts. Follow [first administrator setup](backend/README.md#create-the-first-administrator).
- [x] Start FastAPI and verify /health on port 8010.
- [x] Verify CORS accepts localhost and 127.0.0.1 on port 8010 and rejects an unrelated origin.
- [x] Install Alembic migrations. Local PostgreSQL is at 20261220_03. Disposable PostgreSQL passed fresh installation and populated upgrade checks.

## Isolated verification

The test accounts below are temporary. No real accounts were created or elevated.

- [x] Log in, enroll in MFA and verify /api/v1/auth/me.
- [x] Create a farmer through the admin endpoint.
- [x] Create farms through the admin endpoint.
- [x] Assign a farmer to one farm.
- [x] Verify the farmer sees only the assigned farm and receives 404 for another farm.
- [x] Verify farmer access to administrator endpoints is denied.
- [x] Run the backend suite. All 19 tests passed using temporary SQLite storage.

Repeat from backend with `.venv/bin/python -m pytest -q` and `sh scripts/check_migrations.sh`.

## Before production

- [ ] Keep credentials and personal data out of Git. Both .env files are ignored. The previous Compose password appears in Git history. Rotate any exposed credentials and review history before release.
- [ ] Complete the [Phase 3 security review](PHASE3A_IMPLEMENTATION_NOTES.md#scope-and-limitations), including production origins, session handling, rate limits, backups and monitoring.
