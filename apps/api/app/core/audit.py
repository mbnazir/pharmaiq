from collections.abc import Mapping

from sqlalchemy.orm import Session

from app.core.models import AuditEvent
from app.core.request_context import request_id_var


def record_audit_event(
    db: Session,
    *,
    tenant_id: str,
    actor_user_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    details: Mapping[str, object] | None = None,
) -> None:
    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request_id=request_id_var.get(),
            details=dict(details or {}),
        )
    )
