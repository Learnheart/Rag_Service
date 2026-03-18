---
name: unit-test-generator
description: >
  Tạo unit test cho dự án RAG Service QuickWin (Python FastAPI backend).
  Trigger khi user yêu cầu: "viết test", "tạo unit test", "test module X", "cover function Y",
  "thêm test cho service", "test endpoint", "tạo test suite", "kiểm tra coverage", "pytest",
  hoặc bất kỳ yêu cầu tạo test tự động nào. Skill customize sâu cho architecture layered
  (api → services → models), async-first, pytest + httpx của dự án RAG Service.
---

# Unit Test Generator — RAG Service QuickWin

Skill chuyên dụng cho dự án RAG Service: tạo unit test chất lượng cao, tuân thủ 100%
conventions và patterns của project.

---

## Kiến Trúc Test Của Dự Án

```
tests/
├── conftest.py               # Root conftest: async engine, session, client, auth fixtures
├── __init__.py
├── unit/                     # Unit tests — mock tất cả dependencies
│   ├── conftest.py           # Unit-specific fixtures
│   ├── services/             # Test service layer
│   │   ├── test_auth.py
│   │   ├── test_knowledge_base.py
│   │   ├── test_document.py
│   │   ├── test_audit.py
│   │   └── test_quota.py
│   ├── api/                  # Test API endpoints
│   │   ├── test_auth_api.py
│   │   ├── test_knowledge_base_api.py
│   │   └── test_document_api.py
│   ├── core/                 # Test core modules
│   │   ├── test_security.py
│   │   ├── test_dependencies.py
│   │   └── test_exceptions.py
│   └── models/               # Test model logic (nếu có methods)
│       └── test_model_methods.py
├── integration/              # Integration tests (xem integration-test-runner skill)
└── e2e/                      # E2E tests (xem e2e-test-runner skill)
```

### Quy tắc bất biến

- **Framework**: pytest + pytest-asyncio (`asyncio_mode = "auto"`)
- **HTTP client**: httpx.AsyncClient với ASGITransport (KHÔNG dùng requests, aiohttp)
- **Mocking**: unittest.mock (MagicMock, AsyncMock, patch) — KHÔNG dùng pytest-mock
- **Dependency override**: FastAPI `app.dependency_overrides` cho API tests
- **Test grouping**: Class-based (`class TestFunctionName:`) — mỗi class test 1 function/concern
- **Naming**: `test_<function>_<scenario>` hoặc `test_<function>_<scenario>_<expected_result>`
- **Async tests**: `@pytest.mark.asyncio` + `async def test_*`
- **Database mock**: AsyncMock cho SQLAlchemy AsyncSession — KHÔNG dùng real DB trong unit tests
- **File upload mock**: MagicMock cho UploadFile objects
- **Docstring**: Viết tiếng Việt, mô tả scenario ngắn gọn

---

## Kiến Trúc Ứng Dụng (Tham Chiếu)

```
app/
├── api/v1/                   # API routes (FastAPI routers)
│   ├── auth.py               # POST register, login, refresh; GET me
│   ├── knowledge_bases.py    # CRUD knowledge bases + documents
│   ├── documents.py          # Upload, list, delete, trash/restore
│   ├── health.py             # GET /health
│   └── router.py             # Main router aggregator
├── models/                   # SQLAlchemy ORM models (async)
│   ├── base.py               # Base, TimestampMixin
│   ├── user.py               # User, Role, UserRole, Group, UserGroup
│   ├── knowledge_base.py     # KnowledgeBase, KBPermission
│   ├── document.py           # UploadedDocument
│   ├── chunk.py              # Chunk
│   ├── pipeline.py           # IngestionPipeline, RetrievalPipeline, PipelineRun
│   └── audit.py              # AuditLog
├── schemas/                  # Pydantic v2 request/response schemas
│   ├── auth.py               # RegisterRequest, LoginRequest, TokenResponse
│   ├── knowledge_base.py     # KBCreateRequest, KBResponse, KBUpdateRequest
│   ├── document.py           # DocumentResponse, UploadResponse
│   └── common.py             # PaginationParams, ErrorResponse
├── services/                 # Business logic layer
│   ├── auth.py               # register_user, login_user, oauth_login_or_register
│   ├── knowledge_base.py     # create_kb, list_kbs, get_kb, update_kb, delete_kb
│   ├── document.py           # upload_document, list_documents, delete_document, restore_document
│   ├── audit.py              # log_action
│   ├── quota.py              # check_kb_quota, check_doc_quota, check_storage_quota, check_file_size
│   └── minio_client.py       # MinIO file operations
├── core/                     # Cross-cutting concerns
│   ├── security.py           # JWT tokens, password hashing
│   ├── dependencies.py       # get_current_user, require_admin, get_correlation_id
│   └── exceptions.py         # AppException hierarchy
├── config.py                 # Settings from .env
├── database.py               # AsyncSession factory
└── main.py                   # FastAPI app, CORS, lifespan
```

---

## Step 1: Xác Định Scope

Khi user trigger skill, xác định CHÍNH XÁC target:

### 1.1 Target là gì?

