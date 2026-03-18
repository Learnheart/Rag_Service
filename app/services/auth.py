from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import EmailAlreadyExists, InvalidCredentials
from app.core.security import create_access_token, create_refresh_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import RegisterRequest, TokenResponse


async def register_user(db: AsyncSession, req: RegisterRequest) -> User:
    result = await db.execute(select(User).where(User.email == req.email))
    if result.scalar_one_or_none() is not None:
        raise EmailAlreadyExists()

    user = User(
        email=req.email,
        password_hash=hash_password(req.password),
        display_name=req.display_name,
        role="user",
        status="ACTIVE",
    )
    db.add(user)
    await db.flush()
    return user


async def login_user(db: AsyncSession, email: str, password: str) -> TokenResponse:
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is None or user.password_hash is None or not verify_password(password, user.password_hash):
        raise InvalidCredentials()
    if user.status != "ACTIVE":
        raise InvalidCredentials()

    user.last_login_at = datetime.now(timezone.utc)

    tokens = _create_tokens(user)
    return tokens


async def oauth_login_or_register(
    db: AsyncSession, provider: str, oauth_id: str, email: str, display_name: str, avatar_url: str | None = None
) -> TokenResponse:
    result = await db.execute(
        select(User).where(User.oauth_provider == provider, User.oauth_id == oauth_id)
    )
    user = result.scalar_one_or_none()

    if user is None:
        # Kiểm tra email đã tồn tại chưa
        result = await db.execute(select(User).where(User.email == email))
        existing = result.scalar_one_or_none()
        if existing:
            # Liên kết OAuth vào tài khoản email đã tồn tại
            existing.oauth_provider = provider
            existing.oauth_id = oauth_id
            if avatar_url:
                existing.avatar_url = avatar_url
            existing.last_login_at = datetime.now(timezone.utc)
            user = existing
        else:
            user = User(
                email=email,
                display_name=display_name,
                role="user",
                status="ACTIVE",
                oauth_provider=provider,
                oauth_id=oauth_id,
                avatar_url=avatar_url,
                last_login_at=datetime.now(timezone.utc),
            )
            db.add(user)
            await db.flush()
    else:
        user.last_login_at = datetime.now(timezone.utc)

    return _create_tokens(user)


def _create_tokens(user: User) -> TokenResponse:
    payload = {"sub": str(user.id), "email": user.email, "role": user.role}
    return TokenResponse(
        access_token=create_access_token(payload),
        refresh_token=create_refresh_token(payload),
    )
