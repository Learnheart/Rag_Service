# Phase Planning Chi Tiết — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

---

## Tổng quan

Dự án **RAG Service QuickWin** được triển khai theo mô hình **5 phases / 10 tuần**, mỗi phase kéo dài 2 tuần. Các phase được thiết kế theo nguyên tắc **incremental delivery** — mỗi phase tạo ra deliverables có thể demo và kiểm thử độc lập, đồng thời là nền tảng cho phase tiếp theo.

### Tổng quan Phases

| Phase | Tuần | Focus | Mức độ rủi ro |
|-------|------|-------|---------------|
| Phase 1 | Week 1–2 | Core Foundation | Thấp |
| Phase 2 | Week 3–4 | Ingestion Pipeline | Trung bình |
| Phase 3 | Week 5–6 | Extended Ingestion | Cao |
| Phase 4 | Week 7–8 | Retrieval Pipeline | Cao |
| Phase 5 | Week 9–10 | Integration & Polish | Trung bình |

### Sơ đồ phụ thuộc giữa các Phase

```
Phase 1 (Core Foundation)
   │
   ├──► Phase 2 (Ingestion Pipeline)
   │       │
   │       ├──► Phase 3 (Extended Ingestion)
   │       │       │
   │       │       └──► Phase 4 (Retrieval Pipeline)
   │       │               │
   │       └───────────────┤
   │                       └──► Phase 5 (Integration & Polish)
   └────────────────────────────────┘
```

---

## Phase 1 — Core Foundation (Week 1–2)

### Mục tiêu

Xây dựng nền tảng cốt lõi của hệ thống bao gồm hạ tầng dữ liệu, xác thực/phân quyền, quản lý Knowledge Base và tài liệu. Sau phase này, hệ thống có khả năng nhận user đăng ký, tạo KB, upload file và lưu trữ an toàn.

### Tính năng chi tiết

#### 1.1 Auth & RBAC

| Hạng mục | Chi tiết |
|----------|----------|
| Đăng ký/Đăng nhập | Email/Password với password hashing (bcrypt), validation |
| OAuth2 | Tích hợp Google và GitHub OAuth2 flow |
| JWT | Access token (15 phút) + Refresh token (7 ngày), token rotation |
| RBAC | 2 roles: Admin (quản trị hệ thống) và User (mọi thao tác còn lại) |
| Session management | Redis-backed session store, revoke session khi offboard |

#### 1.2 Knowledge Base CRUD

| Hạng mục | Chi tiết |
|----------|----------|
| Tạo KB | Tên, mô tả, visibility (public/private/custom), classification label |
| Đọc KB | Danh sách KB theo quyền, chi tiết KB với thống kê document |
| Cập nhật KB | Sửa metadata, thay đổi visibility, thay đổi classification |
| Xóa KB | Soft delete → Trash (30 ngày retention), cascade documents |
| Pipeline config | Mỗi KB gắn pipeline config riêng (ingestion + retrieval), smart defaults |

#### 1.3 Document Upload & Management

| Hạng mục | Chi tiết |
|----------|----------|
| Upload | Single/batch upload, size limit 200MB/file, supported types validation |
| Conflict handling | 3 options: skip, rename, replace |
| Storage | MinIO object storage, tổ chức theo `user_id/kb_id/document_id` |
| Soft delete & Restore | Chuyển document vào Trash, restore trong retention period |
| Trạng thái document | `UPLOADED` → `PROCESSING` → `INDEXED` / `FAILED` / `PARTIAL_FAILED` |

#### 1.4 PostgreSQL Schema & Setup

| Hạng mục | Chi tiết |
|----------|----------|
| Schema design | Users, groups, knowledge_bases, documents, pipeline_configs, permissions, audit_logs |
| Migration | Alembic migrations cho schema versioning |
| Indexing | B-tree indexes cho foreign keys, GIN index cho JSONB columns |
| Connection pooling | SQLAlchemy async + connection pool (min 5, max 20) |

#### 1.5 MinIO Setup

| Hạng mục | Chi tiết |
|----------|----------|
| Bucket structure | 1 bucket chính: `rag-documents`, prefix theo `user_id/kb_id/` |
| Access policy | Server-side chỉ API service có quyền truy cập, presigned URLs cho download |
| Lifecycle rules | Auto-delete objects của documents đã PURGED |

