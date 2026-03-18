# 02 — System Architecture

[CẬP NHẬT: 17/03/2026]

---

## Mục đích

Thư mục này chứa toàn bộ tài liệu kiến trúc hệ thống của dự án **RAG Service QuickWin**, bao gồm kiến trúc tổng quan, thiết kế chi tiết từng thành phần, đặc tả API, thiết kế pipeline xử lý dữ liệu, và kiến trúc triển khai trên Kubernetes.

---

## Kiến trúc tổng quan

```
User Interface → API Gateway → Core Services → Queue (Redis)
                                                    ↓
                                              Celery Workers
                                              (Ingestion / Retrieval)
                                                    ↓
                                    ┌───────────────┼───────────────┐
                                    ↓               ↓               ↓
                                PostgreSQL       Milvus      Elasticsearch
                                  MinIO
                                                    ↓
                                          AI Endpoint Platform (AIEP)
```

---

## Danh sách tài liệu

| # | Tài liệu | Mô tả | Nội dung chính |
|---|-----------|-------|----------------|
| 01 | [01_high_level_architecture.md](01_high_level_architecture.md) | Kiến trúc tổng quan | Nguyên tắc thiết kế, sơ đồ kiến trúc layers (UI → API Gateway → Queue → Workers → Data Layer), tech stack, luồng dữ liệu Ingestion + Retrieval, quyết định thiết kế quan trọng |
| 02 | [02_component_design.md](02_component_design.md) | Thiết kế thành phần chi tiết | API Gateway (Upload Middleware, Push to Queue, Management Service), 9 Processing Services (Parser, Content Segmenter, Chunker, Embedder, Indexer, Query Processor, Searcher, Reranker, LLM), Storage Architecture (PostgreSQL, Milvus, ES, MinIO, Redis), Soft Delete & Restore |
| 03 | [03_api_design.md](03_api_design.md) | Thiết kế API endpoints | RESTful API trên FastAPI: KB APIs, Document APIs (upload/conflict/trash/retry), Query APIs (sync/async), Pipeline Config APIs, Admin APIs (user/quota/audit/DLQ/dashboard), Health Check. Request/Response schema, error handling, HTTP status codes |
| 04 | [04_pipeline_design.md](04_pipeline_design.md) | Thiết kế Pipeline | Ingestion Pipeline (Parser → Content Segmenter → Chunker → Embedder → Indexer), Retrieval Pipeline (Query Processor → Embedder → Searcher → Reranker → LLM), pipeline config JSON chi tiết, Content Type Detection & Segmentation, Error Handling & Retry Strategy (exponential backoff, DLQ, partial failure), Graceful Degradation, Query Logging cho future evaluation |
| 05 | [05_deployment_architecture.md](05_deployment_architecture.md) | Kiến trúc triển khai | Kubernetes topology, Service Deployment Specs (replicas, HPA), Health Checks & Probes, Infrastructure Resilience (Circuit Breaker, Correlation ID, Alerting), Backup & Recovery (RPO/RTO), Networking & Security, Implementation Roadmap 10 tuần / 5 phases |
| 06 | [06_sequence_diagrams.md](06_sequence_diagrams.md) | Sequence Diagrams | Mermaid sequence diagrams chi tiết: tổng quan hệ thống, upload document (conflict handling), ingestion pipeline (5 bước), sync/async query, hybrid search (RRF fusion), error handling & retry (DLQ), graceful degradation, soft delete & restore, permission check 2-layer |

---

## Nguyên tắc thiết kế

| Nguyên tắc | Mô tả |
|------------|-------|
| **No-Code First** | Mọi thao tác build pipeline hoàn toàn qua UI |
| **Simplicity** | Smart defaults, auto-detect, config tối thiểu |
| **Stateless Services** | Processing services không giữ state, scale horizontally |
| **2 Queue Only** | Chỉ Ingestion Queue + Retrieval Queue, config trong request |
| **Graceful Degradation** | Hệ thống tiếp tục hoạt động khi dependency down |
| **Simplified RBAC** | 2 roles: Admin + User. KB-level permissions |

---

## Tech Stack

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

## Coverage Matrix — Project Brief v2.1

Bảng mapping yêu cầu từ `00-project-brief-v2.md` sang tài liệu kiến trúc:

| Yêu cầu (Brief Section) | Tài liệu cover |
|--------------------------|-----------------|
| §2 — Tính năng chính (No-Code Pipeline Builder, Hybrid Search, Document Management) | 01, 02, 03 |
| §4 — Tech stack & ràng buộc kỹ thuật (microservices, 2 queue, HPA) | 01, 02, 05 |
| §4 — Ràng buộc business (10 tuần, 5 phases) | 05 |
| §5.1 — Data Governance (lifecycle, retention, classification, backup) | 02, 05 |
| §5.2 — User/Admin Governance (audit logging, quota, onboarding/offboarding, dashboard) | 03 |
| §6 — Error Handling & Retry (ingestion retry, retrieval degradation, circuit breaker) | 04, 05 |
| §7 — Content Type Detection & Segmentation | 02, 04 |
| §10 — AI/ML (multi-model embedding, hybrid search, reranking, LLM, query logging) | 02, 04 |
| §9 — Phase mapping | 05 |

---

## Tài liệu gốc tham chiếu

- `architecture.md` — Solution Design Document v4.1.0
- `00-project-brief-v2.md` — Project Brief v2.1 (nguồn chính thức)

---

## Trạng thái

| Tài liệu | Trạng thái |
|-----------|------------|
| High-Level Architecture | [x] Hoàn thành |
| Component Design | [x] Hoàn thành |
| API Design | [x] Hoàn thành |
| Pipeline Design | [x] Hoàn thành |
| Deployment Architecture | [x] Hoàn thành |
| Sequence Diagrams | [x] Hoàn thành |
