import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.user import User

# Logger riêng cho audit — route vào audit.log qua AuditFilter
audit_logger = logging.getLogger("app.audit")


async def log_action(
    db: AsyncSession,
    *,
    actor: User,
    action: str,
    resource_type: str,
    resource_id: str,
    details: dict | None = None,
    ip_address: str | None = None,
    correlation_id: uuid.UUID | None = None,
):
    entry = AuditLog(
        actor_id=actor.id,
        actor_role=actor.role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        details=details or {},
        ip_address=ip_address,
        correlation_id=correlation_id,
    )
    db.add(entry)
    await db.flush()

    # Ghi song song ra audit.log file (backup + dễ grep khi không có DB access)
    audit_logger.info(
        f"{action} {resource_type}/{resource_id} by user/{actor.id}",
        extra={
            "action": action,
            "resource_type": resource_type,
            "resource_id": str(resource_id),
            "user_id": str(actor.id),
            "ip_address": ip_address,
        },
    )

    return entry