| User nói | Target type | Test location |
|----------|-------------|---------------|
| "test service auth" | Service layer | `tests/unit/services/test_auth.py` |
| "test service knowledge_base" | Service layer | `tests/unit/services/test_knowledge_base.py` |
| "test service document" | Service layer | `tests/unit/services/test_document.py` |
| "test service quota" | Service layer | `tests/unit/services/test_quota.py` |
| "test service audit" | Service layer | `tests/unit/services/test_audit.py` |
| "test endpoint auth" | API endpoint | `tests/unit/api/test_auth_api.py` |
| "test endpoint knowledge-bases" | API endpoint | `tests/unit/api/test_knowledge_base_api.py` |
| "test endpoint documents" | API endpoint | `tests/unit/api/test_document_api.py` |
| "test security" | Core module | `tests/unit/core/test_security.py` |
| "test dependencies" | Core module | `tests/unit/core/test_dependencies.py` |
| "test exceptions" | Core module | `tests/unit/core/test_exceptions.py` |
| "test minio client" | Infrastructure | `tests/unit/services/test_minio_client.py` |
| "test tất cả" | Full scan | Tất cả layers |

### 1.2 Đọc source code TRƯỚC

**Bắt buộc đọc các file sau trước khi viết test:**

1. **Source file cần test** — đọc toàn bộ, hiểu mọi function
2. **conftest.py tương ứng** — biết fixtures nào đã có
3. **Test file đã tồn tại** (nếu có) — tránh duplicate, match style
4. **Dependencies của source** — biết cần mock gì
5. **Pydantic schemas liên quan** — biết request/response structures
6. **Exceptions liên quan** — biết error cases cần test

### 1.3 Module inventory

Dùng bảng này để map module → source → test file:

| Module | Source path | Key functions | Test file |
|--------|-----------|---------------|-----------|
| Auth Service | `app/services/auth.py` | `register_user`, `login_user`, `oauth_login_or_register` | `tests/unit/services/test_auth.py` |
| KB Service | `app/services/knowledge_base.py` | `create_kb`, `list_kbs`, `get_kb`, `update_kb`, `delete_kb` | `tests/unit/services/test_knowledge_base.py` |
| Document Service | `app/services/document.py` | `upload_document`, `list_documents`, `delete_document`, `restore_document` | `tests/unit/services/test_document.py` |
| Audit Service | `app/services/audit.py` | `log_action` | `tests/unit/services/test_audit.py` |
| Quota Service | `app/services/quota.py` | `check_kb_quota`, `check_doc_quota`, `check_storage_quota`, `check_file_size` | `tests/unit/services/test_quota.py` |
| MinIO Client | `app/services/minio_client.py` | `upload_file`, `delete_file`, `get_presigned_url` | `tests/unit/services/test_minio_client.py` |
| Security | `app/core/security.py` | `hash_password`, `verify_password`, `create_access_token`, `decode_token` | `tests/unit/core/test_security.py` |
| Dependencies | `app/core/dependencies.py` | `get_current_user`, `require_admin` | `tests/unit/core/test_dependencies.py` |
| Exceptions | `app/core/exceptions.py` | `AppException`, `InvalidCredentials`, `QuotaExceeded`, etc. | `tests/unit/core/test_exceptions.py` |
| Auth API | `app/api/v1/auth.py` | `register`, `login`, `refresh`, `me` | `tests/unit/api/test_auth_api.py` |
| KB API | `app/api/v1/knowledge_bases.py` | `create_kb`, `list_kbs`, `get_kb`, `update_kb`, `delete_kb` | `tests/unit/api/test_knowledge_base_api.py` |
| Document API | `app/api/v1/documents.py` | `upload`, `list_docs`, `get_doc`, `delete_doc`, `list_trash`, `restore` | `tests/unit/api/test_document_api.py` |

---

## Step 2: Phân Tích Source Code

Với mỗi file source, trích xuất:

### 2.1 Phân loại function

| Loại | Đặc điểm | Cách test |
|------|----------|-----------|
| **Pure logic** | Không deps, không I/O (security hash, validators) | Input → output trực tiếp, KHÔNG mock |
| **Service method** | Gọi DB session, MinIO, Redis | Mock AsyncSession + dependencies, verify logic |
| **API endpoint** | FastAPI route handler | httpx AsyncClient + dependency_overrides |
| **Pydantic schema** | Validation logic | Test valid/invalid inputs, check defaults |
| **Exception handler** | Error formatting | Test status codes, error response format |

### 2.2 Xác định dependencies cần mock

Đọc imports + function parameters của source file, map sang mock:

```python
# Nếu source function nhận:
async def create_kb(db: AsyncSession, user_id: UUID, data: KBCreateRequest):
# → Mock:
#   db = AsyncMock(spec=AsyncSession)
#   user_id = uuid4()
#   data = KBCreateRequest(name="Test KB", description="...")

# Nếu source gọi:
from app.services.audit import log_action          # → Mock: AsyncMock()
from app.services.quota import check_kb_quota       # → Mock: AsyncMock() hoặc patch
from app.services.minio_client import upload_file   # → Mock: AsyncMock(return_value="path/to/file")
from app.core.security import hash_password         # → Load thật nếu pure logic
```

### 2.3 Test cases cho mỗi function

Với mỗi public function, tạo test cases:

1. **Happy path** — Input hợp lệ, flow bình thường
2. **Not found** — Entity không tồn tại (raise NotFound)
3. **Unauthorized** — Sai owner, thiếu permissions (raise Forbidden)
4. **Duplicate** — Email/name đã tồn tại (raise ConflictError / EmailAlreadyExists)
5. **Quota exceeded** — Vượt giới hạn (raise QuotaExceeded)
6. **Invalid input** — Dữ liệu không hợp lệ (Pydantic ValidationError)
7. **Edge cases** — Empty list, boundary values, None inputs

