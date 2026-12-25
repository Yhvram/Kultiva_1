#!/bin/sh
# Run from backend with Docker and the backend virtual environment available.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
container=
cleanup() {
    if [ -n "$container" ]; then docker stop "$container" >/dev/null; fi
    rm -f "$tmp/phase2.py"
    rmdir "$tmp"
}
trap cleanup EXIT
git show 0877bf4:backend/app/models.py > "$tmp/phase2.py"
password=$(openssl rand -hex 24)
container=$(docker run --rm -d -p 127.0.0.1::5432 -e POSTGRES_DB=migration_test \
    -e POSTGRES_PASSWORD="$password" postgres:16)
address=$(docker port "$container" 5432/tcp)
case "$address" in 127.0.0.1:*) ;; *) exit 1 ;; esac
tries=30
until docker exec "$container" pg_isready -q -h 127.0.0.1 -U postgres; do
    tries=$((tries - 1))
    [ "$tries" -gt 0 ] || exit 1
    sleep 1
done
export DATABASE_URL="postgresql+psycopg://postgres:$password@$address/migration_test"
PYTHONPATH=".:$tmp" .venv/bin/python -B - <<'PY'
import os
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy.orm import DeclarativeBase
from app import database

engine = database.engine
if engine.url.render_as_string(hide_password=False) != os.environ["DATABASE_URL"]:
    raise RuntimeError("Unexpected migration target")

# Register the historical and current mappings in independent registries.
import phase2
old = database.Base.metadata

class Current(DeclarativeBase):
    pass

database.Base = Current
from app import models
cfg = Config("alembic.ini")

def check(metadata):
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), metadata)
        assert not diff, diff

def snapshot():
    with engine.connect() as conn:
        return [conn.execute(table.select()).all() for table in old.sorted_tables]

command.upgrade(cfg, "head")
check(Current.metadata)
command.downgrade(cfg, "base")
command.upgrade(cfg, "20261220_00")
check(old)
command.downgrade(cfg, "base")

# Reproduce a legacy installation created without Alembic.
old.create_all(engine)
with engine.begin() as conn:
    conn.execute(old.tables["users"].insert(), dict(email="a@example.org", full_name="A", password_hash="test"))
    conn.execute(old.tables["farms"].insert(), dict(name="B"))
    conn.execute(old.tables["farm_memberships"].insert(), dict(user_id=1, farm_id=1))
    conn.execute(old.tables["audit_logs"].insert(), dict(actor_user_id=1, action="a", target_type="farm", target_id="1"))

before = snapshot()
command.stamp(cfg, "20261220_00")
command.upgrade(cfg, "head")
check(Current.metadata)
assert snapshot() == before
with engine.connect() as conn:
    row = conn.exec_driver_sql(
        "SELECT failed_login_attempts, mfa_enabled, locked_until, "
        "mfa_secret_encrypted, mfa_recovery_codes FROM users"
    ).one()
    assert tuple(row) == (0, False, None, None, None)
print("Fresh install, Phase 2 schema and populated upgrade passed")
PY

# Optional archive rehearsal on the populated, disposable database above.
if [ "${CHECK_ARCHIVE:-0}" = 1 ]; then
    PYTHONPATH="${PYTHONPATH:-}" .venv/bin/python -m scripts.check_archive "$container"
fi
