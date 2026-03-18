"""Admin — Quản lý cấu hình hệ thống (2 endpoints)."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_client_ip, get_correlation_id, require_admin
from app.database import get_db
from app.models.system_config import SystemConfig
from app.models.user import User
from app.schemas.admin import SystemConfigResponse, SystemConfigUpdate
from app.services.audit import log_action

router = APIRouter(prefix="/admin/config", tags=["Admin — Config"])


@router.get("", response_model=SystemConfigResponse, summary="Lấy toàn bộ cấu hình hệ thống")
async def get_system_config(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    result = await db.execute(select(SystemConfig))
    configs = result.scalars().all()

    config_dict = {}
    for cfg in configs:
        config_dict[cfg.key] = cfg.value

    return SystemConfigResponse(configs=config_dict)


@router.put("", response_model=SystemConfigResponse, summary="Cập nhật cấu hình hệ thống")
async def update_system_config(
    req: SystemConfigUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
    correlation_id: uuid.UUID = Depends(get_correlation_id),
):
    now = datetime.now(timezone.utc)
    updated_keys = []

    for key, value in req.configs.items():
        # Tìm config hiện tại
        result = await db.execute(select(SystemConfig).where(SystemConfig.key == key))
        existing = result.scalar_one_or_none()

        if existing:
            # Cập nhật giá trị
            existing.value = value
            existing.updated_by = admin.id
            existing.updated_at = now
        else:
            # Tạo mới
            new_config = SystemConfig(
                key=key,
                value=value,
                updated_by=admin.id,
                updated_at=now,
            )
            db.add(new_config)

        updated_keys.append(key)

    await db.flush()

    # Ghi audit log
    await log_action(
        db,
        actor=admin,
        action="ADMIN_UPDATE_CONFIG",
        resource_type="SYSTEM_CONFIG",
        resource_id="system",
        details={"updated_keys": updated_keys, "values": req.configs},
        ip_address=get_client_ip(request),
        correlation_id=correlation_id,
    )

    # Trả về toàn bộ config sau khi cập nhật
    all_result = await db.execute(select(SystemConfig))
    all_configs = all_result.scalars().all()

    config_dict = {}
    for cfg in all_configs:
        config_dict[cfg.key] = cfg.value

    return SystemConfigResponse(configs=config_dict)