### 2.4 Tạo test plan

Trình bày cho user trước khi viết:

```
Test Plan: app/services/knowledge_base.py
---
Functions: 6
Test classes: 6
Test cases: ~22

  TestCreateKB        — 4 tests (success, quota_exceeded, duplicate_name, audit_logged)
  TestListKBs         — 3 tests (own_kbs, public_kbs, with_pagination)
  TestGetKB           — 3 tests (owned, not_found, forbidden)
  TestUpdateKB        — 4 tests (success, not_found, forbidden, partial_update)
  TestDeleteKB        — 3 tests (success, not_found, forbidden)
  TestGetDocCount     — 2 tests (has_docs, empty_kb)

Proceed?
```

---

## Step 3: Viết Test — Patterns Bắt Buộc

### Pattern A: Service Layer Test (QUAN TRỌNG NHẤT)

Đây là pattern phổ biến nhất. Dùng cho tất cả `app/services/*.py`.

```python
"""
Unit tests cho KnowledgeBaseService.

Covers:
- create_kb: Tạo knowledge base mới
- list_kbs: Liệt kê KBs của user
- get_kb: Lấy chi tiết KB
- update_kb: Cập nhật thông tin KB
- delete_kb: Xoá mềm KB
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone

from app.schemas.knowledge_base import KBCreateRequest, KBUpdateRequest


# === Mock object factories ===

def make_user(user_id=None, email="test@example.com", role="user", **kwargs):
    """Factory cho mock User objects."""
    user = MagicMock()
    user.id = user_id or uuid4()
    user.email = email
    user.role = role
    user.status = "ACTIVE"
    for k, v in kwargs.items():
        setattr(user, k, v)
    return user


def make_kb(kb_id=None, user_id=None, name="Test KB", **kwargs):
    """Factory cho mock KnowledgeBase objects."""
    kb = MagicMock()
    kb.id = kb_id or uuid4()
    kb.user_id = user_id or uuid4()
    kb.name = name
    kb.description = "Test description"
    kb.visibility = "private"
    kb.classification_level = "INTERNAL"
    kb.is_active = True
    kb.created_at = datetime.now(timezone.utc)
    kb.updated_at = datetime.now(timezone.utc)
    for k, v in kwargs.items():
        setattr(kb, k, v)
    return kb


# === Test classes ===

class TestCreateKB:
    """Tests cho create_kb()."""

    @pytest.mark.asyncio
    async def test_create_kb_success(self):
        """Tạo KB thành công với dữ liệu hợp lệ."""
        # Arrange
        db = AsyncMock()
        user_id = uuid4()
        data = KBCreateRequest(name="My KB", description="Test")

        with patch("app.services.knowledge_base.check_kb_quota", new_callable=AsyncMock) as mock_quota, \
             patch("app.services.knowledge_base.log_action", new_callable=AsyncMock) as mock_audit:
            mock_quota.return_value = None  # Không vượt quota

            # Cấu hình db.execute() trả về mock result
            mock_result = MagicMock()
            mock_result.scalar_one_or_none.return_value = None  # Không trùng tên
            db.execute.return_value = mock_result

            # Act
            from app.services.knowledge_base import create_kb
            result = await create_kb(db=db, user_id=user_id, data=data)

        # Assert
        assert result is not None
        db.add.assert_called_once()
        db.commit.assert_called_once()
        mock_audit.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_kb_quota_exceeded(self):
        """Vượt quota KB → raise QuotaExceeded."""
        db = AsyncMock()
        user_id = uuid4()
        data = KBCreateRequest(name="Over Limit", description="Test")

        with patch("app.services.knowledge_base.check_kb_quota", new_callable=AsyncMock) as mock_quota:
            from app.core.exceptions import QuotaExceeded
            mock_quota.side_effect = QuotaExceeded("KB quota exceeded")

            from app.services.knowledge_base import create_kb
            with pytest.raises(QuotaExceeded):
                await create_kb(db=db, user_id=user_id, data=data)

        db.add.assert_not_called()


class TestGetKB:
    """Tests cho get_kb()."""

    @pytest.mark.asyncio
    async def test_get_kb_owned(self):
        """Lấy KB mà user sở hữu → trả về KB."""
        db = AsyncMock()
        user_id = uuid4()
        kb = make_kb(user_id=user_id)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = kb
        db.execute.return_value = mock_result

        from app.services.knowledge_base import get_kb
        result = await get_kb(db=db, kb_id=kb.id, user_id=user_id)

        assert result is not None
        assert result.id == kb.id

    @pytest.mark.asyncio
    async def test_get_kb_not_found(self):
        """KB không tồn tại → raise NotFound."""
        db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        db.execute.return_value = mock_result

        from app.core.exceptions import NotFound
        from app.services.knowledge_base import get_kb
        with pytest.raises(NotFound):
            await get_kb(db=db, kb_id=uuid4(), user_id=uuid4())
```

### Pattern B: Pure Logic Test

Dùng cho `app/core/security.py`, validators, utils — modules không có side effects.

