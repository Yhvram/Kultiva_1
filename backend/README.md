# TerraTwin API — Phase 2 foundation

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
cp .env.example .env
```

Edit `.env` before use. Generate a strong `JWT_SECRET_KEY`; do not commit `.env`.

## Start PostgreSQL

From the repository root:

```bash
docker compose up -d db
```

Set `DATABASE_URL` in `backend/.env` to the connection string shown in `.env.example`, with a strong local database password.

## Create the first administrator

From `backend/` with the virtual environment active:

```bash
python -m scripts.create_admin --email admin@example.com --name "Platform Admin" --password "replace-with-a-long-password"
```

Use a unique strong password. Do not put production credentials in shell history.

## Run the API

```bash
uvicorn app.main:app --reload
```

- Health: http://127.0.0.1:8000/health
- API docs: http://127.0.0.1:8000/docs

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
- The public API never accepts a client-supplied role during farmer registration; only an administrator can create farmer accounts.
- Passwords are stored as Argon2 hashes.
- Access tokens are signed JWTs with an expiry.
- Administrative actions write audit-log records.

## Important limitations before production

This is a Phase 2 development foundation, not a production-ready identity platform. Before deployment, Phase 3 must add and verify: migrations, MFA, refresh/revocation strategy, rate limiting, CSRF protection if cookie auth is adopted, stronger operational secret management, security headers, structured audit review, backups, monitoring and security testing. The current development startup uses SQLAlchemy `create_all`; use Alembic migrations before production. Do not connect real farmer data or robot commands until the security work is completed.
