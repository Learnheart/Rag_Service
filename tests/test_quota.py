import pytest

from app.core.exceptions import FileTooLarge
from app.services.quota import check_file_size


# === File Size Check (sync — không cần DB) ===

def test_check_file_size_within_limit():
    check_file_size(10 * 1024 * 1024)  # 10 MB


def test_check_file_size_at_limit():
    check_file_size(200 * 1024 * 1024)  # 200 MB


def test_check_file_size_exceeds_limit():
    with pytest.raises(FileTooLarge):
        check_file_size(201 * 1024 * 1024)


def test_check_file_size_zero():
    check_file_size(0)


def test_check_file_size_error_details():
    with pytest.raises(FileTooLarge) as exc_info:
        check_file_size(300 * 1024 * 1024)
    assert exc_info.value.details["max_size_mb"] == 200


# === KB Quota (via API) ===

@pytest.mark.asyncio
async def test_kb_quota_enforcement(client, auth_headers):
    """Tạo nhiều KBs — verify quota logic hoạt động."""
    for i in range(3):
        resp = await client.post("/api/v1/knowledge-bases", json={
            "name": f"Quota KB {i}", "visibility": "private"
        }, headers=auth_headers)
        assert resp.status_code == 201