```python
"""
Unit tests cho security module.

Covers: password hashing, JWT token creation/decode
"""

import pytest
from datetime import timedelta

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)


class TestPasswordHashing:
    """Tests cho hash_password() và verify_password()."""

    def test_hash_and_verify_correct_password(self):
        """Hash password rồi verify → True."""
        hashed = hash_password("MyP@ssw0rd")
        assert verify_password("MyP@ssw0rd", hashed) is True

    def test_verify_wrong_password(self):
        """Verify sai password → False."""
        hashed = hash_password("MyP@ssw0rd")
        assert verify_password("WrongPass", hashed) is False

    def test_hash_produces_different_hashes(self):
        """Cùng password, 2 lần hash → 2 hash khác nhau (do salt)."""
        h1 = hash_password("SamePass")
        h2 = hash_password("SamePass")
        assert h1 != h2


class TestJWTTokens:
    """Tests cho create/decode JWT tokens."""

    def test_create_and_decode_access_token(self):
        """Tạo access token rồi decode → đúng payload."""
        token = create_access_token(data={"sub": "user@test.com"})
        payload = decode_token(token)
        assert payload["sub"] == "user@test.com"
        assert "exp" in payload

    def test_decode_expired_token_raises(self):
        """Token hết hạn → raise TokenExpired."""
        from app.core.exceptions import TokenExpired
        token = create_access_token(
            data={"sub": "test@test.com"},
            expires_delta=timedelta(seconds=-1),  # Đã hết hạn
        )
        with pytest.raises(TokenExpired):
            decode_token(token)

    def test_decode_invalid_token_raises(self):
        """Token sai format → raise InvalidCredentials."""
        from app.core.exceptions import InvalidCredentials
        with pytest.raises(InvalidCredentials):
            decode_token("not-a-valid-jwt-token")
```

### Pattern C: API Endpoint Test

Dùng cho `app/api/v1/*.py`. Sử dụng httpx AsyncClient + FastAPI dependency overrides.

```python
"""
Unit tests cho Auth API endpoints.

Covers: POST /register, POST /login, POST /refresh, GET /me
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.database import get_db
from app.core.dependencies import get_current_user


# === Fixtures ===

@pytest.fixture
def mock_db():
    """Mock AsyncSession cho dependency override."""
    db = AsyncMock()
    return db


@pytest.fixture
def mock_user():
    """Mock authenticated user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.display_name = "Test User"
    user.role = "user"
    user.status = "ACTIVE"
    return user


@pytest.fixture
async def client(mock_db):
    """HTTP client với mocked database."""
    app.dependency_overrides[get_db] = lambda: mock_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def auth_client(mock_db, mock_user):
    """HTTP client với mocked database VÀ authenticated user."""
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[get_current_user] = lambda: mock_user
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# === Test classes ===

class TestRegisterEndpoint:
    """Tests cho POST /api/v1/auth/register."""

    @pytest.mark.asyncio
    async def test_register_success(self, client):
        """Đăng ký thành công → 201 + tokens."""
        with patch("app.api.v1.auth.register_user", new_callable=AsyncMock) as mock_register:
            mock_register.return_value = {
                "access_token": "fake-access-token",
                "refresh_token": "fake-refresh-token",
                "token_type": "bearer",
            }

            resp = await client.post("/api/v1/auth/register", json={
                "email": "new@example.com",
                "password": "StrongP@ss123",
                "display_name": "New User",
            })

        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_register_duplicate_email(self, client):
        """Email đã tồn tại → 409."""
        with patch("app.api.v1.auth.register_user", new_callable=AsyncMock) as mock_register:
            from app.core.exceptions import EmailAlreadyExists
            mock_register.side_effect = EmailAlreadyExists()

            resp = await client.post("/api/v1/auth/register", json={
                "email": "exists@example.com",
                "password": "StrongP@ss123",
                "display_name": "Dup User",
            })

        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_register_invalid_body(self, client):
        """Thiếu required fields → 422."""
        resp = await client.post("/api/v1/auth/register", json={
            "email": "no-password@example.com",
            # Thiếu password
        })
        assert resp.status_code == 422


class TestMeEndpoint:
    """Tests cho GET /api/v1/auth/me."""

    @pytest.mark.asyncio
    async def test_me_authenticated(self, auth_client, mock_user):
        """Có auth token hợp lệ → 200 + user info."""
        resp = await auth_client.get("/api/v1/auth/me")
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == mock_user.email

    @pytest.mark.asyncio
    async def test_me_unauthenticated(self, client):
        """Không có auth token → 401."""
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 401
```

### Pattern D: Pydantic Schema Test

Dùng cho `app/schemas/*.py` — test validation logic.

```python
"""
Unit tests cho Pydantic schemas.

Covers: validation rules, default values, optional fields
"""

import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest, LoginRequest
from app.schemas.knowledge_base import KBCreateRequest, KBUpdateRequest


class TestRegisterRequest:
    """Tests cho RegisterRequest schema."""

    def test_valid_input(self):
        """Dữ liệu hợp lệ → tạo thành công."""
        req = RegisterRequest(
            email="user@example.com",
            password="StrongP@ss123",
            display_name="Test User",
        )
        assert req.email == "user@example.com"

    def test_invalid_email(self):
        """Email sai format → ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            RegisterRequest(
                email="not-an-email",
                password="StrongP@ss123",
                display_name="Test",
            )
        assert "email" in str(exc_info.value)

    def test_missing_required_field(self):
        """Thiếu field bắt buộc → ValidationError."""
        with pytest.raises(ValidationError):
            RegisterRequest(email="test@example.com")  # Thiếu password


class TestKBCreateRequest:
    """Tests cho KBCreateRequest schema."""

    def test_valid_minimal(self):
        """Chỉ name (required) → tạo với defaults."""
        req = KBCreateRequest(name="My KB")
        assert req.name == "My KB"
        # Kiểm tra default values
        assert req.visibility == "private"  # hoặc giá trị default khác

    def test_name_too_short(self):
        """Tên quá ngắn → ValidationError (nếu có min_length)."""
        # Tuỳ thuộc vào validation rules trong schema
        pass
```

