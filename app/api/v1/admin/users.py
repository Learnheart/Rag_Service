"""Admin — Quản lý người dùng (5 endpoints)."""

import math
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_client_ip, get_correlation_id, require_admin
from app.core.exceptions import ConflictError, NotFound
from app.core.security import hash_password
from app.database import get_db
from app.models.user import User
from app.schemas.admin import AdminUserCreate, AdminUserResponse, AdminUserUpdate
from app.services.audit import log_action

router = APIRouter(prefix="/admin/users", tags=["Admin — Users"])


def _user_to_response(user: User) -> AdminUserResponse:
    """Chuyển đổi User model sang AdminUserResponse schema."""
    return AdminUserResponse(
        id=str(user.id),
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        status=user.status,
        last_login_at=user.last_login_at.isoformat() if user.last_login_at else None,
        created_at=user.created_at.isoformat(),
        updated_at=user.updated_at.isoformat(),
    )


@router.get("", summary="Danh sách người dùng (phân trang, lọc)")
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = Query(None, description="Lọc theo trạng thái: ACTIVE, INACTIVE"),
    role: str | None = Query(None, description="Lọc theo vai trò: admin, user"),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    # Xây dựng câu truy vấn
    query = select(User)
    count_query = select(func.count(User.id))

    if status:
        query = query.where(User.status == status)
        count_query = count_query.where(User.status == status)
    if role:
        query = query.where(User.role == role)
        count_query = count_query.where(User.role == role)

    # Tổng số bản ghi
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Phân trang
    offset = (page - 1) * page_size
    query = query.order_by(User.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    users = result.scalars().all()

    return {
        "items": [_user_to_response(u) for u in users],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


@router.post("", response_model=AdminUserResponse, status_code=201, summary="Tạo người dùng mới")
async def create_user(
    req: AdminUserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
    correlation_id: uuid.UUID = Depends(get_correlation_id),
):
    # Kiểm tra email trùng lặp
    existing = await db.execute(select(User).where(User.email == req.email))
    if existing.scalar_one_or_none():
        raise ConflictError("Email đã được đăng ký.")

    # Tạo user mới
    new_user = User(
        email=req.email,
        password_hash=hash_password(req.password),
        display_name=req.display_name,
        role=req.role,
        status="ACTIVE",
    )
    db.add(new_user)
    await db.flush()

    # Ghi audit log
    await log_action(
        db,
        actor=admin,
        action="ADMIN_CREATE_USER",
        resource_type="USER",
        resource_id=str(new_user.id),
        details={"email": req.email, "role": req.role},
        ip_address=get_client_ip(request),
        correlation_id=correlation_id,
    )

    return _user_to_response(new_user)


@router.put("/{user_id}", response_model=AdminUserResponse, summary="Cập nhật thông tin người dùng")
async def update_user(
    user_id: uuid.UUID,
    req: AdminUserUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
    correlation_id: uuid.UUID = Depends(get_correlation_id),
):
    # Tìm user
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFound("Người dùng")

    # Cập nhật các trường được phép
    changes = {}
    if req.display_name is not None:
        changes["display_name"] = req.display_name
        user.display_name = req.display_name
    if req.role is not None:
        changes["role"] = req.role
        user.role = req.role

    user.updated_at = datetime.now(timezone.utc)
    await db.flush()

    # Ghi audit log
    await log_action(
        db,
        actor=admin,
        action="ADMIN_UPDATE_USER",
        resource_type="USER",
        resource_id=str(user_id),
        details=changes,
        ip_address=get_client_ip(request),
        correlation_id=correlation_id,
    )

    return _user_to_response(user)


@router.post("/{user_id}/deactivate", response_model=AdminUserResponse, summary="Vô hiệu hóa người dùng")
async def deactivate_user(
    user_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
    correlation_id: uuid.UUID = Depends(get_correlation_id),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFound("Người dùng")

    if user.status == "INACTIVE":
        raise ConflictError("Người dùng đã bị vô hiệu hóa.")

    user.status = "INACTIVE"
    user.updated_at = datetime.now(timezone.utc)
    await db.flush()

    # Ghi audit log
    await log_action(
        db,
        actor=admin,
        action="ADMIN_DEACTIVATE_USER",
        resource_type="USER",
        resource_id=str(user_id),
        details={"previous_status": "ACTIVE"},
        ip_address=get_client_ip(request),
        correlation_id=correlation_id,
    )

    return _user_to_response(user)


@router.post("/{user_id}/activate", response_model=AdminUserResponse, summary="Kích hoạt lại người dùng")
async def activate_user(
    user_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
    correlation_id: uuid.UUID = Depends(get_correlation_id),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFound("Người dùng")

    if user.status == "ACTIVE":
        raise ConflictError("Người dùng đã ở trạng thái kích hoạt.")

    user.status = "ACTIVE"
    user.updated_at = datetime.now(timezone.utc)
    await db.flush()

    # Ghi audit log
    await log_action(
        db,
        actor=admin,
        action="ADMIN_ACTIVATE_USER",
        resource_type="USER",
        resource_id=str(user_id),
        details={"previous_status": "INACTIVE"},
        ip_address=get_client_ip(request),
        correlation_id=correlation_id,
    )

    return _user_to_response(user)
