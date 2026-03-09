# Thiết kế Pipeline — RAG Service QuickWin

[CẬP NHẬT: 09/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.1, Section 6-7) · `architecture.md` (v4.1.0, Section 5, 8-9)

---

## 1. Tổng quan Pipeline

Hệ thống có 2 pipeline chính, mỗi pipeline được xử lý bởi dedicated worker thông qua queue riêng:

| Pipeline | Queue | Worker | Chức năng |
|----------|-------|--------|-----------|
| **Ingestion Pipeline** | Ingestion Queue | Ingestion Workers (min 2, max 20) | Xử lý document: parse → segment → chunk → embed → index |
| **Retrieval Pipeline** | Retrieval Queue | Retrieval Workers (min 2, max 10) | Xử lý query: process → embed → search → rerank → generate |

**Quy tắc chung:**
- Không có queue giữa các step — sequential calls trong worker
- Config đi kèm trong request message
- Mỗi pipeline config được lưu per KB, có thể tùy chỉnh

---

## 2. Ingestion Pipeline

### 2.1 Pipeline Flow

```
Document → Parser → Content Segmenter → Chunker → Embedder → Indexer
```

```
┌─────────────────────────────────────────────────────────────────────┐
│                     INGESTION PIPELINE FLOW                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  Upload Middleware → Ingestion Queue → Ingestion Worker             │
│                                                                     │
│  For each document in request:                                      │
│                                                                     │
│  ┌──────────┐   ┌───────────┐   ┌─────────┐   ┌────────┐  ┌─────┐│
│  │  Parser   │──▶│  Content   │──▶│ Chunker │──▶│Embedder│──▶│Index││
│  │  Service  │   │ Segmenter │   │ Service │   │Service │  │er   ││
│  └──────────┘   └───────────┘   └─────────┘   └────────┘  └─────┘│
│       │              │              │              │           │    │
│       ▼              ▼              ▼              ▼           ▼    │
│   Đọc file      Nhận diện       Chia nhỏ      Tạo vector   Index  │
│   từ MinIO,     content types,  theo strategy  embedding    vào    │
│   extract       gắn label       phù hợp       (multi-      Milvus │
│   nội dung      (TEXT/TABLE/    từng type      model)       + ES   │
│                 CODE/IMAGE)                                        │
│                                                                     │
│  ⚠️ Sequential calls — KHÔNG có queue giữa các services            │
│  ⚠️ Update document status trong PostgreSQL sau mỗi step           │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 Ingestion Queue Message

```json
{
  "request_id": "request_001",
  "document_ids": ["doc_hash_1", "doc_hash_2"],
  "kb_id": "kb_001",
  "pipeline_config": "pipeline_001",
  "user_context": {
    "user_id": "user_001",
    "tenant_id": "tenant_001"
  }
}
```

### 2.3 Ingestion Pipeline Configuration

```json
{
  "parser": {
    "pdf":         { "method": "pypdf", "lang": "Vietnamese", "output_format": "text" },
    "image":       { "method": "vlm", "llm_id": "gpt-4-vision", "output_format": "text" },
    "audio":       { "method": "whisper", "llm_id": "whisper-large-v3", "output_format": "text" },
    "document":    { "method": "unstructured", "output_format": "text" },
    "spreadsheet": { "method": "pandas", "output_format": "json" },
    "code":        { "method": "treesitter", "output_format": "ast" }
  },

  "chunking": {
    "text": {
      "method": "recursive_semantic",
      "chunk_size": 512,
      "chunk_overlap": 50,
      "separators": ["\n\n", "\n", ". ", " "],
      "length_function": "token_count",
      "preserve_metadata": true
    },
    "table": {
      "method": "row_group",
      "rows_per_chunk": 20,
      "include_header": true,
      "overlap_rows": 2,
      "preserve_structure": true,
      "output_format": "markdown_table"
    },
    "code": {
      "method": "ast_semantic",
      "granularity": "function",
      "max_chunk_size": 1000,
      "include_context": true,
      "preserve_imports": true
    },
    "mixed": {
      "method": "adaptive",
      "detect_boundaries": true,
      "fallback": "text"
    }
  },

  "embedding": {
    "text":  { "model": "jinaai-v3",              "dimension": 3072, "batch_size": 100, "max_tokens": 8191, "normalize": true },
    "table": { "model": "embed-multilingual-v3.0", "dimension": 3072, "batch_size": 100, "max_tokens": 8191, "normalize": true, "prefix": "Represent this table for retrieval: " },
    "code":  { "model": "voyage_code",             "dimension": 3072, "batch_size": 100, "max_tokens": 8191, "normalize": true }
  },

  "indexing": {
    "strategy": "multi_collection",
    "vector_db": {
      "type": "milvus",
      "collections": {
        "text":  { "name": "kb_text",  "index_type": "AUTOINDEX", "metric_type": "COSINE", "partition_key": "source_id" },
        "table": { "name": "kb_table", "index_type": "AUTOINDEX", "metric_type": "COSINE", "partition_key": "source_id" },
        "code":  { "name": "kb_code",  "index_type": "AUTOINDEX", "metric_type": "COSINE", "partition_key": "language" }
      }
    },
    "text_db": {
      "type": "elasticsearch",
      "indices": {
        "text":  { "name": "kb_text_keyword",  "analyzer": "vietnamese" },
        "table": { "name": "kb_table_keyword", "analyzer": "standard" },
        "code":  { "name": "kb_code_keyword",  "analyzer": "standard" }
      }
    }
  }
}
```

### 2.4 Document Status Transitions

```
                    ┌──────────┐
                    │  PENDING │
                    └────┬─────┘
                         │ Worker pick up
                         ▼
                    ┌──────────────┐
              ┌─────│  PROCESSING  │─────┐
              │     └──────────────┘     │
              │                          │
         Thành công                  Thất bại
              │                          │
              ▼                          ▼
        ┌───────────┐            ┌──────────┐
        │ COMPLETED │            │  FAILED  │──── retry ──→ PROCESSING
        └───────────┘            └──────────┘
                                       │
                                  DLQ (>3 retries)
                                       │
                                       ▼
                                ┌────────────┐
                                │  DLQ_ITEM  │──── Admin review
                                └────────────┘

        ┌─────────────────┐
        │ PARTIAL_FAILED  │──── retry chunks lỗi ──→ PROCESSING
        └─────────────────┘
