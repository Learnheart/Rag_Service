# Sprint Backlog — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

---

## Tổng quan

Dự án được chia thành **10 sprints**, mỗi sprint kéo dài **1 tuần**. Mỗi sprint có mục tiêu rõ ràng, danh sách task với ước lượng effort (Story Points — thang Fibonacci: 1, 2, 3, 5, 8, 13), dependencies, và tiêu chí nghiệm thu.

### Quy ước Story Points

| SP | Effort ước tính | Ví dụ |
|----|-----------------|-------|
| 1 | ~2 giờ | Config đơn giản, fix nhỏ |
| 2 | ~4 giờ (nửa ngày) | API endpoint đơn giản, unit test |
| 3 | ~1 ngày | Feature trung bình, tích hợp 1 component |
| 5 | ~2 ngày | Feature phức tạp, tích hợp nhiều components |
| 8 | ~3-4 ngày | Module lớn, nhiều edge cases |
| 13 | ~1 tuần | Epic-level task, cần chia nhỏ nếu có thể |

### Tổng quan capacity

- **Velocity mục tiêu**: 30–40 SP/sprint (team 3-4 developers)
- **Tổng ước lượng**: ~350 SP cho 10 sprints

---

## Sprint 1 — Week 1: Nền tảng hạ tầng & Auth

### Mục tiêu Sprint

Thiết lập hạ tầng cơ bản (PostgreSQL, MinIO, Redis) và xây dựng hệ thống xác thực hoàn chỉnh (Email/Password + OAuth2).

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S1-01 | Setup PostgreSQL 15+ (Docker/K8s, connection pooling) | 3 | P0 | — | DevOps |
| S1-02 | Thiết kế và tạo database schema (Alembic migrations) — users, groups, knowledge_bases, documents, permissions, audit_logs, pipeline_configs | 8 | P0 | S1-01 | Backend |
| S1-03 | Setup MinIO (bucket structure, access policies) | 3 | P0 | — | DevOps |
| S1-04 | Setup Redis 7+ (session store, quota counters) | 2 | P0 | — | DevOps |
| S1-05 | Khởi tạo FastAPI project structure (middleware, CORS, error handling, health check) | 5 | P0 | — | Backend |
| S1-06 | Implement đăng ký/đăng nhập Email/Password (bcrypt hash, validation) | 5 | P0 | S1-02, S1-05 | Backend |
| S1-07 | Implement JWT (access token 15min + refresh token 7d, rotation) | 3 | P0 | S1-06 | Backend |
| S1-08 | Implement OAuth2 — Google (authorization code flow) | 5 | P1 | S1-06, S1-07 | Backend |
| S1-09 | Implement OAuth2 — GitHub (authorization code flow) | 3 | P1 | S1-08 | Backend |
| S1-10 | Implement RBAC middleware (Admin/User role check) | 3 | P0 | S1-06 | Backend |
| S1-11 | Unit tests cho Auth APIs | 3 | P1 | S1-06 → S1-10 | Backend |

**Tổng SP: 43**

### Tiêu chí nghiệm thu

- [ ] PostgreSQL chạy ổn định, schema đã migrate thành công
- [ ] MinIO bucket `rag-documents` hoạt động, presigned URL hoạt động
- [ ] Redis hoạt động cho session store
- [ ] User đăng ký bằng email/password thành công, nhận JWT
- [ ] User đăng nhập bằng Google OAuth2 thành công
- [ ] User đăng nhập bằng GitHub OAuth2 thành công
- [ ] RBAC middleware phân biệt đúng Admin vs User
- [ ] Token refresh hoạt động, expired token bị reject
- [ ] Unit tests pass ≥ 80% coverage cho auth module

---

## Sprint 2 — Week 2: KB CRUD, Document Upload & Governance Infrastructure

### Mục tiêu Sprint

