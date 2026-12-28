"""Copy immutable audit events to Firestore and verify each stored field."""
import argparse
from datetime import timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models import AuditLog


def copy_events(session, collection, *, apply):
    from google.api_core.exceptions import AlreadyExists

    count = 0
    for event in session.scalars(select(AuditLog).order_by(AuditLog.id).execution_options(yield_per=100)):
        document = collection.document(str(event.id))
        values = {field.name: getattr(event, field.name) for field in AuditLog.__table__.columns}
        created = values["created_at"]
        if created.tzinfo is None:
            values["created_at"] = created.replace(tzinfo=timezone.utc)
        if apply:
            try:
                document.create(values)
            except AlreadyExists:
                pass
        if document.get().to_dict() != values:
            raise RuntimeError(f"Audit event {event.id} is missing or differs")
        count += 1
    return count


if __name__ == "__main__":
    from google.cloud import firestore

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--apply", action="store_true", help="Create missing records before verification")
    args = parser.parse_args()
    with SessionLocal() as session:
        count = copy_events(session, firestore.Client(project=args.project).collection("audit_logs"),
                            apply=args.apply)
    print(f"Verified {count} source audit events")