```

---

## 3. Retrieval Pipeline

### 3.1 Pipeline Flow

```
Query → Query Processor → Embedder → Searcher → Reranker → LLM → Response
```

```
┌─────────────────────────────────────────────────────────────────────┐
│                     RETRIEVAL PIPELINE FLOW                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  Query Request → Retrieval Queue → Retrieval Worker                 │
│                                                                     │
│  ┌──────────┐  ┌────────┐  ┌──────────┐  ┌────────┐  ┌─────────┐ │
│  │  Query   │─▶│Embedder│─▶│ Searcher │─▶│Reranker│─▶│   LLM   │ │
│  │Processor │  │Service │  │ Service  │  │Service │  │ Service  │ │
│  │(optional)│  │        │  │          │  │(opt.)  │  │          │ │
│  └──────────┘  └────────┘  └──────────┘  └────────┘  └─────────┘ │
│       │            │            │             │            │       │
│       ▼            ▼            ▼             ▼            ▼       │
│   Expansion/   Query       Milvus +       Cross-       Sinh câu  │
│   Rewrite      vector      ES search +    encoder      trả lời   │
│   (LLM)        (multi-    RRF fusion +   reranking    từ context │
│                model)     Permission                              │
│                            filter                                  │
│                                                                     │
│  ⚠️ Sequential calls — KHÔNG có queue giữa các services            │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 Retrieval Queue Message

```json
{
  "job_id": "query_001",
  "query": "Doanh thu Q3 2024 là bao nhiêu?",
  "kb_id": "kb_001",
  "pipeline_config": {
    "search": { "mode": "hybrid", "vector_weight": 0.6, "text_weight": 0.4 },
    "query_processing": { "methods": ["query_expansion"] },
    "retrieval": { "top_k": 10 },
    "reranking": { "enabled": true, "model": "bge-reranker-v2-m3" },
    "llm": { "model": "gpt-4", "temperature": 0.7 }
  },
  "user_context": {
    "user_id": "user_001",
    "groups": ["finance"]
  }
}
```

### 3.3 Retrieval Pipeline Configuration