#### 1.6 Audit Logging Infrastructure

| Hạng mục | Chi tiết |
|----------|----------|
| Log schema | `timestamp`, `actor_id`, `actor_role`, `action`, `resource_type`, `resource_id`, `details` (JSON), `ip_address`, `correlation_id` |
| Storage | PostgreSQL table `audit_logs` (immutable — chỉ INSERT, không UPDATE/DELETE) |
| Actions tracked | KB CRUD, Document upload/delete, Permission changes, User management, Config changes |
| Retention | 365 ngày, configurable bởi Admin |

#### 1.7 Quota Framework

| Hạng mục | Chi tiết |
|----------|----------|
| Quota types | Số KB tối đa (50), storage tổng (100GB), documents/KB (10,000), document size (200MB), query rate (60/phút) |
| Enforcement | Hard limit (block) + Soft limit (warning ở 80%) |
| Admin config | Admin có thể điều chỉnh quota per user |
| Tracking | Redis counters cho real-time tracking, PostgreSQL cho persistent state |

### Dependencies

| Dependency | Nguồn | Loại |
|------------|-------|------|
| PostgreSQL 15+ | Infrastructure | Cần setup trước khi bắt đầu |
| MinIO | Infrastructure | Cần setup song song với PostgreSQL |
| Redis 7+ | Infrastructure | Cần cho session store và quota counters |
| OAuth2 credentials | External | Google/GitHub OAuth2 app credentials |

### Deliverables

| # | Deliverable | Mô tả |
|---|-------------|-------|
| D1.1 | PostgreSQL schema & migrations | Toàn bộ schema ban đầu với Alembic migrations |
| D1.2 | Auth system | Đăng ký, đăng nhập, OAuth2, JWT, session management |
| D1.3 | API structure | FastAPI project structure, middleware, error handling, CORS |
| D1.4 | KB CRUD APIs | Full CRUD cho Knowledge Base |
| D1.5 | Document management APIs | Upload, download, delete, restore, list |
| D1.6 | Audit logging service | Ghi log mọi action quan trọng |
| D1.7 | Quota framework | Enforce quota cho mọi resource |
| D1.8 | Redis setup | Session store, quota counters, chuẩn bị cho queue |
| D1.9 | MinIO setup | Object storage với bucket structure |

### Tiêu chí nghiệm thu (Acceptance Criteria)

- [ ] User có thể đăng ký bằng email/password, nhận JWT token
- [ ] User có thể đăng nhập bằng Google OAuth2 và GitHub OAuth2
- [ ] User có thể tạo, đọc, cập nhật, xóa Knowledge Base
- [ ] User có thể upload document lên KB, file được lưu vào MinIO
- [ ] Conflict handling hoạt động đúng (skip/rename/replace)
- [ ] Soft delete document chuyển vào Trash, restore hoạt động
- [ ] Audit log ghi lại mọi action quan trọng
- [ ] Quota framework block khi vượt hard limit, warning ở 80%
- [ ] API trả về structured error responses với error code
- [ ] Unit tests coverage ≥ 80% cho core APIs

---

## Phase 2 — Ingestion Pipeline (Week 3–4)

### Mục tiêu

Xây dựng pipeline xử lý tài liệu hoàn chỉnh từ parsing đến indexing. Sau phase này, user upload document → hệ thống tự động parse, phân loại nội dung, chia chunk, tạo embedding và index vào Milvus + Elasticsearch.

### Tính năng chi tiết

#### 2.1 Parser Service

| Hạng mục | Chi tiết |
|----------|----------|
| PDF parser | Trích xuất text, tables, images từ PDF sử dụng `pdfplumber` / `PyMuPDF` |
| Word parser | Trích xuất từ DOCX sử dụng `python-docx`, giữ nguyên structure |
| Excel parser | Trích xuất từ XLSX/CSV sử dụng `openpyxl` / `pandas`, mỗi sheet là một unit |
| Output format | Structured output với content blocks, mỗi block có metadata (page, position) |
| Error handling | Catch corrupt files, unsupported formats, encoding issues |

#### 2.2 Content Segmenter (Rule-based — Phase 1)