### Pattern E: Exception Test

Dùng cho `app/core/exceptions.py`.

```python
"""
Unit tests cho exception hierarchy.

Covers: AppException, status codes, error format
"""

import pytest
from app.core.exceptions import (
    AppException,
    InvalidCredentials,
    TokenExpired,
    EmailAlreadyExists,
    Forbidden,
    NotFound,
    QuotaExceeded,
    FileTooLarge,
)


class TestAppException:
    """Tests cho AppException hierarchy."""

    def test_invalid_credentials_status_code(self):
        """InvalidCredentials → 401."""
        exc = InvalidCredentials()
        assert exc.status_code == 401

    def test_forbidden_status_code(self):
        """Forbidden → 403."""
        exc = Forbidden()
        assert exc.status_code == 403

    def test_not_found_status_code(self):
        """NotFound → 404."""
        exc = NotFound("KB not found")
        assert exc.status_code == 404

    def test_quota_exceeded_status_code(self):
        """QuotaExceeded → 429 hoặc 403."""
        exc = QuotaExceeded("Max KBs reached")
        assert exc.status_code in (429, 403)

    def test_exception_message(self):
        """Exception giữ message chính xác."""
        exc = NotFound("Knowledge base not found")
        assert "Knowledge base not found" in str(exc.message)

    def test_exception_with_details(self):
        """Exception có details dict."""
        exc = QuotaExceeded("Quota exceeded", details={"limit": 50, "current": 50})
        assert exc.details["limit"] == 50
```

### Pattern F: Quota Service Test

Dùng cho `app/services/quota.py` — test boundary conditions.

```python
"""
Unit tests cho Quota Service.

Covers: KB quota, document quota, storage quota, file size check
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4


class TestCheckKBQuota:
    """Tests cho check_kb_quota()."""

    @pytest.mark.asyncio
    async def test_within_quota(self):
        """User có ít KBs → không raise."""
        db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar.return_value = 5  # Có 5 KBs
        db.execute.return_value = mock_result

        from app.services.quota import check_kb_quota
        # Không raise exception = pass
        await check_kb_quota(db=db, user_id=uuid4())

    @pytest.mark.asyncio
    async def test_quota_exceeded(self):
        """User đã đạt limit → raise QuotaExceeded."""
        db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar.return_value = 50  # Đạt limit (giả sử max=50)
        db.execute.return_value = mock_result

        from app.core.exceptions import QuotaExceeded
        from app.services.quota import check_kb_quota

        with pytest.raises(QuotaExceeded):
            await check_kb_quota(db=db, user_id=uuid4())


class TestCheckFileSize:
    """Tests cho check_file_size()."""

    def test_file_within_limit(self):
        """File nhỏ hơn limit → không raise."""
        from app.services.quota import check_file_size
        # 10MB file, limit 200MB
        check_file_size(file_size=10 * 1024 * 1024)

    def test_file_too_large(self):
        """File lớn hơn limit → raise FileTooLarge."""
        from app.core.exceptions import FileTooLarge
        from app.services.quota import check_file_size

        with pytest.raises(FileTooLarge):
            check_file_size(file_size=500 * 1024 * 1024)  # 500MB > 200MB limit
```

### Pattern G: Document Service Test (File Upload)

Dùng khi test upload — cần mock UploadFile objects.

