"""Back up the small local Compose database and rehearse recovery in isolation."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import secrets
import subprocess
import time

from cryptography.fernet import Fernet

HOME = Path.home()
DIRECTORY = HOME / "KultivaBackups"
KEY = HOME / ".config" / "kultiva" / "backup.key"
SOURCE = "terratwin-postgres"
TABLES = ("users", "farm_memberships", "farms", "account_links", "auth_sessions",
          "audit_logs", "pricing_inquiries", "alembic_version")


def private_file(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        out.write(data)


def db(container, *args, data=None):
    return subprocess.check_output(["docker", "exec", "-i", container, *args], input=data)


def summary(container):
    query = " UNION ALL ".join(f"SELECT '{name}', count(*) FROM public.{name}" for name in TABLES)
    return db(container, "psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-U", "terratwin",
              "-d", "terratwin", "-c", query + "; SELECT version_num FROM alembic_version;")


def backup():
    before = summary(SOURCE)
    if not KEY.exists():
        if DIRECTORY.exists() and any(DIRECTORY.glob("*.dump.enc")):
            raise RuntimeError("Recover the existing backup key before continuing")
        private_file(KEY, Fernet.generate_key())
    cipher = Fernet(KEY.read_bytes())
    dump = db(SOURCE, "pg_dump", "-Fc", "--no-owner", "--no-acl", "-U", "terratwin", "terratwin")
    target = DIRECTORY / datetime.now(timezone.utc).strftime("kultiva-%Y%m%dT%H%M%SZ.dump.enc")
    private_file(target, cipher.encrypt(dump))
    print("Encrypted snapshot:", target, flush=True)
    fresh = subprocess.check_output([
        "docker", "run", "--rm", "-d", "--network", "none",
        "-e", "POSTGRES_USER=terratwin", "-e", "POSTGRES_DB=terratwin",
        "-e", "POSTGRES_PASSWORD=" + secrets.token_hex(32), "postgres:16"
    ], text=True).strip()
    try:
        for _ in range(60):
            ready = subprocess.run(["docker", "exec", fresh, "pg_isready", "-q",
                                    "-h", "127.0.0.1", "-U", "terratwin"])
            if ready.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Test database failed to start")
        db(fresh, "pg_restore", "--exit-on-error", "--single-transaction", "--no-owner",
           "--no-acl", "-U", "terratwin", "-d", "terratwin", data=cipher.decrypt(target.read_bytes()))
        if before != summary(fresh):
            raise RuntimeError("Counts or revision differ. Pause writes and retry.")
        print("Restore verified against eight table counts and the Alembic revision.")
    finally:
        subprocess.run(["docker", "stop", fresh], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decrypt-to-pipe", type=Path)
    args = parser.parse_args()
    if args.decrypt_to_pipe:
        import sys
        if sys.stdout.isatty():
            parser.error("Pipe the archive directly into pg_restore")
        sys.stdout.buffer.write(Fernet(KEY.read_bytes()).decrypt(args.decrypt_to_pipe.read_bytes()))
    else:
        backup()
