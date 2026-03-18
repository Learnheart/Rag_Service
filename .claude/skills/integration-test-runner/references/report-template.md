# Mẫu báo cáo kết quả Integration Test — RAG Service QuickWin

Lưu report tại root project: `INTEGRATION_TEST_REPORT.md`

---

```markdown
# Integration Test Report — RAG Service QuickWin

## Metadata

| Trường | Giá trị |
|--------|---------|
| **Dự án** | RAG Service QuickWin |
| **Ngày chạy** | {YYYY-MM-DD HH:MM} |
| **Người chạy** | Claude Code (Integration Test Runner Skill) |
| **Framework** | pytest + pytest-asyncio + httpx |
| **Infrastructure** | {Docker Compose / Testcontainers / Mock} |
| **Môi trường** | test |
| **Python** | {python --version} |
| **Thời gian chạy** | {X phút Y giây} |

---

## Tóm tắt

{Tóm tắt 3-5 câu: Tổng bao nhiêu tests, pass/fail ratio, có vấn đề nghiêm trọng không,
recommendation chính.}

---

## Kết quả tổng quan

### Bảng điểm

| Metric | Giá trị |
|--------|---------|
| **Tổng số tests** | {N} |
| **Passed** | {P} |
| **Failed** | {F} |
| **Skipped** | {S} |
| **Tỷ lệ pass** | {P/N x 100}% |
| **Thời gian** | {duration} |

### Thanh tiến độ: {percentage}%

```
{progress_bar} {percentage}% ({P}/{N} passed)
```

### Kết quả theo nhóm

| Nhóm | Tổng | Passed | Failed | Skip | Tỷ lệ |
|------|------|--------|--------|------|--------|
| Auth (Xác thực) | {n} | {p} | {f} | {s} | {rate}% |
| Knowledge Base (Quản lý KB) | {n} | {p} | {f} | {s} | {rate}% |
| Document (Quản lý tài liệu) | {n} | {p} | {f} | {s} | {rate}% |
| Quota (Hạn mức) | {n} | {p} | {f} | {s} | {rate}% |
| Audit (Nhật ký) | {n} | {p} | {f} | {s} | {rate}% |
| E2E (Luồng hoàn chỉnh) | {n} | {p} | {f} | {s} | {rate}% |

---

## Kết quả chi tiết

### Auth — Xác thực người dùng

#### Passed Tests
| # | Test Name | Thời gian |
|---|-----------|-----------|
| 1 | test_register_success | {duration} |
| 2 | test_login_success | {duration} |
| 3 | test_me_with_valid_token | {duration} |

#### Failed Tests
| # | Test Name | Loại lỗi | Thời gian |
|---|-----------|----------|-----------|
| 1 | {test_name} | {Assertion/Timeout/Infrastructure} | {duration} |

**Chi tiết lỗi:**

##### {test_name}
- **File**: `tests/integration/test_auth_api.py:{line}`
- **Lỗi**: `{error_message}`
- **Mong đợi**: `{expected_value}`
- **Thực tế**: `{actual_value}`
- **Stack Trace** (rút gọn):
```
{10 dòng đầu stack trace}
```
- **Phân tích nguyên nhân**: {phân tích}
- **Đề xuất sửa**: {gợi ý fix}

---

### Knowledge Base — Quản lý cơ sở kiến thức

{Lặp lại format tương tự}

---

### Document — Quản lý tài liệu

{Lặp lại format — đặc biệt chú ý:}
- Upload tests: Kiểm tra MinIO connection
- Delete/Restore tests: Kiểm tra soft delete logic

---

### Quota — Hạn mức sử dụng

{Lặp lại format — chú ý:}
- MAX_KB_PER_USER: Test tạo vượt giới hạn
- MAX_DOC_SIZE_MB: Test upload file quá lớn
- QUERY_RATE_PER_MINUTE: Test rate limiting qua Redis

---

### Audit — Nhật ký hoạt động

{Lặp lại format — chú ý:}
- Mỗi action phải tạo audit log entry
- Audit log chứa: user_id, action, resource_type, resource_id, timestamp

---

### E2E — Luồng hoàn chỉnh

{Lặp lại format — chú ý:}
- Register → Login → Create KB → Upload Doc → List → Delete → Trash → Restore

---

## Phân tích Coverage Gap

### Điểm tích hợp CHƯA có test

| # | Loại | Vị trí | Đích | Mức rủi ro | Đề xuất |
|---|------|--------|------|-----------|---------|
| 1 | {DB/API/MinIO/Redis/Celery} | {file:line} | {target} | {Cao/Trung bình/Thấp} | {viết test cho...} |

### Luồng quan trọng chưa có đầy đủ test

| Luồng | Bước đã test | Bước còn thiếu |
|-------|-------------|---------------|
| Đăng ký & Xác thực | Register, Login | Refresh token, OAuth2 |
| Quản lý KB | CRUD | Permissions sharing |
| Document Pipeline | Upload, Delete | Ingestion, Chunking, Embedding |
| Truy vấn RAG | - | Query → Retrieval → Ranking → Response |

---

## Flaky Tests (nếu có)

Tests không ổn định — kết quả không nhất quán:

| # | Test Name | Triệu chứng | Nguyên nhân có thể | Đề xuất |
|---|-----------|-------------|-------------------|---------|
| 1 | {name} | {mô tả} | {timing/race condition/shared state} | {fix} |

---

## Vấn đề hiệu năng

Tests chạy lâu bất thường:

| # | Test Name | Thực tế | Kỳ vọng | Nguyên nhân có thể |
|---|-----------|---------|---------|-------------------|
| 1 | {name} | {actual} | {<Xs} | {slow query/connection/setup} |

---

## Vấn đề Infrastructure (nếu có)

| # | Vấn đề | Service | Cách giải quyết |
|---|--------|---------|----------------|
| 1 | {mô tả} | {PostgreSQL/Redis/MinIO} | {cách đã xử lý} |

---

## Đề xuất

### Sửa ngay (critical)
1. {Fix failed test X — nguyên nhân Y}
2. {Fix flaky test Z — thêm retry/wait}

### Sprint tiếp theo
1. {Viết integration tests cho module A — hiện chưa có}
2. {Thêm test cho error scenarios ở endpoint B}
3. {Test ingestion pipeline khi Celery tasks hoàn thành}

### Backlog (dài hạn)
1. {Thiết lập CI pipeline chạy integration tests tự động}
2. {Thêm test cho Milvus vector search integration}
3. {Thêm test cho Elasticsearch fulltext search integration}
4. {Setup test data management strategy}
5. {Performance benchmarks cho critical queries}

---

## Danh sách file test đã tạo/sửa

| # | Hành động | File | Mô tả |
|---|-----------|------|-------|
| 1 | Tạo mới | tests/conftest.py | Global fixtures (engine, session, client, auth) |
| 2 | Tạo mới | tests/integration/conftest.py | Integration fixtures |
| 3 | Tạo mới | tests/integration/test_auth_api.py | Auth endpoint tests |
| 4 | Tạo mới | tests/integration/test_knowledge_base_api.py | KB CRUD tests |
| 5 | Tạo mới | tests/integration/test_document_api.py | Document tests |
| 6 | Tạo mới | tests/integration/test_quota_enforcement.py | Quota tests |
| 7 | Tạo mới | tests/integration/test_audit_logging.py | Audit log tests |
| 8 | Tạo mới | tests/integration/test_e2e_flow.py | E2E flow tests |

---

## Cách chạy lại

```bash
# Tất cả integration tests
docker compose -f docker-compose.test.yml up -d --wait
pytest tests/integration/ -v --tb=long
docker compose -f docker-compose.test.yml down -v

