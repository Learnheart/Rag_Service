import io
import pytest


def _make_file(name: str = "test.pdf", content: bytes = b"fake pdf content"):
    return ("files", (name, io.BytesIO(content), "application/pdf"))


# === Upload ===

@pytest.mark.asyncio
async def test_upload_document_success(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("report.pdf", b"x" * 100)],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert len(data["uploaded"]) == 1
    assert data["uploaded"][0]["filename"] == "report.pdf"
    assert data["uploaded"][0]["file_type"] == "pdf"
    assert data["uploaded"][0]["status"] == "PENDING"
    assert "request_id" in data


@pytest.mark.asyncio
async def test_upload_multiple_documents(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[
            _make_file("file1.pdf", b"content1"),
            _make_file("file2.docx", b"content2"),
        ],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    assert len(resp.json()["uploaded"]) == 2


@pytest.mark.asyncio
async def test_upload_conflict_skip(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    # Upload lần 1
    await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("same.pdf")],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    # Upload lần 2 — conflict skip
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("same.pdf")],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    assert len(resp.json()["uploaded"]) == 0
    assert len(resp.json()["conflicts"]) == 1


@pytest.mark.asyncio
async def test_upload_conflict_rename(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("dup.pdf")],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("dup.pdf")],
        data={"conflict_strategy": "rename"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    assert len(resp.json()["uploaded"]) == 1
    # Filename phải khác tên gốc
    assert resp.json()["uploaded"][0]["filename"] != "dup.pdf"


@pytest.mark.asyncio
async def test_upload_conflict_replace(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("replace.pdf", b"old")],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("replace.pdf", b"new content")],
        data={"conflict_strategy": "replace"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    assert len(resp.json()["uploaded"]) == 1
    assert resp.json()["uploaded"][0]["filename"] == "replace.pdf"


@pytest.mark.asyncio
async def test_upload_without_auth(client, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file()],
    )
    assert resp.status_code == 403


# === List Documents ===

@pytest.mark.asyncio
async def test_list_documents_empty(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}/documents", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


@pytest.mark.asyncio
async def test_list_documents_after_upload(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("doc1.pdf"), _make_file("doc2.pdf")],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}/documents", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] == 2


# === Get Document ===

@pytest.mark.asyncio
async def test_get_document_success(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    upload_resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("get_me.pdf")],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    doc_id = upload_resp.json()["uploaded"][0]["id"]

    resp = await client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["filename"] == "get_me.pdf"


@pytest.mark.asyncio
async def test_get_document_not_found(client, auth_headers):
    resp = await client.get("/api/v1/documents/nonexistent_hash", headers=auth_headers)
    assert resp.status_code == 404


# === Delete Document ===

@pytest.mark.asyncio
async def test_delete_document_success(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    upload_resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("delete_me.pdf")],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    doc_id = upload_resp.json()["uploaded"][0]["id"]

    resp = await client.delete(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert resp.status_code == 204

    # Verify deleted
    resp = await client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert resp.status_code == 404


# === Trash & Restore ===

@pytest.mark.asyncio
async def test_trash_list(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    # Upload then delete
    upload_resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("trash_me.pdf")],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    doc_id = upload_resp.json()["uploaded"][0]["id"]
    await client.delete(f"/api/v1/documents/{doc_id}", headers=auth_headers)

    # List trash
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}/trash", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["filename"] == "trash_me.pdf"


@pytest.mark.asyncio
async def test_restore_document(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    upload_resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=[_make_file("restore_me.pdf")],
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    doc_id = upload_resp.json()["uploaded"][0]["id"]
    await client.delete(f"/api/v1/documents/{doc_id}", headers=auth_headers)

    # Restore
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/trash/restore",
        json=[doc_id],
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert len(resp.json()["restored"]) == 1

    # Verify restored — should be accessible again
    resp = await client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert resp.status_code == 200