| Hạng mục | Chi tiết |
|----------|----------|
| Content types | `TEXT`, `TABLE`, `CODE`, `IMAGE_TEXT`, `MIXED` |
| Detection | Rule-based: HTML tags (`<table>`, `<code>`), PDF layout analysis, font patterns |
| Boundary handling | Overlap context: 1-2 câu trước/sau ranh giới giữa 2 loại content |
| Output | Mỗi segment: `content`, `content_type`, `source_location`, `context_before`, `context_after` |
| POC validation | Cần đạt >90% chính xác trên bộ test 50+ documents (xem POC Plan) |

#### 2.3 Chunker Service

| Hạng mục | Chi tiết |
|----------|----------|
| Text chunking | Recursive semantic chunking, chunk size configurable (default 512 tokens), overlap 50 tokens |
| Table chunking | Row group chunking — nhóm các hàng liên quan, giữ header |
| Metadata | Mỗi chunk gắn: `chunk_id`, `document_id`, `kb_id`, `content_type`, `position`, `source_page` |

#### 2.4 Embedder Service (Single Model)

| Hạng mục | Chi tiết |
|----------|----------|
| Model | `jinaai-v3` (dimension 3072) — single model cho tất cả content types trong phase này |
| API call | Gọi qua AIEP (AI Endpoint Platform) |
| Batch processing | Batch embed để tối ưu throughput (batch size configurable, default 32) |
| Error handling | Retry 3 lần với exponential backoff nếu AIEP fail |

#### 2.5 Indexer Service

| Hạng mục | Chi tiết |
|----------|----------|
| Milvus indexing | Tạo collection per KB, insert vectors với metadata, COSINE similarity |
| Elasticsearch indexing | Index fulltext content với Vietnamese analyzer, metadata fields |
| Dual-write | Đồng thời index vào cả Milvus và Elasticsearch |
| Consistency | Nếu một engine fail, retry riêng engine đó, không ảnh hưởng engine kia |

#### 2.6 Celery Workers & Redis Queue

| Hạng mục | Chi tiết |
|----------|----------|
| Queue | Ingestion Queue trên Redis |
| Worker config | Min 2, max 20 workers (HPA), mỗi worker xử lý sequential trong pipeline |
| Task format | `document_ids`, `pipeline_config`, `kb_id`, `user_context` |
| Monitoring | Flower dashboard cho task monitoring |

#### 2.7 Error Handling & Retry

| Hạng mục | Chi tiết |
|----------|----------|
| Retry policy | Tối đa 3 lần, exponential backoff (2s → 4s → 8s) per step |
| Failure | Sau 3 retries → mark `FAILED` với error message chi tiết |
| Partial failure | 95/100 chunks thành công, 5 fail → `PARTIAL_FAILED`, retry chỉ 5 chunks |
| DLQ | Documents fail >3 retries → Dead Letter Queue cho Admin review |
| Manual retry | User trigger retry từ step bị lỗi qua UI |

#### 2.8 Data Classification Labels