Hoàn thành APIs cho Knowledge Base CRUD và Document upload/management. Xây dựng audit logging infrastructure và quota framework.

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S2-01 | Implement KB CRUD APIs (tạo, đọc, cập nhật, xóa, list theo quyền) | 5 | P0 | Sprint 1 | Backend |
| S2-02 | Implement KB visibility (public/private/custom) | 3 | P0 | S2-01 | Backend |
| S2-03 | Implement Document Upload API (single + batch, size validation, type validation) | 5 | P0 | Sprint 1 | Backend |
| S2-04 | Implement Document Upload → MinIO storage (presigned upload, file naming convention) | 5 | P0 | S2-03 | Backend |
| S2-05 | Implement conflict handling (skip/rename/replace) | 3 | P0 | S2-03, S2-04 | Backend |
| S2-06 | Implement Document management APIs (list, download, metadata update) | 3 | P0 | S2-03 | Backend |
| S2-07 | Implement Soft Delete & Restore (Trash với 30-day retention) | 3 | P1 | S2-06 | Backend |
| S2-08 | Implement Audit Logging Service (immutable log, structured format) | 5 | P0 | Sprint 1 | Backend |
| S2-09 | Tích hợp audit logging vào KB CRUD và Document APIs | 3 | P0 | S2-08, S2-01, S2-03 | Backend |
| S2-10 | Implement Quota Framework (Redis counters + PostgreSQL persistent) | 5 | P1 | Sprint 1 | Backend |
| S2-11 | Implement Rate Limiting middleware (60 queries/min per user) | 2 | P1 | S2-10 | Backend |
| S2-12 | Unit tests cho KB, Document, Audit, Quota | 3 | P1 | S2-01 → S2-11 | Backend |

**Tổng SP: 45**

### Tiêu chí nghiệm thu

- [ ] KB CRUD hoạt động đầy đủ (tạo, đọc, sửa, xóa)
- [ ] KB visibility (public/private/custom) enforcement đúng
- [ ] Document upload thành công, file lưu vào MinIO
- [ ] Conflict handling: skip/rename/replace hoạt động đúng
- [ ] Soft delete chuyển document vào Trash, restore hoạt động
- [ ] Audit log ghi lại mọi action quan trọng, immutable
- [ ] Quota enforcement: block khi vượt hard limit, warning ở 80%
- [ ] Rate limiting trả về HTTP 429 khi vượt limit
- [ ] API documentation (Swagger/OpenAPI) đầy đủ cho Phase 1

---

## Sprint 3 — Week 3: Parser Service & Content Segmenter v1

### Mục tiêu Sprint

Xây dựng Parser service cho 3 loại document chính (PDF, Word, Excel) và Content Segmenter v1 (rule-based). Đây là nền tảng cho toàn bộ ingestion pipeline.

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S3-01 | Thiết kế Parser Service interface (input/output contract, error types) | 2 | P0 | — | Backend |
| S3-02 | Implement PDF Parser (pdfplumber/PyMuPDF — text, tables, images extraction) | 8 | P0 | S3-01 | Backend |
| S3-03 | Implement Word Parser (python-docx — text, tables, styles extraction) | 5 | P0 | S3-01 | Backend |
| S3-04 | Implement Excel Parser (openpyxl/pandas — sheet-by-sheet, row/column extraction) | 5 | P0 | S3-01 | Backend |
| S3-05 | Implement Content Segmenter v1 — Rule-based detection (TEXT, TABLE, CODE, IMAGE_TEXT) | 8 | P0 | S3-02 | Backend |
| S3-06 | Implement boundary handling — overlap context giữa segments | 3 | P1 | S3-05 | Backend |
| S3-07 | **POC: Content Segmentation** — test trên 50+ mixed documents, đo accuracy | 5 | P0 | S3-05 | Backend |
| S3-08 | Unit tests cho Parser + Segmenter | 3 | P1 | S3-02 → S3-06 | Backend |

**Tổng SP: 39**

### Tiêu chí nghiệm thu

- [ ] PDF parser trích xuất đúng text, tables, image references
- [ ] Word parser trích xuất đúng text, tables, giữ nguyên structure
- [ ] Excel parser trích xuất đúng từng sheet, giữ header/data rows
- [ ] Content Segmenter phát hiện đúng TEXT, TABLE, CODE, IMAGE_TEXT
- [ ] Boundary handling: overlap context 1-2 câu hoạt động
- [ ] POC Content Segmentation: accuracy > 90% trên bộ test
- [ ] Parser xử lý đúng corrupt files (trả error, không crash)
- [ ] Unit tests pass cho mọi parser + segmenter

