# Mẫu Báo cáo E2E Test — API-Level

Lưu report tại root project: `E2E_TEST_REPORT.md`

---

## Cấu trúc report bắt buộc

```markdown
# Báo cáo E2E Test — RAG Service

## Metadata
- **Dự án:** RAG Service QuickWin
- **Ngày chạy:** YYYY-MM-DD HH:MM
- **Framework:** pytest + pytest-asyncio + httpx
- **API Base URL:** http://localhost:8000
- **Python version:** 3.12.x
- **Thời gian chạy tổng:** X phút Y giây

## Trạng thái Services

| Service | Status | Port | Ghi chú |
|---------|--------|------|---------|
| FastAPI | OK / FAILED | 8000 | |
| PostgreSQL | OK / FAILED | 5432 | |
| Redis | OK / FAILED | 6379 | |
| MinIO | OK / FAILED | 9000/9001 | |
| Milvus | OK / SKIP | 19530 | Chưa triển khai |
| Elasticsearch | OK / SKIP | 9200 | Chưa triển khai |
| Celery Worker | OK / SKIP | — | Chưa triển khai |

## Tóm tắt kết quả

| Metric | Giá trị |
|--------|---------|
| Tổng test cases | X |
| Passed | X |
| Failed | X |
| Skipped | X |
| Pass rate | XX% |
| Thời gian chạy | X phút Y giây |

## Kết quả theo Suite

### Suite 1: Auth Flows (P0)
| # | Test Case | Status | Thời gian | Ghi chú |
|---|-----------|--------|-----------|---------|
| 1 | Register + Login chain | PASS/FAIL | Xs | |
| 2 | Token refresh | PASS/FAIL | Xs | |
| 3 | Invalid credentials | PASS/FAIL | Xs | |
| 4 | Missing/Invalid token | PASS/FAIL | Xs | |
| 5 | Duplicate email | PASS/FAIL | Xs | |

### Suite 2: KB Management (P0)
| # | Test Case | Status | Thời gian | Ghi chú |
|---|-----------|--------|-----------|---------|
| 1 | KB full CRUD | PASS/FAIL | Xs | |
| 2 | KB not found | PASS/FAIL | Xs | |
| 3 | KB update | PASS/FAIL | Xs | |
| 4 | KB delete cascade | PASS/FAIL | Xs | |

### Suite 3: Document Lifecycle (P0)
| # | Test Case | Status | Thời gian | Ghi chú |
|---|-----------|--------|-----------|---------|
| 1 | Upload document | PASS/FAIL | Xs | |
| 2 | List documents | PASS/FAIL | Xs | |
| 3 | Delete document | PASS/FAIL | Xs | |
| 4 | Invalid file upload | PASS/FAIL | Xs | |
| 5 | Multiple file upload | PASS/FAIL | Xs | |

### Suite 4: Pipeline E2E (P1)
| # | Test Case | Status | Thời gian | Ghi chú |
|---|-----------|--------|-----------|---------|
| 1 | Ingestion pipeline | SKIP | — | Celery chưa triển khai |
| 2 | Chunk verification | SKIP | — | Milvus chưa triển khai |

### Suite 5: Query Flows (P2)
| # | Test Case | Status | Thời gian | Ghi chú |
|---|-----------|--------|-----------|---------|
| 1 | Semantic search | SKIP | — | Query endpoint chưa có |
| 2 | Hybrid search | SKIP | — | ES chưa triển khai |

## API Response Time Metrics

| Endpoint | Method | P50 | P95 | P99 | Threshold |
|----------|--------|-----|-----|-----|-----------|
| /health | GET | Xms | Xms | Xms | < 500ms |
| /api/v1/auth/register | POST | Xms | Xms | Xms | < 2000ms |
| /api/v1/auth/login | POST | Xms | Xms | Xms | < 1000ms |
| /api/v1/auth/me | GET | Xms | Xms | Xms | < 500ms |
| /api/v1/knowledge-bases | GET | Xms | Xms | Xms | < 1000ms |
| /api/v1/knowledge-bases | POST | Xms | Xms | Xms | < 1000ms |
| /api/v1/.../documents | POST | Xms | Xms | Xms | < 5000ms |

## Pipeline Processing Time (khi có)

| Operation | Thời gian trung bình | Threshold | Ghi chú |
|-----------|---------------------|-----------|---------|
| Document upload → stored | Xs | < 5s | |
| Document → chunks (Celery) | Xs | < 60s | Chưa triển khai |
| Query → results | Xs | < 3s | Chưa triển khai |

## Chi tiết Test Thất bại

### Failure 1: {tên test}
- **File:** `tests/e2e/test_xxx.py:NN`
- **Bước thất bại:** Bước N trong journey
- **Expected:** {mô tả kỳ vọng}
- **Actual:** {mô tả thực tế}
- **Request:** `POST /api/v1/xxx` — payload: `{...}`
- **Response:** `HTTP {status}` — body: `{...}`
- **Nguyên nhân gốc:** {phân tích}
- **Khuyến nghị:** {cách fix}

## API Journey Coverage Map

| User Journey | Tested? | P0/P1/P2 | Tests |
|-------------|---------|----------|-------|
| Register → Login → Access | YES/NO | P0 | test_auth_flow.py |
| Token refresh chain | YES/NO | P0 | test_auth_flow.py |
| KB CRUD lifecycle | YES/NO | P0 | test_kb_lifecycle.py |
| Document upload + list | YES/NO | P0 | test_document_lifecycle.py |
| Document delete/restore | YES/NO | P0 | test_document_lifecycle.py |
| Ingestion pipeline | YES/NO | P1 | test_ingestion_pipeline.py |
| Query/Search | YES/NO | P2 | test_query_flow.py |
| Multi-user sharing | YES/NO | P3 | test_multi_user.py |
| Quota enforcement | YES/NO | P3 | test_quota_enforcement.py |
| Error recovery | YES/NO | P3 | test_error_recovery.py |

## Journeys Chưa Covered

1. {Journey chưa test} — Lý do: {tại sao}
2. ...

## Khuyến nghị

### Cần làm ngay (Critical)
- [ ] {khuyến nghị 1}

### Ngắn hạn (1-2 tuần)
- [ ] {khuyến nghị 2}

### Dài hạn
- [ ] {khuyến nghị 3}

## Cách chạy lại

```bash
# Start services
docker compose up -d --wait
uvicorn app.main:app --host 0.0.0.0 --port 8000 &

