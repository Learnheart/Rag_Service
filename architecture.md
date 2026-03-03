# RAG Service QuickWin - Solution Design Document

**Version:** 4.1.0  
**Last Updated:** 2025-01-27  
**Author:** Solution Architect Team

---

## Table of Contents

- [RAG Service QuickWin - Solution Design Document](#rag-service-quickwin---solution-design-document)
  - [Table of Contents](#table-of-contents)
  - [1. Executive Summary](#1-executive-summary)
    - [Design Principles](#design-principles)
    - [Key Features](#key-features)
  - [2. High-Level Architecture](#2-high-level-architecture)
  - [3. Core Components](#3-core-components)
    - [3.1 API Gateway](#31-api-gateway)
      - [3.1.2. Data type routing](#312-data-type-routing)
    - [3.2 Processing Services](#32-processing-services)
    - [3.3 Queue Architecture](#33-queue-architecture)
      - [Mô tả luồng:](#mô-tả-luồng)
    - [3.4 Key Design Decisions](#34-key-design-decisions)
  - [4. Document Upload Flow](#4-document-upload-flow)
    - [4.1 Design Decisions](#41-design-decisions)
    - [4.2 Upload Flow Diagram](#42-upload-flow-diagram)
    - [4.3 Upload Case Handling](#43-upload-case-handling)
    - [4.4 Conflict Resolution Options](#44-conflict-resolution-options)
    - [4.5 Soft Delete \& Restore](#45-soft-delete--restore)
  - [5. Pipeline Configuration](#5-pipeline-configuration)
    - [5.1 Ingestion Pipeline Configuration](#51-ingestion-pipeline-configuration)
    - [5.2 Retrieval Pipeline Configuration](#52-retrieval-pipeline-configuration)
  - [6. Storage Architecture](#6-storage-architecture)
  - [7. Data Models \& Database Schema](#7-data-models--database-schema)
    - [7.1 User Management Tables](#71-user-management-tables)
    - [7.2 RAG Data Tables](#72-rag-data-tables)
    - [7.3 Pipeline Tables](#73-pipeline-tables)
  - [8. Ingestion Pipeline Flow](#8-ingestion-pipeline-flow)
  - [9. Retrieval Pipeline Flow](#9-retrieval-pipeline-flow)
  - [10. Permission Model](#10-permission-model)
    - [10.1 Roles](#101-roles)
    - [10.2 Query-Time Filter](#102-query-time-filter)
      - [KB Level](#kb-level)
      - [Document Level (Inherit)](#document-level-inherit)
    - [🔄 Permission Filter Flow (Đơn giản hóa)](#-permission-filter-flow-đơn-giản-hóa)
  - [11. API Design](#11-api-design)
    - [11.1 Document APIs](#111-document-apis)
    - [11.2 Query APIs](#112-query-apis)
  - [12. Technology Stack](#12-technology-stack)
  - [13. Deployment Architecture](#13-deployment-architecture)
  - [14. Implementation Roadmap](#14-implementation-roadmap)

---

## 1. Executive Summary

RAG Service QuickWin là một **No-Code RAG Platform** cho phép người dùng doanh nghiệp - đặc biệt là những người **không có background kỹ thuật** - có thể tự xây dựng và vận hành một hệ thống RAG hoàn chỉnh chỉ thông qua giao diện cấu hình trực quan.

### Design Principles

| Principle | Description |
|-----------|-------------|
| **No-Code First** | Người dùng non-technical có thể tự build pipeline |
| **Simplicity** | Config tối thiểu, auto-detect khi có thể |
| **Multi data types processing** | Cho phép tạo dynamic pipeline để adapt với nhiều loại data |

### Key Features

| Feature | Description |
|---------|-------------|
| **No-Code Pipeline Builder** | Xây dựng RAG pipeline chỉ bằng UI config, không cần viết code |
| **RBAC** | Role-Based Access Control đầy đủ (Admin, Tenant Admin, KB Manager, Contributor, Viewer) |
| **Multi-Type Support** | Hỗ trợ PDF, Excel, Word, Image, Audio, HTML - tự động detect và parse |
| **Hybrid Search** | Vector (Milvus) + Fulltext (Elasticsearch) với weight tuỳ chỉnh |
| **Document Management** | Upload với conflict handling, soft delete, restore từ Trash |
| **Fine-grained Permissions** | Phân quyền ở mức Document và Knowledge Base |

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           RAG SERVICE QUICKWIN                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌──────────────────────────────────────────────────────────────────────────┐   │
│  │                            User Interface                                 │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │   │
│  │  │   Upload     │  │  Configure   │  │    Query     │  │    Trash     │  │   │
│  │  │  Documents   │  │  Pipelines   │  │   Interface  │  │   Manager    │  │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘  │   │
│  └──────────────────────────────────────────────────────────────────────────┘   │
│                                     │                                            │
│                                     ▼                                            │
│  ┌──────────────────────────────────────────────────────────────────────────┐   │
│  │                           API Gateway                                     │   │
│  │                    (Auth, Rate Limit, Routing)                            │   │
│  └──────────────────────────────────────────────────────────────────────────┘   │
│                                     │                                            │
│         ┌───────────────────────────┼───────────────────────────┐               │
│         ▼                           ▼                           ▼               │
│  ┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐         │
│  │    Upload       │      │    Push to      │      │   Management    │         │
│  │   Middleware    │      │     Queue       │      │    Service      │         │
│  │                 │      │                 │      │                 │         │
│  │ • Validate      │      │                 │      │ • User/Group    │         │
│  │ • Check conflict│      │                 │      │ • KB CRUD       │         │
│  │ • Store MinIO   │      │                 │      │ • Pipeline cfg  │         │
│  │                 │      │                 │      │ • Permissions   │         │
│  └────────┬────────┘      └────────┬────────┘      └─────────────────┘         │
│           │                        │                                             │
│           ▼                        ▼                                             │
│  ┌──────────────────────────────────────────────────────────────────────────┐   │
│  │                      Message Queue (Redis)                                │   │
│  │                                                                           │   │
│  │  ┌────────────────────────────┐    ┌────────────────────────────┐        │   │
│  │  │     Ingestion Queue        │    │     Retrieval Queue        │        │   │
│  │  │                            │    │                            │        │   │
│  │  │  Request contains:         │    │  Request contains:         │        │   │
│  │  │  • document_ids            │    │  • query                   │        │   │
│  │  │  • pipeline_config         │    │  • pipeline_config         │        │   │
│  │  │  • kb_id                   │    │  • kb_id                   │        │   │
│  │  │  • user_context            │    │  • user_context            │        │   │
│  │  └────────────────────────────┘    └────────────────────────────┘        │   │
│  └──────────────────────────────────────────────────────────────────────────┘   │
│           │                                    │                                │
│           ▼                                    ▼                                │
│  ┌───────────────────────────────┐   ┌───────────────────────────────┐         │
│  │      Ingestion Worker         │   │      Retrieval Worker         │         │
│  │      (Auto-scale)             │   │      (Auto-scale)             │         │
│  │                               │   │                               │         │
│  │  ┌─────────────────────────┐  │   │  ┌─────────────────────────┐  │         │
│  │  │ 1. Parser Service       │  │   │  │ 1. Query Processor      │  │         │
│  │  │    (Extract content)    │  │   │  │    (Optiona l)          │  │         │
│  │  └───────────┬─────────────┘  │   │  └───────────┬─────────────┘  │         │
│  │              ▼                │   │              ▼                │         │
│  │  ┌─────────────────────────┐  │   │  ┌─────────────────────────┐  │         │
│  │  │ 2. Content Router       │  │   │  │ 2. Embedder Service     │  │         │
│  │  │    (Detect content type)│  │   │  │    (Query vector)       │  │         │
│  │  └─────┬───────┬───────┬───┘  │   │  └───────────┬─────────────┘  │         │
│  │        │       │       │      │   │              ▼                │         │
│  │        ▼       ▼       ▼      │   │  ┌─────────────────────────┐  │         │
│  │  ┌─────────────────────────┐  │   │  │ 3. Searcher Service     │  │         │
│  │  │ 3. Chunker Service      │  │   │  │    (Milvus + ES + RRF)  │  │         │
│  │  │  ┌───────┬───────┬────┐ │  │   │  └───────────┬─────────────┘  │         │
│  │  │  │Unstru-│Struc- │Code│ │  │   │              ▼                │         │
│  │  │  │ctured │tured  │AST │ │  │   │  ┌─────────────────────────┐  │         │
│  │  │  └───────┴───────┴────┘ │  │   │  │ 4. Reranker Service     │  │         │
│  │  └───────────┬─────────────┘  │   │  │    (Optional)           │  │         │
│  │              ▼                │   │  └───────────┬─────────────┘  │         │
│  │  ┌─────────────────────────┐  │   │              ▼                │         │
│  │  │ 4. Embedder Service     │  │   │  ┌─────────────────────────┐  │         │
│  │  │    (Same for all types) │  │   │  │ 5. LLM Service          │  │         │
│  │  └───────────┬─────────────┘  │   │  │    (Generate answer)    │  │         │
│  │              ▼                │   │  └─────────────────────────┘  │         │
│  │  ┌─────────────────────────┐  │   │                               │         │
│  │  │ 5. Indexer Service      │  │   │                               │         │
│  │  │    (Milvus + ES)        │  │   │                               │         │
│  │  └─────────────────────────┘  │   │                               │         │
│  └───────────────┬───────────────┘   └───────────────┬───────────────┘         │
│                  │                                   │                          │
│                  └─────────────────┬─────────────────┘                          │
│                                    ▼                                            │
│  ┌──────────────────────────────────────────────────────────────────────────┐   │
│  │                         Processing Services                               │   │
│  │                                                                           │   │
│  │  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐  │   │
│  │  │  Parser   │ │  Chunker  │ │  Embedder │ │  Indexer  │ │  Searcher │  │   │
│  │  │  Service  │ │  Service  │ │  Service  │ │  Service  │ │  Service  │  │   │
│  │  └───────────┘ └───────────┘ └───────────┘ └───────────┘ └───────────┘  │   │
│  │  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐               │   │
│  │  │  Query    │ │  Reranker │ │    LLM    │ │  Content  │               │   │
│  │  │ Processor │ │  Service  │ │  Service  │ │  Router   │               │   │
│  │  └───────────┘ └───────────┘ └───────────┘ └───────────┘               │   │
│  └──────────────────────────────────────────────────────────────────────────┘   │
│                                     │                                            │
│                                     ▼                                            │
│  ┌──────────────────────────────────────────────────────────────────────────┐   │
│  │                            Data Layer                                     │   │
│  │  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐             │   │
│  │  │  MinIO    │  │PostgreSQL │  │  Milvus   │  │  Elastic  │             │   │
│  │  │  (Files)  │  │ (Metadata)│  │ (Vector)  │  │  (Text)   │             │   │
│  │  └───────────┘  └───────────┘  └───────────┘  └───────────┘             │   │
│  └──────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Core Components

### 3.1 API Gateway

| Service | Type | Responsibility |
|---------|------|----------------|
| **Push to MinIO** | API | Validate files, check conflicts, store object to MinIO and metadata to db |
| **Push to Queue** | API | Push request to correct queue (Ingestion/Retrieval) |
| **Management Service** | API | User/Group management, KB CRUD, Pipeline config, Permissions |

#### 3.1.2. Data type routing
(*Used when user upload data in multiple types*)
| Service | Type | Responsibility |
|---------|------|----------------|
| **Category input data** | Hard code | Based on file types, category them into same group for apply chunking strategies better|

### 3.2 Processing Services

| Service | Input | Output | Called By |
|---------|-------|--------|-----------|
| **Parser Service** | File path (MinIO) | Extracted text | Ingestion Worker |
| **Chunker Service** | Text + Config | Chunks | Ingestion Worker |
| **Embedder Service** | Chunks + Model config | Vectors | Ingestion Worker / Retrieval Worker |
| **Indexer Service** | Chunks + Vectors | Indexed in Milvus/ES | Ingestion Worker |
| **Query Processor** | Query + Config | Processed query | Retrieval Worker |
| **Searcher Service** | Query + Config | Search results | Retrieval Worker |
| **Reranker Service** | Results + Config | Reranked results | Retrieval Worker |
| **LLM Service** | Context + Query | Generated answer | Retrieval Worker |

### 3.3 Queue Architecture
```
┌──────────┐      ┌─────────┐      ┌─────────┐      ┌──────────┐
│  User    │ ──── │   API   │ ──── │   DB    │      │  Worker  │
└──────────┘      └─────────┘      └─────────┘      └──────────┘
                       │                                  │
                       │          ┌─────────┐             │
                       └───────── │  Queue  │ ────────────┘
                                  └─────────┘
```

#### Mô tả luồng:

Request của người dùng sẽ được đẩy vào queue với request_id và status = pending

**1. User gửi request:**

| Component | Action |
|-----------|--------|
| API | Tạo record trong DB với status = `"pending"` |
| API | Push chỉ `request_id` vào queue |
| API | Return thông báo tạo request bot được gửi thành công |

**2. User cancel:**

| Component | Action |
|-----------|--------|
| API | Update DB: status = `"cancelled"` |
| API | Done (không cần xóa message trong queue) |

**3. Worker xử lý:**

| Component | Action |
|-----------|--------|
| Worker | Nhận `request_id` từ queue |
| Worker | Query DB lấy request + status |
| Worker | IF status == `"cancelled"` → skip, ack message |
| Worker | IF status == `"pending"` → update status = `"processing"` → xử lý → update status = `"completed"` |

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           QUEUE ARCHITECTURE                                     │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  KEY DESIGN: 2 Queues Only, Config in Request, Sequential Service Calls         │
│                                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                        INGESTION QUEUE                                   │    │
│  │                                                                          │    │
│  │  Request Message:                                                        │    │
│  │  {                                                                       │    │
│  │    "request_id": "request_001",                                          │    │
│  │    "document_ids": ["doc_hash_1", "doc_hash_2"],                        │    │
│  │    "kb_id": "kb_001",                                                    │    │
│  │    "pipeline_config": "pipeline_001",                                                                    │    │
│  │    "user_context": { "user_id": "user_001", "tenant_id": "tenant_001" } │    │
│  │  }                                                                       │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                     │                                            │
│                                     ▼                                            │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                       INGESTION WORKER                                   │    │
│  │                                                                          │    │
│  │  for each document_id:                                                   │    │
│  │    1. Call Parser Service    → extracted_text                           │    │
│  │    2. Call Chunker Service   → chunks (based on config)                 │    │
│  │    3. Call Embedder Service  → vectors (based on config)                │    │
│  │    4. Call Indexer Service   → index to Milvus/ES (based on config)     │    │
│  │    5. Update document status in PostgreSQL                              │    │
│  │                                                                          │    │
│  │  ⚠️ NO queue between steps - sequential calls within worker             │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  ═══════════════════════════════════════════════════════════════════════════    │
│                                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                        RETRIEVAL QUEUE                                  │    │
│  │                                                                          │    │
│  │  Request Message:                                                        │    │
│  │  {                                                                       │    │
│  │    "job_id": "query_001",                                                │    │
│  │    "kb_id": "kb_001",                                                    │    │
│  │    "pipeline_config": {                                                  │    │
│  │      "search": { "type": "hybrid", "vector_weight": 0.6 },              │    │
│  │      "prompt_processing": { "methods": ["query_expansion"] },           │    │
│  │      "retrieval": { "top_k": 10 },                                       │    │
│  │      "reranking": { "enabled": true, "model": "bge-reranker-v2" },      │    │
│  │      "llm": { "model": "gpt-4", "temperature": 0.7 }                    │    │
│  │    },                                                                    │    │
│  │    "user_context": { "user_id": "user_001", "groups": ["finance"] }     │    │
│  │  }                                                                       │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                     │                                            │
│                                     ▼                                            │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                       RETRIEVAL WORKER                                   │    │
│  │                                                                          │    │
│  │  1. Call Query Processor  → processed_query (based on config)           │    │
│  │  2. Call Embedder Service → query_vector                                │    │
│  │  3. Call Searcher Service → results (with permission filter)            │    │
│  │  4. Call Reranker Service → reranked_results (if enabled)               │    │
│  │  5. Call LLM Service      → generated_answer                            │    │
│  │  6. Return/Store response                                               │    │
│  │                                                                          │    │
│  │  ⚠️ NO queue between steps - sequential calls within worker             │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 3.4 Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **2 Queues only** | Đơn giản hóa, mỗi pipeline có 1 queue riêng |
| **Config in request** | Worker linh hoạt, có thể xử lý nhiều config khác nhau |
| **Sequential service calls** | Không cần queue giữa các steps, giảm complexity |
| **Services stateless** | Dễ scale, mỗi service làm 1 việc duy nhất |

  ---

  ## 4. Document Upload Flow

  ### 4.1 Design Decisions

  | Decision | Value | Rationale |
  |----------|-------|-----------|
  | **Uniqueness** | `kb_id + filename` | 1 file chỉ tồn tại 1 lần trong 1 KB |
  | **ID Generation** | `hash(kb_id + ":" + filename)` | Deterministic, dễ check conflict |
  | **Versioning** | Không có | Đơn giản hóa, user tự quản lý |
  | **Delete** | Soft delete | Cho phép restore từ Trash UI |
  | **Cross-KB** | Cho phép | Cùng file có thể tồn tại ở nhiều KB (physical copy) |

  ### 4.2 Upload Flow Diagram

  ```
  ┌─────────────────────────────────────────────────────────────────────────────────┐
  │                           DOCUMENT UPLOAD FLOW                                   │
  ├─────────────────────────────────────────────────────────────────────────────────┤
  │                                                                                  │
  │  User Upload File(s)                                                            │
  │         │                                                                        │
  │         ▼                                                                        │
  │  ┌─────────────────────────────────────────────────────────────────────────┐    │
  │  │                      UPLOAD MIDDLEWARE SERVICE                           │    │
  │  └─────────────────────────────────────────────────────────────────────────┘    │
  │         │                                                                        │
  │         ▼                                                                        │
  │  ┌─────────────────┐                                                            │
  │  │ 1. Validation   │ ── Check file type, size, KB exists?                       │
  │  └────────┬────────┘                                                            │
  │           │                                                                      │
  │           ▼                                                                      │
  │  ┌─────────────────┐                                                            │
  │  │ 2. Generate ID  │ ── id = hash(kb_id + ":" + filename)                       │
  │  └────────┬────────┘                                                            │
  │           │                                                                      │
  │           ▼                                                                      │
  │  ┌─────────────────┐                                                            │
  │  │ 3. Check Exist  │ ── SELECT * FROM uploaded_documents WHERE id = ?           │
  │  └────────┬────────┘                                                            │
  │           │                                                                      │
  │      ┌────┴────────────────────┐                                                │
  │      │                         │                                                │
  │   Không tồn tại             Đã tồn tại                                          │
  │      │                         │                                                │
  │      │                    ┌────┴────┐                                           │
  │      │                    │         │                                           │
  │      │               is_active   is_active                                      │
  │      │                = TRUE     = FALSE                                        │
  │      │                    │         │                                           │
  │      ▼                    ▼         ▼                                           │
  │   CREATE              CONFLICT   REACTIVATE                                     │
  │      │                    │         │                                           │
  │      │              Return 409      │                                           │
  │      │              with options    │                                           │
  │      │                    │         │                                           │
  │      ▼                    ▼         ▼                                           │
  │  ┌─────────────────────────────────────────────────────────────────────────┐    │
  │  │ 4. Store to MinIO + Save metadata to PostgreSQL                         │    │
  │  └────────┬────────────────────────────────────────────────────────────────┘    │
  │           │                                                                      │
  │           ▼                                                                      │
  │  ┌─────────────────────────────────────────────────────────────────────────┐    │
  │  │ 5. Push to INGESTION QUEUE                                               │    │
  │  │    {                                                                     │    │
  │  │      document_ids: ["doc_hash_1"],                                       │    │
  │  │      kb_id: "kb_001",                                                    │    │
  │  │      pipeline_config: { ... from KB's active ingestion pipeline }        │    │
  │  │    }                                                                     │    │
  │  └─────────────────────────────────────────────────────────────────────────┘    │
  │           │                                                                      │
  │           ▼                                                                      │
  │  ┌─────────────────────────────────────────────────────────────────────────┐    │
  │  │ 6. INGESTION WORKER picks up job and processes sequentially             │    │
  │  │    → Parser Service → Chunker Service → Embedder Service → Indexer      │    │
  │  └─────────────────────────────────────────────────────────────────────────┘    │
  │                                                                                  │
  └─────────────────────────────────────────────────────────────────────────────────┘
  ```

  ### 4.3 Upload Case Handling

  | Case | Condition | Action |
  |------|-----------|--------|
  | **CREATE** | Document không tồn tại | Tạo mới record + upload MinIO + push queue |
  | **CONFLICT** | Document tồn tại, `is_active = TRUE` | Return 409 với options: SKIP / RENAME / REPLACE |
  | **REACTIVATE** | Document tồn tại, `is_active = FALSE` | Kích hoạt lại + update content mới |

  ### 4.4 Conflict Resolution Options

  | Option | Action |
  |--------|--------|
  | **SKIP** | Không làm gì, giữ nguyên file cũ |
  | **RENAME** | User đổi tên file → tạo ID mới → retry as CREATE |
  | **REPLACE** | Ghi đè content mới + delete chunks cũ + re-process |

  ### 4.5 Soft Delete & Restore

  ```
  SOFT DELETE:
  • Set is_active = FALSE
  • Set deleted_at = NOW()
  • KHÔNG xóa record, KHÔNG xóa file trong MinIO
  • Chunks đánh dấu is_active = FALSE

  RESTORE (từ Trash UI):
  • Set is_active = TRUE
  • Không cần upload lại (file vẫn còn trong MinIO)
  • Chunks được reactivate
  ```

---

## 5. Pipeline Configuration

### 5.1 Ingestion Pipeline Configuration

```json
{
  "parser": {
    "pdf": {
      "method": "pypdf",
      "lang": "Vietnamese",
      "output_format": "text            "
    },
    "image": {
      "method": "vlm",
      "llm_id": "gpt-4-vision",
      "output_format": "text"
    },
    "audio": {
      "method": "whisper",
      "llm_id": "whisper-large-v3",
      "output_format": "text"
    },
    "document": {
      "method": "unstructured",
      "output_format": "text"
    },
    "spreadsheet": {
      "method": "pandas",
      "output_format": "json"
    },
    "code": {
      "method": "treesitter",
      "output_format": "ast"
    }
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
      "preserve_structure": true, // giữ nguyên cấu trúc hoặc flatten về text
      "output_format": "markdown_table"
    },
    
    "code": {
      "method": "ast_semantic",
      "granularity": "function", // function/class = split by chunking
      "max_chunk_size": 1000,
      "include_context": true,  // gồm context cần thiết để hiểu task đó (ex: docstring)
      "preserve_imports": true  // có gán các import lib vào mỗi chunk hay ko
    },
    
    "mixed": {
      "method": "adaptive", //adaptive = tự động detect phần nào là structure phần nào unstructure
      "detect_boundaries": true, // phát hiên và split theo boundaries của từng loại data
      "fallback": "text" // nếu không thể detect, mặc định treat như text
    }
  }
  
  "embedding": { 
    "text": {
      "model": "jinaai-v3",
      "normalize": true,
      "base_url": "aiep_path",
      "dimension": 3072,
      "batch_size": 100,
      "max_tokens": 8191,
    },
    "table": {
      "model": "embed-multilingual-v3.0",
      "normalize": true,
      "base_url": "aiep_path",
      "dimension": 3072,
      "batch_size": 100,
      "max_tokens": 8191,
      "prefix": "Represent this table for retrieval: "
    },
    "code": {
      "model": "voyage_code",
      "normalize": true,
      "base_url": "aiep_path",
      "dimension": 3072,
      "batch_size": 100,
      "max_tokens": 8191
    }
  },
  
  "indexing": {
    "strategy": "multi_collection",
    
    "vector_db": {
      "type": "milvus",
      "collections": {
        "text": {
          "name": "kb_text",
          "index_type": "AUTOINDEX",
          "metric_type": "COSINE",
          "partition_key": "source_id"
        },
        "table": {
          "name": "kb_table",
          "index_type": "AUTOINDEX",
          "metric_type": "COSINE",
          "partition_key": "source_id"
        },
        "code": {
          "name": "kb_code",
          "index_type": "AUTOINDEX",
          "metric_type": "COSINE",
          "partition_key": "language"
        }
      }
    },
    
    "text_db": {
      "type": "elasticsearch",
      "indices": {
        "text": {
          "name": "kb_text_keyword",
          "analyzer": "vietnamese"
        },
        "table": {
          "name": "kb_table_keyword",
          "analyzer": "standard"
        },
        "code": {
          "name": "kb_code_keyword",
          "analyzer": "standard"
        }
      }
    }
  }
}
```

### 5.2 Retrieval Pipeline Configuration

```json
{
  "query_processing": {
    "enabled": true,
    "language_detection": {
      "enabled": true,
      "default_language": "vi"
    },
    "query_expansion": {
      "enabled": false,
      "method": "llm",
      "llm_config": {
        "model": "gpt-4o-mini",
        "base_url": "aiep_path",
        "max_expansions": 3
      }
    },
    "query_rewrite": {
      "enabled": false,
      "method": "llm"
    }
  },

  "embedding": {
    "strategy": "multi_model",
    "models": {
      "text": {
        "model": "jinaai-v3",
        "base_url": "aiep_path",
        "dimension": 3072,
        "normalize": true,
        "max_tokens": 8191
      },
      "table": {
        "model": "embed-multilingual-v3.0",
        "base_url": "aiep_path",
        "dimension": 3072,
        "normalize": true,
        "max_tokens": 8191,
        "prefix": "Represent this query for table retrieval: "
      },
      "code": {
        "model": "voyage_code",
        "base_url": "aiep_path",
        "dimension": 3072,
        "normalize": true,
        "max_tokens": 8191
      }
    },
    "parallel_embedding": true
  },

  "search": {
    "mode": "hybrid",    
    "vector_search": {
      "enabled": true,
      "top_k_per_collection": 20,
      "score_threshold": 0.5,
      "metric_type": "COSINE"
    },

    "text_search": {
      "enabled": true,
      "top_k_per_collection": 20,
      "analyzer": "auto",
      "fields": ["content", "metadata.title"],
      "boost": {
        "content": 1.0,
        "metadata.title": 1.5
      }
    },

    "hybrid": {
      "fusion_method": "rrf",
      "rrf_k": 60,
      "weights": {
        "vector": 0.6,
        "text": 0.4
      }
    },

    "collections": {
      "search_all": true,
      "include": ["text", "table", "code"],
      "collection_weights": {
        "text": 1.0,
        "table": 1.0,
        "code": 1.0
      }
    }
  },

  "merge": {
    "strategy": "interleave",
    "score_normalization": "min_max",
    "deduplication": {
      "enabled": true,
      "method": "content_hash",
      "similarity_threshold": 0.95
    },
    "max_results_before_rerank": 100
  },

  "reranking": {
    "enabled": true,
    "model": "bge-reranker-v2-m3",
    "base_url": "aiep_path",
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

---

## 6. Storage Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           STORAGE ARCHITECTURE                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  PostgreSQL                                                                    │
│  ├── User Management: tenants, users, roles, groups, audit_logs                │
│  ├── RAG Data: knowledge_bases, uploaded_documents, chunks                     │
│  └── Pipeline Config: ingestion_pipelines, retrieval_pipelines, pipeline_runs  │
│                                                                                  │
│  Milvus (Vector Search)                                                         │
│  └── chunk_id, embedding, document_id, is_active, permissions                  │
│                                                                                  │
│  Elasticsearch (Fulltext Search)                                                │
│  └── chunk_id, content, document_id, is_active, permissions                    │
│                                                                                  │
│  MinIO (File Storage) - tenant là optional                                      │
│  └── rag-storage/{kb_id}/documents/{doc_id_hash}.{ext}                         │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Data Models & Database Schema

> **Schema Definition:** Xem chi tiết tại [schema_design.sql](./schema_design.sql)

### 7.1 User Management Tables
- `tenants` - Quản lý tenant
- `users` - Quản lý user
- `roles` - Định nghĩa role
- `user_roles` - Gán role cho user
- `groups` - Quản lý group
- `user_groups` - Gán user vào group

### 7.2 RAG Data Tables
- `knowledge_bases` - Quản lý Knowledge Base
- `uploaded_documents` - Quản lý document (soft delete)
- `chunks` - Lưu trữ chunks của document

### 7.3 Pipeline Tables
- `ingestion_pipelines` - Cấu hình Ingestion Pipeline
- `retrieval_pipelines` - Cấu hình Retrieval Pipeline
- `pipeline_runs` - Tracking job execution

---

## 8. Ingestion Pipeline Flow

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         INGESTION PIPELINE FLOW                                  │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Config (6 Steps) → Upload Middleware → INGESTION QUEUE → INGESTION WORKER │
│                                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                       INGESTION WORKER                                   │    │
│  │                                                                          │    │
│  │  For each document in request:                                          │    │
│  │                                                                          │    │
│  │  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌───────────┐ │    │
│  │  │   Parser    │───▶│   Chunker   │───▶│  Embedder   │───▶│  Indexer  │ │    │
│  │  │   Service   │    │   Service   │    │   Service   │    │  Service  │ │    │
│  │  └─────────────┘    └─────────────┘    └─────────────┘    └───────────┘ │    │
│  │        │                  │                  │                  │        │    │
│  │        ▼                  ▼                  ▼                  ▼        │    │
│  │   Read MinIO       Save chunks to      Generate vectors   Index to      │    │
│  │   Extract text     PostgreSQL          (batch)            Milvus + ES   │    │
│  │                                                                          │    │
│  │  ⚠️ Sequential calls - NO queue between services                        │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 9. Retrieval Pipeline Flow

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         RETRIEVAL PIPELINE FLOW                                  │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  Query Request → Query Service  → RETRIEVAL WORKER                              │
│                                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                       RETRIEVAL WORKER                                   │    │
│  │                                                                          │    │
│  │  ┌───────────┐   ┌───────────┐   ┌───────────┐   ┌───────────┐         │    │
│  │  │  Query    │──▶│  Embedder │──▶│  Searcher │──▶│  Reranker │──▶ LLM  │    │
│  │  │ Processor │   │  Service  │   │  Service  │   │  Service  │         │    │
│  │  └───────────┘   └───────────┘   └───────────┘   └───────────┘         │    │
│  │        │               │               │               │                │    │
│  │        ▼               ▼               ▼               ▼                │    │
│  │   Process query   Query vector   Search Milvus    Rerank results       │    │
│  │   (expansion,                    + Elasticsearch  (if enabled)         │    │
│  │    rewrite)                      + RRF fusion                          │    │
│  │                                  + Permission filter                   │    │
│  │                                  + is_active filter                    │    │
│  │                                                                          │    │
│  │  ⚠️ Sequential calls - NO queue between services                        │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 10. Permission Model

### 10.1 Roles

| Role | Permissions |
|------|-------------|
| **Admin** | Manage tenants, users, system settings |
| **KB Builder** | Configure pipelines, upload/delete documents, create/delete KBs |
| **General user** | Query on built KB |

### 10.2 Query-Time Filter

**✅ Confirm Permission Logic**

#### KB Level

| Aspect | Rule |
|--------|------|
| **Ai được sửa KB** | Chỉ KB owner (upload, delete, config pipeline) |
| **Ai được query** | Users/Groups được cấp quyền |
| **Visibility** | KB không hiển thị với user không có quyền |

#### Document Level (Inherit)

| Document permission_type | Behavior |
|--------------------------|----------|
| **public** (default) | Kế thừa từ KB → ai access được KB thì query được document |
| **private** | Override → chỉ document owner |
| **custom** | Override → chỉ users/groups được chỉ định |

---

### 🔄 Permission Filter Flow (Đơn giản hóa)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                      PERMISSION FILTERING FLOW                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Query: "What was Q3 revenue?" to KB "finance-reports"                     │
│         │                                                                        │
│         ▼                                                                        │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  LAYER 1: KB Permission Check (API Level)                                │    │
│  │                                                                          │    │
│  │  Check: User có quyền access KB không?                                  │    │
│  │                                                                          │    │
│  │  KB.permission_type = 'public'  → Tất cả user trong tenant OK           │    │
│  │  KB.permission_type = 'private' → Chỉ KB owner OK                       │    │
│  │  KB.permission_type = 'custom'  → Check kb_access table                 │    │
│  │                                                                          │    │
│  │  ❌ Không có quyền → 403 Forbidden (KB không hiển thị)                  │    │
│  │  ✅ Có quyền → Tiếp tục Layer 2                                         │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│         │                                                                        │
│         ▼                                                                        │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  LAYER 2: Document Filter (Search Level - Milvus/ES)                    │    │
│  │                                                                          │    │
│  │  Filter:                                                                │    │
│  │  ┌───────────────────────────────────────────────────────────────────┐  │    │
│  │  │  MUST: is_active = TRUE                                           │  │    │
│  │  └───────────────────────────────────────────────────────────────────┘  │    │
│  │                          AND                                            │    │
│  │  ┌───────────────────────────────────────────────────────────────────┐  │    │
│  │  │  Document Permission (at least one):                              │  │    │
│  │  │                                                                   │  │    │
│  │  │  • permission_type = 'public'  → OK (đã pass KB check)           │  │    │
│  │  │  • permission_type = 'private'  → owner_id = current_user        │  │    │
│  │  │  • permission_type = 'custom'   → user in allowed_users/groups   │  │    │
│  │  └───────────────────────────────────────────────────────────────────┘  │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│         │                                                                        │
│         ▼                                                                        │
│  Search Results                                                                 │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```
---

## 11. API Design

### 11.1 Document APIs

```yaml
POST   /api/v1/knowledge-bases/{kb_id}/documents/upload
POST   /api/v1/knowledge-bases/{kb_id}/documents/upload/resolve
GET    /api/v1/knowledge-bases/{kb_id}/documents
DELETE /api/v1/documents/{id}

# Trash
GET    /api/v1/knowledge-bases/{kb_id}/trash
POST   /api/v1/knowledge-bases/{kb_id}/trash/restore
```

### 11.2 Query APIs

```yaml
# Sync
POST   /api/v1/knowledge-bases/{kb_id}/query

# Async
POST   /api/v1/knowledge-bases/{kb_id}/query/async
GET    /api/v1/jobs/{job_id}
```

---

## 12. Technology Stack

| Component | Technology |
|-----------|------------|
| **API** | FastAPI |
| **Database** | PostgreSQL 15+ |
| **Vector DB** | Milvus 2.3+ |
| **Search** | Elasticsearch 8.x |
| **Storage** | MinIO |
| **Queue** | Redis 7+ |
| **Workers** | Celery |

---

## 13. Deployment Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        KUBERNETES DEPLOYMENT                                     │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  Ingress (NGINX)                                                                │
│       │                                                                          │
│       ▼                                                                          │
│  API Services                                                                   │
│  ├── Upload Middleware (replicas: 3)                                           │
│  ├── Query Service (replicas: 3)                                               │
│  └── Management Service (replicas: 2)                                          │
│       │                                                                          │
│       ▼                                                                          │
│  Workers (HPA)                                                                  │
│  ├── Ingestion Workers (min: 2, max: 20)                                       │
│  └── Retrieval Workers (min: 2, max: 10)                                       │
│       │                                                                          │
│       ▼                                                                          │
│  Processing Services                                                            │
│  ├── Parser, Chunker, Embedder, Indexer                                        │
│  └── Query Processor, Searcher, Reranker, LLM                                  │
│       │                                                                          │
│       ▼                                                                          │
│  Data Layer (StatefulSets)                                                      │
│  └── PostgreSQL, Milvus, Elasticsearch, MinIO, Redis                           │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 14. Implementation Roadmap

| Phase | Duration | Deliverables |
|-------|----------|--------------|
| **1. Foundation** | Week 1-2 | PostgreSQL schema, Auth, API structure, Redis queues |
| **2. Services** | Week 3-4 | Parser, Chunker, Embedder, Indexer services |
| **3. Ingestion** | Week 5-6 | Upload middleware, Ingestion Worker, conflict handling |
| **4. Retrieval** | Week 7-8 | Searcher, Reranker, LLM services, Retrieval Worker |
| **5. Production** | Week 9-10 | UI, monitoring, testing, documentation |

**Total: 10 weeks**

---

*Document Version: 4.1.0*  
*Last Updated: 2025-01-27*

theê model adapter
agent response -> kêt noố voớvoiwcác module