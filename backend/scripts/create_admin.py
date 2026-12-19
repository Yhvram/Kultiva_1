import argparse
from sqlalchemy import select
from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password


def main():
    parser = argparse.ArgumentParser(description="Create the first TerraTwin platform administrator.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--password", required=True, help="Use a strong password of at least 12 characters.")
    args = parser.parse_args()
    if len(args.password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        email = args.email.lower()
        if db.scalar(select(User).where(User.email == email)):
            raise SystemExit("An account with this email already exists.")
        admin = User(email=email, full_name=args.name, password_hash=hash_password(args.password), role="admin")
        db.add(admin)
        db.commit()
        print(f"Administrator created: {email}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