---

## Sprint 4 — Week 4: Chunker, Embedder, Indexer & Celery Workers

### Mục tiêu Sprint

Hoàn thành phần còn lại của ingestion pipeline: Chunker, Embedder (single model), Indexer (Milvus + ES), Celery workers, và error handling/retry.

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S4-01 | Setup Milvus 2.3+ (collection schema, index config, COSINE similarity) | 5 | P0 | — | DevOps |
| S4-02 | Setup Elasticsearch 8.x (index mapping, Vietnamese analyzer) | 5 | P0 | — | DevOps |
| S4-03 | Implement Chunker Service — Recursive Semantic (text, configurable chunk size/overlap) | 5 | P0 | Sprint 3 | Backend |
| S4-04 | Implement Chunker Service — Row Group (table, giữ header) | 3 | P0 | Sprint 3 | Backend |
| S4-05 | Implement Embedder Service — single model jinaai-v3 (batch processing qua AIEP) | 5 | P0 | S4-01 | Backend |
| S4-06 | Implement Indexer Service — Milvus (insert vectors + metadata) | 5 | P0 | S4-01, S4-05 | Backend |
| S4-07 | Implement Indexer Service — Elasticsearch (insert fulltext + metadata) | 3 | P0 | S4-02 | Backend |
| S4-08 | Setup Celery Workers + Redis Queue (Ingestion Queue, worker config, Flower monitoring) | 5 | P0 | — | Backend |
| S4-09 | Implement end-to-end Ingestion Worker (parse → segment → chunk → embed → index) | 5 | P0 | S4-03 → S4-08 | Backend |
| S4-10 | Implement Error handling + Retry (3 retries, exponential backoff, per-step retry) | 3 | P0 | S4-09 | Backend |
| S4-11 | Implement DLQ (Dead Letter Queue) cho persistent failures | 2 | P1 | S4-10 | Backend |
| S4-12 | Implement Partial Failure handling (retry chỉ failed chunks) | 3 | P1 | S4-10 | Backend |
| S4-13 | Implement Data Classification Labels (PUBLIC/INTERNAL/CONFIDENTIAL) | 2 | P1 | Sprint 2 | Backend |
| S4-14 | Integration tests cho toàn bộ ingestion pipeline | 3 | P1 | S4-09 | Backend |

**Tổng SP: 54**

### Tiêu chí nghiệm thu

- [ ] Upload PDF → parse → segment → chunk → embed → index vào Milvus + ES thành công
- [ ] Upload Word → pipeline end-to-end thành công
- [ ] Upload Excel → pipeline end-to-end thành công
- [ ] Milvus collection chứa vectors với đúng metadata
- [ ] Elasticsearch index chứa fulltext với Vietnamese analyzer
- [ ] Celery worker xử lý task từ Redis queue
- [ ] Document status: UPLOADED → PROCESSING → INDEXED
- [ ] Error retry: 3 lần với exponential backoff
- [ ] DLQ: document fail >3 lần vào DLQ
- [ ] Partial failure: chỉ retry chunks bị lỗi
- [ ] Ingestion error rate < 5%
- [ ] Integration tests pass cho happy path + error scenarios

---

## Sprint 5 — Week 5: Extended Parsers (Image, Audio, HTML, Code)

### Mục tiêu Sprint

Mở rộng parser để hỗ trợ thêm 4 loại document: Image (OCR), Audio (Whisper), HTML, và Code. Bắt đầu POC cho Multi-Model Embedding.

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S5-01 | Implement Image/OCR Parser (Tesseract hoặc VLM qua AIEP) | 5 | P0 | Sprint 4 | Backend |
| S5-02 | Implement Audio/Whisper Parser (transcription qua AIEP) | 5 | P0 | Sprint 4 | Backend |
| S5-03 | Implement HTML Parser (BeautifulSoup — clean text, tables, code extraction) | 3 | P0 | Sprint 4 | Backend |
| S5-04 | Implement Code Parser (Tree-sitter — AST parsing, function/class extraction) | 5 | P0 | Sprint 4 | Backend |
| S5-05 | Implement AST Semantic Chunker cho code files | 3 | P0 | S5-04 | Backend |
| S5-06 | Cập nhật Upload Middleware — validation cho image, audio, HTML, code file types | 2 | P0 | S5-01 → S5-04 | Backend |
| S5-07 | Cập nhật Ingestion Worker — routing document mới vào đúng parser | 3 | P0 | S5-01 → S5-06 | Backend |
| S5-08 | **POC: Multi-Model Embedding** — so sánh single model vs multi-model trên mixed corpus | 5 | P1 | Sprint 4 | Backend |
| S5-09 | Unit tests cho 4 parser mới | 3 | P1 | S5-01 → S5-04 | Backend |