# Chạy toàn bộ E2E
pytest tests/e2e/ -v --tb=short

# Chạy 1 suite cụ thể
pytest tests/e2e/test_auth_flow.py -v

# Cleanup
pkill -f "uvicorn app.main" || true
docker compose down -v
```

## Test Files

| File | Số tests | Mô tả |
|------|---------|-------|
| tests/e2e/conftest.py | — | Fixtures chung |
| tests/e2e/test_smoke.py | X | Health check |
| tests/e2e/test_auth_flow.py | X | Auth journey |
| tests/e2e/test_kb_lifecycle.py | X | KB CRUD |
| tests/e2e/test_document_lifecycle.py | X | Document lifecycle |
| ... | ... | ... |
```

---

## Severity definitions cho API E2E findings

| Severity | Định nghĩa | Ví dụ |
|----------|-----------|-------|
| Critical | User journey chính bị gãy hoàn toàn | Login fails, không tạo được KB |
| Major | Feature quan trọng không hoạt động | Upload doc lỗi, search không trả kết quả |
| Minor | Lỗi nhỏ, không chặn luồng chính | Error message không rõ ràng, response chậm |
| Info | Ghi nhận, không phải lỗi | Response time hơi chậm, missing optional field |

## Cách ghi failure details

Mỗi failed test PHẢI có:
1. **File:line** — vị trí test trong source code
2. **Step** — bước nào trong API chain fail
3. **Request** — HTTP method + URL + headers + body
4. **Expected Response** — status code + body mong đợi
5. **Actual Response** — status code + body thực tế
6. **Nguyên nhân gốc** — phân tích tại sao fail
7. **Khuyến nghị** — gợi ý cách fix

## Khi tất cả pass

Vẫn cần report đầy đủ — focus vào:
- Coverage gaps (journeys chưa test)
- Response time metrics (có endpoint nào chậm?)
- Pipeline processing time (nếu có)
- Khuyến nghị cho improvement
