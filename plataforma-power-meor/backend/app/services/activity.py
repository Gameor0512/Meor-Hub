from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import ActivityLog, User


def log(db: Session, user: User | None, action: str, entity_type: str, entity_id: object = None, **data) -> None:
    """Registra una acción relevante para auditoría. El commit lo hace quien llama."""
    db.add(ActivityLog(
        user_id=user.id if user else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        data=data,
    ))
