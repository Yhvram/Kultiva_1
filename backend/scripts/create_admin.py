import argparse
from getpass import getpass
from sqlalchemy import select
from app.database import SessionLocal
from app.models import User
from app.security import hash_password


def main():
    parser = argparse.ArgumentParser(description="Create the first TerraTwin platform administrator.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--password", help="Omit to enter the password securely at the prompt.")
    args = parser.parse_args()
    password = args.password or getpass("Administrator password (12+ characters): ")
    confirm = getpass("Confirm password: ") if not args.password else password
    if password != confirm:
        raise SystemExit("Passwords do not match.")
    try:
        password_hash = hash_password(password)
    except ValueError as exc:
        raise SystemExit(str(exc))
    db = SessionLocal()
    try:
        email = args.email.lower()
        if db.scalar(select(User).where(User.email == email)):
            raise SystemExit("An account with this email already exists.")
        admin = User(email=email, full_name=args.name, password_hash=password_hash, role="admin")
        db.add(admin)
        db.commit()
        print(f"Administrator created: {email}")
        print("Administrator MFA enrollment is required at first sign-in.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
