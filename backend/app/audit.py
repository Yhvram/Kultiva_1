from sqlalchemy.orm import Session
from app.models import AuditLog, User


def record_audit(db: Session, actor: User | None, action: str, target_type: str, target_id: str, details: str = ""):
    db.add(AuditLog(
        actor_user_id=actor.id if actor else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        details=details,
    ))