| Hạng mục | Chi tiết |
|----------|----------|
| Labels | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` |
| Assignment | KB-level (kế thừa xuống document) hoặc override ở document level |
| Enforcement | Classification ảnh hưởng đến audit logging level (CONFIDENTIAL → log mọi access) |

### Dependencies

| Dependency | Nguồn | Loại |
|------------|-------|------|
| Phase 1 hoàn thành | Internal | Auth, KB, Document APIs, PostgreSQL, MinIO |
| Milvus 2.3+ | Infrastructure | Cần setup và cấu hình |
| Elasticsearch 8.x | Infrastructure | Cần setup với Vietnamese analyzer |
| Redis 7+ (Queue) | Infrastructure | Đã setup ở Phase 1, cần cấu hình queue |
| AIEP | External | Cần endpoint cho embedding model |
| Celery | Library | Task queue framework |

### Deliverables

| # | Deliverable | Mô tả |
|---|-------------|-------|
| D2.1 | Parser service | Parse PDF, Word, Excel thành structured content |
| D2.2 | Content Segmenter v1 | Rule-based detection cho TEXT, TABLE, CODE, IMAGE_TEXT |
| D2.3 | Chunker service | Recursive semantic (text) + Row group (table) |
| D2.4 | Embedder service | Single model (jinaai-v3) qua AIEP |
| D2.5 | Indexer service | Dual-write vào Milvus + Elasticsearch |
| D2.6 | Celery workers | Ingestion workers với auto-scale |
| D2.7 | Error handling | Retry, DLQ, partial failure handling |
| D2.8 | Data classification | Labels system cho documents/KBs |

### Tiêu chí nghiệm thu (Acceptance Criteria)

- [ ] Upload PDF → parse → segment → chunk → embed → index hoạt động end-to-end
- [ ] Upload Word (.docx) → pipeline xử lý thành công
- [ ] Upload Excel (.xlsx/.csv) → pipeline xử lý thành công
- [ ] Content Segmenter phát hiện đúng TEXT và TABLE trong mixed PDF
- [ ] Chunks được index thành công vào cả Milvus và Elasticsearch
- [ ] Document status chuyển từ `UPLOADED` → `PROCESSING` → `INDEXED`
- [ ] Khi AIEP fail, retry 3 lần với backoff rồi mark `FAILED`
- [ ] Document fail >3 lần được đẩy vào DLQ
- [ ] Partial failure: retry chỉ chunks bị lỗi
- [ ] Ingestion error rate < 5%
- [ ] Data classification labels gắn đúng theo KB settings
- [ ] Integration tests cho toàn bộ pipeline

---

## Phase 3 — Extended Ingestion (Week 5–6)

### Mục tiêu

Mở rộng pipeline ingestion để hỗ trợ thêm nhiều loại document (Image, Audio, HTML, Code), triển khai multi-model embedding theo content type, cải thiện Content Segmenter, và xây dựng data lifecycle management.

### Tính năng chi tiết

#### 3.1 Thêm Document Types

| Loại | Parser | Chi tiết |
|------|--------|----------|
| Image (PNG/JPG) | OCR / VLM | Trích xuất text từ image qua OCR (Tesseract) hoặc Vision Language Model |
| Audio | Whisper | Transcribe audio thành text qua OpenAI Whisper (gọi qua AIEP) |
| HTML | BeautifulSoup | Trích xuất clean text, tables, code blocks từ HTML, loại bỏ scripts/styles |
| Code | Tree-sitter | Parse source code, giữ nguyên structure, trích xuất comments/docstrings |

#### 3.2 Multi-Model Embedding

| Content Type | Model | Dimension | Ghi chú |
|-------------|-------|-----------|---------|
| `TEXT` | jinaai-v3 | 3072 | Text thuần, paragraphs |
| `TABLE` | embed-multilingual-v3.0 | 3072 | Structured data, bảng |
| `CODE` | voyage_code | 3072 | Source code, snippets |
| `IMAGE_TEXT` | jinaai-v3 | 3072 | OCR/caption text |

- Model tự động chọn dựa trên `content_type` label từ Content Segmenter
- Fallback về `jinaai-v3` nếu model specific không khả dụng
- Tất cả models cùng dimension (3072) để có thể index vào cùng Milvus collection

#### 3.3 Content Segmenter Improvements

| Hạng mục | Chi tiết |
|----------|----------|
| Cải thiện detection | Xử lý edge cases: table format bằng spaces/tabs, inline code vs code blocks |
| Confidence scoring | Mỗi segment có confidence score, low-confidence segments được flag để review |
| Mixed content | Cải thiện tách mixed content (text + table + code trong cùng page) |
| Boundary refinement | Tinh chỉnh overlap context cho ranh giới giữa các loại content |

#### 3.4 Chunking Strategies Mở Rộng

| Strategy | Content Type | Chi tiết |
|----------|-------------|----------|
| Recursive semantic | `TEXT`, `IMAGE_TEXT` | Chunk theo semantic boundaries (paragraphs, sentences) |
| Row group | `TABLE` | Nhóm hàng liên quan, giữ header |
| AST semantic | `CODE` | Chunk theo function/class/module boundaries |
| Adaptive | `MIXED` | Tự động chọn strategy theo content type của từng segment |

#### 3.5 Data Lifecycle Management

| Trạng thái | Chuyển tiếp | Trigger |
|------------|-------------|---------|
| `ACTIVE` → `ARCHIVED` | Manual (user) hoặc Policy (auto sau N ngày không access) | API call hoặc scheduled job |
| `ARCHIVED` → `ACTIVE` | Restore bởi user/admin | API call |
| `ACTIVE` → `SOFT_DELETED` | User xóa document | API call |
| `SOFT_DELETED` → `PURGED` | Auto sau retention period (30 ngày default) | Scheduled job |
| `ARCHIVED` → `SOFT_DELETED` | User xóa document đã archive | API call |

- **Archive**: Document không tham gia search nhưng vẫn lưu trữ, có thể restore
- **Retention policy**: Configurable per KB hoặc system-wide
- **Auto-purge**: Scheduled job chạy hàng ngày, purge documents quá retention period
- **Purge**: Xóa vĩnh viễn từ MinIO, Milvus, Elasticsearch, PostgreSQL

### Dependencies

| Dependency | Nguồn | Loại |
|------------|-------|------|
| Phase 2 hoàn thành | Internal | Ingestion pipeline core |
| OCR service (Tesseract) | Infrastructure | Cần setup |
| Whisper endpoint | AIEP | Audio transcription |
| embed-multilingual-v3.0 endpoint | AIEP | Table embedding |
| voyage_code endpoint | AIEP | Code embedding |
| Tree-sitter | Library | Code parsing |

### Deliverables

| # | Deliverable | Mô tả |
|---|-------------|-------|
| D3.1 | Image/OCR parser | Trích xuất text từ images |
| D3.2 | Audio/Whisper parser | Transcribe audio thành text |
| D3.3 | HTML parser | Clean extraction từ HTML |
| D3.4 | Code parser | Parse source code với Tree-sitter |
| D3.5 | Multi-model embedding | Routing embedding theo content type |
| D3.6 | Content Segmenter v2 | Cải thiện detection và boundary handling |
| D3.7 | Data lifecycle management | Archive, restore, retention, auto-purge |
| D3.8 | Upload middleware update | Validation cho document types mới |

### Tiêu chí nghiệm thu (Acceptance Criteria)

- [ ] Upload image (PNG/JPG) → OCR → index thành công
- [ ] Upload audio → Whisper transcribe → index thành công
- [ ] Upload HTML → clean extraction → index thành công
- [ ] Upload code file → AST parsing → index thành công
- [ ] Multi-model embedding: TEXT dùng jinaai-v3, TABLE dùng embed-multilingual-v3.0, CODE dùng voyage_code
- [ ] Content Segmenter v2 cải thiện accuracy trên edge cases
- [ ] Archive document → không xuất hiện trong search results
- [ ] Restore archived document → xuất hiện lại trong search results
- [ ] Auto-purge chạy đúng schedule, xóa documents quá retention period
- [ ] Purge xóa hoàn toàn từ mọi storage (MinIO, Milvus, ES, PostgreSQL)
- [ ] Hỗ trợ 6+ loại document types
- [ ] Ingestion error rate < 2%
- [ ] Performance test: ingestion throughput chấp nhận được

---

## Phase 4 — Retrieval Pipeline (Week 7–8)

### Mục tiêu

Xây dựng pipeline truy vấn hoàn chỉnh bao gồm hybrid search (Vector + Fulltext), RRF fusion, reranking, và LLM generation. Sau phase này, user có thể đặt câu hỏi và nhận câu trả lời dựa trên tài liệu trong KB.

### Tính năng chi tiết

#### 4.1 Hybrid Search

| Component | Chi tiết |
|-----------|----------|
| Vector Search | Milvus COSINE similarity, query embedding bằng jinaai-v3 |
| Fulltext Search | Elasticsearch BM25 với Vietnamese analyzer, highlight support |
| Top-K | Default 20 results per engine (configurable) |
| Permission filter | Query-time filter: chỉ trả về chunks từ KBs mà user có quyền truy cập |

#### 4.2 RRF Fusion

| Hạng mục | Chi tiết |
|----------|----------|
| Algorithm | Reciprocal Rank Fusion |
| Weights | Vector: 0.6, Fulltext: 0.4 (configurable per KB) |
| Output | Merged & deduplicated ranked list |
| Top-K after fusion | Default 10 (configurable) |

#### 4.3 Reranker Service

| Hạng mục | Chi tiết |
|----------|----------|
| Model | BGE Reranker v2 M3 (cross-encoder) qua AIEP |
| Score threshold | 0.3 — chunks dưới threshold bị loại bỏ |
| Timeout | 5s — nếu timeout, skip reranking và dùng kết quả search trực tiếp |
| Skip-able | Configurable: user có thể tắt reranking trong pipeline config |

#### 4.4 LLM Generation

| Hạng mục | Chi tiết |
|----------|----------|
| Model | GPT-4 hoặc tương đương qua AIEP |
| Temperature | 0.7 (configurable) |
| Context | Top-K chunks sau reranking được ghép thành context |
| Prompt template | System prompt + context chunks + user query |
| Timeout | 30s |
| Response | Answer text + source citations (document_id, chunk_id, relevance score) |

#### 4.5 Query Expansion & Rewrite (Tùy chọn)

| Hạng mục | Chi tiết |
|----------|----------|
| Query expansion | LLM sinh thêm queries tương tự để tăng recall |
| Query rewrite | LLM viết lại query cho rõ ràng hơn |
| Configurable | User bật/tắt trong pipeline config |
| Cost | Thêm 1 LLM call per query → tăng latency, nên là optional |

#### 4.6 Graceful Degradation

| Tình huống | Hành vi |
|------------|---------|
| Elasticsearch down | Fallback sang chỉ Vector Search (Milvus) |
| Milvus down | Fallback sang chỉ Fulltext Search (Elasticsearch) |
| Reranker down | Skip reranking, trả kết quả search trực tiếp |
| LLM down | Trả về top chunks kèm snippets, không sinh answer |
| Cả Milvus + ES down | Trả error message rõ ràng cho user |

- Circuit Breaker: 5 failures trong 30s → open 60s → half-open → test → close/re-open
- Mỗi fallback scenario trả về `degradation_info` cho user biết mode nào bị thiếu

#### 4.7 Query Audit Logging cho CONFIDENTIAL KBs

| Hạng mục | Chi tiết |
|----------|----------|
| Trigger | Khi query truy cập KB có label `CONFIDENTIAL` |
| Log content | Query text, retrieved document IDs, retrieved chunk IDs, relevance scores, user_id, timestamp |
| Storage | PostgreSQL `audit_logs` table, immutable |
| Compliance | Đáp ứng yêu cầu audit cho dữ liệu nhạy cảm |

### Dependencies

| Dependency | Nguồn | Loại |
|------------|-------|------|
| Phase 2 + Phase 3 hoàn thành | Internal | Documents đã indexed trong Milvus + ES |
| Milvus 2.3+ | Infrastructure | Đã setup ở Phase 2 |
| Elasticsearch 8.x | Infrastructure | Đã setup ở Phase 2 |
| Reranker model endpoint | AIEP | BGE Reranker v2 M3 |
| LLM endpoint | AIEP | GPT-4 hoặc tương đương |
| Redis queue | Infrastructure | Retrieval Queue |

### Deliverables

| # | Deliverable | Mô tả |
|---|-------------|-------|
| D4.1 | Searcher service | Hybrid search (Milvus + ES) với RRF fusion |
| D4.2 | Reranker service | Cross-encoder reranking qua AIEP |
| D4.3 | LLM generation service | Answer generation từ context |
| D4.4 | Retrieval Worker | Celery worker cho retrieval pipeline |
| D4.5 | Graceful degradation | Fallback logic cho mọi tình huống |
| D4.6 | Circuit Breaker | Áp dụng cho mọi external dependencies |
| D4.7 | Query audit | Logging chi tiết cho CONFIDENTIAL KBs |
| D4.8 | Query logging | Metadata logging cho future evaluation module |

### Tiêu chí nghiệm thu (Acceptance Criteria)

- [ ] User gửi query → nhận câu trả lời dựa trên tài liệu trong KB
- [ ] Hybrid search (Vector + Fulltext) trả về kết quả merged
- [ ] RRF fusion hoạt động đúng với configurable weights
- [ ] Reranker cải thiện thứ tự kết quả so với search trực tiếp
- [ ] LLM sinh answer với source citations
- [ ] Khi ES down → fallback sang Vector Search only, user được thông báo
- [ ] Khi Milvus down → fallback sang Fulltext only, user được thông báo
- [ ] Khi Reranker down → skip reranking, kết quả vẫn trả về
- [ ] Circuit Breaker hoạt động đúng (open sau 5 failures/30s)
- [ ] Query trên CONFIDENTIAL KB được audit log đầy đủ
- [ ] Query P95 latency < 10s (end-to-end)
- [ ] Permission filter: user chỉ thấy kết quả từ KBs có quyền truy cập
- [ ] End-to-end tests cho retrieval pipeline

---

## Phase 5 — Integration & Polish (Week 9–10)

### Mục tiêu

Hoàn thiện sản phẩm với giao diện No-Code Pipeline Builder, hệ thống sharing/permissions, admin monitoring dashboard, user lifecycle management, và đảm bảo chất lượng toàn diện qua end-to-end testing và performance tuning.

### Tính năng chi tiết

#### 5.1 No-Code Pipeline Builder UI

| Hạng mục | Chi tiết |
|----------|----------|
| Ingestion config | Chọn chunking strategy, chunk size, overlap, embedding model qua UI |
| Retrieval config | Chọn search mode, fusion weights, reranker on/off, LLM model, temperature |
| Smart defaults | Pre-configured profiles cho common use cases (General Text, Technical Docs, Code Repository) |
| Advanced mode | Expose đầy đủ config cho power users |
| Preview | Cho phép test pipeline config với sample documents trước khi áp dụng |

#### 5.2 KB Sharing & Permissions

| Hạng mục | Chi tiết |
|----------|----------|
| Share KB | Owner share KB cho user cụ thể hoặc group |
| Permission levels | Read (query only), Write (upload docs), Manage (modify config, share) |
| Visibility | Public (mọi user truy cập), Private (chỉ owner), Custom (share cho users/groups cụ thể) |
| Revoke | Owner hoặc Admin revoke permission bất kỳ lúc nào |
| Audit | Mọi permission change được audit log |

#### 5.3 Smart Defaults

| Document Type | Chunking | Embedding | Search Mode |
|--------------|----------|-----------|-------------|
| PDF/Word (text-heavy) | Recursive semantic, 512 tokens | jinaai-v3 | Hybrid (0.6/0.4) |
| Excel/CSV | Row group | embed-multilingual-v3.0 | Hybrid (0.4/0.6) |
| Code | AST semantic | voyage_code | Vector-only |
| Mixed | Adaptive | Auto-select | Hybrid (0.6/0.4) |

#### 5.4 Query Logging (cho Future Evaluation Module)

| Hạng mục | Chi tiết |
|----------|----------|
| Logged metadata | Query text, retrieved chunk IDs + scores, reranker scores, final answer, total latency, per-step latency |
| Purpose | Cho phép future evaluation module consume mà không cần modify core |
| Storage | PostgreSQL `query_logs` table |
| Retention | 90 ngày (configurable) |

#### 5.5 Admin Monitoring Dashboard

| Metric | Mô tả |
|--------|-------|
| Active users | Số user active trong 7/30 ngày |
| KB usage | Số KB, tổng documents, tổng storage |
| Ingestion health | Success rate, fail rate, DLQ size, processing queue backlog |
| Query metrics | Queries per day, P50/P95 latency, top queried KBs |
| Resource utilization | Storage vs quota, worker utilization |
| Audit highlights | Recent permission changes, CONFIDENTIAL access |

#### 5.6 User Onboarding/Offboarding

| Flow | Chi tiết |
|------|----------|
| Onboarding | Self-registration (email/password hoặc OAuth2), default role = User, Admin có thể add vào groups |
| Offboarding | Admin deactivate → revoke sessions, xử lý KBs (transfer/archive/delete), revoke shared permissions |
| Dormant | 90 ngày không login → flag `DORMANT`, Admin notification |

#### 5.7 Data Export/Portability

| Hạng mục | Chi tiết |
|----------|----------|
| KB export | Documents gốc + metadata + pipeline config → ZIP package |
| Audit export | Audit logs theo time range → CSV/JSON |
| Không bao gồm | Vector embeddings, search index (sẽ re-generate khi import) |

#### 5.8 End-to-End Testing

| Test category | Chi tiết |
|---------------|----------|
| Happy path | Upload → Ingest → Query → Answer cho mỗi document type |
| Error scenarios | Invalid file, oversized file, corrupted file, service down |
| Permission | User chỉ thấy KBs/docs có quyền, admin thấy tất cả |
| Degradation | Query khi Milvus/ES/Reranker/LLM down |
| Concurrent | Multiple users upload/query đồng thời |
| Data lifecycle | Archive → Restore → Delete → Purge flow |

#### 5.9 Performance Tuning

| Metric | Target |
|--------|--------|
| Query P95 latency | < 10s end-to-end |
| Ingestion throughput | ≥ 10 documents/phút (tùy document size) |
| Concurrent users | ≥ 50 concurrent queries |
| Worker scale | HPA auto-scale response time < 30s |

### Dependencies

| Dependency | Nguồn | Loại |
|------------|-------|------|
| Phase 1–4 hoàn thành | Internal | Toàn bộ backend APIs |
| Frontend framework | Technology | React/Vue cho UI |
| Monitoring stack | Infrastructure | Prometheus/Grafana cho dashboard |

### Deliverables

| # | Deliverable | Mô tả |
|---|-------------|-------|
| D5.1 | No-Code Pipeline Builder UI | Giao diện cấu hình pipeline |
| D5.2 | KB sharing UI & APIs | Sharing/permissions management |
| D5.3 | Smart defaults | Pre-configured profiles |
| D5.4 | Query logging service | Metadata logging cho evaluation |
| D5.5 | Admin monitoring dashboard | Real-time metrics dashboard |
| D5.6 | User lifecycle management | Onboarding/offboarding flows |
| D5.7 | Data export | KB export ZIP, audit export CSV/JSON |
| D5.8 | E2E test suite | Comprehensive test coverage |
| D5.9 | Performance report | Benchmark results & tuning documentation |
| D5.10 | Kubernetes deployment | HPA, health checks, probes, production-ready config |

### Tiêu chí nghiệm thu (Acceptance Criteria)

- [ ] User có thể cấu hình pipeline hoàn toàn qua UI, không cần viết code
- [ ] Smart defaults hoạt động — user mới bắt đầu ngay mà không cần hiểu chi tiết
- [ ] KB sharing hoạt động — owner share, user thấy shared KBs
- [ ] Permission enforcement chính xác ở mọi level
- [ ] Admin dashboard hiển thị real-time metrics
- [ ] Onboarding flow: đăng ký → tạo KB → upload → query trong < 1 giờ
- [ ] Offboarding flow: deactivate user → xử lý KBs → revoke sessions hoàn tất
- [ ] Data export: KB export ZIP và audit export CSV/JSON hoạt động
- [ ] E2E tests pass rate ≥ 95%
- [ ] Query P95 latency < 10s
- [ ] Hệ thống chịu được ≥ 50 concurrent queries
- [ ] Kubernetes deployment với HPA, health checks hoạt động
- [ ] Documentation hoàn chỉnh cho user guide và admin guide

---

## Ma trận phụ thuộc tổng hợp

| Phase | Phụ thuộc vào | Blocking? |
|-------|---------------|-----------|
| Phase 1 | Infrastructure setup (PostgreSQL, MinIO, Redis) | Có — phải setup trước |
| Phase 2 | Phase 1 + Milvus + Elasticsearch + AIEP (embedding) | Có — cần auth, KB, document APIs |
| Phase 3 | Phase 2 + AIEP (thêm models) + OCR/Whisper | Có — cần ingestion pipeline core |
| Phase 4 | Phase 2 (tối thiểu) + AIEP (reranker, LLM) | Có — cần documents đã indexed |
| Phase 5 | Phase 1–4 | Có — cần toàn bộ backend |

## Tổng kết Timeline

```
Week 1  ████████ Phase 1: Core Foundation
Week 2  ████████
Week 3  ████████ Phase 2: Ingestion Pipeline
Week 4  ████████
Week 5  ████████ Phase 3: Extended Ingestion
Week 6  ████████
Week 7  ████████ Phase 4: Retrieval Pipeline
Week 8  ████████
Week 9  ████████ Phase 5: Integration & Polish
Week 10 ████████
```
