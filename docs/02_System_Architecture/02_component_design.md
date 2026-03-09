# Thiết kế thành phần — RAG Service QuickWin

[CẬP NHẬT: 09/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.1) · `architecture.md` (v4.1.0)

---

## 1. Tổng quan thành phần

Hệ thống gồm 4 nhóm thành phần chính:

```
┌─ API Gateway ──────────────────────────────────┐
│  Upload Middleware · Push to Queue · Management │
└────────────────────────────────────────────────┘
┌─ Processing Services ─────────────────────────────────────────────┐
│  Parser · Content Segmenter · Chunker · Embedder · Indexer        │
│  Query Processor · Searcher · Reranker · LLM Service              │
└───────────────────────────────────────────────────────────────────┘
┌─ Queue & Workers ─────────────────────────┐
│  Redis Queues · Ingestion/Retrieval Workers │
└────────────────────────────────────────────┘
┌─ Data Layer ──────────────────────────────────┐
│  PostgreSQL · Milvus · Elasticsearch · MinIO  │
└───────────────────────────────────────────────┘
```

---

## 2. API Gateway

### 2.1 Upload Middleware

| Thuộc tính | Giá trị |
|-----------|---------|
| **Trách nhiệm** | Validate file, check conflict, store object, save metadata |
| **Replicas** | 3 |
| **Stateless** | Có |

**Luồng xử lý:**

1. **Validation** — Kiểm tra file type, file size (tối đa 200 MB), KB tồn tại
2. **Generate ID** — `id = hash(kb_id + ":" + filename)` — deterministic, dễ check conflict
3. **Check conflict** — Query PostgreSQL theo ID
4. **Xử lý conflict:**

| Case | Điều kiện | Hành động |
|------|-----------|-----------|
| **CREATE** | Document không tồn tại | Tạo mới record + upload MinIO + push queue |
| **CONFLICT** | Tồn tại, `is_active = TRUE` | Return HTTP 409 với options: SKIP / RENAME / REPLACE |
| **REACTIVATE** | Tồn tại, `is_active = FALSE` | Kích hoạt lại + update content mới |

5. **Store** — Upload file vào MinIO (`rag-storage/{kb_id}/documents/{doc_id_hash}.{ext}`)
6. **Save metadata** — Lưu record vào PostgreSQL (`uploaded_documents`)
7. **Push queue** — Đẩy message vào Ingestion Queue

**Conflict Resolution Options:**

| Option | Hành động |
|--------|-----------|
| **SKIP** | Không làm gì, giữ nguyên file cũ |
| **RENAME** | User đổi tên file → tạo ID mới → retry as CREATE |
| **REPLACE** | Ghi đè content mới + xóa chunks cũ + re-process pipeline |

### 2.2 Push to Queue Service

| Thuộc tính | Giá trị |
|-----------|---------|
| **Trách nhiệm** | Đẩy request vào đúng queue (Ingestion/Retrieval) |
| **Stateless** | Có |

**Cơ chế hoạt động:**

1. API tạo record trong DB với `status = "pending"`
2. Push chỉ `request_id` vào queue
3. Return response xác nhận request đã được gửi

**Xử lý cancel:**

- API update DB: `status = "cancelled"`
- Worker nhận message → query DB → thấy `"cancelled"` → skip, ack message

### 2.3 Management Service

| Thuộc tính | Giá trị |
|-----------|---------|
| **Trách nhiệm** | CRUD cho User, Group, KB, Pipeline Config, Permissions |
| **Replicas** | 2 |
| **Stateless** | Có |

**Phạm vi quản lý:**

| Domain | Chức năng |
|--------|-----------|
| **User/Group** | CRUD user, assign group, onboarding/offboarding |
| **Knowledge Base** | Tạo/sửa/xóa KB, thay đổi visibility, export |
| **Pipeline Config** | Cấu hình ingestion pipeline + retrieval pipeline per KB |
| **Permissions** | Share KB cho user/group, quản lý KB-level permissions |
| **Quota** | Quản lý quota per tenant/user (KB count, storage, rate limit) |

