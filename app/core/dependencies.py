import uuid

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import ExpiredSignatureError, InvalidTokenError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Forbidden, InvalidCredentials, TokenExpired
from app.core.middleware import correlation_id_ctx
from app.core.security import decode_token
from app.database import get_db
from app.models.user import User

security_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            raise InvalidCredentials()
        user_id = uuid.UUID(payload["sub"])
    except ExpiredSignatureError:
        raise TokenExpired()
    except (InvalidTokenError, KeyError, ValueError):
        raise InvalidCredentials()

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or user.status != "ACTIVE":
        raise InvalidCredentials()
    return user


async def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise Forbidden("Chỉ Admin mới có quyền thực hiện thao tác này.")
    return user


def get_correlation_id() -> uuid.UUID:
    """Lấy correlation ID từ context variable (đã set bởi middleware)."""
    cid = correlation_id_ctx.get("")
    if cid:
        try:
            return uuid.UUID(cid)
        except ValueError:
            pass
    return uuid.uuid4()


def get_client_ip(request: Request) -> str | None:
    """Lấy IP address từ request, ưu tiên X-Forwarded-For."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return None