**Tổng SP: 34**

### Tiêu chí nghiệm thu

- [ ] Upload image (PNG/JPG) → OCR trích xuất text → pipeline thành công
- [ ] Upload audio (MP3/WAV) → Whisper transcribe → pipeline thành công
- [ ] Upload HTML → clean extraction → pipeline thành công
- [ ] Upload code file (.py, .js, .java) → AST parsing → pipeline thành công
- [ ] AST Semantic Chunker chia code theo function/class boundaries
- [ ] Upload middleware reject file types không hỗ trợ
- [ ] Ingestion Worker routing đúng parser cho mỗi document type
- [ ] POC Multi-Model Embedding hoàn thành, có kết quả so sánh
- [ ] Unit tests pass cho 4 parser mới

---

## Sprint 6 — Week 6: Multi-Model Embedding, Segmenter v2 & Data Lifecycle

### Mục tiêu Sprint

Triển khai multi-model embedding production, cải thiện Content Segmenter, và xây dựng data lifecycle management (archive, retention, auto-purge).

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S6-01 | Implement Multi-Model Embedding — routing theo content_type (jinaai-v3, embed-multilingual-v3.0, voyage_code) | 5 | P0 | Sprint 5 (POC) | Backend |
| S6-02 | Implement fallback logic — dùng jinaai-v3 nếu model specific không khả dụng | 2 | P0 | S6-01 | Backend |
| S6-03 | Content Segmenter v2 — cải thiện edge cases (table bằng spaces/tabs, inline code vs block code) | 5 | P0 | Sprint 3 | Backend |
| S6-04 | Content Segmenter v2 — confidence scoring cho mỗi segment | 3 | P1 | S6-03 | Backend |
| S6-05 | Implement Adaptive Chunker cho MIXED content | 3 | P0 | S6-03 | Backend |
| S6-06 | Implement Archive/Restore API (ACTIVE ↔ ARCHIVED, remove/re-add vectors + fulltext) | 5 | P0 | Sprint 4 | Backend |
| S6-07 | Implement Data Retention Policy (configurable per KB và system-wide) | 3 | P1 | S6-06 | Backend |
| S6-08 | Implement Auto-Purge scheduled job (daily cleanup SOFT_DELETED documents quá retention) | 3 | P1 | S6-07 | Backend |
| S6-09 | Implement Purge logic — xóa hoàn toàn từ MinIO, Milvus, ES, PostgreSQL | 3 | P0 | S6-08 | Backend |
| S6-10 | Performance testing cho ingestion pipeline (throughput, latency per document type) | 3 | P1 | S6-01 → S6-09 | Backend |
| S6-11 | Integration tests cho multi-model embedding + data lifecycle | 3 | P1 | S6-01 → S6-09 | Backend |

**Tổng SP: 38**

### Tiêu chí nghiệm thu

- [ ] TEXT segments dùng jinaai-v3, TABLE dùng embed-multilingual-v3.0, CODE dùng voyage_code
- [ ] Khi model specific down → fallback về jinaai-v3
- [ ] Content Segmenter v2: cải thiện trên edge cases (manual review)
- [ ] Confidence scoring hoạt động, low-confidence segments được flag
- [ ] Adaptive Chunker xử lý đúng mixed content
- [ ] Archive document → vectors + fulltext bị remove → không xuất hiện trong search
- [ ] Restore archived document → vectors + fulltext được re-add → xuất hiện trong search
- [ ] Auto-purge chạy hàng ngày, xóa documents quá retention period
- [ ] Purge xóa hoàn toàn data từ mọi storage layer
- [ ] Ingestion error rate < 2%
- [ ] 6+ document types được hỗ trợ

