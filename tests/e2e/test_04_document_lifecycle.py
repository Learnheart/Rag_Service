"""E2E Document Lifecycle — Upload → List → Get → Delete → Trash → Restore → Archive.

Journeys:
  1. Upload file → Verify trong list → Get chi tiết
  2. Delete → Xác nhận trong trash → Restore
  3. Archive → Restore archive
  4. Upload nhiều files, conflict handling
  5. Authorization: user khác không truy cập được
"""

import io
import uuid

import pytest
from httpx import AsyncClient

from tests.e2e.conftest import make_test_file


@pytest.mark.e2e
class TestDocumentUpload:
    """Journey: Upload document vào KB."""

    async def test_upload_single_txt_file(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """Upload 1 file .txt → 201 + document trong response."""
        kb_id = kb_of_user_a["id"]
        file_tuple = make_test_file("hello.txt", "Nội dung file test")
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
            files={"files": file_tuple},
            data={"conflict_strategy": "skip"},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert len(data["uploaded"]) == 1
        doc = data["uploaded"][0]
        assert doc["filename"] == "hello.txt"
        assert doc["file_type"] == "txt"
        assert doc["status"] == "PENDING"
        assert doc["kb_id"] == kb_id

    async def test_upload_multiple_files(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """Upload 3 files cùng lúc → 201 + 3 documents."""
        kb_id = kb_of_user_a["id"]
        files = [
            ("files", ("file1.txt", io.BytesIO(b"Content 1"), "text/plain")),
            ("files", ("file2.md", io.BytesIO(b"# Markdown"), "text/markdown")),
            ("files", ("file3.csv", io.BytesIO(b"a,b,c\n1,2,3"), "text/csv")),
        ]
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
            files=files,
            data={"conflict_strategy": "skip"},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert len(data["uploaded"]) == 3

    async def test_upload_duplicate_file_skip_strategy(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """Upload file trùng tên + strategy=skip → conflict."""
        kb_id = kb_of_user_a["id"]

        # Upload lần 1
        file1 = make_test_file("dup.txt", "Lần 1")
        resp1 = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
            files={"files": file1},
            data={"conflict_strategy": "skip"},
            headers=auth_headers,
        )
        assert resp1.status_code == 201
        assert len(resp1.json()["uploaded"]) == 1

        # Upload lần 2 cùng tên → skip
        file2 = make_test_file("dup.txt", "Lần 2")
        resp2 = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
            files={"files": file2},
            data={"conflict_strategy": "skip"},
            headers=auth_headers,
        )
        assert resp2.status_code == 201
        data2 = resp2.json()
        # Phải có conflict (skip)
        assert len(data2["conflicts"]) >= 1 or len(data2["uploaded"]) == 0


@pytest.mark.e2e
class TestDocumentList:
    """Journey: List documents trong KB."""

    async def test_list_documents_empty_kb(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """KB mới → list documents → empty."""
        kb_id = kb_of_user_a["id"]
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0

    async def test_list_documents_after_upload(self, client: AsyncClient, uploaded_doc):
        """Upload → list → có document."""
        doc, kb_data, headers = uploaded_doc
        kb_id = kb_data["id"]
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        doc_ids = [d["id"] for d in data["items"]]
        assert doc["id"] in doc_ids


@pytest.mark.e2e
class TestDocumentGetAndDelete:
    """Journey: Get chi tiết + Delete document."""

    async def test_get_document_by_id(self, client: AsyncClient, uploaded_doc):
        """GET /documents/{id} → 200 + chi tiết chính xác."""
        doc, _, headers = uploaded_doc
        resp = await client.get(
            f"/api/v1/documents/{doc['id']}",
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == doc["id"]
        assert data["filename"] == doc["filename"]

    async def test_delete_document(self, client: AsyncClient, uploaded_doc):
        """DELETE /documents/{id} → 204."""
        doc, _, headers = uploaded_doc
        resp = await client.delete(
            f"/api/v1/documents/{doc['id']}",
            headers=headers,
        )
        assert resp.status_code == 204

    async def test_get_nonexistent_document(self, client: AsyncClient, auth_headers):
        """GET document không tồn tại → 404."""
        resp = await client.get(
            "/api/v1/documents/nonexistent_doc_id",
            headers=auth_headers,
        )
        assert resp.status_code == 404


@pytest.mark.e2e
class TestDocumentTrashRestore:
    """Journey: Delete → Trash → Restore."""

    async def test_deleted_doc_appears_in_trash(self, client: AsyncClient, uploaded_doc):
        """Delete doc → list trash → doc xuất hiện."""
        doc, kb_data, headers = uploaded_doc
        kb_id = kb_data["id"]

        # Delete
        del_resp = await client.delete(f"/api/v1/documents/{doc['id']}", headers=headers)
        assert del_resp.status_code == 204

        # List trash
        trash_resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/trash",
            headers=headers,
        )
        assert trash_resp.status_code == 200
        trash_data = trash_resp.json()
        trash_ids = [d["id"] for d in trash_data["items"]]
        assert doc["id"] in trash_ids

    async def test_restore_from_trash(self, client: AsyncClient, uploaded_doc):
        """Delete → Restore → doc hoạt động lại."""
        doc, kb_data, headers = uploaded_doc
        kb_id = kb_data["id"]

        # Delete
        await client.delete(f"/api/v1/documents/{doc['id']}", headers=headers)

        # Restore
        restore_resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/trash/restore",
            json=[doc["id"]],
            headers=headers,
        )
        assert restore_resp.status_code == 200
        restored = restore_resp.json()["restored"]
        assert len(restored) >= 1
        assert restored[0]["id"] == doc["id"]

        # Verify doc accessible again
        get_resp = await client.get(f"/api/v1/documents/{doc['id']}", headers=headers)
        assert get_resp.status_code == 200


@pytest.mark.e2e
class TestDocumentArchive:
    """Journey: Archive → Restore Archive.

    Lưu ý: Archive yêu cầu doc status COMPLETED/PARTIAL_FAILED.
    Khi Celery worker không chạy, doc ở trạng thái PENDING → archive sẽ 404.
    Test kiểm tra cả 2 trường hợp.
    """

    async def test_archive_pending_doc_returns_404(self, client: AsyncClient, uploaded_doc):
        """Archive doc PENDING → 404 (chỉ COMPLETED/PARTIAL_FAILED mới archive được)."""
        doc, _, headers = uploaded_doc
        # Doc mới upload ở status PENDING (Celery chưa xử lý)
        resp = await client.post(
            f"/api/v1/documents/{doc['id']}/archive",
            headers=headers,
        )
        # Expected: 404 vì document chưa COMPLETED
        assert resp.status_code == 404

    async def test_archive_nonexistent_doc(self, client: AsyncClient, auth_headers):
        """Archive doc không tồn tại → 404."""
        resp = await client.post(
            "/api/v1/documents/nonexistent_doc_id/archive",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    async def test_restore_archive_nonexistent(self, client: AsyncClient, auth_headers):
        """Restore-archive doc không tồn tại → 404."""
        resp = await client.post(
            "/api/v1/documents/nonexistent_doc_id/restore-archive",
            headers=auth_headers,
        )
        assert resp.status_code == 404


@pytest.mark.e2e
class TestDocumentAuthorization:
    """Authorization: user B không truy cập document của user A."""

    async def test_user_b_cannot_get_doc_of_user_a(
        self, client: AsyncClient, uploaded_doc, user_b
    ):
        """User B → GET doc của A → 403/404."""
        doc, _, _ = uploaded_doc
        _, _, headers_b = user_b
        resp = await client.get(
            f"/api/v1/documents/{doc['id']}",
            headers=headers_b,
        )
        assert resp.status_code in (403, 404)

    async def test_user_b_cannot_delete_doc_of_user_a(
        self, client: AsyncClient, uploaded_doc, user_b
    ):
        """User B → DELETE doc của A → 403/404."""
        doc, _, _ = uploaded_doc
        _, _, headers_b = user_b
        resp = await client.delete(
            f"/api/v1/documents/{doc['id']}",
            headers=headers_b,
        )
        assert resp.status_code in (403, 404)

    async def test_user_b_cannot_upload_to_kb_of_user_a(
        self, client: AsyncClient, kb_of_user_a, user_b
    ):
        """User B → upload vào KB của A → 403/404."""
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]
        file_tuple = make_test_file("hacked.txt", "malicious content")
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
            files={"files": file_tuple},
            data={"conflict_strategy": "skip"},
            headers=headers_b,
        )
        assert resp.status_code in (403, 404)
