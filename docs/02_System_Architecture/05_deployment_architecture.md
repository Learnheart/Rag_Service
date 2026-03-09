# Kiến trúc triển khai — RAG Service QuickWin

[CẬP NHẬT: 09/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.1, Section 4, 5, 6.3) · `architecture.md` (v4.1.0, Section 13)

---

## 1. Tổng quan triển khai

Hệ thống deploy trên **Kubernetes** (on-premise hoặc cloud), kiến trúc microservices, mỗi processing service là stateless và scale độc lập. Ingress qua NGINX.

---

## 2. Kubernetes Deployment Topology

```
┌─────────────────────────────────────────────────────────────────────┐
│                      KUBERNETES CLUSTER                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │  Ingress (NGINX)                                              │  │
│  │  • TLS termination                                            │  │
│  │  • Path-based routing                                         │  │
│  │  • Rate limiting (global)                                     │  │
│  └───────────────────────────┬───────────────────────────────────┘  │
│                               │                                     │
│  ┌────────────────────────────▼──────────────────────────────────┐  │
│  │  API Services (Deployments)                                   │  │
│  │  ┌──────────────────┐ ┌──────────────┐ ┌──────────────────┐  │  │
│  │  │Upload Middleware │ │Query Service │ │Management Service│  │  │
│  │  │  replicas: 3     │ │ replicas: 3  │ │  replicas: 2     │  │  │
│  │  └──────────────────┘ └──────────────┘ └──────────────────┘  │  │
│  └───────────────────────────┬───────────────────────────────────┘  │
│                               │                                     │
│  ┌────────────────────────────▼──────────────────────────────────┐  │
│  │  Workers (HPA - Horizontal Pod Autoscaler)                    │  │
│  │  ┌──────────────────────┐  ┌──────────────────────┐           │  │
│  │  │  Ingestion Workers   │  │  Retrieval Workers    │           │  │
│  │  │  min: 2, max: 20     │  │  min: 2, max: 10     │           │  │
│  │  │  scale on: queue     │  │  scale on: queue      │           │  │
│  │  │  backlog depth       │  │  backlog depth        │           │  │
│  │  └──────────────────────┘  └──────────────────────┘           │  │
│  └───────────────────────────┬───────────────────────────────────┘  │
│                               │                                     │
│  ┌────────────────────────────▼──────────────────────────────────┐  │
│  │  Processing Services (Deployments - Stateless)                │  │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐     │  │
│  │  │Parser  │ │Content │ │Chunker │ │Embedder│ │Indexer │     │  │
│  │  │Service │ │Segment.│ │Service │ │Service │ │Service │     │  │
│  │  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘     │  │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐                │  │
│  │  │Query   │ │Searcher│ │Reranker│ │  LLM   │                │  │
│  │  │Process.│ │Service │ │Service │ │Service │                │  │
│  │  └────────┘ └────────┘ └────────┘ └────────┘                │  │
│  └───────────────────────────┬───────────────────────────────────┘  │
│                               │                                     │
│  ┌────────────────────────────▼──────────────────────────────────┐  │
│  │  Data Layer (StatefulSets / Operators)                        │  │
│  │  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌──────┐ ┌─────┐│  │
│  │  │PostgreSQL │ │  Milvus   │ │Elastic-   │ │MinIO │ │Redis││  │
│  │  │  (HA)     │ │ (Cluster) │ │search     │ │      │ │     ││  │
│  │  │           │ │           │ │(Cluster)  │ │      │ │     ││  │
│  │  └───────────┘ └───────────┘ └───────────┘ └──────┘ └─────┘│  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. Service Deployment Specs

### 3.1 API Services

| Service | Type | Replicas | Resources (request/limit) | Notes |
|---------|------|----------|--------------------------|-------|
| Upload Middleware | Deployment | 3 | CPU: 500m/1000m · Mem: 512Mi/1Gi | Xử lý file upload, cần memory cho buffering |
| Query Service | Deployment | 3 | CPU: 250m/500m · Mem: 256Mi/512Mi | Lightweight — chỉ push to queue |
| Management Service | Deployment | 2 | CPU: 250m/500m · Mem: 256Mi/512Mi | CRUD operations |

### 3.2 Workers (HPA)

| Worker | Min | Max | Scale Metric | Target |
|--------|-----|-----|-------------|--------|
| Ingestion Workers | 2 | 20 | Queue backlog depth (Ingestion Queue) | Scale up khi backlog > 10 messages |
| Retrieval Workers | 2 | 10 | Queue backlog depth (Retrieval Queue) | Scale up khi backlog > 5 messages |

### 3.3 Processing Services

| Service | Type | Replicas | Notes |
|---------|------|----------|-------|
| Parser Service | Deployment | 2-5 | CPU-intensive cho PDF/Image parsing |
| Content Segmenter | Deployment | 2-3 | Nhẹ — rule-based detection |
| Chunker Service | Deployment | 2-3 | Nhẹ — text processing |
| Embedder Service | Deployment | 3-5 | Gọi AIEP — latency phụ thuộc external |
| Indexer Service | Deployment | 2-3 | Ghi vào Milvus + ES |
| Query Processor | Deployment | 2 | Optional — gọi AIEP cho expansion |
| Searcher Service | Deployment | 3-5 | Đọc Milvus + ES — performance critical |
| Reranker Service | Deployment | 2-3 | Gọi AIEP — optional |
| LLM Service | Deployment | 2-3 | Gọi AIEP — latency cao (30s timeout) |

### 3.4 Data Layer (StatefulSets)

| Component | Deployment Type | HA Strategy | Persistent Storage |
|-----------|----------------|-------------|-------------------|
| PostgreSQL 15+ | StatefulSet / Operator | Primary-Replica (sync) | PVC — SSD recommended |
| Milvus 2.3+ | Helm chart (distributed mode) | Multi-node cluster | PVC cho data nodes |
| Elasticsearch 8.x | StatefulSet / Operator | Multi-node cluster (3+ nodes) | PVC — SSD recommended |
| MinIO | StatefulSet | Erasure coding (4+ nodes) hoặc single node (dev) | PVC |
| Redis 7+ | Deployment | Sentinel hoặc single node | Ephemeral — không cần PVC |

---

## 4. Health Checks & Probes

Mỗi service expose `/health` endpoint. Kubernetes probes:

| Probe | Endpoint | Interval | Timeout | Failure Threshold |
|-------|----------|----------|---------|-------------------|
| **Liveness** | `/health` | 30s | 5s | 3 |
| **Readiness** | `/health/ready` | 10s | 5s | 3 |
| **Startup** | `/health` | 10s | 5s | 30 (cho Data Layer services khởi động chậm) |

**Readiness check bao gồm dependency health:**
- API Services: check PostgreSQL + Redis connection
- Ingestion Workers: check PostgreSQL + Redis + MinIO + Milvus + Elasticsearch
- Retrieval Workers: check PostgreSQL + Redis + Milvus + Elasticsearch + AIEP

---

## 5. Infrastructure Resilience

### 5.1 Circuit Breaker

Áp dụng cho mọi external dependency (AIEP, Milvus, Elasticsearch):

| Tham số | Giá trị |
|---------|---------|
| Failure threshold | 5 failures trong 30 giây |
| Open duration | 60 giây |
| Half-open | Cho 1 request test → close nếu thành công, re-open nếu fail |

```
CLOSED ──(5 failures/30s)──▶ OPEN ──(60s)──▶ HALF-OPEN
  ▲                                              │
  │              success                         │
  └──────────────────────────────────────────────┘
                   failure → OPEN lại