---

## Sprint 7 — Week 7: Searcher Service & Hybrid Search

### Mục tiêu Sprint

Xây dựng Searcher service với hybrid search (Vector + Fulltext) và RRF fusion. Bắt đầu POC cho Hybrid Search + RRF.

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S7-01 | Implement Vector Search Service (Milvus, COSINE similarity, top-K, permission filter) | 5 | P0 | Sprint 4 | Backend |
| S7-02 | Implement Fulltext Search Service (Elasticsearch, BM25, Vietnamese analyzer, highlight, top-K) | 5 | P0 | Sprint 4 | Backend |
| S7-03 | Implement Query Embedding (embed query text qua jinaai-v3) | 3 | P0 | S7-01 | Backend |
| S7-04 | Implement RRF Fusion (merge + deduplicate + rank, configurable weights 0.6/0.4) | 5 | P0 | S7-01, S7-02 | Backend |
| S7-05 | Setup Retrieval Queue + Retrieval Worker (Celery, min 2 max 10 workers) | 3 | P0 | — | Backend |
| S7-06 | Implement Permission Filter — query-time check KB/document permissions | 3 | P0 | S7-01, S7-02 | Backend |
| S7-07 | **POC: Hybrid Search + RRF Fusion** — test trên 100+ documents, 50+ queries, so sánh hybrid vs single-mode | 5 | P0 | S7-04 | Backend |
| S7-08 | Implement Query API endpoint (POST /query, input validation, response format) | 3 | P0 | S7-04 | Backend |
| S7-09 | Unit tests cho Searcher + RRF | 3 | P1 | S7-01 → S7-08 | Backend |

**Tổng SP: 35**

### Tiêu chí nghiệm thu

- [ ] Vector Search trả về relevant chunks từ Milvus
- [ ] Fulltext Search trả về relevant chunks từ Elasticsearch
- [ ] RRF Fusion merge kết quả từ 2 engines, deduplicate đúng
- [ ] Configurable weights hoạt động (thay đổi 0.6/0.4 → kết quả thay đổi)
- [ ] Permission filter: user chỉ thấy kết quả từ KBs có quyền
- [ ] Retrieval Worker xử lý tasks từ queue
- [ ] POC: Hybrid search outperforms single-mode (manual evaluation)
- [ ] Query API endpoint hoạt động, trả về structured response
- [ ] Unit tests pass

---

## Sprint 8 — Week 8: Reranker, LLM Generation & Degradation

### Mục tiêu Sprint

Hoàn thành retrieval pipeline với Reranker, LLM generation, graceful degradation, và query audit logging. POC cho Graceful Degradation.

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S8-01 | Implement Reranker Service (BGE Reranker v2 M3, score threshold 0.3, qua AIEP) | 5 | P0 | Sprint 7 | Backend |
| S8-02 | Implement LLM Generation Service (GPT-4 qua AIEP, context assembly, prompt template) | 5 | P0 | Sprint 7 | Backend |
| S8-03 | Implement source citations trong LLM response (document_id, chunk_id, relevance score) | 3 | P0 | S8-02 | Backend |
| S8-04 | Implement Query Expansion & Rewrite (LLM-based, optional/configurable) | 3 | P2 | S8-02 | Backend |
| S8-05 | Implement Graceful Degradation — ES down fallback, Milvus down fallback | 5 | P0 | Sprint 7 | Backend |
| S8-06 | Implement Graceful Degradation — Reranker down skip, LLM down fallback | 3 | P0 | S8-01, S8-02 | Backend |
| S8-07 | Implement Circuit Breaker cho AIEP, Milvus, Elasticsearch (5 fail/30s → open 60s) | 3 | P0 | S8-05 | Backend |
| S8-08 | Implement `degradation_info` trong response (thông báo mode nào bị thiếu) | 2 | P1 | S8-05, S8-06 | Backend |
| S8-09 | Implement Query Audit Logging cho CONFIDENTIAL KBs | 3 | P0 | Sprint 7 | Backend |
| S8-10 | **POC: Graceful Degradation** — simulate Milvus/ES/Reranker down, validate fallback | 2 | P0 | S8-05, S8-06 | Backend |
| S8-11 | End-to-end tests cho retrieval pipeline | 3 | P1 | S8-01 → S8-10 | Backend |

