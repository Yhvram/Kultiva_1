# Kultiva backend

This is the first backend implementation: identity, roles, farm membership and tenant-scoped farm access.

## Requirements

- Python 3.11+
- PostgreSQL 15+ recommended
- For a quick local smoke test, SQLite can be used by setting `DATABASE_URL=sqlite:///./terratwin_dev.db`.

## Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp -n .env.example .env
```

Edit backend/.env before first use. Generate independent values for JWT_SECRET_KEY and MFA_ENCRYPTION_KEY. Use Python secrets.token_urlsafe(48) and cryptography.fernet.Fernet.generate_key().decode() respectively. Keep these stable. Changing the MFA key without migrating existing secrets can lock administrators out.

## Start PostgreSQL

Create an ignored .env in the repository root with POSTGRES_PASSWORD set to your own database password. The backend/.env file is separate. For an existing volume, use the current database password. Changing the Compose variable alone does not rotate it.

From the repository root:

```bash
docker compose up -d db
```

Set `DATABASE_URL` in `backend/.env` to the connection string shown in `.env.example`, with a strong local database password.

From backend, check the target database and run `python -m alembic current`. For a fresh database, use `python -m alembic upgrade head`. For existing databases review [migration notes](../PHASE3A_IMPLEMENTATION_NOTES.md) and back up first.

## Login data

Check the effective DATABASE_URL from the backend directory. Environment variables override backend/.env. The local setup uses PostgreSQL at 127.0.0.1:5432, database terratwin, schema public. Compose mounts volume terratwin_pgdata at /var/lib/postgresql/data. The Render service uses its own DATABASE_URL. A local query cannot verify a separate hosted database.

| Table | Stored information |
|---|---|
| users | Account ID, name, email or phone, external identity, role, status, password hash for password accounts, login lockout fields, encrypted MFA secret and hashed recovery codes |
| auth_sessions | User ID, session ID, refresh token hash, last use, expiry and revocation |
| audit_logs | Recorded authentication and administrative events |
| farm_memberships | Account-to-farm assignments |
| pricing_inquiries | Contact details and quote requests, separate from signups |

See [models](app/models.py), [registration](app/routers/public.py), [login](app/routers/auth.py) and [external sign-in](app/routers/external.py). Browser access and refresh tokens are held in HttpOnly cookies. The readable CSRF cookie is used for writes.

Inspect accounts locally without displaying passwords, tokens, email addresses or MFA keys.

```sh
docker exec -it terratwin-postgres psql -X -U terratwin -d terratwin -c "SELECT id, role, is_active, mfa_enabled, created_at FROM public.users ORDER BY id;"
```

## Create the first administrator

From `backend/` with the virtual environment active:

```bash
python -m scripts.create_admin --email admin@example.com --name "Platform Admin"
```

Use your own email and name. Enter the password at the prompt. Sign in with the administrator code blank on first use, enroll your authenticator and save the recovery codes privately.

## Run the API

```bash
uvicorn app.web:app --host 127.0.0.1 --port 8010 --reload
```

- Health: http://127.0.0.1:8010/health
- API docs: http://127.0.0.1:8010/docs

## Initial API routes

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/v1/auth/login` | Obtain a bearer token |
| GET | `/api/v1/auth/me` | Current authenticated user |
| GET | `/api/v1/farms` | Admin: all farms; farmer: assigned farms only |
| GET | `/api/v1/farms/{farm_id}` | Tenant-scoped farm detail |
| POST | `/api/v1/admin/users` | Admin creates a farmer account |
| POST | `/api/v1/admin/farms` | Admin creates a farm |
| POST | `/api/v1/admin/memberships` | Admin assigns a farmer to a farm |
| GET | `/api/v1/admin/farms` | Admin-only full farm list |

## Security boundaries

- Roles are checked in the backend, not merely hidden in the frontend.
- Farmers are filtered by explicit `farm_memberships`.
- A farmer requesting another farmer's farm receives 404 to avoid confirming that the farm exists.
- Public signup creates farmer accounts only. Administrators can also create farmers.
- Passwords are stored as Argon2 hashes.
- Access tokens are signed JWTs with an expiry.
- Administrative actions write audit-log records.

## Important limitations before production

See the [release checklist](../PHASE2_CHECKLIST.md#before-production). The API uses Alembic for schema management.
