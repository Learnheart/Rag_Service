# Kiến trúc tổng quan — RAG Service QuickWin

[CẬP NHẬT: 10/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.1) · `architecture.md` (v4.1.0)

---

## 1. Tầm nhìn kiến trúc

RAG Service QuickWin là **No-Code RAG Platform** cho phép knowledge workers tự xây dựng và vận hành hệ thống RAG hoàn chỉnh qua giao diện cấu hình trực quan. Kiến trúc được thiết kế theo hướng **microservices**, mỗi processing service là stateless và scale độc lập trên Kubernetes.

---

## 2. Nguyên tắc thiết kế

| Nguyên tắc | Mô tả |
|------------|-------|
| **No-Code First** | Mọi thao tác build pipeline hoàn toàn qua UI, không cần viết code |
| **Simplicity** | Config tối thiểu, auto-detect khi có thể, smart defaults cho mọi lựa chọn |
| **Multi Data Types** | Pipeline động, tự động adapt với nhiều loại dữ liệu đầu vào |
| **Stateless Services** | Mỗi processing service không giữ state, dễ scale horizontally |
| **Queue-based Decoupling** | Chỉ 2 queue (Ingestion + Retrieval), config đi kèm trong request |
| **Graceful Degradation** | Hệ thống tiếp tục hoạt động khi một thành phần bị lỗi |

---

## 3. Sơ đồ kiến trúc tổng quan

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        RAG SERVICE QUICKWIN                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                      User Interface Layer                         │  │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌──────────────┐   │  │
│  │  │  Upload    │ │  Pipeline  │ │   Query    │ │   Admin      │   │  │
│  │  │ Documents  │ │  Builder   │ │ Interface  │ │  Dashboard   │   │  │
│  │  └────────────┘ └────────────┘ └────────────┘ └──────────────┘   │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                  │                                      │
│                                  ▼                                      │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                    API Gateway Layer                               │  │
│  │              (Auth · Rate Limit · Routing)                        │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐    │  │
│  │  │   Upload     │  │   Push to    │  │   Management         │    │  │
│  │  │  Middleware   │  │    Queue     │  │    Service           │    │  │
│  │  └──────┬───────┘  └──────┬───────┘  └──────────────────────┘    │  │
│  └─────────┼─────────────────┼──────────────────────────────────────┘  │
│            │                 │                                          │
│            ▼                 ▼                                          │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                    Message Queue Layer (Redis)                     │  │
│  │    ┌─────────────────────┐    ┌─────────────────────┐             │  │
│  │    │   Ingestion Queue   │    │   Retrieval Queue    │             │  │
│  │    └──────────┬──────────┘    └──────────┬──────────┘             │  │
│  └───────────────┼──────────────────────────┼────────────────────────┘  │
│                  ▼                          ▼                           │
│  ┌───────────────────────────┐  ┌───────────────────────────┐          │
│  │    Ingestion Workers      │  │    Retrieval Workers       │          │
│  │    (HPA: min 2, max 20)   │  │    (HPA: min 2, max 10)   │          │
│  │                           │  │                            │          │
│  │  Parser                   │  │  Query Processor           │          │
│  │    → Content Segmenter    │  │    → Embedder              │          │
│  │    → Chunker              │  │    → Searcher (Hybrid)     │          │
│  │    → Embedder             │  │    → Reranker              │          │
│  │    → Indexer              │  │    → LLM Generator         │          │
│  └───────────┬───────────────┘  └──────────┬─────────────────┘          │
│              │                              │                           │
│              └──────────────┬───────────────┘                           │
│                             ▼                                           │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                      Data Layer                                   │  │
│  │  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐        │  │
│  │  │PostgreSQL │ │  Milvus   │ │Elastic-   │ │   MinIO   │        │  │
│  │  │(Metadata) │ │ (Vector)  │ │search     │ │  (Files)  │        │  │
│  │  │           │ │           │ │(Fulltext) │ │           │        │  │
│  │  └───────────┘ └───────────┘ └───────────┘ └───────────┘        │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│                    ┌────────────────────────┐                           │
│                    │  AI Endpoint Platform  │                           │
│                    │       (AIEP)           │                           │
│                    └────────────────────────┘                           │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Các layer chính

### 4.1 User Interface Layer

Giao diện No-Code cho phép người dùng thực hiện mọi thao tác qua UI:

| Module | Chức năng |
|--------|-----------|
| **Upload Documents** | Upload file, xử lý conflict (skip/rename/replace), quản lý Trash |
| **Pipeline Builder** | Cấu hình pipeline ingestion/retrieval với smart defaults + advanced options |
| **Query Interface** | Truy vấn hỏi đáp trên KB, xem kết quả với source citations |
| **Admin Dashboard** | Giám sát hệ thống, quản lý user, quota, audit logs |

### 4.2 API Gateway Layer

Điểm entry duy nhất cho mọi request, chịu trách nhiệm:

- **Authentication/Authorization** — Email/password + OAuth2 (Google, GitHub), kiểm tra quyền
- **Rate Limiting** — Áp dụng quota per user (60 queries/phút per user)
- **Request Routing** — Phân phối request đến đúng service

Gồm 3 service chính:

| Service | Trách nhiệm |
|---------|-------------|
| **Upload Middleware** | Validate file, check conflict, store MinIO, save metadata PostgreSQL |
| **Push to Queue** | Đẩy request vào đúng queue (Ingestion/Retrieval) với config đi kèm |
| **Management Service** | User/Group CRUD, KB CRUD, Pipeline config, Permissions |