```python
"""
Unit tests cho Document Service.

Covers: upload_document, delete_document, restore_document
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from io import BytesIO


def make_upload_file(filename="test.pdf", content=b"fake-pdf-content", content_type="application/pdf"):
    """Factory cho mock UploadFile."""
    file = MagicMock()
    file.filename = filename
    file.content_type = content_type
    file.size = len(content)
    file.read = AsyncMock(return_value=content)
    file.seek = AsyncMock()
    file.close = AsyncMock()
    return file


class TestUploadDocument:
    """Tests cho upload_document()."""

    @pytest.mark.asyncio
    async def test_upload_success(self):
        """Upload file hợp lệ → tạo document record + upload MinIO."""
        db = AsyncMock()
        kb_id = uuid4()
        user_id = uuid4()
        file = make_upload_file()

        with patch("app.services.document.check_doc_quota", new_callable=AsyncMock), \
             patch("app.services.document.check_file_size") as mock_size, \
             patch("app.services.document.upload_file", new_callable=AsyncMock) as mock_minio, \
             patch("app.services.document.log_action", new_callable=AsyncMock):
            mock_minio.return_value = f"kbs/{kb_id}/test.pdf"

            # Mock DB operations
            mock_result = MagicMock()
            mock_result.scalar_one_or_none.return_value = None  # Không trùng file
            db.execute.return_value = mock_result

            from app.services.document import upload_document
            result = await upload_document(
                db=db, kb_id=kb_id, user_id=user_id, file=file,
            )

        assert result is not None
        db.add.assert_called_once()
        db.commit.assert_called_once()
        mock_minio.assert_called_once()

    @pytest.mark.asyncio
    async def test_upload_file_too_large(self):
        """File vượt size limit → raise FileTooLarge."""
        db = AsyncMock()
        file = make_upload_file(content=b"x" * (300 * 1024 * 1024))  # 300MB

        with patch("app.services.document.check_file_size") as mock_size:
            from app.core.exceptions import FileTooLarge
            mock_size.side_effect = FileTooLarge("File too large")

            from app.services.document import upload_document
            with pytest.raises(FileTooLarge):
                await upload_document(
                    db=db, kb_id=uuid4(), user_id=uuid4(), file=file,
                )


class TestDeleteDocument:
    """Tests cho delete_document() — soft delete."""

    @pytest.mark.asyncio
    async def test_soft_delete_success(self):
        """Xoá document → set status=SOFT_DELETED."""
        db = AsyncMock()
        doc_id = uuid4()
        user_id = uuid4()

        # Mock document exists
        mock_doc = MagicMock()
        mock_doc.id = doc_id
        mock_doc.status = "COMPLETED"
        mock_doc.kb = MagicMock(user_id=user_id)  # Owner match

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_doc
        db.execute.return_value = mock_result

        with patch("app.services.document.log_action", new_callable=AsyncMock):
            from app.services.document import delete_document
            await delete_document(db=db, doc_id=doc_id, user_id=user_id)

        assert mock_doc.status == "SOFT_DELETED"
        db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_not_found(self):
        """Document không tồn tại → raise NotFound."""
        db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        db.execute.return_value = mock_result

        from app.core.exceptions import NotFound
        from app.services.document import delete_document
        with pytest.raises(NotFound):
            await delete_document(db=db, doc_id=uuid4(), user_id=uuid4())
```

---

## Step 4: Quy Tắc Viết Test

### 4.1 PHẢI làm

- **Mỗi test class 1 function/concern** — `class TestCreateKB:`, `class TestDeleteDocument:`
- **Mock factories ở module level** — `def make_user(...)`, `def make_kb(...)`, `def make_upload_file(...)`
- **Tên test mô tả scenario** — `test_create_kb_quota_exceeded`, `test_get_kb_not_found`
- **Assert cụ thể** — `assert result.status == "COMPLETED"`, KHÔNG chỉ `assert result`
- **Verify mock calls khi quan trọng** — `db.commit.assert_called_once()`, `mock_audit.assert_called_once()`
- **Docstring tiếng Việt** — `"""Tạo KB thành công với dữ liệu hợp lệ."""`
- **Dùng patch() context manager** — `with patch("app.services.module.dependency"):` để scope rõ ràng
- **AsyncMock cho async functions** — `AsyncMock()` cho coroutines, `MagicMock()` cho sync
- **Test exception type + message** — `with pytest.raises(NotFound, match="not found")`

### 4.2 KHÔNG được làm

- **KHÔNG dùng real database** trong unit tests — dùng AsyncMock cho session
- **KHÔNG gọi real MinIO/Redis/Milvus** — mock tất cả external services
- **KHÔNG dùng pytest-mock** (monkeypatch) — dùng unittest.mock
- **KHÔNG test private methods** (dấu `_`) — test qua public interface
- **KHÔNG hardcode test data phức tạp** — dùng factory functions
- **KHÔNG dùng `time.sleep()`** — mock time nếu cần
- **KHÔNG test logging output** — chỉ test behavior
- **KHÔNG tạo test cho `__init__.py`**, auto-generated code (migrations)
- **KHÔNG dùng `@pytest.fixture(autouse=True)`** trừ khi trong conftest.py
- **KHÔNG sửa source code** — skill này chỉ viết test
- **KHÔNG import trực tiếp từ conftest** — fixtures inject tự động bởi pytest

### 4.3 Async conventions

```python
# ĐÚNG — async test method
@pytest.mark.asyncio
async def test_create_kb_success(self):
    db = AsyncMock()
    result = await create_kb(db=db, user_id=uuid4(), data=data)
    assert result is not None

# ĐÚNG — mock async dependency
mock_service.create_kb = AsyncMock(return_value=mock_kb)

# ĐÚNG — mock async DB methods
db.execute = AsyncMock(return_value=mock_result)
db.commit = AsyncMock()
db.add = MagicMock()  # add() is sync in SQLAlchemy

# SAI — quên await
result = create_kb(db=db, ...)  # THIẾU await!

# SAI — dùng MagicMock cho async function
mock_service.create_kb = MagicMock(return_value=mock_kb)  # Phải dùng AsyncMock!
```

### 4.4 Assertion patterns

```python
# Status codes (API tests)
assert resp.status_code == 200
assert resp.status_code == 201
assert resp.status_code == 401
assert resp.status_code == 404
assert resp.status_code == 422

# Response body
data = resp.json()
assert data["email"] == "test@example.com"
assert "access_token" in data
assert len(data["items"]) == 3

# None checks
assert result is not None
assert result is None

# Exception testing
with pytest.raises(NotFound):
    await get_kb(db=db, kb_id=uuid4(), user_id=uuid4())

with pytest.raises(QuotaExceeded, match="KB quota"):
    await check_kb_quota(db=db, user_id=user_id)

# Mock verification
db.commit.assert_called_once()
db.add.assert_called_once()
mock_minio.upload_file.assert_called_once_with(expected_args)
mock_audit.assert_not_called()

# Boolean
assert verify_password("correct", hashed) is True
assert verify_password("wrong", hashed) is False

# Collection checks
assert len(result.items) == 5
assert result.total == 10
assert kb.id in [item.id for item in result.items]
```

