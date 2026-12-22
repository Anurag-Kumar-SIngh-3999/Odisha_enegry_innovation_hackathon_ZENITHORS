from sqlalchemy.orm import Session

from app.models.entities import AuditLog
from app.models.user import User


def record_audit(
    db: Session,
    actor: User,
    action: str,
    resource_type: str,
    resource_id: str | int,
    details: dict | None = None,
) -> None:
    db.add(AuditLog(
        actor_user_id=actor.id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        details=details,
    ))