### 4.3 Message Queue Layer

Sử dụng **Redis 7+** với thiết kế **chỉ 2 queue**:

| Queue | Mục đích | Message chứa |
|-------|----------|-------------|
| **Ingestion Queue** | Xử lý document ingestion | `request_id`, `document_ids`, `kb_id`, `pipeline_config`, `user_context` |
| **Retrieval Queue** | Xử lý query retrieval | `job_id`, `query`, `kb_id`, `pipeline_config`, `user_context` |

Config pipeline đi kèm trong request — worker linh hoạt xử lý nhiều config khác nhau.

### 4.4 Worker Layer

| Worker | Auto-scale | Chức năng |
|--------|------------|-----------|
| **Ingestion Workers** | HPA: min 2, max 20 | Gọi tuần tự: Parser → Content Segmenter → Chunker → Embedder → Indexer |
| **Retrieval Workers** | HPA: min 2, max 10 | Gọi tuần tự: Query Processor → Embedder → Searcher → Reranker → LLM |

Quy tắc quan trọng: **Không có queue giữa các step** — mọi service call là sequential trong worker.

### 4.5 Data Layer

| Component | Vai trò | Dữ liệu lưu trữ |
|-----------|---------|-------------------|
| **PostgreSQL 15+** | Metadata & config | Users, KBs, documents, chunks, pipeline configs, audit logs |
| **Milvus 2.3+** | Vector search | Chunk embeddings (COSINE, dimension 3072) |
| **Elasticsearch 8.x** | Fulltext search | Chunk content, Vietnamese analyzer |
| **MinIO** | Object storage | File gốc upload (path: `rag-storage/{kb_id}/documents/{doc_id_hash}.{ext}`) |
| **Redis 7+** | Message queue | Ingestion Queue + Retrieval Queue (ephemeral, không backup) |

### 4.6 External Dependencies

| Hệ thống | Vai trò |
|-----------|---------|
| **AI Endpoint Platform (AIEP)** | Cung cấp LLM, embedding models, reranker models — mọi model AI gọi qua AIEP |
| **Auth nội bộ (Email/Password + OAuth2)** | Authentication — user tự đăng ký (B2C), hỗ trợ Google, GitHub |

---

## 5. Tech Stack

| Component | Technology |
|-----------|------------|
| API Framework | FastAPI (Python) |
| Database | PostgreSQL 15+ |
| Vector DB | Milvus 2.3+ |
| Fulltext Search | Elasticsearch 8.x |
| File Storage | MinIO |
| Message Queue | Redis 7+ |
| Task Workers | Celery |
| Container Orchestration | Kubernetes |
| Ingress | NGINX |

---

## 6. Luồng dữ liệu chính

### 6.1 Luồng Ingestion (Upload → Index)

```
User upload file
  → Upload Middleware: validate, check conflict, store MinIO, save metadata
    → Push to Ingestion Queue
      → Ingestion Worker pick up job
        → Parser Service: đọc file từ MinIO, extract nội dung
          → Content Segmenter: nhận diện và tách content types (TEXT/TABLE/CODE/IMAGE_TEXT)
            → Chunker Service: chia nhỏ theo strategy phù hợp từng content type
              → Embedder Service: tạo vector embedding (multi-model theo content type)
                → Indexer Service: index vào Milvus (vector) + Elasticsearch (fulltext)
                  → Update document status trong PostgreSQL
```

### 6.2 Luồng Retrieval (Query → Answer)

```
User gửi query
  → Push to Retrieval Queue
    → Retrieval Worker pick up job
      → Query Processor: expansion/rewrite (optional)
        → Embedder Service: tạo query vector (multi-model)
          → Searcher Service: search Milvus + Elasticsearch + RRF fusion + permission filter
            → Reranker Service: cross-encoder reranking (optional, skip-able)
              → LLM Service: sinh câu trả lời từ context + query
                → Return response + log metadata
```

---

## 7. Quyết định thiết kế quan trọng

| Quyết định | Lý do |
|------------|-------|
| **2 Queue duy nhất** | Đơn giản hóa — mỗi pipeline có 1 queue riêng, không cần orchestration phức tạp |
| **Config trong request** | Worker linh hoạt, cùng worker xử lý được nhiều pipeline config khác nhau |
| **Sequential service calls** | Không cần queue giữa các step, giảm complexity, dễ debug và trace |
| **Stateless services** | Dễ scale horizontally, mỗi service làm 1 việc duy nhất |
| **Multi-model embedding** | Model khác nhau cho text/table/code — tối ưu chất lượng embedding theo content type |
| **Hybrid Search + RRF** | Kết hợp vector search + fulltext search, bù đắp nhược điểm của từng phương pháp |
| **Simplified RBAC (2 roles)** | Chỉ Admin + User — giảm complexity, mọi user đều có thể tạo KB |
| **Soft delete** | Cho phép restore từ Trash, tránh mất dữ liệu do thao tác nhầm |

---

## 8. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [02_component_design.md](02_component_design.md) | Thiết kế chi tiết từng component |
| [03_api_design.md](03_api_design.md) | Đặc tả API endpoints |
| [04_pipeline_design.md](04_pipeline_design.md) | Thiết kế pipeline Ingestion + Retrieval |
| [05_deployment_architecture.md](05_deployment_architecture.md) | Kiến trúc triển khai Kubernetes |