### 4.5 FastAPI dependency override pattern

```python
# ĐÚNG — override trong fixture, clear sau test
@pytest.fixture
async def client(mock_db, mock_user):
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[get_current_user] = lambda: mock_user
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()  # QUAN TRỌNG: cleanup

# ĐÚNG — override từng test khi cần behavior khác
@pytest.mark.asyncio
async def test_admin_only_endpoint(self, client, mock_db):
    admin_user = make_user(role="admin")
    app.dependency_overrides[get_current_user] = lambda: admin_user
    resp = await client.get("/api/v1/admin/users")
    assert resp.status_code == 200
```

---

## Step 5: Fixtures Có Sẵn

### Root conftest (`tests/conftest.py`)

| Fixture | Scope | Dùng cho |
|---------|-------|----------|
| `event_loop` | session | Async test infrastructure |

### Unit conftest (tạo nếu chưa có: `tests/unit/conftest.py`)

Fixtures nên có:

```python
"""Shared fixtures cho unit tests."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.database import get_db
from app.core.dependencies import get_current_user


@pytest.fixture
def mock_db():
    """Mock AsyncSession."""
    db = AsyncMock()
    db.add = MagicMock()
    return db


@pytest.fixture
def mock_user():
    """Mock authenticated user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.display_name = "Test User"
    user.role = "user"
    user.status = "ACTIVE"
    return user


@pytest.fixture
def mock_admin():
    """Mock admin user."""
    admin = MagicMock()
    admin.id = uuid4()
    admin.email = "admin@example.com"
    admin.display_name = "Admin"
    admin.role = "admin"
    admin.status = "ACTIVE"
    return admin


@pytest.fixture
async def client(mock_db):
    """Unauthenticated HTTP client."""
    app.dependency_overrides[get_db] = lambda: mock_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def auth_client(mock_db, mock_user):
    """Authenticated HTTP client (regular user)."""
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[get_current_user] = lambda: mock_user
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def admin_client(mock_db, mock_admin):
    """Authenticated HTTP client (admin user)."""
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[get_current_user] = lambda: mock_admin
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
```

---

## Step 6: Coverage Scan — Tìm Functions Chưa Có Test

Khi user yêu cầu "scan coverage" hoặc "tìm function chưa test":

### 6.1 Lấy danh sách functions từ source

Đọc tất cả `*.py` files trong target module, trích xuất:
- `def {name}(` và `async def {name}(` — bỏ qua `_private` methods
- Class methods: `{ClassName}.{method_name}`

### 6.2 Lấy danh sách functions đã test

Đọc test files tương ứng, tìm:
- Test class names: `class Test{FunctionName}:` → function `{function_name}` đã có test
- Test method names: `test_{function}_*` → function `{function}` đã có test
- Grep: nếu function name xuất hiện trong `await svc.{name}(` hoặc assertion

### 6.3 Report coverage gaps

```
Coverage Scan: app/services/knowledge_base.py
---
Functions: 6
Tested: 4
Untested: 2

Covered:
  [x] create_kb          — TestCreateKB (4 tests)
  [x] get_kb             — TestGetKB (3 tests)
  [x] update_kb          — TestUpdateKB (4 tests)
  [x] delete_kb          — TestDeleteKB (3 tests)

Gaps:
  [ ] list_kbs           — 0 tests (Priority: HIGH — business logic với visibility filtering)
  [ ] get_doc_count      — 0 tests (Priority: LOW — simple query)

Generate tests for gaps? (Y/n)
```

---

## Step 7: Domain-Specific Test Scenarios

### 7.1 Auth scenarios

| Scenario | Input | Expected |
|----------|-------|----------|
| Đăng ký thành công | Valid email + password | 201 + tokens |
| Email đã tồn tại | Duplicate email | 409 ConflictError |
| Password yếu | Short password (nếu có validation) | 422 ValidationError |
| Login thành công | Correct credentials | 200 + tokens |
| Login sai password | Wrong password | 401 InvalidCredentials |
| Login email không tồn tại | Unknown email | 401 InvalidCredentials |
| Refresh token hợp lệ | Valid refresh token | 200 + new tokens |
| Refresh token hết hạn | Expired token | 401 TokenExpired |
| GET /me có token | Valid Bearer token | 200 + user info |
| GET /me không token | No Authorization header | 401 |

### 7.2 Knowledge Base scenarios

| Scenario | Input | Expected |
|----------|-------|----------|
| Tạo KB thành công | Valid name + description | KB created |
| Tạo KB vượt quota | User đã có max KBs | QuotaExceeded |
| List KBs (owner) | User có 3 KBs | Trả về 3 KBs |
| List KBs (public) | Có KBs public của user khác | Bao gồm public KBs |
| Get KB (owner) | Owner request | Trả về KB details |
| Get KB (not owner, private) | Non-owner request private KB | Forbidden |
| Get KB (not owner, public) | Non-owner request public KB | Trả về KB |
| Update KB (owner) | Valid update data | KB updated |
| Update KB (not owner) | Non-owner request | Forbidden |
| Delete KB | Owner request | Soft delete, cascade docs |
| Delete KB không tồn tại | Invalid KB ID | NotFound |

### 7.3 Document scenarios