```json
{
  "query_processing": {
    "enabled": true,
    "language_detection": { "enabled": true, "default_language": "vi" },
    "query_expansion": { "enabled": false, "method": "llm", "llm_config": { "model": "gpt-4o-mini", "max_expansions": 3 } },
    "query_rewrite": { "enabled": false, "method": "llm" }
  },

  "embedding": {
    "strategy": "multi_model",
    "models": {
      "text":  { "model": "jinaai-v3",              "dimension": 3072, "normalize": true, "max_tokens": 8191 },
      "table": { "model": "embed-multilingual-v3.0", "dimension": 3072, "normalize": true, "max_tokens": 8191, "prefix": "Represent this query for table retrieval: " },
      "code":  { "model": "voyage_code",             "dimension": 3072, "normalize": true, "max_tokens": 8191 }
    },
    "parallel_embedding": true
  },

  "search": {
    "mode": "hybrid",
    "vector_search": { "enabled": true, "top_k_per_collection": 20, "score_threshold": 0.5, "metric_type": "COSINE" },
    "text_search":   { "enabled": true, "top_k_per_collection": 20, "analyzer": "auto", "fields": ["content", "metadata.title"], "boost": { "content": 1.0, "metadata.title": 1.5 } },
    "hybrid": { "fusion_method": "rrf", "rrf_k": 60, "weights": { "vector": 0.6, "text": 0.4 } },
    "collections": { "search_all": true, "include": ["text", "table", "code"], "collection_weights": { "text": 1.0, "table": 1.0, "code": 1.0 } }
  },

  "merge": {
    "strategy": "interleave",
    "score_normalization": "min_max",
    "deduplication": { "enabled": true, "method": "content_hash", "similarity_threshold": 0.95 },
    "max_results_before_rerank": 100
  },

  "reranking": {
    "enabled": true,
    "model": "bge-reranker-v2-m3",
    "top_k": 10,
    "batch_size": 32,
    "score_threshold": 0.3
  },

  "output": {
    "top_k": 10,
    "include_metadata": true,
    "include_scores": true,
    "include_source": true,
    "group_by_document": false
  }
}
```

### 3.4 Permission Filter Flow

Áp dụng tại Searcher Service, 2 lớp filter:

```
Layer 1: KB Permission Check (API Level)
  ├── KB visibility = public   → Mọi user trong tenant OK
  ├── KB visibility = private  → Chỉ KB owner
  └── KB visibility = custom   → Check kb_access table
  ❌ Không có quyền → 403 Forbidden

Layer 2: Document Filter (Search Level - Milvus/ES)
  MUST: is_active = TRUE
  AND (at least one):
  ├── permission_type = public   → OK (đã pass KB check)
  ├── permission_type = private  → owner_id = current_user
  └── permission_type = custom   → user in allowed_users/groups
```

### 3.5 Graceful Degradation

| Tình huống | Hành vi |
|-----------|---------|
| Elasticsearch down | Fallback sang chỉ Milvus (vector search only) |
| Milvus down | Fallback sang chỉ Elasticsearch (fulltext only) |
| Reranker down | Skip reranking, trả kết quả search trực tiếp |
| LLM down | Trả search results không có generated answer |
| Cả Milvus + ES down | Trả structured error message |

---

## 4. Content Type Detection & Segmentation

> Module nằm giữa Parser và Chunker trong Ingestion Pipeline.

### 4.1 Supported Content Types

| Content Type | Label | Chunking Strategy | Embedding Model |
|-------------|-------|-------------------|-----------------|
| Pure Text | `TEXT` | Recursive semantic | jinaai-v3 |
| Table / Structured Data | `TABLE` | Row group | embed-multilingual-v3.0 |
| Code | `CODE` | AST semantic | voyage_code |
| Mixed (text + table) | `MIXED` | Adaptive | Theo segment sau khi tách |
| Image Caption / OCR Text | `IMAGE_TEXT` | Recursive semantic | jinaai-v3 |

### 4.2 Detection Approach

| Phase | Phương pháp | Ưu tiên |
|-------|-------------|---------|
| **Phase 1** — Rule-based | Structural cues: HTML tags (`<table>`, `<code>`), PDF layout analysis (bounding boxes, font patterns), file metadata | Mặc định — cost thấp, latency thấp, deterministic |
| **Phase 2** — ML-enhanced (optional) | Lightweight classifier cho edge cases | Bổ sung khi rule-based không đủ |

