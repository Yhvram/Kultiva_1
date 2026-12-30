"""Manage a verified account's staff role from a trusted operator environment."""
import argparse

from sqlalchemy import select, update

from app.audit import record_audit
from app.database import SessionLocal
from app.models import AccountLink, AuthSession, Farm, FarmMembership, User, utcnow


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--role", required=True, choices=("admin", "developer", "farmer"))
    parser.add_argument("--grant", action="append", choices=("farms", "inquiries"), default=[])
    args = parser.parse_args()
    if args.grant and args.role != "developer":
        parser.error("Only developer accounts have optional grants")
    with SessionLocal.begin() as db:
        user = db.scalar(select(User).where(User.email == args.email.lower()).with_for_update())
        if not user or not user.is_active or not user.has_password:
            parser.exit(1, "An active password account is required.\n")
        link = db.get(AccountLink, user.id)
        if args.role != "farmer":
            if (link and link.pending) or (user.role == "farmer" and (not link or not link.verified_at)):
                parser.exit(1, "Verify the staff email first.\n")
            if db.scalar(select(FarmMembership.id).where(FarmMembership.user_id == user.id).limit(1)):
                parser.exit(1, "Use a dedicated staff account without farm assignments.\n")
        if user.role == "admin" and args.role != "admin":
            db.execute(update(Farm).where(Farm.monitor_id == user.id).values(monitor_id=None))
        user.role = args.role
        user.developer_grants = (int("farms" in args.grant) + 2 * int("inquiries" in args.grant)
                                 if args.role == "developer" else None)
        db.execute(update(AuthSession).where(AuthSession.user_id == user.id,
                   AuthSession.revoked_at.is_(None)).values(revoked_at=utcnow()))
        if link:
            link.digest = link.purpose = None
        record_audit(db, None, "staff.access.changed", "user", user.id,
                     args.role + " " + ", ".join(sorted(set(args.grant))))
    print("Access updated. Sign in again.")


if __name__ == "__main__":
    main()