# Theo nhóm
pytest tests/integration/test_auth_api.py -v --tb=long
pytest tests/integration/test_knowledge_base_api.py -v --tb=long
pytest tests/integration/test_document_api.py -v --tb=long
pytest tests/integration/test_quota_enforcement.py -v --tb=long

# Test cụ thể
pytest tests/integration/test_auth_api.py::test_register_success -v

# Với coverage
pytest tests/integration/ -v --tb=long --cov=app --cov-report=term-missing

# Start/Stop infrastructure
docker compose -f docker-compose.test.yml up -d --wait
docker compose -f docker-compose.test.yml down -v --remove-orphans
```

---

## Phụ lục

### A. Biến môi trường sử dụng
```bash
DATABASE_URL=postgresql+asyncpg://test:***@localhost:5433/rag_test
REDIS_URL=redis://localhost:6380/1
MINIO_ENDPOINT=localhost:9002
MINIO_ACCESS_KEY=***
MINIO_SECRET_KEY=***
MINIO_BUCKET=test-rag-storage
JWT_SECRET_KEY=***
```

### B. Dependencies đã cài thêm
```bash
pytest>=8.0.0
pytest-asyncio>=0.24.0
httpx>=0.28.0
faker>=28.0.0
respx>=0.22.0
pytest-cov>=5.0.0
```

### C. Config files đã tạo/sửa
```bash
.env.test
docker-compose.test.yml
tests/conftest.py
tests/integration/conftest.py
pyproject.toml (cập nhật [tool.pytest.ini_options])
```

---

*Report được tạo bởi Integration Test Runner Skill — Claude Code*
```

---

## Hướng dẫn điền report

### Khi tất cả tests pass
- Vẫn cần report — focus vào coverage gaps và recommendations
- Highlight pass rate, nhưng nêu rõ những gì chưa được test
- Đặc biệt nêu: Milvus, Elasticsearch, Celery chưa có tests

### Khi có failures
- Chia failures thành categories:
  - **Assertion** (logic bug trong app code)
  - **Infrastructure** (DB/Redis/MinIO connection issue)
  - **Session** (SQLAlchemy async session lifecycle)
  - **Timeout** (test hoặc operation quá chậm)
- Mỗi failure cần root cause analysis rõ ràng
- Không chỉ paste error — phải phân tích tại sao fail

### Khi không chạy được tests
- Ghi rõ lý do (missing Docker, config error, dependency issue)
- Ghi các steps đã thử
- Gợi ý cách fix (xem `references/troubleshooting.md`)

### Report ngắn gọn (Mode: Run Only)
Nếu chỉ chạy tests đã có (không viết tests mới), bỏ sections:
- Phân tích Coverage Gap
- Danh sách file test đã tạo/sửa
Focus vào: Kết quả, Lỗi, Đề xuất
