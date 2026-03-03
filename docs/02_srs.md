# SRS — RAG Service QuickWin

## Software Requirements Specification

**Version:** 1.2
**Date:** 2025-03-03
**Author:** Product Strategist Agent
**Input:** `00-project-brief-v2.md`, `architecture.md`, `01_prd.md`
**Status:** Draft — Pending Human Review

> **Quan hệ với PRD:** Tài liệu này là **single source of truth** cho technical specifications.
> PRD ([01_prd.md](01_prd.md)) định nghĩa business context (WHY/WHAT): scope, priorities, business rules, edge cases.
> SRS định nghĩa technical implementation (HOW): functional specs, API design, data model, NFRs.
> Cross-references: PRD Section 7 (Business Rules) → SRS implements. PRD Section 9 (Edge Cases) → SRS handles.

---

## Table of Contents

- [1. Introduction](#1-introduction)
- [2. System Overview](#2-system-overview)
- [3. System Actors](#3-system-actors)
- [4. Functional Requirements](#4-functional-requirements)
  - [4.1 Authentication & Authorization](#41-authentication--authorization)
  - [4.2 Knowledge Base Management](#42-knowledge-base-management)
  - [4.3 Document Management](#43-document-management)
  - [4.4 Ingestion Pipeline](#44-ingestion-pipeline)
  - [4.5 Retrieval Pipeline](#45-retrieval-pipeline)
  - [4.6 Pipeline Configuration](#46-pipeline-configuration)
  - [4.7 KB Sharing & Permissions](#47-kb-sharing--permissions)
  - [4.8 Audit & Governance](#48-audit--governance)
  - [4.9 Admin Operations](#49-admin-operations)
- [5. External Interface Requirements](#5-external-interface-requirements)
- [6. Data Requirements](#6-data-requirements)
- [7. Non-Functional Requirements](#7-non-functional-requirements)
- [8. System Constraints](#8-system-constraints)
- [9. Appendix — State Diagrams](#9-appendix--state-diagrams)
- [10. Cross-Reference to PRD](#10-cross-reference-to-prd)

---

## 1. Introduction

### 1.1 Purpose

Tài liệu này mô tả chi tiết các yêu cầu phần mềm (Software Requirements Specification) cho hệ thống RAG Service QuickWin — một No-Code RAG Platform cho phép knowledge workers tự xây dựng và vận hành hệ thống RAG thông qua giao diện cấu hình.

### 1.2 Scope

Hệ thống bao gồm:
- API services: Upload Middleware, Query Service, Management Service
- Processing services: Parser, Content Segmenter, Chunker, Embedder, Indexer, Searcher, Reranker, LLM Service, Query Processor
- Worker services: Ingestion Worker, Retrieval Worker
- Data layer: PostgreSQL, Milvus, Elasticsearch, MinIO, Redis
- UI: Pipeline configuration, document management, query interface, admin dashboard

### 1.3 Definitions & Abbreviations

| Term | Definition |
|---|---|
| **KB** | Knowledge Base — một tập hợp documents và pipeline config phục vụ một use case |
| **RAG** | Retrieval-Augmented Generation — kỹ thuật kết hợp search + LLM generation |
| **AIEP** | AI Endpoint Platform — hệ thống nội bộ cung cấp LLM/embedding/reranker API |
| **RRF** | Reciprocal Rank Fusion — phương pháp kết hợp kết quả từ nhiều search engine |
| **DLQ** | Dead Letter Queue — hàng đợi chứa messages xử lý thất bại nhiều lần |
| **HPA** | Horizontal Pod Autoscaler — Kubernetes auto-scaling mechanism |
| **Chunk** | Đoạn nhỏ được tách ra từ document sau khi chunking |
| **Segment** | Khối nội dung đã được phân loại (TEXT/TABLE/CODE) bởi Content Segmenter |

### 1.4 References

| Document | Description |
|---|---|
| `00-project-brief-v2.md` | Project brief với full requirements & governance |
| `architecture.md` | Solution Design Document v4.1.0 |
| `01_prd.md` | Product Requirements Document |
| `schema_design.sql` | Database schema chi tiết |

---

## 2. System Overview

### 2.1 System Context

```
                    ┌─────────────┐
                    │    SSO /    │
                    │  Auth System│
                    └──────┬──────┘
                           │
┌──────────┐        ┌──────┴──────┐        ┌─────────────┐
│   User   │───────▶│   RAG       │───────▶│    AIEP     │
│ (Browser)│◀───────│  Service    │◀───────│  (LLM/     │
└──────────┘        │  QuickWin   │        │  Embedding) │
                    └──────┬──────┘        └─────────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌──────────┐
        │PostgreSQL│ │  Milvus  │ │   MinIO  │
        │          │ │          │ │          │
        └──────────┘ └──────────┘ └──────────┘
              ▲            ▲
              │            │
        ┌──────────┐ ┌──────────┐
        │  Redis   │ │Elastic-  │
        │          │ │search    │
        └──────────┘ └──────────┘
```

### 2.2 Major Components

| Component | Type | Responsibility |
|---|---|---|
| **API Gateway** (NGINX) | Infrastructure | Routing, TLS termination, rate limiting |
| **Upload Middleware** | API Service | File validation, conflict detection, MinIO storage, queue push |
| **Query Service** | API Service | Query validation, permission check, queue push, response delivery |
| **Management Service** | API Service | KB CRUD, user/group management, pipeline config, permissions |
| **Ingestion Worker** | Background Worker | Orchestrates: Parser → Segmenter → Chunker → Embedder → Indexer |
| **Retrieval Worker** | Background Worker | Orchestrates: Query Processor → Embedder → Searcher → Reranker → LLM |
| **Parser Service** | Processing Service | Extract content from files (MinIO) |
| **Content Segmenter** | Processing Service | Detect content types, split into labeled segments |
| **Chunker Service** | Processing Service | Split segments into chunks per strategy |
| **Embedder Service** | Processing Service | Generate vector embeddings via AIEP |
| **Indexer Service** | Processing Service | Store vectors in Milvus + fulltext in Elasticsearch |
| **Query Processor** | Processing Service | Query expansion, rewrite (optional) |
| **Searcher Service** | Processing Service | Hybrid search (Milvus + ES), RRF fusion, permission filter |
| **Reranker Service** | Processing Service | Cross-encoder reranking via AIEP |
| **LLM Service** | Processing Service | Answer generation via AIEP |

---

## 3. System Actors

| Actor | Type | Description |
|---|---|---|
| **Admin** | Human | System administrator — quản lý user, system config, governance (⚠️ POC: no tenant management) |
| **User** | Human | Knowledge worker — tạo KB, upload docs, config pipeline, query, share |
| **Ingestion Worker** | System | Background process xử lý document ingestion |
| **Retrieval Worker** | System | Background process xử lý query retrieval |
| **Scheduler** | System | Cron-based jobs: auto-purge, data rotation, dormant account check |
| **AIEP** | External System | Cung cấp LLM, embedding, reranker APIs |
| **SSO** | External System | Cung cấp authentication |

---

## 4. Functional Requirements

> **Edge Cases:** Business-level edge cases (EC-001→012) và expected behavior được định nghĩa trong PRD Section 9 ([01_prd.md](01_prd.md#section-9-edge-cases--exception-handling)).
> Các specs dưới đây implement edge case handling theo PRD definitions.

### 4.1 Authentication & Authorization

#### SRS-AUTH-001: User Login

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Trigger** | User accesses system |
| **Input** | Credentials (via SSO redirect) |
| **Output** | JWT token (user_id, role, exp) ⚠️ tenant_id sẽ được bổ sung khi enable multi-tenant (future) |
| **Process** | 1. Redirect to SSO (OIDC via Keycloak) → 2. SSO authenticates → 3. System receives identity → 4. Issue JWT → 5. Set session |
| **Error** | SSO failure → display login error. Invalid token → 401 Unauthorized. |

#### SRS-AUTH-002: Role-based Access Control

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Roles** | `admin`, `user` |

**Permission Matrix:**

| Resource / Action | Admin | User (own KB) | User (shared KB) | User (no access) |
|---|---|---|---|---|
| Create KB | N/A | ALLOW | N/A | ALLOW |
| View KB | READ-ONLY (all) | ALLOW | ALLOW | DENY (KB invisible) |
| Update KB (name, desc, visibility) | DENY | ALLOW | DENY | DENY |
| Delete KB | DENY | ALLOW | DENY | DENY |
| Upload document | DENY | ALLOW | DENY | DENY |
| Delete document | DENY | ALLOW | DENY | DENY |
| Configure pipeline | DENY | ALLOW | DENY | DENY |
| Query KB | ALLOW (read-only, audit logged — per BR-015) | ALLOW | ALLOW | DENY |
| Share KB | DENY | ALLOW | DENY | DENY |
| Manage users | ALLOW | DENY | DENY | DENY |
| Manage tenants | [FUTURE] — không thuộc scope POC | DENY | DENY | DENY |
| View audit logs | ALLOW | DENY | DENY | DENY |
| View admin dashboard | ALLOW | DENY | DENY | DENY |
| Manage quotas | ALLOW | DENY | DENY | DENY |
| Review DLQ | ALLOW | DENY | DENY | DENY |

---

### 4.2 Knowledge Base Management

#### SRS-KB-001: Create Knowledge Base

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Actor** | User |
| **Precondition** | Authenticated, system-wide KB quota not exceeded (⚠️ POC: system-wide; future: per-tenant) |
| **Input** | `name` (required, max 255), `description` (optional, max 2000) |
| **Process** | 1. Validate input → 2. Check quota → 3. Create KB record (owner_id = user, visibility = 'private') → 4. Create default ingestion pipeline config → 5. Create default retrieval pipeline config → 6. Log audit |
| **Output** | KB object with id, name, description, visibility, created_at |
| **Postcondition** | KB exists in DB, appears in owner's KB list |
| **Error** | Quota exceeded → 429. Validation fail → 400. |

#### SRS-KB-002: Update Knowledge Base

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Actor** | User (owner only) |
| **Precondition** | KB exists, is_active = TRUE, user is owner |
| **Input** | `name` and/or `description` and/or `visibility` |
| **Process** | 1. Verify ownership → 2. Validate input → 3. Update record → 4. If visibility changed: update access accordingly → 5. Log audit (with before/after) |
| **Output** | Updated KB object |
| **Error** | Not owner → 403. KB not found → 404. |

#### SRS-KB-003: Delete Knowledge Base (Soft)

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Actor** | User (owner only) |
| **Precondition** | KB exists, is_active = TRUE, user is owner |
| **Process** | 1. Verify ownership → 2. Set KB is_active = FALSE, deleted_at = NOW() → 3. Soft-delete all documents (set is_active = FALSE) → 4. Deactivate all chunks (Milvus + ES filter) → 5. Revoke all kb_access records → 6. Cancel pending ingestion jobs (status → CANCELLED) → 7. Log audit |
| **Output** | Confirmation message |
| **Postcondition** | KB and all children in soft-deleted state. KB appears in Trash. |
| **Error** | Not owner → 403. |

#### SRS-KB-004: Restore Knowledge Base

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Actor** | User (owner) |
| **Precondition** | KB in Trash (is_active = FALSE), within retention period |
| **Process** | 1. Verify ownership → 2. Set KB is_active = TRUE, deleted_at = NULL → 3. Reactivate all documents → 4. Reactivate all chunks → 5. Log audit |
| **Output** | Restored KB object |
| **Postcondition** | KB and all children active again. Previously shared permissions NOT restored (must re-share). |
| **UI Note** | Response includes warning message: "KB restored successfully. Note: Previous sharing permissions were removed during deletion. Please re-share if needed." UI should display this prominently. |

#### SRS-KB-005: List Knowledge Bases

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Actor** | User |
| **Process** | Return KBs where: (owner_id = user) OR (visibility = 'public') OR (visibility = 'custom' AND user in kb_access). ⚠️ POC: no tenant scope; future: add `AND same tenant` filter. |
| **Output** | List of KB objects with metadata (name, description, visibility, document_count, owner info, created_at) |
| **Filters** | owned_by_me, shared_with_me, all_accessible |

---

### 4.3 Document Management

#### SRS-DOC-001: Upload Document(s)

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Actor** | User (KB owner) |
| **Endpoint** | `POST /api/v1/knowledge-bases/{kb_id}/documents/upload` |
| **Input** | Multipart form: file(s) + kb_id |
| **Validation** | File type in supported list, file size <= 200MB, KB exists, user is owner, document count quota not exceeded, storage quota not exceeded |

**Process Flow:**

```
1. Validate request
2. For each file:
   a. Generate doc_id = SHA-256(kb_id + ":" + filename)
      ⚠️ Business rule chủ đích: hệ thống identify document bằng filename
      trong scope KB. Cùng filename trong cùng KB = cùng document.
      Nội dung file do user tự chủ động quản lý — hệ thống không compare
      content giữa các lần upload.
      Hash algorithm: SHA-256 (deterministic, collision-resistant)
   b. Check uploaded_documents table for doc_id
   c. CASE: Not exists
      → Upload to MinIO: rag-storage/{kb_id}/documents/{doc_id_hash}.{ext}
      → Re-check quota with DB lock (SELECT ... FOR UPDATE on quota counter)
        → IF quota exceeded: cleanup MinIO file (delete uploaded object),
          return HTTP 429 "Storage quota exceeded. Available: {remaining}MB, required: {file_size}MB."
        → ELSE: proceed
      → Insert metadata to PostgreSQL (status = 'UPLOADED', is_active = TRUE), commit
      → Push to Ingestion Queue
      → Return {doc_id, status: 'UPLOADED'}
      ⚠️ Implements EC-013 (concurrent quota): validate → upload MinIO →
      re-check quota with lock → commit DB (hoặc rollback + cleanup MinIO)
   d. CASE: Exists AND is_active = TRUE
      → Return HTTP 409 {doc_id, conflict: true, options: ['SKIP', 'RENAME', 'REPLACE']}
   e. CASE: Exists AND is_active = FALSE
      → Reactivate: is_active = TRUE, deleted_at = NULL
      → Overwrite in MinIO
      → Push to Ingestion Queue
      → Return {doc_id, status: 'REACTIVATED'}
3. Log audit for each document
```

**Response:**

```json
{
  "results": [
    {"doc_id": "abc123", "filename": "report.pdf", "status": "UPLOADED"},
    {"doc_id": "def456", "filename": "data.xlsx", "status": "CONFLICT",
     "options": ["SKIP", "RENAME", "REPLACE"]}
  ]
}
```

#### SRS-DOC-002: Resolve Upload Conflict

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Endpoint** | `POST /api/v1/knowledge-bases/{kb_id}/documents/upload/resolve` |
| **Input** | `doc_id`, `action` (SKIP/RENAME/REPLACE), `new_filename` (if RENAME) |

| Action | System Behavior |
|---|---|
| **SKIP** | No operation. Return original document info. |
| **RENAME** | Generate new doc_id from new_filename. Process as new upload (SRS-DOC-001 case Not exists). |
| **REPLACE** | Overwrite file in MinIO. Mark old chunks is_active = FALSE. Update document metadata (uploaded_at = NOW(), status = 'UPLOADED'). Push new ingestion job. |

#### SRS-DOC-003: List Documents

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Endpoint** | `GET /api/v1/knowledge-bases/{kb_id}/documents` |
| **Actor** | User (KB owner or user with KB access) |
| **Output** | Paginated list: doc_id, filename, file_type, file_size, status, chunk_count, uploaded_at, uploaded_by |
| **Filters** | status (UPLOADED, PROCESSING, COMPLETED, FAILED, PARTIAL_FAILED, CANCELLED, SOFT_DELETED, PURGED), file_type |
| **Sort** | uploaded_at (desc default), filename, status |
| **Note** | KB owner sees all documents. Shared user sees only documents matching their document-level permission. |

#### SRS-DOC-004: Delete Document (Soft)

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Endpoint** | `DELETE /api/v1/documents/{id}` |
| **Actor** | User (KB owner) |
| **Process** | Set is_active = FALSE, deleted_at = NOW(). Set chunks is_active = FALSE. Do NOT delete MinIO file. Log audit. |

#### SRS-DOC-005: View Trash

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Endpoint** | `GET /api/v1/knowledge-bases/{kb_id}/trash` |
| **Output** | List of soft-deleted documents with deleted_at, days_until_purge |

#### SRS-DOC-006: Restore Document

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Endpoint** | `POST /api/v1/knowledge-bases/{kb_id}/trash/restore` |
| **Input** | `document_ids` (array) |
| **Process** | Set is_active = TRUE, deleted_at = NULL. Reactivate chunks. No re-upload needed. Log audit. |

#### SRS-DOC-007: Retry Failed Document

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Actor** | User (KB owner) |
| **Precondition** | Document status IN ['FAILED', 'PARTIAL_FAILED'] |
| **Process** | Create new ingestion job starting from failed step (for FAILED) or failed chunks only (for PARTIAL_FAILED). Update status → 'PROCESSING'. Log audit. |

---

### 4.4 Ingestion Pipeline

#### SRS-ING-001: Ingestion Job Processing

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Actor** | Ingestion Worker (system) |
| **Trigger** | Message consumed from Ingestion Queue |

**Queue Message Schema:**

```json
{
  "request_id": "string",
  "document_ids": ["string"],
  "kb_id": "string",
  "pipeline_config": "string (pipeline_id, resolved at execution)",
  "user_context": {
    "user_id": "string"
  }
}
```

> ⚠️ `tenant_id` sẽ được bổ sung vào `user_context` khi enable multi-tenant (future).

**Processing Steps (sequential, per document):**

> ⚠️ **Pre-check & inter-step checks** (implements EC-002, EC-012):
> - **Step 0 (pre-check):** Before processing each document, worker queries DB:
>   `document.is_active = TRUE AND document.status != 'CANCELLED'`.
>   If FALSE → skip document, ack message, log "skipped — document deactivated/cancelled".
> - **Between each step:** Lightweight check `document.is_active = TRUE`.
>   If FALSE → abort remaining steps, ack message, log "aborted at step {N} — document deactivated".
>   This handles KB deleted while ingestion in progress (EC-002).

| Step | Service | Input | Output | Failure Handling | current_step |
|---|---|---|---|---|---|
| 0 | **Pre-check** | document_id | DB query: is_active, status | If inactive/cancelled → skip, ack, log | — |
| 1 | **Parser Service** | MinIO file path + parser config | Extracted raw content (text/json/ast) | Retry 3x → FAILED | PARSING |
| 2 | **Content Segmenter** | Raw content | Labeled segments [{content, content_type, source_location}] | Retry 3x → fallback: treat all as TEXT | SEGMENTING |
| 3 | **Chunker Service** | Segments + chunking config per type | Chunks [{content, content_type, metadata}] | Retry 3x → FAILED | CHUNKING |
| 4 | **Embedder Service** | Chunks + embedding model per type | Vectors (dimension: 3072) | Retry 3x → FAILED / PARTIAL_FAILED | EMBEDDING |
| 5 | **Indexer Service** | Chunks + vectors + metadata | Indexed in Milvus + Elasticsearch | Retry 3x → FAILED / PARTIAL_FAILED | INDEXING |

> ⚠️ Khi worker bắt đầu xử lý một step, system cập nhật `document.current_step` = tên step hiện tại.
> UI có thể hiển thị progress indicator dựa trên `current_step`. `current_step = NULL` khi status != PROCESSING.

**Document Status Enum:**

| Status | Mô tả | Transition |
|---|---|---|
| `UPLOADED` | File đã lưu vào MinIO, chờ xử lý | → `PROCESSING` |
| `PROCESSING` | Worker đang xử lý, xem `current_step` để biết chi tiết | → `COMPLETED` / `FAILED` / `PARTIAL_FAILED` |
| `COMPLETED` | Tất cả chunks đã indexed thành công | → `SOFT_DELETED` (user xóa) |
| `FAILED` | Pipeline fail sau 3 retries | → `PROCESSING` (user retry) |
| `PARTIAL_FAILED` | Một số chunks fail, còn lại thành công | → `PROCESSING` (user retry failed chunks) |
| `CANCELLED` | User hủy trước khi worker pick up | → `UPLOADED` (re-upload) |
| `SOFT_DELETED` | Trong Trash, chờ purge hoặc restore | → `COMPLETED` (restore) / `PURGED` |
| `PURGED` | Xóa vĩnh viễn | Terminal state |

**Status Transitions:** See [Section 9: State Diagrams](#9-appendix--state-diagrams)

#### SRS-ING-002: Parser Service Specifications

| File Type Category | Parser Method | Input | Output Format |
|---|---|---|---|
| PDF | pypdf | MinIO file path | text (with page markers) |
| Word (docx/doc) | unstructured | MinIO file path | text |
| Spreadsheet (xlsx/xls/csv) | pandas | MinIO file path | json (structured rows) |
| Image (png/jpg) | vlm (via AIEP) | MinIO file path | text (OCR/description) |
| Audio (mp3/wav) | whisper (via AIEP) | MinIO file path | text (transcription) |
| HTML | unstructured | MinIO file path | text (cleaned) |
| Code (py/js/ts/java/go/rs) | treesitter | MinIO file path | ast (abstract syntax tree) |

#### SRS-ING-003: Content Segmenter Specifications

| Attribute | Value |
|---|---|
| **Position in pipeline** | After Parser, before Chunker |
| **Input** | Parser output (raw content) |
| **Output** | Array of segments: `{content, content_type, source_location, context_before, context_after}` |
| **Supported labels** | TEXT, TABLE, CODE, IMAGE_TEXT, MIXED |

**Detection Rules (Phase 1 — Rule-based):**

| Signal | Detected As |
|---|---|
| HTML `<table>` tags | TABLE |
| HTML `<code>`, `<pre>` tags | CODE |
| PDF bounding box analysis (grid pattern) | TABLE |
| Consistent column alignment (tabs/spaces) | TABLE |
| Code-like syntax (imports, function definitions) | CODE |
| OCR/VLM output with image source | IMAGE_TEXT |
| Everything else | TEXT |
| Cannot determine | TEXT (fallback) |

**Boundary handling:**
- Overlap context: 1-2 sentences before/after segment boundary
- Segments include `context_before` and `context_after` fields

#### SRS-ING-004: Chunker Service Specifications

| Content Type | Method | Key Config |
|---|---|---|
| TEXT | recursive_semantic | chunk_size: 512 tokens, overlap: 50, separators: ["\n\n", "\n", ". ", " "] |
| TABLE | row_group | rows_per_chunk: 20, include_header: true, overlap_rows: 2, output: markdown_table |
| CODE | ast_semantic | granularity: function, max_chunk_size: 1000, include_context: true, preserve_imports: true |
| MIXED | adaptive | detect_boundaries: true, fallback: text |
| IMAGE_TEXT | recursive_semantic | Same as TEXT |

#### SRS-ING-005: Embedder Service Specifications

| Content Type | Model | Dimension | Max Tokens | Batch Size |
|---|---|---|---|---|
| TEXT / IMAGE_TEXT | jinaai-v3 | 3072 | 8191 | 100 |
| TABLE | embed-multilingual-v3.0 | 3072 | 8191 | 100 |
| CODE | voyage_code | 3072 | 8191 | 100 |

- All models accessed via AIEP (`base_url: aiep_path`)
- Vectors normalized (`normalize: true`)
- TABLE embedding includes prefix: `"Represent this table for retrieval: "`

#### SRS-ING-006: Indexer Service Specifications

**Milvus (Vector Index):**

> ⚠️ **POC Collection Strategy:** Tất cả KBs share chung 3 collections dưới đây,
> filter bằng `kb_id`. Với POC scale (50K–100K vectors) đây là design phù hợp.
> Khi scale lên production, có thể cần chuyển sang collection-per-KB hoặc
> partition strategy khác — sẽ evaluate sau khi POC validate.

| Collection | Index Type | Metric | Partition Key |
|---|---|---|---|
| kb_text | AUTOINDEX | COSINE | source_id |
| kb_table | AUTOINDEX | COSINE | source_id |
| kb_code | AUTOINDEX | COSINE | language |

**Stored fields per vector record:**
- chunk_id, embedding (3072d), document_id, kb_id, content_type, is_active, permission_type, owner_id, allowed_users (⚠️ tenant_id, allowed_groups sẽ được bổ sung khi enable multi-tenant/groups)

**Elasticsearch (Fulltext Index):**

| Index | Analyzer |
|---|---|
| kb_text_keyword | vietnamese |
| kb_table_keyword | standard |
| kb_code_keyword | standard |

**Stored fields per document:**
- chunk_id, content, document_id, kb_id, content_type, is_active, permission_type, owner_id, allowed_users, metadata (title, source_location) (⚠️ tenant_id, allowed_groups sẽ được bổ sung khi enable multi-tenant/groups)

---

### 4.5 Retrieval Pipeline

#### SRS-RET-001: Sync Query

> ⚠️ **Scope v1.0:** Mỗi query chỉ thực hiện trên 1 KB duy nhất.
> User phải chọn KB trước khi query (specify `kb_id` trong endpoint).
> Cross-KB search (query across nhiều KBs cùng lúc) nằm trong future plan, không thuộc scope v1.0.

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Endpoint** | `POST /api/v1/knowledge-bases/{kb_id}/query` (single KB, user phải specify kb_id) |
| **Actor** | User (with KB access) |
| **Input** | `query` (required, max 10,000 chars) |
| **Timeout** | 30s total (configurable) |

**Processing Steps (sequential):**

| Step | Service | Timeout | Fallback |
|---|---|---|---|
| 1 | Permission Check (API level) | — | No fallback → 403 if no access |
| 2 | Query Processor (optional) | 5s | Skip → use original query |
| 3 | Embedder Service | 5s | Retry 2x → error |
| 4 | Searcher Service | 3s (vector) + 3s (fulltext) | If ES down → vector only. If Milvus down → fulltext only. |
| 5 | Reranker Service (if enabled) | 5s | Skip reranking → return search results directly |
| 6 | LLM Service | 30s | Retry 2x → return chunks without generated answer |

**Response Schema:**

```json
{
  "answer": "string (LLM-generated)",
  "sources": [
    {
      "chunk_id": "string",
      "content": "string",
      "content_type": "TEXT|TABLE|CODE",
      "document_id": "string",
      "document_name": "string",
      "score": 0.85,
      "reranker_score": 0.92,
      "metadata": {
        "page": 5,
        "source_location": "..."
      }
    }
  ],
  "metadata": {
    "total_results": 10,
    "search_mode": "hybrid",
    "reranker_applied": true,
    "latency_ms": {
      "total": 4500,
      "query_processing": 200,
      "embedding": 300,
      "search": 800,
      "reranking": 1200,
      "llm_generation": 2000
    }
  }
}
```

#### SRS-RET-002: Async Query

| Attribute | Value |
|---|---|
| **Priority** | P0 |
| **Endpoint (submit)** | `POST /api/v1/knowledge-bases/{kb_id}/query/async` |
| **Endpoint (poll)** | `GET /api/v1/jobs/{job_id}` |
| **Process** | Create job record (status = PENDING) → push to Retrieval Queue → return job_id. Worker processes same as sync. Result stored in DB. |

**Retrieval Queue Message Schema:**

```json
{
  "request_id": "string",
  "job_id": "string",
  "kb_id": "string",
  "query_text": "string",
  "pipeline_config": "string (pipeline_id, resolved at execution)",
  "user_context": {
    "user_id": "string"
  }
}
```

> ⚠️ `tenant_id` sẽ được bổ sung vào `user_context` khi enable multi-tenant (future).

**Job Status Response:**

```json
{
  "job_id": "string",
  "status": "PENDING | PROCESSING | COMPLETED | FAILED",
  "created_at": "timestamp",
  "completed_at": "timestamp | null",
  "result": "null | (same as sync response)",
  "error": "null | {code, message}"
}
```

#### SRS-RET-003: Search Service Specifications

**Hybrid Search Flow:**

```
1. Vector Search (Milvus):
   - Search across collections: kb_text, kb_table, kb_code
   - top_k_per_collection: 20 → total max 60 candidates
   - score_threshold: 0.5
   - metric: COSINE
   - Filter: kb_id = target_kb AND is_active = TRUE AND permission_filter(user)
   - Cross-collection merge: results from 3 collections are pooled into
     a single ranked list by COSINE score before entering RRF

2. Fulltext Search (Elasticsearch):
   - Search across indices: kb_text_keyword, kb_table_keyword, kb_code_keyword
   - top_k_per_index: 20 → total max 60 candidates
   - Fields: content (boost 1.0), metadata.title (boost 1.5)
   - Filter: kb_id = target_kb AND is_active = TRUE AND permission_filter(user)
   - Cross-index merge: results from 3 indices are pooled into
     a single ranked list by ES score before entering RRF

3. Fusion (RRF):
   - Input: pooled vector results (max 60) + pooled fulltext results (max 60)
   - Method: Reciprocal Rank Fusion
   - rrf_k: 60
   - Weights: vector = 0.6, text = 0.4

4. Deduplication:
   - Method: content_hash
   - Similarity threshold: 0.95

5. Score Normalization: min_max

6. Output: max 100 results → Reranker
```

**Permission Filter (applied at search time):**

```
WHERE is_active = TRUE
AND (
    current_user.role = 'admin'  -- Admin bypass: read-only access to all KBs (BR-015)
    OR document.permission_type = 'public'
    OR (document.permission_type = 'private' AND document.owner_id = current_user_id)
    OR (document.permission_type = 'custom' AND (
        current_user_id IN document.allowed_users
    ))
)
-- ⚠️ Admin access: tại application layer (trước khi gọi search), nếu Admin query
-- private/custom KB → log audit với mandatory reason field (per BR-015).
-- ⚠️ FUTURE: Thêm tenant_id filter và group-based permission khi enable multi-tenant/groups:
--   AND document.tenant_id = current_tenant_id
--   OR current_user_groups INTERSECT document.allowed_groups IS NOT EMPTY
```

#### SRS-RET-004: Reranker Specifications

| Attribute | Value |
|---|---|
| Model | bge-reranker-v2-m3 |
| Via | AIEP |
| Input | Top 100 search results + original query |
| Output | Reranked top_k (default: 10) |
| Score threshold | 0.3 (results below threshold excluded) |
| Batch size | 32 |
| Skip condition | Reranker disabled in config OR reranker service unavailable (circuit breaker open) |

#### SRS-RET-005: LLM Generation Specifications

| Attribute | Value |
|---|---|
| Model | GPT-4 (or equivalent via AIEP) |
| Temperature | 0.7 (configurable per KB) |
| Input | Top-k context chunks + original query |
| Output | Generated answer in natural language |
| Max tokens | Configurable (default: 2048) |
| Language | Match query language (auto-detect, default: Vietnamese) |

---

### 4.6 Pipeline Configuration

#### SRS-CFG-001: Ingestion Pipeline Config

| Attribute | Value |
|---|---|
| **Actor** | User (KB owner) |
| **Storage** | `ingestion_pipelines` table (JSON config) |
| **Scope** | Per KB — each KB has exactly 1 active ingestion pipeline |
| **Effect** | Applies to next upload. Existing documents not re-processed. |

**Configurable Parameters:**

| Category | Parameters | Default |
|---|---|---|
| Parser | method per file type, language, output format | Auto-detect based on file type |
| Chunking | method, chunk_size, overlap, separators per content type | TEXT: recursive_semantic/512/50 |
| Embedding | model per content type, batch_size | TEXT: jinaai-v3, TABLE: embed-multilingual-v3.0, CODE: voyage_code |
| Indexing | strategy (multi_collection), metric_type | COSINE, AUTOINDEX |

**Config Parameter Validation Rules:**

| Parameter | Valid Range | Error Message |
|---|---|---|
| chunk_size | 64 – 2048 tokens | "Chunk size must be between 64 and 2048" |
| chunk_overlap | 0 – 50% of chunk_size | "Overlap cannot exceed 50% of chunk size" |
| temperature | 0.0 – 2.0 | "Temperature must be between 0.0 and 2.0" |
| top_k_retrieval | 1 – 100 | "Top K must be between 1 and 100" |
| top_k_final | 1 – 20 | "Final Top K must be between 1 and 20" |
| score_threshold | 0.0 – 1.0 | "Score threshold must be between 0.0 and 1.0" |
| vector_weight | 0.0 – 1.0 | "Vector weight must be between 0.0 and 1.0" |
| text_weight | 0.0 – 1.0 | "Text weight must be between 0.0 and 1.0" |
| vector_weight + text_weight | = 1.0 | "Vector weight and text weight must sum to 1.0" |

> Invalid parameters → HTTP 400 with error message. Validation applied before saving config.

**Smart Defaults (System Defaults — áp dụng khi user không chọn preset và không tùy chỉnh):**

| Config | Default | Rationale |
|---|---|---|
| Chunking method | Auto-detect by content type | Leverage Content Segmenter |
| Chunk size | 512 tokens | Balance context richness / retrieval precision |
| Chunk overlap | 50 tokens (~10%) | Context continuity |
| Embedding model | Auto-detect by content type | TEXT→jina, TABLE→cohere, CODE→voyage |

**Preset Profiles (user chọn từ UI, override system defaults):**

| Profile | Use case | Chunk size | Overlap | Key differences |
|---|---|---|---|---|
| General (default) | Hầu hết documents | 512 | 50 | System defaults |
| Technical Docs | Code, API docs, technical writing | 768 | 50 | Code-aware chunking |
| Legal / Compliance | Contracts, regulations, policies | 256 | 20% | Temperature 0.3 |
| Customer Support | FAQ, knowledge articles | 384 | 50 | Fulltext weight 0.5 |

#### SRS-CFG-002: Retrieval Pipeline Config

| Attribute | Value |
|---|---|
| **Actor** | User (KB owner) |
| **Storage** | `retrieval_pipelines` table (JSON config) |
| **Scope** | Per KB — each KB has exactly 1 active retrieval pipeline |
| **Effect** | Applies to next query immediately. |

**Configurable Parameters:**

| Category | Parameters | Default |
|---|---|---|
| Query Processing | expansion enabled, rewrite enabled, LLM model | Disabled |
| Search | mode (hybrid/vector/text), weights, top_k, score_threshold | Hybrid, vector=0.6/text=0.4, top_k=20 |
| Reranking | enabled, model, top_k, score_threshold | Enabled, bge-reranker-v2-m3, top_k=10, threshold=0.3 |
| LLM | model, temperature, max_tokens | GPT-4, 0.7, 2048 |
| Output | top_k, include_metadata, include_scores, include_source | 10, true, true, true |

**Smart Defaults (Retrieval — System Defaults):**

| Config | Default | Rationale |
|---|---|---|
| Search mode | Hybrid | Best retrieval quality |
| Vector weight | 0.6 | Proven effective |
| Text weight | 0.4 | Complement vector |
| Reranker | Enabled | Significant quality boost |
| Top K retrieval | 20 | Enough candidates for reranker |
| Top K final | 5 | Reasonable LLM context window |
| LLM temperature | 0.7 | Balance creativity / accuracy |

**Retrieval Preset Overrides (per profile):**

| Profile | Search mode | Vector/Text weight | Top K final | Temperature |
|---|---|---|---|---|
| General (default) | Hybrid | 0.6 / 0.4 | 5 | 0.7 |
| Technical Docs | Hybrid | 0.6 / 0.4 | 5 | 0.5 |
| Legal / Compliance | Hybrid | 0.5 / 0.5 | 3 | 0.3 |
| Customer Support | Hybrid | 0.5 / 0.5 | 5 | 0.7 |

---

### 4.7 KB Sharing & Permissions

#### SRS-PERM-001: KB Visibility Levels

| Visibility | Who can see/query | Who can manage |
|---|---|---|
| `private` (default) | Owner only | Owner only |
| `public` | All users (⚠️ POC: all users; future: scoped within tenant) | Owner only |
| `custom` | Owner + explicitly granted users | Owner only |

#### SRS-PERM-002: Share KB

| Attribute | Value |
|---|---|
| **Actor** | User (KB owner) |
| **Precondition** | KB visibility = 'custom' |
| **Input** | user_ids to grant access (⚠️ group_ids sẽ được bổ sung khi enable groups — future) |
| **Process** | Insert records into kb_access table → Log audit |
| **Constraint** | ⚠️ POC: no tenant boundary; future: cannot share across tenants |

#### SRS-PERM-003: Document-level Permission

| Type | Behavior |
|---|---|
| `public` (default) | Inherits from KB — anyone with KB access can search this document |
| `private` | Override — only document owner (uploaded_by) can search |
| `custom` | Override — only specified users can search (⚠️ group-based permission — future) |

**Note:** Document-level permission is enforced at search time via Milvus/ES filters, NOT at API level.

---

### 4.8 Audit & Governance

#### SRS-AUDIT-001: Audit Log Schema

```json
{
  "id": "uuid",
  "timestamp": "ISO 8601",
  "actor_id": "uuid",
  "actor_role": "admin | user",
  "action": "CREATE | UPDATE | DELETE | SHARE | REVOKE | ACCESS | QUERY | CONFIG_CHANGE | EXPORT | RESTORE | PURGE",
  "resource_type": "KB | DOCUMENT | USER | TENANT | PIPELINE_CONFIG",
  "resource_id": "uuid",
  "details": {},
  "ip_address": "string",
  "correlation_id": "uuid"
}
```

**Immutability:** Audit log table does not support UPDATE or DELETE operations. Application layer enforces write-only access.

#### SRS-AUDIT-002: Tracked Actions

| Category | Actions |
|---|---|
| **Knowledge Base** | Create, delete, archive, restore, change visibility, export |
| **Document** | Upload, delete, restore, purge, retry failed, access CONFIDENTIAL docs |
| **Permission** | Share KB, revoke share, change permission level |
| **Pipeline Config** | Any change to ingestion or retrieval pipeline config |
| **User Management** | Create user, deactivate user, role change, offboard user |
| **Query** | Queries on CONFIDENTIAL KBs (log query text + retrieved docs) |
| **System** | Tenant config change, retention policy change, force purge |

> **Business rules** cho audit: xem PRD Section 7 — BR-060→063 (notification rules), BR-070→073 (time-based rules).

#### SRS-AUDIT-003: Query Logging (for future evaluation)

Each query logs:

```json
{
  "query_id": "uuid",
  "kb_id": "uuid",
  "user_id": "uuid",
  "query_text": "string",
  "retrieved_chunks": [
    {"chunk_id": "string", "search_score": 0.85, "reranker_score": 0.92}
  ],
  "final_answer": "string",
  "latency_ms": {
    "total": 4500,
    "query_processing": 200,
    "embedding": 300,
    "search": 800,
    "reranking": 1200,
    "llm_generation": 2000
  },
  "search_mode": "hybrid",
  "reranker_applied": true,
  "pipeline_config_snapshot": {}
}
```

---

### 4.9 Admin Operations

#### SRS-ADMIN-001: User Management

| Operation | Process |
|---|---|
| **Create user** | Admin creates OR SSO auto-provision (OIDC via Keycloak). Default role = 'user'. (⚠️ POC: no tenant assignment, no groups; future: assign to tenant, add to groups) |
| **Deactivate user** | Offboarding flow (implements EC-010): 1. List all KBs where user is owner → 2. For each KB, Admin MUST choose: `TRANSFER(target_user_id)` / `ARCHIVE` / `DELETE` → 3. All KB choices must be resolved before deactivation completes (if any KB unresolved → block deactivation, return HTTP 400 "Unresolved KB ownership") → 4. Process each KB per chosen action → 5. Revoke all shared KB access (user as recipient, not owner) → 6. Set user.active = FALSE, revoke all sessions → 7. Log audit (including each KB resolution action). |
| **Change role** | Admin updates role. Effective immediately. Log audit. |

#### SRS-ADMIN-002: Quota Management

> ⚠️ POC: Quotas áp dụng system-wide hoặc per-user. Per-tenant quotas sẽ được bổ sung khi enable multi-tenant.

| Resource | Default | Enforcement | Scope |
|---|---|---|---|
| KBs per user | 50 | Hard limit (block create) | Per-user |
| Storage system-wide | 100 GB | Soft limit at 80% (warning) → Hard at 100% (block upload) | System-wide |
| Documents per KB | 10,000 | Hard limit | Per-KB |
| Document size | 200 MB | Hard limit | Per-file |
| Ingestion concurrency | 10 | Queue-based throttling | System-wide |
| Query rate per user | 60/min | Rate limiter → HTTP 429 | Per-user |
| Exports per user per day | 5 | Soft limit | Per-user |

#### SRS-ADMIN-003: DLQ Management

| Attribute | Value |
|---|---|
| **Actor** | Admin |
| **Trigger** | Document fails ingestion > 3 retries |
| **View** | Admin sees DLQ list with: document info, error details, retry count, timestamps |
| **Actions** | Retry (push back to ingestion queue), Delete (permanent), Investigate (view full error trace) |

---

## 5. External Interface Requirements

### 5.1 API Endpoints Summary

#### Document APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/knowledge-bases/{kb_id}/documents/upload` | Upload document(s) |
| POST | `/api/v1/knowledge-bases/{kb_id}/documents/upload/resolve` | Resolve upload conflict |
| GET | `/api/v1/knowledge-bases/{kb_id}/documents` | List documents |
| DELETE | `/api/v1/documents/{id}` | Soft delete document |
| GET | `/api/v1/knowledge-bases/{kb_id}/trash` | View trash |
| POST | `/api/v1/knowledge-bases/{kb_id}/trash/restore` | Restore from trash |
| GET | `/api/v1/documents/{id}` | Get document detail (status, current_step, chunk_count, error details) |
| POST | `/api/v1/documents/{id}/retry` | Retry failed document |
| POST | `/api/v1/documents/{id}/cancel` | Cancel document processing (EC-012) |

#### Query APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/knowledge-bases/{kb_id}/query` | Sync query |
| POST | `/api/v1/knowledge-bases/{kb_id}/query/async` | Async query |
| GET | `/api/v1/jobs/{job_id}` | Get job status/result |

#### Knowledge Base APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/knowledge-bases` | Create KB |
| GET | `/api/v1/knowledge-bases` | List accessible KBs |
| GET | `/api/v1/knowledge-bases/{kb_id}` | Get KB details |
| PUT | `/api/v1/knowledge-bases/{kb_id}` | Update KB |
| DELETE | `/api/v1/knowledge-bases/{kb_id}` | Soft delete KB |
| POST | `/api/v1/knowledge-bases/{kb_id}/restore` | Restore KB from trash |
| GET | `/api/v1/knowledge-bases/{kb_id}/stats` | Get KB stats (document_count, total_chunks, storage_used, last_query_at) |

#### Permission APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/knowledge-bases/{kb_id}/share` | Share KB with users/groups |
| DELETE | `/api/v1/knowledge-bases/{kb_id}/share` | Revoke share |
| GET | `/api/v1/knowledge-bases/{kb_id}/access` | List users/groups with access |

#### Pipeline Config APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion` | Get ingestion config |
| PUT | `/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion` | Update ingestion config |
| GET | `/api/v1/knowledge-bases/{kb_id}/pipelines/retrieval` | Get retrieval config |
| PUT | `/api/v1/knowledge-bases/{kb_id}/pipelines/retrieval` | Update retrieval config |

#### Admin APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/admin/users` | List users |
| POST | `/api/v1/admin/users` | Create user |
| PUT | `/api/v1/admin/users/{id}` | Update user (role, status) |
| DELETE | `/api/v1/admin/users/{id}` | Deactivate user |
| GET | `/api/v1/admin/audit-logs` | Query audit logs |
| GET | `/api/v1/admin/dlq` | List DLQ items |
| POST | `/api/v1/admin/dlq/{id}/retry` | Retry DLQ item |
| GET | `/api/v1/admin/dashboard/metrics` | Get dashboard metrics |
| GET | `/api/v1/admin/quotas` | Get system-wide quotas (⚠️ future: `/api/v1/admin/quotas/{tenant_id}` khi enable multi-tenant) |
| PUT | `/api/v1/admin/quotas` | Update system-wide quotas (⚠️ future: per-tenant) |

#### Health APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Service health check (liveness) |
| GET | `/ready` | Service readiness check |

### 5.2 External System Interfaces

| System | Protocol | Usage |
|---|---|---|
| **AIEP** | REST/HTTP | Embedding generation, reranking, LLM generation |
| **SSO** | OIDC (via Keycloak) | User authentication — Keycloak as identity broker, connect upstream provider (AD/LDAP/SAML). RAG Service implements OIDC client. |
| **MinIO** | S3-compatible API | File storage (upload, download, delete) |
| **PostgreSQL** | TCP/SQL | Metadata, config, audit logs |
| **Milvus** | gRPC/REST | Vector indexing and search |
| **Elasticsearch** | REST/HTTP | Fulltext indexing and search |
| **Redis** | TCP | Message queue (Celery broker) |

---

## 6. Data Requirements

### 6.1 Database Tables Overview

#### User Management

| Table | Primary Key | Description | Status |
|---|---|---|---|
| `tenants` | id (uuid) | Tenant/organization | **[FUTURE]** — không thuộc scope POC |
| `users` | id (uuid) | User accounts | Active |
| `roles` | id (uuid) | Role definitions (admin, user) | Active |
| `user_roles` | (user_id, role_id) | User-role assignments | Active |
| `groups` | id (uuid) | User groups | **[FUTURE]** — không thuộc scope POC |
| `user_groups` | (user_id, group_id) | User-group memberships | **[FUTURE]** — không thuộc scope POC |

#### RAG Data

| Table | Primary Key | Description |
|---|---|---|
| `knowledge_bases` | id (uuid) | KB metadata + visibility |
| `kb_access` | id (uuid) | KB sharing (user_id or group_id) |
| `uploaded_documents` | id (hash) | Document metadata + status |
| `chunks` | id (uuid) | Chunk metadata (content stored in Milvus/ES) |

#### Pipeline

| Table | Primary Key | Description |
|---|---|---|
| `ingestion_pipelines` | id (uuid) | Ingestion pipeline JSON config |
| `retrieval_pipelines` | id (uuid) | Retrieval pipeline JSON config |
| `pipeline_runs` | id (uuid) | Ingestion job execution tracking |
| `query_jobs` | id (uuid) | Async query job tracking (status, result, timestamps) — used by SRS-RET-002 |

> ⚠️ `pipeline_runs` tracks ingestion jobs. `query_jobs` tracks async query jobs (SRS-RET-002).
> Separated because query jobs have different lifecycle, result schema, and retention policy.

#### Governance

| Table | Primary Key | Description |
|---|---|---|
| `audit_logs` | id (uuid) | Immutable audit trail |
| `query_logs` | id (uuid) | Query metadata for evaluation |

### 6.2 Data Lifecycle & Retention

> Implements business rules PRD BR-070→073.

| Data Type | Retention | Policy | Trigger |
|---|---|---|---|
| **Active documents** | Unlimited | Lưu trữ cho đến khi user xóa hoặc archive | — |
| **Soft-deleted documents (Trash)** | 30 days (configurable system-wide; ⚠️ future: per-tenant) | Auto-purge: permanent delete from MinIO, Milvus, ES, PostgreSQL | Scheduler cron job checks `deleted_at + retention_period < NOW()` |
| **Query logs & metadata** | 90 days (configurable system-wide; ⚠️ future: per-tenant) | Auto-rotate: archive or delete | Scheduler cron job checks `created_at + 90 days < NOW()` |
| **Ingestion pipeline logs** | 30 days | Auto-rotate structured logs | Scheduler cron job |
| **User activity audit logs** | 365 days (configurable) | Archive only — NOT delete (compliance). Immutable. | Scheduler flags records eligible for archival |
| **Dormant accounts** | 90 days no login | Flag as DORMANT, notify Admin. No auto-deactivate. | Scheduler checks `last_login + 90 days < NOW()` |

**Purge process (document):**
1. Scheduler identifies documents where `deleted_at + retention_period < NOW()`
2. Delete file from MinIO
3. Delete vector records from Milvus
4. Delete fulltext records from Elasticsearch
5. Delete chunk metadata from PostgreSQL
6. Update document status → `PURGED` (or delete record entirely)
7. Log audit event (action = PURGE)

### 6.3 Storage Architecture

| Storage | Data | Path Pattern |
|---|---|---|
| **MinIO** | Raw document files | `rag-storage/{kb_id}/documents/{doc_id_hash}.{ext}` |
| **PostgreSQL** | All metadata, config, audit | Tables as defined above |
| **Milvus** | Vector embeddings | Collections: kb_text, kb_table, kb_code |
| **Elasticsearch** | Fulltext content | Indices: kb_text_keyword, kb_table_keyword, kb_code_keyword |
| **Redis** | Queue messages (ephemeral) | Celery broker queues: ingestion_queue, retrieval_queue |

---

## 7. Non-Functional Requirements

### 7.1 Performance

| ID | Requirement | Target |
|---|---|---|
| NFR-P01 | Upload API response (< 50MB) | < 2s |
| NFR-P02 | Upload API response (50–200MB) | < 5s |
| NFR-P03 | Ingestion throughput per worker | >= 10 docs/min (avg 10-page PDF) |
| NFR-P04 | Query P50 latency (end-to-end) | < 5s |
| NFR-P05 | Query P95 latency (end-to-end) | < 10s |
| NFR-P06 | Vector search latency | < 500ms (1M vectors) |
| NFR-P07 | Fulltext search latency | < 500ms |
| NFR-P08 | Reranking latency (top-100) | < 2s |

### 7.2 Scalability (POC Targets)

> ⚠️ Đây là targets cho giai đoạn POC. Scale targets cho production
> sẽ được xác định sau khi POC validate xong core functionality.

| ID | Requirement | POC Target |
|---|---|---|
| NFR-S01 | Concurrent users | 10–50 |
| NFR-S02 | Total documents (all KBs) | 1,000–5,000 |
| NFR-S03 | Total vector records (Milvus) | 50,000–100,000 |
| NFR-S04 | Concurrent ingestion jobs | 5–10 |
| NFR-S05 | Ingestion Workers | 2–10 (HPA) |
| NFR-S06 | Retrieval Workers | 2–5 (HPA) |

### 7.3 Availability & Reliability

| ID | Requirement | Target |
|---|---|---|
| NFR-A01 | System uptime | >= 99.5% |
| NFR-A02 | RTO | < 4 hours |
| NFR-A03 | RPO (PostgreSQL) | < 1 hour |
| NFR-A04 | RPO (MinIO) | < 24 hours |
| NFR-A05 | Milvus/ES recovery | Rebuild from source if needed (< 8h) |
| NFR-A06 | Circuit breaker | 5 failures/30s → open 60s → half-open |

### 7.4 Security

| ID | Requirement |
|---|---|
| NFR-SEC01 | JWT-based authentication (issued by SSO) |
| NFR-SEC02 | All endpoints require auth (except /health, /ready) |
| NFR-SEC03 | Encryption at rest: PostgreSQL (TDE), MinIO (SSE-S3) |
| NFR-SEC04 | Encryption in transit: TLS 1.2+ all communications |
| NFR-SEC05 | **[FUTURE]** Multi-tenant data isolation (tenant_id filter enforced) — không thuộc scope POC |
| NFR-SEC06 | PII encryption/hashing (email, password) |
| NFR-SEC07 | Immutable audit logs |
| NFR-SEC08 | Rate limiting per user |

### 7.5 Resilience

| ID | Requirement |
|---|---|
| NFR-R01 | Graceful degradation: ES down → vector-only search |
| NFR-R02 | Graceful degradation: Milvus down → fulltext-only search |
| NFR-R03 | Graceful degradation: Reranker down → skip reranking |
| NFR-R04 | Retry policy: 3x exponential backoff for ingestion, 2x for retrieval external calls |
| NFR-R05 | DLQ for documents failing > 3 retries |
| NFR-R06 | Correlation ID tracing across all services |
| NFR-R07 | Structured logging (JSON) with correlation_id, step, status, duration_ms |

---

## 8. System Constraints

| ID | Constraint | Description |
|---|---|---|
| SC-001 | **2 queues only** | System uses exactly 2 Redis queues (Ingestion + Retrieval). Config travels in request. |
| SC-002 | **Sequential service calls** | Within each worker, services are called sequentially (no inter-step queues) |
| SC-003 | **Stateless processing services** | All processing services are stateless — no local state between calls |
| SC-004 | **AIEP dependency** | All AI model calls (embedding, reranking, LLM) go through AIEP — no direct external API calls |
| SC-005 | **Kubernetes deployment** | System designed for Kubernetes deployment with HPA |
| SC-006 | **Embedding dimension** | All embedding models must produce 3072-dimension vectors |
| SC-007 | **No document versioning** | System does not track document versions. Replace = overwrite. |
| SC-008 | **Single-turn queries** | Each query is independent — no conversation memory |
| SC-009 | **Single-KB queries** | Each query targets exactly 1 KB. Cross-KB search is out of scope (OOS-006). |

---

## 9. Appendix — State Diagrams

### 9.1 Document Status State Machine

```
                    ┌─────────────┐
                    │  UPLOADED    │
                    └──────┬──────┘
                           │ Worker picks up job
                           ▼
                    ┌─────────────────────────────┐
               ┌───│ PROCESSING                   │───┐
               │   │ (current_step: PARSING →      │   │
               │   │  SEGMENTING → CHUNKING →      │   │
               │   │  EMBEDDING → INDEXING)         │   │
               │   └─────────────────────────────┘   │
               │                                      │
        All steps OK                  Step fails (after 3 retries)
               │                                      │
               ▼                         ┌────────────┴────────────┐
        ┌─────────────┐                ▼                          ▼
        │  COMPLETED   │     ┌─────────────┐          ┌──────────────────┐
        └──────┬──────┘     │   FAILED     │          │  PARTIAL_FAILED  │
               │             └──────┬──────┘          └──────┬───────────┘
               │                    │                         │
               │              User clicks Retry         User clicks Retry
               │                    │                         │
               │                    └────────┬────────────────┘
               │                             ▼
               │                      ┌─────────────┐
               │                      │ PROCESSING  │ (resume from failed step/chunks)
               │                      └─────────────┘
               │
               ▼
        ┌──────────────┐          ┌──────────┐
        │ SOFT_DELETED │─────────▶│  PURGED  │  (retention expires / admin purge)
        │   (Trash)    │          └──────────┘  Terminal state
        └──────┬───────┘
               │ Restore
               ▼
          COMPLETED

Side transitions:
  UPLOADED → CANCELLED       (User cancels before worker pick up)
  CANCELLED → UPLOADED       (User re-uploads)
  COMPLETED → SOFT_DELETED   (User soft-deletes)
  SOFT_DELETED → COMPLETED   (User restores from trash)
  SOFT_DELETED → PURGED      (Retention expires / admin purge — terminal)
```

### 9.2 KB Lifecycle State Machine

```
        ┌──────────┐
        │  ACTIVE   │ ←── User creates KB
        └────┬─────┘
             │
        ┌────┴──────────────┐
        │                   │
   Owner deletes       Owner archives (V2)
        │                   │
        ▼                   ▼
  ┌──────────────┐   ┌──────────┐
  │ SOFT_DELETED │   │ ARCHIVED │ (V2)
  │   (Trash)    │   └────┬─────┘
  └──────┬───────┘        │
         │            Restore
    ┌────┴────┐           │
    │         │           ▼
  Restore   Retention   ACTIVE
    │       expires
    ▼         │
  ACTIVE      ▼
           ┌──────────┐
           │  PURGED   │ (permanent delete)
           └──────────┘
```

### 9.3 Pipeline Run State Machine

```
  ┌─────────┐        ┌────────────┐        ┌───────────┐
  │ PENDING │──────▶│ PROCESSING │──────▶│ COMPLETED │
  └────┬────┘        └─────┬──────┘        └───────────┘
       │                   │
  User cancels        Step fails
       │                   │
       ▼                   ▼
  ┌───────────┐      ┌──────────┐
  │ CANCELLED │      │  FAILED  │
  └───────────┘      └──────────┘
```

---

## 10. Cross-Reference to PRD

> Các nội dung sau được định nghĩa trong PRD ([01_prd.md](01_prd.md)) — SRS **không** duplicate, chỉ reference.

| Nội dung | PRD Section | Lý do giữ trong PRD |
|---|---|---|
| **Business Rules** (BR-001→073) | PRD Section 7 | Business policy — PO owns, SRS implements |
| **Edge Cases** (EC-001→013) | PRD Section 9 | Expected behavior from business perspective |
| **Success Metrics** (PM, SM, GM) | PRD Section 3 | Product-level KPIs, không phải technical specs |
| **Scope & Priorities** (MVP/V2/OOS) | PRD Section 4 | Prioritization decisions — PO owns |
| **Risks & Dependencies** | PRD Section 5 | Project-level concerns |
| **Data Sensitivity** | PRD Section 8.2 | Classification policy |

---

*Document Version: 1.2*
*Generated from: 00-project-brief-v2.md, architecture.md, 01_prd.md*
*Changelog v1.1: Made SRS self-contained (tracked actions inline instead of referencing PRD). Added cross-reference section to clearly delineate PRD vs SRS ownership. Added relationship note in header.*
*Changelog v1.2: Bỏ multi-tenant/Group scope (POC). JWT bỏ tenant_id. Document ID = SHA-256. Thêm current_step field + full status enum (CANCELLED, SOFT_DELETED, PURGED). Single-KB query constraint. Quotas → system-wide/per-user. Scalability → POC targets. Smart defaults & preset profiles. OIDC/Keycloak auth. Updated state diagrams. Upload quota re-check with lock (EC-013). Worker pre-check Step 0 + inter-step checks (EC-002, EC-012). Admin bypass in permission filter (BR-015). KB restore UI warning. Config validation rules. Missing APIs (document detail, cancel, KB stats). Milvus collection strategy clarification. Offboarding flow detail (EC-010). query_jobs table.*