---

## 3. Processing Services

Mọi processing service đều **stateless**, được gọi tuần tự bởi worker, và gọi AI models qua **AIEP** (AI Endpoint Platform).

### 3.1 Parser Service

| Thuộc tính | Giá trị |
|-----------|---------|
| **Input** | File path (MinIO) |
| **Output** | Extracted text/content |
| **Gọi bởi** | Ingestion Worker |

**Parser theo loại file:**

| Nhóm file | File types | Parser method | Output format |
|-----------|------------|---------------|---------------|
| **PDF** | `.pdf` | pypdf | text |
| **Document** | `.docx`, `.doc` | unstructured | text |
| **Spreadsheet** | `.xlsx`, `.xls`, `.csv` | pandas | json |
| **Image** | `.png`, `.jpg`, `.jpeg` | VLM (GPT-4 Vision) | text |
| **Audio** | `.mp3`, `.wav`, `.m4a` | Whisper (whisper-large-v3) | text |
| **Code** | `.py`, `.js`, `.java`, v.v. | tree-sitter | AST |
| **HTML** | `.html` | unstructured | text |

### 3.2 Content Segmenter

| Thuộc tính | Giá trị |
|-----------|---------|
| **Input** | Parsed content từ Parser |
| **Output** | Danh sách segments, mỗi segment có `content_type` label |
| **Gọi bởi** | Ingestion Worker |
| **Vị trí trong pipeline** | Giữa Parser và Chunker |

> Module tự động nhận diện và tách mixed content trong document, gắn label cho từng segment trước khi đưa vào Chunker/Embedder.

**Content types được hỗ trợ:**

| Content Type | Label | Chunking Strategy áp dụng | Embedding Model áp dụng |
|-------------|-------|---------------------------|------------------------|
| Pure Text | `TEXT` | Recursive semantic | jinaai-v3 |
| Table / Structured Data | `TABLE` | Row group | embed-multilingual-v3.0 |
| Code | `CODE` | AST semantic | voyage_code |
| Mixed (text + table) | `MIXED` | Adaptive | Theo segment sau khi tách |
| Image Caption / OCR Text | `IMAGE_TEXT` | Recursive semantic | jinaai-v3 |

**Detection approach:**

| Phase | Phương pháp | Mô tả |
|-------|-------------|-------|
| **Phase 1** (Rule-based) | Structural cues | HTML tags (`<table>`, `<code>`), PDF layout analysis (bounding boxes, font patterns), file metadata. Ưu tiên vì cost thấp, latency thấp, deterministic |
| **Phase 2** (ML-enhanced, optional) | Lightweight classifier | Cho edge cases rule-based không handle tốt (ví dụ: table format bằng spaces/tabs) |

**Boundary handling:**

- Khi segment nằm ở ranh giới 2 loại content → giữ overlap context: text segment bao gồm 1-2 câu cuối trước bảng, table segment bao gồm caption/header text phía trên
- Mỗi segment output bao gồm: `content`, `content_type`, `source_location` (page, position), `context_before`, `context_after`

### 3.3 Chunker Service

| Thuộc tính | Giá trị |
|-----------|---------|
| **Input** | Segments + Config (từ Content Segmenter) |
| **Output** | Chunks |
| **Gọi bởi** | Ingestion Worker |

**Chunking strategy theo content type:**

| Content Type | Method | Tham số chính |
|-------------|--------|---------------|
| **Text** | `recursive_semantic` | `chunk_size: 512`, `chunk_overlap: 50`, separators: `["\n\n", "\n", ". ", " "]`, length function: `token_count` |
| **Table** | `row_group` | `rows_per_chunk: 20`, `include_header: true`, `overlap_rows: 2`, output: `markdown_table` |
| **Code** | `ast_semantic` | `granularity: function`, `max_chunk_size: 1000`, `include_context: true`, `preserve_imports: true` |
| **Mixed** | `adaptive` | `detect_boundaries: true`, `fallback: "text"` — tự động detect rồi áp dụng strategy phù hợp |

