# Report Template — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

Khi tạo report, follow template dưới đây. Điền thông tin vào các placeholder `{...}`.
Lưu report dưới dạng Markdown file tại root của project: `ARCHITECTURE_REVIEW_REPORT.md`

---

```markdown
# Architecture Code Review Report — RAG Service QuickWin

## Metadata

| Field | Value |
|-------|-------|
| **Project** | RAG Service QuickWin |
| **Review Date** | {YYYY-MM-DD} |
| **Reviewer** | Claude Code (Architecture Code Reviewer Skill) |
| **Scope** | {mô tả scope — full codebase / specific modules} |
| **Architecture Docs Reviewed** | {danh sách file docs đã đọc} |
| **Codebase Size** | {số files} files, ~{số dòng code} LOC |
| **Tech Stack** | FastAPI, PostgreSQL (asyncpg), SQLAlchemy 2.0, Milvus 2.3+, Elasticsearch 8.x, MinIO, Redis 7+, Celery |
| **Project Phase** | {phase hiện tại theo docs/05_POC_&_Roadmap/01_phase_planning.md} |

---

## Executive Summary

{Tóm tắt 3-5 câu cho leadership. Trả lời: codebase có khoẻ không? Kiến trúc layered FastAPI có được
tuân thủ không? RAG pipeline (ingestion/retrieval) có hoàn chỉnh không? Rủi ro lớn nhất là gì?
Có cần action gấp gì không?}

---

## Overall Health Score

### Total: {score}/100

| Category | Score | Max | Status |
|----------|-------|-----|--------|
| Architecture Compliance (layered FastAPI) | {score_arch}/30 | 30 | {status} |
| Logic Correctness (RAG business logic) | {score_logic}/30 | 30 | {status} |
| Hidden Issues (async, sessions, security) | {score_hidden}/20 | 20 | {status} |
| Performance (PostgreSQL, Milvus, ES, Redis, Celery) | {score_perf}/20 | 20 | {status} |

**Score Legend**: >=80% Tốt | 60-79% Cần cải thiện | <60% Cần xử lý gấp

**Deductions breakdown**:
- Critical findings: {count} x (-10) = {total}
- Major findings: {count} x (-5) = {total}
- Minor findings: {count} x (-2) = {total}
- Info findings: {count} x (0) = 0

---

## Level 1: Architecture Compliance

### Summary
{1-2 câu tóm tắt tình trạng kiến trúc layered: api/v1/ → services/ → models/ có đúng không?}

### Findings

#### Compliant Items
{Liệt kê những gì code đã follow đúng docs}

#### Partial Compliance
| # | Item | Docs Say | Code Reality | Severity | File(s) |
|---|------|----------|-------------|----------|---------|
| 1 | {item} | {docs description} | {actual code behavior} | {Major/Minor} | `app/{path}:{line}` |

#### Violations
| # | Item | Docs Say | Code Reality | Severity | File(s) | Recommendation |
|---|------|----------|-------------|----------|---------|----------------|
| 1 | {item} | {docs description} | {actual code behavior} | {Critical/Major} | `app/{path}:{line}` | {gợi ý sửa} |

### Architecture Mapping

So sánh kiến trúc tài liệu vs kiến trúc thực tế:

```
Docs Architecture (layered):       Actual Code:
┌──────────────────────┐           ┌──────────────────────┐
│  api/v1/ (routers)   │           │  app/api/v1/         │
├──────────────────────┤           ├──────────────────────┤
│  services/ (logic)   │  vs       │  app/services/       │ ← {ghi chú}
├──────────────────────┤           ├──────────────────────┤
│  models/ (ORM)       │           │  app/models/         │ ← {ghi chú}
├──────────────────────┤           ├──────────────────────┤
│  schemas/ (Pydantic) │           │  app/schemas/        │ ← {ghi chú}
├──────────────────────┤           ├──────────────────────┤
│  core/ (cross-cut)   │           │  app/core/           │ ← {ghi chú}
└──────────────────────┘           └──────────────────────┘
```

---

## Level 2: Logic Correctness

### Summary
{1-2 câu tóm tắt: business logic RAG có đúng theo PRD không? Có thiếu features nào không?}

### Findings

| # | Severity | Category | Description | File:Line | Recommendation |
|---|----------|----------|-------------|-----------|----------------|
| 1 | {Critical/Major/Minor/Info} | {KB CRUD / Document Mgmt / Ingestion Pipeline / Retrieval Pipeline / Quota / Audit / Auth / Error Handling} | {mô tả vấn đề} | `app/{path}:{line}` | {gợi ý sửa} |

### RAG Pipeline Compliance

#### Ingestion Pipeline
| Step | Docs Requirement | Implementation Status | Notes |
|------|-----------------|----------------------|-------|
| Document Upload | MinIO storage + metadata PostgreSQL | {Implemented/Missing/Partial} | {ghi chú} |
| Content Extraction | PDF, DOCX, TXT, MD support | {Implemented/Missing/Partial} | {ghi chú} |
| Chunking | {strategy theo docs} | {Implemented/Missing/Partial} | {ghi chú} |
| Embedding | {model + dimensions theo docs} | {Implemented/Missing/Partial} | {ghi chú} |
| Vector Storage | Milvus collection insert | {Implemented/Missing/Partial} | {ghi chú} |
| Fulltext Indexing | Elasticsearch document index | {Implemented/Missing/Partial} | {ghi chú} |
| Status Tracking | pending → processing → completed → failed | {Implemented/Missing/Partial} | {ghi chú} |

#### Retrieval Pipeline
| Step | Docs Requirement | Implementation Status | Notes |
|------|-----------------|----------------------|-------|
| Query Embedding | Same model as ingestion | {Implemented/Missing/Partial} | {ghi chú} |
| Vector Search | Milvus similarity search | {Implemented/Missing/Partial} | {ghi chú} |
| Fulltext Search | Elasticsearch query | {Implemented/Missing/Partial} | {ghi chú} |
| Hybrid Search | Vector + Fulltext combination | {Implemented/Missing/Partial} | {ghi chú} |
| RBAC Filtering | User-scoped results only | {Implemented/Missing/Partial} | {ghi chú} |
| Reranking | Cross-encoder / RRF | {Implemented/Missing/Partial} | {ghi chú} |

### Vector DB Alignment

| Aspect | Docs/Config | Actual Code | Match? |
|--------|------------|-------------|--------|
| Embedding Model | {model name} | {model used in code} | {Yes/No} |
| Vector Dimensions | {dim} | {dim in Milvus schema} | {Yes/No} |
| Index Type | {type} | {type in code} | {Yes/No} |
| Metric Type | {metric} | {metric in code} | {Yes/No} |
| Collection Schema | {expected fields} | {actual fields} | {Yes/No} |

### Critical Business Logic Issues (nếu có)

#### Finding L2-{n}: {Tiêu đề}
- **File**: `app/{path}:{line}`
- **Description**: {mô tả chi tiết vấn đề}
- **Impact**: {hậu quả nếu không sửa}
- **Current code**:
```python
{đoạn code có vấn đề — giữ ngắn, chỉ phần relevant}
```
- **Suggested fix**:
```python
{đoạn code gợi ý — hoặc mô tả approach}
```

---

## Level 3: Hidden Issues & Potential Bugs

### Summary
{1-2 câu tóm tắt: async/await correctness, SQLAlchemy session management, security}

### Risk Matrix

| Issue | Likelihood | Impact | Risk Level | Category |
|-------|-----------|--------|------------|----------|
| {mô tả ngắn} | {High/Medium/Low} | {High/Medium/Low} | {Critical/Major/Minor} | {Async/SQLAlchemy Session/Security/File Upload/Resource Leak} |

### Security Findings (nếu có)

| # | Issue | Severity | CWE | File:Line | Remediation |
|---|-------|----------|-----|-----------|-------------|
| 1 | {mô tả} | {severity} | {CWE-ID nếu biết} | `app/{path}:{line}` | {cách sửa} |

### Detailed Hidden Issue Reports

#### Finding L3-{n}: {Tiêu đề}
- **Category**: {Async/Await / SQLAlchemy Session / Security / File Upload / Resource Leak / Error Handling}
- **File**: `app/{path}:{line}`
- **Likelihood**: {High/Medium/Low} — {tại sao}
- **Impact**: {High/Medium/Low} — {hậu quả}
- **Description**: {mô tả chi tiết, bao gồm scenario có thể trigger bug}
- **Reproduction scenario**: {mô tả cách bug có thể xảy ra}
- **Suggested fix**: {gợi ý cách sửa}

---

## Level 4: Performance Analysis

### Summary
{1-2 câu tóm tắt: PostgreSQL queries, Milvus search, Elasticsearch, Redis caching, Celery tasks}

### Performance Concerns

| # | Category | Issue | Estimated Impact | File:Line | Recommendation |
|---|----------|-------|-----------------|-----------|----------------|
| 1 | {PostgreSQL / Milvus / Elasticsearch / Redis / Celery / Async I/O / Memory} | {mô tả} | {High/Medium/Low} | `app/{path}:{line}` | {gợi ý} |

### Critical Performance Issues (nếu có)

#### Finding L4-{n}: {Tiêu đề}
- **Category**: {PostgreSQL / Milvus / Elasticsearch / Redis / Celery / Async I/O / Memory}
- **File**: `app/{path}:{line}`
- **Estimated Impact**: {mô tả impact — ví dụ "có thể gây timeout khi >10k chunks"}
- **Description**: {mô tả chi tiết}
- **Benchmark suggestion**: {gợi ý cách đo lường actual impact}
- **Suggested fix**: {gợi ý cách sửa}

---

## Consolidated Risk Matrix

Tổng hợp tất cả findings từ Level 1-4:

| Risk Level | Count | Top Items |
|-----------|-------|-----------|
| Critical | {n} | {liệt kê top 3} |
| Major | {n} | {liệt kê top 3} |
| Minor | {n} | {tóm tắt} |
| Info | {n} | {tóm tắt} |

---

## Top 10 Recommendations

Xếp theo priority (business impact x effort), hành động cụ thể:

| Priority | Recommendation | Addresses Finding(s) | Effort | Impact |
|----------|---------------|---------------------|--------|--------|
| 1 | {hành động cụ thể} | L{level}-{n}, L{level}-{n} | {S/M/L} | {High/Medium} |
| 2 | ... | ... | ... | ... |

---

## Appendix

### A. Files Reviewed
{Danh sách files đã review, grouped by layer: api/, services/, models/, schemas/, core/}

### B. Files Excluded
{Danh sách files/dirs bị bỏ qua: __pycache__, .venv, .git, alembic/versions/, node_modules}

### C. Architecture Documents Referenced

Tài liệu đã dùng làm baseline:
- `00-project-brief-v2.md` — Project brief (source of truth)
- `docs/01_Business_Logic/01_prd.md` — PRD
- `docs/02_System_Architecture/01_high_level_architecture.md` — Kiến trúc tổng thể
- `docs/02_System_Architecture/03_api_design.md` — API design
- `docs/03_Data_Integration/01_data_models.md` — Data models / ER diagram
- `docs/03_Data_Integration/02_ingestion_pipeline.md` — Ingestion pipeline
- `docs/03_Data_Integration/03_retrieval_pipeline.md` — Retrieval pipeline
- `docs/03_Data_Integration/04_content_segmentation.md` — Content segmentation
- `docs/04_Security_Tiers/01_rbac_permission.md` — RBAC
- `docs/04_Security_Tiers/03_audit_logging.md` — Audit logging
- `docs/04_Security_Tiers/04_quota_rate_limiting.md` — Quota & rate limiting
- `docs/04_Security_Tiers/05_error_handling.md` — Error handling
- `docs/PROGRESS.md` — Progress tracking

### D. Tools & Commands Used
{Các command đã chạy để phát hiện issues}

### E. Limitations & Caveats
- {Ghi rõ phạm vi review — không cover gì}
- {Ghi rõ assumptions đã đặt ra}
- {Ghi rõ nếu thiếu docs hoặc docs outdated}
- Static analysis only — không chạy runtime tests
- Findings dựa trên code snapshot tại thời điểm review
- Chưa test với actual Milvus/Elasticsearch/MinIO instances

---

*Report generated by Architecture Code Reviewer Skill — Claude Code*
*Review methodology: High-level → Low-level, 4-pillar analysis*
*Tech stack: FastAPI + PostgreSQL + Milvus + Elasticsearch + MinIO + Redis + Celery*
```

---

## Hướng dẫn điền report

### Khi tài liệu kiến trúc chưa đầy đủ
Nếu một số tài liệu trong `docs/` chưa được viết hoặc outdated:
- Ghi rõ trong Metadata tài liệu nào đã được tham chiếu
- Trong Level 1, note rằng baseline docs chưa đầy đủ
- Dùng `00-project-brief-v2.md` làm fallback source of truth
- Gợi ý update tài liệu trong Recommendations

### RAG-specific scoring
Khi tính Health Score, cân nhắc thêm:
- Pipeline completeness: ingestion + retrieval có đủ các bước không
- Vector DB alignment: embedding model consistency
- RBAC coverage: security filtering trong retrieval
- Quota enforcement: có block operations khi over quota không

### Severity definitions

| Severity | Definition | Action Required |
|----------|-----------|----------------|
| Critical | Có thể gây data loss, security breach, pipeline failure, hoặc search results sai | Sửa ngay |
| Major | Bug rõ ràng, vi phạm architecture nghiêm trọng, performance issue đáng kể | Sửa trong sprint tiếp theo |
| Minor | Code smell, minor inconsistency, improvement opportunity | Backlog |
| Info | Observation, suggestion, best practice reminder | Nice-to-have |