**Tổng SP: 37**

### Tiêu chí nghiệm thu

- [ ] Reranker cải thiện thứ tự kết quả (manual evaluation)
- [ ] Score threshold 0.3 loại bỏ chunks không liên quan
- [ ] LLM sinh answer từ context với source citations
- [ ] Khi ES down → Vector Search only, response có `degradation_info`
- [ ] Khi Milvus down → Fulltext only, response có `degradation_info`
- [ ] Khi Reranker down → skip reranking, kết quả vẫn trả về
- [ ] Khi LLM down → trả top chunks kèm snippets
- [ ] Circuit Breaker hoạt động đúng logic
- [ ] CONFIDENTIAL KB queries được audit log đầy đủ
- [ ] POC: Graceful Degradation pass cho mọi scenario
- [ ] Query P95 latency < 10s
- [ ] End-to-end tests pass

---

## Sprint 9 — Week 9: No-Code UI, Sharing & Smart Defaults

### Mục tiêu Sprint

Xây dựng giao diện No-Code Pipeline Builder, hệ thống KB sharing/permissions, smart defaults, và query logging cho future evaluation module.

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S9-01 | Thiết kế UI wireframes cho Pipeline Builder (ingestion config + retrieval config) | 3 | P0 | — | Frontend |
| S9-02 | Implement Pipeline Builder UI — Ingestion Config (chunking strategy, chunk size, overlap, embedding model) | 8 | P0 | S9-01 | Frontend |
| S9-03 | Implement Pipeline Builder UI — Retrieval Config (search mode, fusion weights, reranker, LLM, temperature) | 5 | P0 | S9-01 | Frontend |
| S9-04 | Implement Smart Defaults profiles (General Text, Technical Docs, Code Repository, Spreadsheets) | 3 | P0 | S9-02, S9-03 | Backend + Frontend |
| S9-05 | Implement KB Sharing APIs (share KB với user/group, permission levels: Read/Write/Manage) | 5 | P0 | Sprint 2 | Backend |
| S9-06 | Implement KB Sharing UI (share dialog, permission management) | 3 | P0 | S9-05 | Frontend |
| S9-07 | Implement KB visibility enforcement (public/private/custom) end-to-end | 3 | P0 | S9-05 | Backend |
| S9-08 | Implement Query Logging Service (metadata cho future evaluation: chunks, scores, latency) | 3 | P1 | Sprint 8 | Backend |
| S9-09 | Implement Query Logging retention (90 ngày, auto-rotate) | 2 | P1 | S9-08 | Backend |
| S9-10 | Unit tests + integration tests cho sharing + pipeline config | 3 | P1 | S9-02 → S9-09 | Full team |

**Tổng SP: 38**

### Tiêu chí nghiệm thu

- [ ] Pipeline Builder UI cho phép cấu hình ingestion pipeline hoàn toàn qua giao diện
- [ ] Pipeline Builder UI cho phép cấu hình retrieval pipeline hoàn toàn qua giao diện
- [ ] Smart defaults: chọn profile → tự động fill config phù hợp
- [ ] Advanced mode: expose toàn bộ config options
- [ ] KB sharing: owner share KB cho user, user thấy shared KB
- [ ] Permission levels (Read/Write/Manage) enforcement đúng
- [ ] Revoke permission hoạt động
- [ ] Query logging ghi đầy đủ metadata
- [ ] Query logs auto-rotate sau 90 ngày
- [ ] Tests pass cho sharing + pipeline config

---

## Sprint 10 — Week 10: Admin Dashboard, Lifecycle & Testing

### Mục tiêu Sprint

Hoàn thiện Admin Monitoring Dashboard, user onboarding/offboarding flows, data export, end-to-end testing toàn hệ thống, performance tuning, và chuẩn bị Kubernetes deployment production-ready.

### Backlog

