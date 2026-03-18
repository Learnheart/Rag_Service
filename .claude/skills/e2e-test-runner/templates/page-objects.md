# API Client Helpers — Templates cho RAG Service E2E Testing

Thay vì Page Objects (dùng cho browser testing), dự án này sử dụng API Client Helpers
để đóng gói logic gọi API, giúp tests gọn gàng và dễ bảo trì.

---

## BaseAPIClient

```python
# tests/e2e/helpers/api_client.py
"""
API Client Helpers cho E2E testing.
Đóng gói logic gọi API, xử lý auth token, và error handling.
"""
import io
import uuid
from typing import Any, Optional

import httpx


class BaseAPIClient:
    """Base class cho tất cả API clients. Quản lý httpx client và auth."""

    def __init__(self, client: httpx.AsyncClient, headers: Optional[dict] = None):
        self.client = client
        self.headers = headers or {}

    def with_auth(self, token: str) -> "BaseAPIClient":
        """Trả về client mới với auth token."""
        new_headers = {**self.headers, "Authorization": f"Bearer {token}"}
        return self.__class__(self.client, new_headers)

    async def _request(
        self,
        method: str,
        url: str,
        *,
        json: Any = None,
        data: Any = None,
        files: Any = None,
        params: Any = None,
        expected_status: Optional[int] = None,
    ) -> httpx.Response:
        """Gửi request với headers mặc định."""
        # Không gửi headers khi có files (httpx tự set Content-Type cho multipart)
        headers = self.headers if not files else {
            k: v for k, v in self.headers.items()
            if k.lower() != "content-type"
        }
        resp = await self.client.request(
            method, url,
            headers=headers,
            json=json,
            data=data,
            files=files,
            params=params,
        )
        if expected_status is not None:
            assert resp.status_code == expected_status, (
                f"{method} {url} → {resp.status_code} (expected {expected_status})\n"
                f"Response: {resp.text}"
            )
        return resp
```

---

## AuthClient

```python
class AuthClient(BaseAPIClient):
    """Client cho Auth API endpoints."""

    PREFIX = "/api/v1/auth"

    async def register(
        self,
        email: Optional[str] = None,
        password: str = "E2eTestP@ss123!",
        display_name: Optional[str] = None,
    ) -> dict:
        """Đăng ký user mới. Trả về token response."""
        unique = uuid.uuid4().hex[:8]
        data = {
            "email": email or f"e2e-{unique}@test.com",
            "password": password,
            "display_name": display_name or f"E2E User {unique}",
        }
        resp = await self._request(
            "POST", f"{self.PREFIX}/register",
            json=data, expected_status=201,
        )
        result = resp.json()
        result["_email"] = data["email"]
        result["_password"] = data["password"]
        return result

    async def login(self, email: str, password: str) -> dict:
        """Đăng nhập. Trả về token response."""
        resp = await self._request(
            "POST", f"{self.PREFIX}/login",
            json={"email": email, "password": password},
            expected_status=200,
        )
        return resp.json()

    async def refresh(self, refresh_token: str) -> dict:
        """Refresh access token."""
        resp = await self._request(
            "POST", f"{self.PREFIX}/refresh",
            json={"refresh_token": refresh_token},
            expected_status=200,
        )
        return resp.json()

    async def get_me(self) -> dict:
        """Lấy thông tin user hiện tại."""
        resp = await self._request(
            "GET", f"{self.PREFIX}/me", expected_status=200,
        )
        return resp.json()

    async def register_and_get_headers(self, prefix: str = "e2e") -> tuple[dict, dict]:
        """Đăng ký user mới, trả về (user_data, auth_headers)."""
        tokens = await self.register()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        return tokens, headers
```

---

## KnowledgeBaseClient

```python
class KnowledgeBaseClient(BaseAPIClient):
    """Client cho Knowledge Base API endpoints."""

    PREFIX = "/api/v1/knowledge-bases"

    async def create(
        self,
        name: Optional[str] = None,
        description: str = "E2E test knowledge base",
    ) -> dict:
        """Tạo Knowledge Base mới."""
        data = {
            "name": name or f"E2E KB {uuid.uuid4().hex[:6]}",
            "description": description,
        }
        resp = await self._request(
            "POST", self.PREFIX, json=data, expected_status=201,
        )
        return resp.json()

    async def get(self, kb_id: str) -> dict:
        """Lấy chi tiết KB."""
        resp = await self._request(
            "GET", f"{self.PREFIX}/{kb_id}", expected_status=200,
        )
        return resp.json()

    async def list(self, page: int = 1, per_page: int = 20) -> dict:
        """Liệt kê KBs."""
        resp = await self._request(
            "GET", self.PREFIX,
            params={"page": page, "per_page": per_page},
            expected_status=200,
        )
        return resp.json()

    async def update(self, kb_id: str, **kwargs) -> dict:
        """Cập nhật KB."""
        resp = await self._request(
            "PUT", f"{self.PREFIX}/{kb_id}", json=kwargs, expected_status=200,
        )
        return resp.json()

    async def delete(self, kb_id: str) -> None:
        """Xóa KB."""
        await self._request(
            "DELETE", f"{self.PREFIX}/{kb_id}",
        )

    async def share(self, kb_id: str, user_id: str, role: str = "viewer") -> dict:
        """Chia sẻ KB cho user khác. (Tương lai)"""
        resp = await self._request(
            "POST", f"{self.PREFIX}/{kb_id}/permissions",
            json={"user_id": user_id, "role": role},
        )
        return resp.json()
```

