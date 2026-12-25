"""Encrypt a streamed pg_dump for private object storage. Install pyrage==1.4.0 separately."""
import argparse
import os
from pathlib import Path
import sys

from pyrage import decrypt_io, encrypt_io, x25519


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["keygen", "encrypt", "decrypt"])
    parser.add_argument("--key", type=Path, default=Path.home() / ".config/kultiva/neon-backup.key")
    args = parser.parse_args()
    if args.action == "keygen":
        args.key.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not args.key.exists():
            identity = x25519.Identity.generate()
            fd = os.open(args.key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as file:
                print(identity, file=file)
        print(x25519.Identity.from_str(args.key.read_text().strip()).to_public())
        return
    if sys.stdout.isatty() or sys.stdin.isatty():
        parser.error("Use pipes or redirection for archive data")
    if args.action == "encrypt":
        recipient = x25519.Recipient.from_str(os.environ["AGE_RECIPIENT"])
        if sys.stdin.buffer.peek(5)[:5] != b"PGDMP":
            parser.error("Expected a custom-format PostgreSQL dump")
        encrypt_io(sys.stdin.buffer, sys.stdout.buffer, [recipient])
    else:
        identity = x25519.Identity.from_str(args.key.read_text().strip())
        decrypt_io(sys.stdin.buffer, sys.stdout.buffer, [identity])


if __name__ == "__main__":
    main()