```

### 5.2 Correlation ID & Tracing

- Mỗi request (upload hoặc query) gắn unique `correlation_id`
- Trace xuyên suốt mọi step trong pipeline
- Tất cả logs theo structured format (JSON):

```json
{
  "correlation_id": "corr_abc123",
  "step": "embedder",
  "status": "success",
  "duration_ms": 85,
  "error_type": null,
  "error_message": null,
  "timestamp": "2026-03-09T10:00:01.234Z"
}
```

### 5.3 Alerting

| Điều kiện | Severity | Action |
|-----------|----------|--------|
| Circuit breaker open | Critical | Alert team ngay lập tức |
| DLQ size > 10 | Warning | Admin review |
| Queue backlog > 100 messages | Warning | Kiểm tra worker capacity |
| Error rate > 5% trong 5 phút | Critical | Alert + investigation |
| Storage usage > 80% quota | Warning | Notify admin + tenant owner |
| Worker pod OOM killed | Critical | Review resource limits |

---

## 6. Backup & Recovery

| Component | Backup Strategy | RPO | RTO |
|-----------|----------------|-----|-----|
| **PostgreSQL** | Daily full + WAL continuous archiving | < 1 giờ | < 2 giờ |
| **MinIO** | Daily incremental + cross-site replication (nếu multi-DC) | < 24 giờ | < 4 giờ |
| **Milvus** | Daily snapshot. Rebuild từ documents nếu mất | Rebuild from source | < 8 giờ (rebuild) |
| **Elasticsearch** | Daily snapshot. Rebuild từ documents nếu mất | Rebuild from source | < 4 giờ (rebuild) |
| **Redis** | Không backup — ephemeral. Tasks retry từ PostgreSQL state | N/A | N/A |

> **RPO** = Recovery Point Objective (dữ liệu tối đa có thể mất)
> **RTO** = Recovery Time Objective (thời gian khôi phục tối đa)

**Lưu ý:**
- Milvus và Elasticsearch có thể rebuild hoàn toàn từ documents gốc (MinIO) + metadata (PostgreSQL)
- Redis là ephemeral — nếu mất, pending tasks sẽ retry dựa trên persistent state trong PostgreSQL

---

## 7. Multi-Tenant Data Isolation

| Layer | Isolation Mechanism |
|-------|-------------------|
| **API** | Tenant ID từ auth token, enforce ở mọi query |
| **PostgreSQL** | `tenant_id` column trong mọi bảng chính, query filter luôn bao gồm tenant_id |
| **Milvus** | Partition key hoặc collection prefix per tenant |
| **Elasticsearch** | Index alias hoặc filter per tenant |
| **MinIO** | Bucket hoặc prefix per tenant (optional — hiện tại dùng `rag-storage/{kb_id}/`) |
| **Redis Queue** | Shared queue — tenant isolation qua request metadata, throttling per tenant |

---

## 8. Networking & Security

| Aspect | Cấu hình |
|--------|----------|
| **Ingress** | NGINX — TLS termination, path-based routing |
| **Service-to-Service** | ClusterIP services, internal DNS |
| **External** | Chỉ Ingress exposed ra ngoài. AIEP gọi qua internal network |
| **Secrets** | Kubernetes Secrets cho DB passwords, API keys, AIEP credentials |
| **Network Policies** | Restrict traffic: chỉ API → Workers → Processing Services → Data Layer |

---

## 9. Implementation Roadmap

| Phase | Tuần | Focus | Infrastructure |
|-------|------|-------|---------------|
| **Phase 1** — Foundation | Week 1-2 | Core Foundation | PostgreSQL, Redis, MinIO setup, Auth/RBAC, API structure |
| **Phase 2** — Ingestion | Week 3-4 | Ingestion Pipeline | Parser, Content Segmenter, Chunker, Embedder, Indexer, Celery workers, Milvus + ES setup |
| **Phase 3** — Extended | Week 5-6 | Extended Ingestion | Thêm document types, multi-model embedding, data lifecycle |
| **Phase 4** — Retrieval | Week 7-8 | Retrieval Pipeline | Searcher, Reranker, LLM, hybrid search, graceful degradation |
| **Phase 5** — Production | Week 9-10 | Integration & Polish | No-Code UI, monitoring dashboard, HPA tuning, E2E testing, performance tuning |

**Tổng thời gian: 10 tuần**

---

## 10. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_high_level_architecture.md](01_high_level_architecture.md) | Kiến trúc tổng quan |
| [02_component_design.md](02_component_design.md) | Thiết kế thành phần |
| [03_api_design.md](03_api_design.md) | Thiết kế API |
| [04_pipeline_design.md](04_pipeline_design.md) | Thiết kế pipeline |
