from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models import AuditLog, User


def log_audit(
    db: Session,
    *,
    user: Optional[User] = None,
    action: str,
    entity_type: str,
    entity_id: Optional[Any] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else "system",
        user_role=user.role.name if (user and user.role) else "system",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