| Scenario | Input | Expected |
|----------|-------|----------|
| Upload thành công | Valid PDF file | Document created + MinIO upload |
| Upload file quá lớn | >200MB file | FileTooLarge |
| Upload vượt doc quota | KB đã có max docs | QuotaExceeded |
| Upload vượt storage quota | User đã dùng hết storage | QuotaExceeded |
| Upload duplicate (skip) | Same filename, strategy=skip | Bỏ qua, trả về existing |
| Upload duplicate (rename) | Same filename, strategy=rename | Tạo với tên mới |
| Upload duplicate (replace) | Same filename, strategy=replace | Thay thế file cũ |
| Delete document | Owner request | Soft delete |
| Delete document (not owner) | Non-owner | Forbidden |
| List trash | Owner request | Trả về deleted docs |
| Restore from trash | Valid doc ID | Restore status |

### 7.4 Quota boundary tests

| Scenario | Limit | Current | Action | Expected |
|----------|-------|---------|--------|----------|
| KB quota: at limit | 50 | 50 | Create KB | QuotaExceeded |
| KB quota: one below | 50 | 49 | Create KB | Success |
| Doc quota: at limit | 10000 | 10000 | Upload | QuotaExceeded |
| Storage: at limit | 100GB | 100GB | Upload 1MB | QuotaExceeded |
| File size: at limit | 200MB | N/A | Upload 200MB | Success |
| File size: over limit | 200MB | N/A | Upload 201MB | FileTooLarge |

### 7.5 Audit logging verification

Mọi mutation operation PHẢI test rằng `log_action` được gọi:

```python
# Verify audit log được gọi đúng
mock_audit.assert_called_once_with(
    db=db,
    actor_id=user_id,
    action="CREATE",
    resource_type="knowledge_base",
    resource_id=ANY,
    details=ANY,
)
```

---

## Step 8: Chạy và Validate Tests

### 8.1 Chạy tests

```bash
# Chạy test cụ thể
python -m pytest tests/unit/services/test_knowledge_base.py -v --tb=short

# Chạy 1 test class
python -m pytest tests/unit/services/test_knowledge_base.py::TestCreateKB -v

# Chạy toàn bộ unit tests
python -m pytest tests/unit/ -v --tb=short

# Chạy với coverage
python -m pytest tests/unit/ -v --cov=app --cov-report=term-missing

# Chạy chỉ tests chứa keyword
python -m pytest tests/unit/ -v -k "quota"
```

### 8.2 Fix failures

Khi test fail:

1. **ImportError** → Kiểm tra import paths, đảm bảo `app/` accessible
2. **AttributeError trên mock** → Mock thiếu attribute, thêm vào factory function
3. **AssertionError** → Đọc lại source code, verify expected behavior
4. **TypeError: object X can't be used in 'await'** → Dùng `AsyncMock` thay vì `MagicMock`
5. **RuntimeError: Event loop closed** → Kiểm tra `asyncio_mode = "auto"` trong pyproject.toml
6. **Dependency override không hoạt động** → Đảm bảo `app.dependency_overrides.clear()` sau mỗi test

### 8.3 Phân biệt test bug vs code bug

- **Test bug**: Import sai, mock thiếu, assertion sai → fix silently
- **Code bug**: Logic sai, edge case không handle → BÁO CHO USER, ghi rõ file:line

---

## Step 9: Output Summary

Sau khi viết tests xong:

```
Unit Test Generation Complete
---
Module: app/services/knowledge_base.py
Test file: tests/unit/services/test_knowledge_base.py

Test classes: 6
Test cases: 22
Status: All passing / {n} failures

Files created/modified:
  tests/unit/services/test_knowledge_base.py — 22 tests (6 classes)
  tests/unit/conftest.py — Added mock_user, mock_db fixtures

Coverage:
  Functions tested: 6/6
  Remaining gaps: None

Code bugs found:
  - {file}:{line} — {mô tả bug} (nếu có)
```

---

## Lưu Ý Quan Trọng

1. **ĐỌC SOURCE TRƯỚC KHI VIẾT TEST** — Không bao giờ viết test mà không đọc implementation
2. **MATCH EXISTING STYLE** — Nếu test file đã tồn tại, match style chính xác
3. **KHÔNG OVER-MOCK** — Nếu module là pure logic (security.py), load thật, không mock
4. **KHÔNG SỬA SOURCE CODE** — Skill này chỉ viết test. Nếu phát hiện bug → report, không fix
5. **FACTORY FUNCTIONS > INLINE DATA** — Dùng `make_user()`, `make_kb()`, không inline MagicMock trong mỗi test
6. **MOCKING BOUNDARY** — Chỉ mock ở ranh giới: Services mock DB session + external services, API tests mock services
7. **GIỮ TEST FILE NHỎ** — Nếu > 300 dòng, tách thành multiple test files
8. **KIỂM TRA CONFTEST TRƯỚC** — Đọc conftest.py trước khi tạo fixture mới, tránh duplicate
9. **DEPENDENCY OVERRIDES PHẢI CLEAR** — Luôn `app.dependency_overrides.clear()` sau mỗi test/fixture
10. **ASYNCMOCK CHO ASYNC, MAGICMOCK CHO SYNC** — Quy tắc bất biến

## Keywords
unit test, pytest, tạo test, viết test, test module, test service, test endpoint,
test coverage, mock, fixture, test suite, kiểm tra, test function
