# Cultinex backend

FastAPI serves the website and its API. Start in the repository root. The commands below use a macOS or Linux shell.

## Requirements

- Python 3.13 (the version used by CI and Render)
- Docker with Compose for the bundled PostgreSQL 16 database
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

Set `DATABASE_URL` in `backend/.env` to the connection string shown in `.env.example`, using the same password you set for Compose.

## Apply migrations

From `backend/`, activate the virtual environment and confirm that `DATABASE_URL` points to the intended database. Back up an existing database before upgrading.

```sh
python -m alembic current
python -m alembic upgrade head
```

For a legacy database with tables but no Alembic revision, first compare its entire schema, indexes and constraints with [the original schema](migrations/versions/20261220_00_phase2.py). Only an exact match can be stamped with `python -m alembic stamp 20261220_00` before upgrading. Stamping records a revision without creating tables. Downgrading to base drops the application tables.

## Run the site

From `backend/` with the virtual environment active:

```sh
python -m uvicorn app.web:app --host 127.0.0.1 --port 8010 --reload
```

Open the [website](http://127.0.0.1:8010/), [interactive API reference](http://127.0.0.1:8010/docs) or [readiness endpoint](http://127.0.0.1:8010/health/ready). VS Code Live Server on port 5500 shows a static preview when FastAPI is unavailable. Set the preview origin’s `localStorage` key `kultiva.previewPort` if FastAPI runs on a different port.

## Login data

Check the effective DATABASE_URL from the backend directory. Environment variables override backend/.env. The local setup uses PostgreSQL at 127.0.0.1:5432, database terratwin, schema public. Compose mounts volume terratwin_pgdata at /var/lib/postgresql/data. The Render service uses its own DATABASE_URL. A local query cannot verify a separate hosted database.

| Table | Stored information |
|---|---|
| users | Account ID, name, email or phone, external identity, role, status, password hash for password accounts, login lockout fields, encrypted MFA secret and hashed recovery codes |
| auth_sessions | User ID, session ID, refresh token hash, last use, expiry and revocation |
| audit_logs | Recorded authentication and administrative events |
| farm_memberships | Account-to-farm assignments |
| pricing_inquiries | Contact details and quote requests, separate from signups |

See [models](app/models.py), [registration](app/routers/public.py), [login](app/routers/auth.py) and [external sign-in](app/routers/external.py). Browser access and refresh tokens are held in HttpOnly cookies. For cookie-authenticated writes, send the readable `tt_csrf` cookie value in the `X-CSRF-Token` header. Refresh sessions rotate and can be revoked.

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


See [workspace access](../docs/workspace-access.md) for permissions and [website testing](../docs/accounts-and-testing.md#checks) for verification.