### 3.4 Embedder Service

| Thuộc tính | Giá trị |
|-----------|---------|
| **Input** | Chunks + Model config |
| **Output** | Vectors (dimension 3072) |
| **Gọi bởi** | Ingestion Worker / Retrieval Worker |

**Multi-model embedding — model được chọn tự động dựa trên `content_type` label:**

| Content Type | Model | Dimension | Batch Size | Max Tokens |
|-------------|-------|-----------|------------|------------|
| **Text / Image_Text** | jinaai-v3 | 3072 | 100 | 8191 |
| **Table** | embed-multilingual-v3.0 | 3072 | 100 | 8191 |
| **Code** | voyage_code | 3072 | 100 | 8191 |

- Tất cả model gọi qua **AIEP** (AI Endpoint Platform)
- `normalize: true` cho mọi model
- Table embedding sử dụng prefix: `"Represent this table for retrieval: "`

### 3.5 Indexer Service

| Thuộc tính | Giá trị |
|-----------|---------|
| **Input** | Chunks + Vectors |
| **Output** | Indexed data trong Milvus + Elasticsearch |
| **Gọi bởi** | Ingestion Worker |

**Indexing strategy: `multi_collection`**

**Milvus (Vector DB):**

| Collection | Index Type | Metric | Partition Key |
|-----------|-----------|--------|---------------|
| `kb_text` | AUTOINDEX | COSINE | `source_id` |
| `kb_table` | AUTOINDEX | COSINE | `source_id` |
| `kb_code` | AUTOINDEX | COSINE | `language` |

**Elasticsearch (Fulltext):**

| Index | Analyzer |
|-------|----------|
| `kb_text_keyword` | `vietnamese` |
| `kb_table_keyword` | `standard` |
| `kb_code_keyword` | `standard` |

### 3.6 Query Processor

| Thuộc tính | Giá trị |
|-----------|---------|
| **Input** | Query + Config |
| **Output** | Processed query |
| **Gọi bởi** | Retrieval Worker |
| **Optional** | Có — có thể bỏ qua nếu không cần expansion/rewrite |

**Chức năng:**

| Feature | Mặc định | Mô tả |
|---------|----------|-------|
| Language detection | Enabled | Detect ngôn ngữ query, default: `vi` |
| Query expansion | Disabled | Mở rộng query bằng LLM (GPT-4o-mini), tối đa 3 expansions |
| Query rewrite | Disabled | Viết lại query bằng LLM cho rõ nghĩa hơn |

### 3.7 Searcher Service

| Thuộc tính | Giá trị |
|-----------|---------|
| **Input** | Query vector + Config |
| **Output** | Search results (merged + deduplicated) |
| **Gọi bởi** | Retrieval Worker |

**Hybrid Search:**

| Thành phần | Cấu hình |
|-----------|----------|
| **Vector Search** (Milvus) | `top_k_per_collection: 20`, `score_threshold: 0.5`, metric: COSINE |
| **Text Search** (Elasticsearch) | `top_k_per_collection: 20`, fields: `[content, metadata.title]`, boost title: 1.5 |
| **RRF Fusion** | `rrf_k: 60`, weights: vector `0.6` / text `0.4` |
| **Merge** | Strategy: interleave, score normalization: min_max, dedup: content_hash (threshold 0.95) |

**Permission filter** được áp dụng tại search level:
- `is_active = TRUE`
- KB permission check (public/private/custom)
- Document permission check (inherit từ KB hoặc override)

**Graceful Degradation:**

| Tình huống | Fallback |
|-----------|----------|
| Elasticsearch down | Chỉ dùng Milvus (vector search only) |
| Milvus down | Chỉ dùng Elasticsearch (fulltext only) |
| Cả hai down | Trả lỗi có structured error message |

### 3.8 Reranker Service

