"""Used only by check_migrations.sh on its disposable PostgreSQL instance."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from scripts.cloud_backup import TABLES


def check(container):
    def run(*args, **kwargs):
        return subprocess.run(args, check=True, **kwargs)

    def docker(*args, **kwargs):
        return run("docker", "exec", "-i", container, *args, **kwargs)

    def summary(database):
        query = " UNION ALL ".join(f"SELECT '{name}', count(*) FROM public.{name}" for name in (*TABLES, "platform_controls"))
        return docker("psql", "-XAt", "-U", "postgres", "-d", database, "-v", "ON_ERROR_STOP=1",
                      "-c", query + "; SELECT version_num FROM alembic_version; SELECT email FROM users;",
                      stdout=subprocess.PIPE).stdout

    docker("psql", "-X", "-U", "postgres", "-d", "migration_test", "-v", "ON_ERROR_STOP=1",
           "-c", "CREATE ROLE kultiva_backup LOGIN; GRANT USAGE ON SCHEMA public TO kultiva_backup; "
                 "GRANT SELECT ON ALL TABLES IN SCHEMA public TO kultiva_backup; "
                 "GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO kultiva_backup;")
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "test.dump.age"
        archive = [sys.executable, "-m", "scripts.neon_archive", "--key", str(Path(directory) / "test.key")]
        recipient = run(*archive, "keygen", stdout=subprocess.PIPE, text=True).stdout.strip()
        with target.open("wb") as out:
            with subprocess.Popen(["docker", "exec", container, "pg_dump", "-U", "kultiva_backup",
                                   "-Fc", "--no-owner", "--no-acl", "--table=public.*", "--table=public.users",
                                   "--table=public.alembic_version", "--strict-names", "migration_test"],
                                  stdout=subprocess.PIPE) as dump:
                run(*archive, "encrypt", stdin=dump.stdout, stdout=out,
                    env={**os.environ, "AGE_RECIPIENT": recipient})
                if dump.wait():
                    raise RuntimeError("Dump failed")
        docker("createdb", "-U", "postgres", "restore_check")
        with target.open("rb") as data:
            recovered = run(*archive, "decrypt", stdin=data, stdout=subprocess.PIPE).stdout
        docker("pg_restore", "-U", "postgres", "-d", "restore_check", "--exit-on-error",
               "--single-transaction", "--no-owner", "--no-acl", input=recovered)
        if summary("migration_test") != summary("restore_check"):
            raise RuntimeError("Restored data differs")
        altered = bytearray(target.read_bytes())
        altered[-1] ^= 1
        bad = subprocess.run([*archive, "decrypt"], input=altered,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if bad.returncode == 0:
            raise RuntimeError("Damaged archive accepted")
        print("Encrypted restore, row counts, revision, test identity and tamper rejection passed")


if __name__ == "__main__":
    check(sys.argv[1])