### 4.3 Segment Output Format

Mỗi segment output bao gồm:

```json
{
  "content": "Nội dung segment...",
  "content_type": "TABLE",
  "source_location": { "page": 5, "position": { "top": 120, "left": 50 } },
  "context_before": "Bảng dưới đây thể hiện doanh thu theo quý:",
  "context_after": "Tổng cộng doanh thu năm 2024 đạt..."
}
```

### 4.4 Boundary Handling

- Khi segment nằm ở ranh giới giữa 2 loại content → giữ **overlap context**
- Text segment bao gồm 1-2 câu cuối trước bảng
- Table segment bao gồm caption/header text phía trên
- Đảm bảo không mất ngữ cảnh khi tách content

---

## 5. Error Handling & Retry Strategy

### 5.1 Ingestion Pipeline

| Khía cạnh | Chính sách |
|-----------|-----------|
| **Retry** | Tối đa 3 lần, exponential backoff (2s → 4s → 8s) cho mỗi step (parse, segment, chunk, embed, index) |
| **Failure** | Sau 3 lần fail → mark `FAILED` với error message chi tiết (step, error type, timestamp) |
| **Manual Retry** | User chọn document `FAILED` trên UI → trigger retry từ step bị lỗi (không cần chạy lại từ đầu) |
| **Dead Letter Queue** | Document fail liên tục (>3 retries) → đẩy vào DLQ để Admin review |
| **Partial Failure** | 95/100 chunks OK, 5 fail → mark `PARTIAL_FAILED`, cho phép retry chỉ 5 chunks lỗi |

### 5.2 Retrieval Pipeline

| Khía cạnh | Chính sách |
|-----------|-----------|
| **Retry** | Tối đa 2 lần cho external calls (embedding, reranker, LLM) |
| **Timeout** | Embedding: 5s · Vector Search: 3s · Fulltext Search: 3s · Reranker: 5s · LLM: 30s |
| **Graceful Degradation** | Xem Section 3.5 |
| **Error Response** | Structured error message (error code + human-readable message + suggestion) — không fail im lặng |

### 5.3 Infrastructure Resilience

| Khía cạnh | Chính sách |
|-----------|-----------|
| **Circuit Breaker** | Áp dụng cho mọi external dependency (AIEP, Milvus, ES). Threshold: 5 failures trong 30s → open 60s → half-open → test → close/re-open |
| **Correlation ID** | Mỗi request gắn unique ID, trace xuyên suốt mọi step |
| **Structured Logging** | JSON format: `correlation_id`, `step`, `status`, `duration_ms`, `error_type`, `error_message` |
| **Health Checks** | Mỗi service expose `/health`. K8s liveness/readiness probes dựa trên health của dependencies |
| **Alerting** | Alert khi: circuit breaker open, DLQ size > threshold, queue backlog > threshold, error rate > 5% trong 5 phút |

---

## 6. Query Logging (cho future Evaluation Module)

Mỗi query log đầy đủ metadata phục vụ future evaluation module:

| Field | Mô tả |
|-------|-------|
| `query_id` | ID query |
| `query_text` | Nội dung query gốc |
| `kb_id` | KB được truy vấn |
| `retrieved_chunks` | Danh sách chunk IDs + relevance scores |
| `reranker_scores` | Scores sau reranking |
| `final_answer` | Câu trả lời LLM sinh ra |
| `total_latency_ms` | Tổng thời gian xử lý |
| `per_step_latency` | Latency từng step (query_processing, embedding, search, reranking, llm) |
| `search_mode` | Hybrid/vector/fulltext |
| `correlation_id` | Trace ID |

> Core service log sẵn metadata — evaluation module tương lai consume mà không cần modify core.

---

## 7. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_high_level_architecture.md](01_high_level_architecture.md) | Kiến trúc tổng quan |
| [02_component_design.md](02_component_design.md) | Thiết kế thành phần |
| [03_api_design.md](03_api_design.md) | Thiết kế API |
| [05_deployment_architecture.md](05_deployment_architecture.md) | Kiến trúc triển khai |