---

## DocumentClient

```python
class DocumentClient(BaseAPIClient):
    """Client cho Document API endpoints."""

    def _prefix(self, kb_id: str) -> str:
        return f"/api/v1/knowledge-bases/{kb_id}/documents"

    async def upload(
        self,
        kb_id: str,
        filename: str = "test-doc.txt",
        content: bytes = b"Test document content for E2E testing.",
        content_type: str = "text/plain",
    ) -> dict:
        """Upload document vào KB."""
        files = {"file": (filename, io.BytesIO(content), content_type)}
        resp = await self._request(
            "POST", self._prefix(kb_id), files=files,
        )
        assert resp.status_code in (200, 201), (
            f"Upload failed: {resp.status_code} - {resp.text}"
        )
        return resp.json()

    async def list(self, kb_id: str, page: int = 1, per_page: int = 20) -> dict:
        """Liệt kê documents trong KB."""
        resp = await self._request(
            "GET", self._prefix(kb_id),
            params={"page": page, "per_page": per_page},
            expected_status=200,
        )
        return resp.json()

    async def get(self, kb_id: str, doc_id: str) -> dict:
        """Lấy chi tiết document."""
        resp = await self._request(
            "GET", f"{self._prefix(kb_id)}/{doc_id}",
            expected_status=200,
        )
        return resp.json()

    async def delete(self, kb_id: str, doc_id: str) -> None:
        """Xóa document (soft delete / trash)."""
        await self._request(
            "DELETE", f"{self._prefix(kb_id)}/{doc_id}",
        )

    async def restore(self, kb_id: str, doc_id: str) -> dict:
        """Khôi phục document từ trash. (Tương lai)"""
        resp = await self._request(
            "POST", f"{self._prefix(kb_id)}/{doc_id}/restore",
        )
        return resp.json()
```

---

## QueryClient (tương lai)

```python
class QueryClient(BaseAPIClient):
    """Client cho Query/Search API endpoints. (Tương lai — khi có query endpoint)"""

    async def search(
        self,
        kb_id: str,
        query: str,
        top_k: int = 5,
        search_type: str = "hybrid",
    ) -> dict:
        """Tìm kiếm trong KB."""
        resp = await self._request(
            "POST", f"/api/v1/knowledge-bases/{kb_id}/query",
            json={"query": query, "top_k": top_k, "search_type": search_type},
            expected_status=200,
        )
        return resp.json()

    async def generate(
        self,
        kb_id: str,
        query: str,
        top_k: int = 5,
    ) -> dict:
        """RAG generation — tìm kiếm + sinh câu trả lời. (Tương lai)"""
        resp = await self._request(
            "POST", f"/api/v1/knowledge-bases/{kb_id}/generate",
            json={"query": query, "top_k": top_k},
            expected_status=200,
        )
        return resp.json()
```

---

## PipelineClient (tương lai)

```python
class PipelineClient(BaseAPIClient):
    """Client cho Pipeline configuration API. (Tương lai)"""

    async def get_config(self, kb_id: str) -> dict:
        """Lấy cấu hình pipeline của KB."""
        resp = await self._request(
            "GET", f"/api/v1/knowledge-bases/{kb_id}/pipeline",
            expected_status=200,
        )
        return resp.json()

    async def update_config(
        self,
        kb_id: str,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        embedding_model: str = "text-embedding-3-small",
    ) -> dict:
        """Cập nhật cấu hình pipeline."""
        resp = await self._request(
            "PUT", f"/api/v1/knowledge-bases/{kb_id}/pipeline",
            json={
                "chunk_size": chunk_size,
                "chunk_overlap": chunk_overlap,
                "embedding_model": embedding_model,
            },
            expected_status=200,
        )
        return resp.json()
```

---

## Test Data Builders