| Thuộc tính | Giá trị |
|-----------|---------|
| **Input** | Search results + Config |
| **Output** | Reranked results |
| **Gọi bởi** | Retrieval Worker |
| **Optional** | Có — skip-able khi reranker service không khả dụng |

| Tham số | Giá trị |
|---------|---------|
| Model | BGE Reranker v2 M3 (cross-encoder) |
| Top K | 10 |
| Batch Size | 32 |
| Score Threshold | 0.3 |

### 3.9 LLM Service

| Thuộc tính | Giá trị |
|-----------|---------|
| **Input** | Context (retrieved chunks) + Query |
| **Output** | Generated answer |
| **Gọi bởi** | Retrieval Worker |

| Tham số | Giá trị |
|---------|---------|
| Model | GPT-4 (hoặc tương đương qua AIEP) |
| Temperature | 0.7 |
| Timeout | 30s |

---

## 4. Storage Architecture

### 4.1 PostgreSQL (Metadata & Config)

```
PostgreSQL
├── User Management
│   ├── tenants          — Quản lý tenant
│   ├── users            — Quản lý user
│   ├── groups           — Quản lý group
│   ├── user_groups      — Gán user vào group
│   └── audit_logs       — Immutable audit trail
│
├── RAG Data
│   ├── knowledge_bases      — Quản lý KB
│   ├── uploaded_documents   — Quản lý document (soft delete)
│   ├── chunks               — Lưu trữ chunk metadata
│   └── kb_access            — KB-level permissions
│
└── Pipeline Config
    ├── ingestion_pipelines   — Cấu hình Ingestion Pipeline
    ├── retrieval_pipelines   — Cấu hình Retrieval Pipeline
    └── pipeline_runs         — Tracking job execution
```

### 4.2 Milvus (Vector Search)

- 3 collections tách biệt: `kb_text`, `kb_table`, `kb_code`
- Index type: AUTOINDEX, Metric: COSINE
- Mỗi vector dimension: 3072
- Fields: `chunk_id`, `embedding`, `document_id`, `is_active`, `permissions`

### 4.3 Elasticsearch (Fulltext Search)

- 3 indices: `kb_text_keyword`, `kb_table_keyword`, `kb_code_keyword`
- Vietnamese analyzer cho text index
- Fields: `chunk_id`, `content`, `document_id`, `is_active`, `permissions`

### 4.4 MinIO (File Storage)

- Path format: `rag-storage/{kb_id}/documents/{doc_id_hash}.{ext}`
- Soft delete: file vẫn giữ trong MinIO khi document bị soft delete
- Purge: xóa vĩnh viễn khỏi MinIO sau retention period (30 ngày mặc định)

### 4.5 Redis (Message Queue)

- 2 queues: Ingestion Queue + Retrieval Queue
- Ephemeral — không backup
- Tasks retry từ persistent state (PostgreSQL) nếu mất

---

## 5. Soft Delete & Restore

```
SOFT DELETE:
  • Set is_active = FALSE
  • Set deleted_at = NOW()
  • KHÔNG xóa record, KHÔNG xóa file trong MinIO
  • Chunks đánh dấu is_active = FALSE → loại khỏi search results

RESTORE (từ Trash UI):
  • Set is_active = TRUE
  • Clear deleted_at
  • Không cần upload lại (file vẫn còn trong MinIO)
  • Chunks được reactivate → tham gia search results trở lại

AUTO PURGE (sau retention period):
  • Xóa vĩnh viễn khỏi PostgreSQL, MinIO, Milvus, Elasticsearch
  • Không thể phục hồi
  • Retention period mặc định: 30 ngày (configurable per tenant)
```

---

## 6. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_high_level_architecture.md](01_high_level_architecture.md) | Kiến trúc tổng quan |
| [03_api_design.md](03_api_design.md) | Đặc tả API endpoints |
| [04_pipeline_design.md](04_pipeline_design.md) | Thiết kế pipeline chi tiết |
| [05_deployment_architecture.md](05_deployment_architecture.md) | Kiến trúc triển khai |
