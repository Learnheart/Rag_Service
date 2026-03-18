import pytest
from datetime import datetime, timedelta, timezone

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)


# === Password Hashing ===

def test_hash_password():
    hashed = hash_password("mypassword")
    assert hashed != "mypassword"
    assert len(hashed) > 50  # bcrypt hash is ~60 chars


def test_verify_password_correct():
    hashed = hash_password("correct")
    assert verify_password("correct", hashed) is True


def test_verify_password_wrong():
    hashed = hash_password("correct")
    assert verify_password("wrong", hashed) is False


def test_hash_different_each_time():
    h1 = hash_password("same")
    h2 = hash_password("same")
    assert h1 != h2  # bcrypt uses random salt


def test_unicode_password():
    hashed = hash_password("Mật_khẩu_tiếng_Việt_123")
    assert verify_password("Mật_khẩu_tiếng_Việt_123", hashed) is True


# === JWT Tokens ===

def test_create_access_token():
    token = create_access_token({"sub": "user1", "email": "a@b.com", "role": "user"})
    assert isinstance(token, str)
    assert len(token) > 50


def test_decode_access_token():
    data = {"sub": "user1", "email": "a@b.com", "role": "user"}
    token = create_access_token(data)
    payload = decode_token(token)
    assert payload["sub"] == "user1"
    assert payload["email"] == "a@b.com"
    assert payload["role"] == "user"
    assert payload["type"] == "access"
    assert "exp" in payload


def test_create_refresh_token():
    token = create_refresh_token({"sub": "user1", "email": "a@b.com", "role": "user"})
    payload = decode_token(token)
    assert payload["type"] == "refresh"


def test_access_and_refresh_tokens_differ():
    data = {"sub": "user1", "email": "a@b.com", "role": "user"}
    access = create_access_token(data)
    refresh = create_refresh_token(data)
    assert access != refresh


def test_decode_invalid_token():
    import jwt
    with pytest.raises(jwt.InvalidTokenError):
        decode_token("invalid.token.string")


def test_decode_expired_token():
    """Token đã hết hạn phải raise error."""
    import jwt as pyjwt
    from app.config import settings

    payload = {"sub": "user1", "exp": datetime.now(timezone.utc) - timedelta(hours=1), "type": "access"}
    token = pyjwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    with pytest.raises(pyjwt.ExpiredSignatureError):
        decode_token(token)