```python
# tests/e2e/helpers/data_builders.py
"""Builders tạo test data với giá trị mặc định hợp lệ."""
import io
import uuid
from typing import Optional


def build_user(
    email: Optional[str] = None,
    password: str = "E2eTestP@ss123!",
    display_name: Optional[str] = None,
) -> dict:
    """Tạo user data cho registration."""
    unique = uuid.uuid4().hex[:8]
    return {
        "email": email or f"e2e-{unique}@test.com",
        "password": password,
        "display_name": display_name or f"E2E User {unique}",
    }


def build_kb(
    name: Optional[str] = None,
    description: str = "Knowledge base tạo bởi E2E test",
) -> dict:
    """Tạo knowledge base data."""
    unique = uuid.uuid4().hex[:6]
    return {
        "name": name or f"E2E KB {unique}",
        "description": description,
    }


def build_upload_file(
    filename: str = "test-document.txt",
    content: Optional[str] = None,
    content_type: str = "text/plain",
) -> tuple[str, io.BytesIO, str]:
    """Tạo file tuple cho upload. Trả về (filename, file_obj, content_type)."""
    text = content or f"Nội dung test document {uuid.uuid4().hex[:6]}. Tạo bởi E2E test."
    return (filename, io.BytesIO(text.encode("utf-8")), content_type)


def build_pdf_file(filename: str = "test-document.pdf") -> tuple[str, io.BytesIO, str]:
    """Tạo file PDF giả cho upload test."""
    # PDF header tối thiểu
    pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    return (filename, io.BytesIO(pdf_content), "application/pdf")


def build_large_text_file(
    filename: str = "large-document.txt",
    size_kb: int = 100,
) -> tuple[str, io.BytesIO, str]:
    """Tạo file text lớn cho stress test."""
    line = "Đây là dòng text dùng cho E2E stress testing. " * 10 + "\n"
    target_bytes = size_kb * 1024
    content = line * (target_bytes // len(line.encode("utf-8")) + 1)
    return (filename, io.BytesIO(content.encode("utf-8")[:target_bytes]), "text/plain")
```

---

## Wait Utilities

```python
# tests/e2e/helpers/wait_utils.py
"""Utilities cho việc chờ async operations."""
import asyncio
from typing import Any, Callable, Optional

import httpx


async def wait_for_healthy(
    client: httpx.AsyncClient,
    url: str = "/health",
    timeout: int = 60,
    interval: int = 2,
) -> bool:
    """Chờ API server sẵn sàng."""
    for _ in range(timeout // interval):
        try:
            resp = await client.get(url)
            if resp.status_code == 200:
                return True
        except httpx.ConnectError:
            pass
        await asyncio.sleep(interval)
    return False


async def poll_until(
    check_fn: Callable[[], Any],
    condition_fn: Callable[[Any], bool],
    timeout: int = 120,
    interval: int = 2,
    error_msg: str = "Poll timeout",
) -> Any:
    """
    Poll cho đến khi điều kiện thỏa mãn.

    Args:
        check_fn: Async function gọi mỗi lần poll
        condition_fn: Function kiểm tra kết quả — trả True khi xong
        timeout: Timeout tính bằng giây
        interval: Khoảng cách giữa các lần poll (giây)
        error_msg: Message khi timeout
    """
    for _ in range(timeout // interval):
        result = await check_fn()
        if condition_fn(result):
            return result
        await asyncio.sleep(interval)
    raise TimeoutError(f"{error_msg} (sau {timeout} giây)")


async def wait_for_document_status(
    client: httpx.AsyncClient,
    headers: dict,
    kb_id: str,
    doc_id: str,
    target_status: str = "processed",
    timeout: int = 120,
) -> dict:
    """Chờ document đạt trạng thái mong muốn."""
    async def check():
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=headers,
        )
        return resp.json()

    def is_done(doc):
        status = doc.get("status", "")
        if status == "failed":
            raise AssertionError(f"Document processing thất bại: {doc}")
        return status == target_status

    return await poll_until(
        check, is_done,
        timeout=timeout,
        error_msg=f"Document {doc_id} không đạt status '{target_status}'",
    )
```

---

## Cách sử dụng trong tests

```python
# tests/e2e/test_with_helpers.py
"""Ví dụ sử dụng API Client Helpers trong tests."""
import pytest
from helpers.api_client import AuthClient, KnowledgeBaseClient, DocumentClient
from helpers.data_builders import build_user, build_kb, build_upload_file


@pytest.fixture
async def auth_client(api_client):
    return AuthClient(api_client)


@pytest.fixture
async def kb_client(api_client, auth_headers):
    return KnowledgeBaseClient(api_client, auth_headers)


@pytest.fixture
async def doc_client(api_client, auth_headers):
    return DocumentClient(api_client, auth_headers)


@pytest.mark.e2e
class TestWithHelpers:

    async def test_complete_flow(self, auth_client, kb_client, doc_client):
        # Register
        tokens = await auth_client.register()
        auth_kb = KnowledgeBaseClient(
            kb_client.client,
            {"Authorization": f"Bearer {tokens['access_token']}"},
        )

        # Tạo KB
        kb = await auth_kb.create(name="Helper Test KB")

        # Upload document
        auth_doc = DocumentClient(
            doc_client.client,
            {"Authorization": f"Bearer {tokens['access_token']}"},
        )
        doc = await auth_doc.upload(kb["id"], filename="test.txt")

        # Verify
        docs = await auth_doc.list(kb["id"])
        assert any(d["id"] == doc["id"] for d in docs["items"])

        # Cleanup
        await auth_kb.delete(kb["id"])
```