| # | Task | SP | Ưu tiên | Phụ thuộc | Người phụ trách |
|---|------|---:|---------|-----------|-----------------|
| S10-01 | Implement Admin Monitoring Dashboard — Active users, KB usage, Storage metrics | 5 | P0 | Sprint 1–9 | Frontend |
| S10-02 | Implement Admin Dashboard — Ingestion health (success/fail rate, DLQ size, queue backlog) | 3 | P0 | S10-01 | Frontend |
| S10-03 | Implement Admin Dashboard — Query metrics (queries/day, P50/P95 latency, top KBs) | 3 | P0 | S10-01 | Frontend |
| S10-04 | Implement Admin Dashboard — Audit highlights (permission changes, CONFIDENTIAL access) | 2 | P1 | S10-01 | Frontend |
| S10-05 | Implement User Onboarding flow (self-registration → tạo KB → upload → query) | 3 | P0 | Sprint 1–9 | Full team |
| S10-06 | Implement User Offboarding flow (deactivate → revoke sessions → handle KBs → cleanup) | 5 | P0 | Sprint 1–9 | Backend |
| S10-07 | Implement Dormant Account detection (90 ngày không login → flag, Admin notification) | 2 | P1 | S10-06 | Backend |
| S10-08 | Implement Data Export — KB export (docs + metadata + config → ZIP) | 3 | P1 | Sprint 2 | Backend |
| S10-09 | Implement Data Export — Audit log export (time range → CSV/JSON) | 2 | P1 | Sprint 2 | Backend |
| S10-10 | End-to-end testing toàn hệ thống (happy path, error, permission, degradation, concurrent) | 8 | P0 | Sprint 1–9 | QA + Backend |
| S10-11 | Performance tuning — query latency optimization, ingestion throughput | 5 | P0 | Sprint 1–9 | Backend |
| S10-12 | Kubernetes deployment finalization (HPA, health checks, liveness/readiness probes, resource limits) | 5 | P0 | — | DevOps |
| S10-13 | Documentation — user guide, admin guide, API docs review | 3 | P1 | Sprint 1–10 | Full team |

**Tổng SP: 49**

### Tiêu chí nghiệm thu

- [ ] Admin Dashboard hiển thị tất cả metrics real-time
- [ ] Onboarding flow: từ đăng ký đến query trong < 1 giờ
- [ ] Offboarding flow: deactivate user → mọi data/permission được xử lý
- [ ] Dormant account detection hoạt động
- [ ] KB export → ZIP chứa đúng documents + metadata + config
- [ ] Audit export → CSV/JSON chứa đúng logs theo time range
- [ ] E2E tests pass rate ≥ 95%
- [ ] Query P95 latency < 10s
- [ ] Hệ thống chịu ≥ 50 concurrent queries
- [ ] Kubernetes deployment với HPA hoạt động
- [ ] Documentation hoàn chỉnh

---

## Tổng hợp Sprint Metrics

| Sprint | Week | Phase | SP | Focus chính |
|--------|------|-------|----|-------------|
| Sprint 1 | W1 | Phase 1 | 43 | Hạ tầng + Auth |
| Sprint 2 | W2 | Phase 1 | 45 | KB CRUD + Document + Governance |
| Sprint 3 | W3 | Phase 2 | 39 | Parser + Content Segmenter |
| Sprint 4 | W4 | Phase 2 | 54 | Chunker + Embedder + Indexer + Workers |
| Sprint 5 | W5 | Phase 3 | 34 | Extended Parsers |
| Sprint 6 | W6 | Phase 3 | 38 | Multi-Model + Data Lifecycle |
| Sprint 7 | W7 | Phase 4 | 35 | Hybrid Search + RRF |
| Sprint 8 | W8 | Phase 4 | 37 | Reranker + LLM + Degradation |
| Sprint 9 | W9 | Phase 5 | 38 | No-Code UI + Sharing |
| Sprint 10 | W10 | Phase 5 | 49 | Dashboard + Testing + Deploy |
| **Tổng** | | | **412** | |

### Ghi chú quản lý

- Sprint 4 và Sprint 10 có SP cao nhất — cân nhắc điều chuyển một số task P2 sang sprint sau hoặc tăng capacity.
- POC tasks (S3-07, S5-08, S7-07, S8-10) là critical — nếu POC fail, cần thời gian buffer để điều chỉnh approach.
- Mỗi sprint nên dành ~10% capacity cho bug fixes và technical debt từ sprint trước.
