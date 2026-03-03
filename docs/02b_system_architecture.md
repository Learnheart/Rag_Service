# System Architecture — RAG Service QuickWin

**Version:** 1.0
**Date:** 2026-03-03
**Author:** System Architect Agent
**Input:** `01_prd.md`, `02_srs.md`, `02a_ux_design.md`, `00-project-brief-v2.md`, `architecture.md`
**Status:** Draft — Pending Human Review

> **Source of truth** cho toan bo code agents. Moi quyet dinh ky thuat deu document tai day.
> Code agents reference bang "doc Section N" thay vi "doc file X".

---

## Table of Contents

- [Section 1: High-level Architecture](#section-1-high-level-architecture)
- [Section 2: Module Details & Sequence Diagrams](#section-2-module-details--sequence-diagrams)
- [Section 3: Tech Stack Selection](#section-3-tech-stack-selection)
- [Section 4: API Contracts](#section-4-api-contracts)
- [Section 5: Database Schema](#section-5-database-schema)
- [Section 6: Design Rules & Constraints](#section-6-design-rules--constraints)
- [Section 7: Task Breakdown](#section-7-task-breakdown)

---

# Section 1: High-level Architecture

## 1.1 Architecture Style: Modular Monolith with Worker Pattern

**Chon:** Modular Monolith (API services) + Background Workers (async processing)
**Khong chon:** Pure microservices

**Ly do:**
- POC scale (10-50 users, 1K-5K documents) — microservices la overkill
- Team size nho, 10-week timeline — modular monolith giam operational overhead
- Processing services (Parser, Chunker, Embedder...) la stateless functions goi sequential trong worker — khong can tach thanh independent services
- Escape hatch: module boundaries ro rang, co the tach thanh microservices khi scale len production

**Communication patterns:**
- **Sync (REST/HTTP):** User → API Gateway → API Services (Upload Middleware, Query Service, Management Service)
- **Async (Redis Queue via Celery):** API Services → Queue → Workers (Ingestion Worker, Retrieval Worker)
- **Internal:** Workers goi Processing Services nhu library calls (in-process), KHONG qua HTTP

**Deployment:** Containerized tren Kubernetes, moi service la 1 Deployment/Pod group

## 1.2 System Context Diagram

```mermaid
graph TB
    User[User - Browser] -->|HTTPS| NGINX[API Gateway - NGINX]
    Admin[Admin - Browser] -->|HTTPS| NGINX

    NGINX -->|REST| UploadMW[Upload Middleware]
    NGINX -->|REST| QuerySvc[Query Service]
    NGINX -->|REST| MgmtSvc[Management Service]

    UploadMW -->|Push| RedisQ[(Redis Queue)]
    QuerySvc -->|Push| RedisQ

    RedisQ -->|Consume| IngWorker[Ingestion Worker]
    RedisQ -->|Consume| RetWorker[Retrieval Worker]

    IngWorker -->|Call| AIEP[AIEP - LLM/Embedding/Reranker]
    RetWorker -->|Call| AIEP

    UploadMW -->|S3 API| MinIO[(MinIO)]
    IngWorker -->|Read| MinIO

    UploadMW -->|SQL| PG[(PostgreSQL)]
    MgmtSvc -->|SQL| PG
    IngWorker -->|SQL| PG
    RetWorker -->|SQL| PG
    QuerySvc -->|SQL| PG

    IngWorker -->|gRPC/REST| Milvus[(Milvus)]
    IngWorker -->|REST| ES[(Elasticsearch)]
    RetWorker -->|gRPC/REST| Milvus
    RetWorker -->|REST| ES

    NGINX -->|OIDC| SSO[SSO - Keycloak]
```

## 1.3 Data Flow Overview

```
INGESTION FLOW:
User Upload → NGINX → Upload Middleware → [Validate + Store MinIO + Save PG]
    → Push Ingestion Queue (Redis)
    → Ingestion Worker picks up
    → Parser(MinIO file) → Content Segmenter → Chunker → Embedder(AIEP) → Indexer(Milvus+ES)
    → Update document status in PG

RETRIEVAL FLOW:
User Query → NGINX → Query Service → [Permission check + Push Retrieval Queue]
    → Retrieval Worker picks up
    → Query Processor(optional) → Embedder(AIEP) → Searcher(Milvus+ES+RRF)
    → Reranker(AIEP, optional) → LLM(AIEP) → Return answer
    → Store query log in PG

MANAGEMENT FLOW:
User/Admin → NGINX → Management Service → PostgreSQL (CRUD operations)
```

## 1.4 Component Registry

### C1: API Gateway (NGINX)

| Field | Value |
|-------|-------|
| **Responsibility** | TLS termination, routing, rate limiting (basic), load balancing |
| **Dependencies** | None (entry point) |
| **Exposes** | HTTPS endpoints to external clients |
| **Consumes** | Upstream services (Upload MW, Query Svc, Management Svc) |
| **Scaling** | Horizontal (multiple NGINX pods) |
| **Data owned** | None |

### C2: Upload Middleware

| Field | Value |
|-------|-------|
| **Responsibility** | File validation, conflict detection, MinIO storage, metadata save to PG, push to Ingestion Queue |
| **Dependencies** | MinIO, PostgreSQL, Redis (Celery broker) |
| **Exposes** | `POST /api/v1/knowledge-bases/{kb_id}/documents/upload`, `POST .../upload/resolve` |
| **Consumes** | MinIO S3 API, PostgreSQL SQL, Redis Queue push |
| **Scaling** | Horizontal, stateless |
| **Data owned** | `uploaded_documents` table (write), MinIO files (write) |

### C3: Query Service

| Field | Value |
|-------|-------|
| **Responsibility** | Query validation, permission check, sync query execution hoac async job creation, response delivery |
| **Dependencies** | PostgreSQL, Redis (Celery broker), Retrieval Worker (for sync) |
| **Exposes** | `POST /api/v1/knowledge-bases/{kb_id}/query`, `POST .../query/async`, `GET /api/v1/jobs/{job_id}` |
| **Consumes** | PostgreSQL SQL, Redis Queue push |
| **Scaling** | Horizontal, stateless |
| **Data owned** | `query_jobs` table (write), `query_logs` table (write) |

### C4: Management Service

| Field | Value |
|-------|-------|
| **Responsibility** | KB CRUD, user management, pipeline config, permissions, audit logs, admin operations, quota management |
| **Dependencies** | PostgreSQL |
| **Exposes** | KB APIs, User APIs, Pipeline Config APIs, Permission APIs, Admin APIs |
| **Consumes** | PostgreSQL SQL |
| **Scaling** | Horizontal, stateless |
| **Data owned** | `knowledge_bases`, `users`, `roles`, `user_roles`, `kb_access`, `ingestion_pipelines`, `retrieval_pipelines`, `audit_logs` tables |

### C5: Ingestion Worker

| Field | Value |
|-------|-------|
| **Responsibility** | Consume Ingestion Queue, orchestrate sequential processing: Parser → Content Segmenter → Chunker → Embedder → Indexer. Update document status. |
| **Dependencies** | Redis (Celery broker), PostgreSQL, MinIO, Milvus, Elasticsearch, AIEP |
| **Exposes** | None (consumer only) |
| **Consumes** | Ingestion Queue messages, MinIO files, AIEP embedding API |
| **Scaling** | Horizontal via HPA (min 2, max 20 pods) |
| **Data owned** | `chunks` table (write), `pipeline_runs` table (write), Milvus collections (write), ES indices (write) |

### C6: Retrieval Worker

| Field | Value |
|-------|-------|
| **Responsibility** | Consume Retrieval Queue, orchestrate: Query Processor → Embedder → Searcher → Reranker → LLM. Return/store results. |
| **Dependencies** | Redis (Celery broker), PostgreSQL, Milvus, Elasticsearch, AIEP |
| **Exposes** | None (consumer only) |
| **Consumes** | Retrieval Queue messages, AIEP (embedding, reranker, LLM APIs), Milvus search, ES search |
| **Scaling** | Horizontal via HPA (min 2, max 10 pods) |
| **Data owned** | `query_jobs` table (update), `query_logs` table (write) |

### C7: Processing Modules (Library, NOT separate services)

> Processing modules la Python modules/packages goi truc tiep trong Workers, KHONG phai HTTP services rieng.
> Moi module la 1 Python class voi interface chuan, stateless, co the test doc lap.

| Module | Called By | Input | Output | External Dependency |
|--------|-----------|-------|--------|---------------------|
| **ParserModule** | Ingestion Worker | MinIO file path + parser config | Extracted raw content (text/json/ast) | MinIO (read file) |
| **ContentSegmenterModule** | Ingestion Worker | Raw content | Labeled segments `[{content, content_type, source_location}]` | None |
| **ChunkerModule** | Ingestion Worker | Segments + chunking config per type | Chunks `[{content, content_type, metadata}]` | None |
| **EmbedderModule** | Ingestion/Retrieval Worker | Text/chunks + model config | Vectors (dimension 3072) | AIEP (HTTP call) |
| **IndexerModule** | Ingestion Worker | Chunks + vectors + metadata | Indexed records | Milvus (gRPC), ES (HTTP) |
| **QueryProcessorModule** | Retrieval Worker | Query text + config | Processed query (expanded/rewritten) | AIEP (HTTP call, optional) |
| **SearcherModule** | Retrieval Worker | Query vector + search config + permission context | Search results (merged, deduplicated) | Milvus (gRPC), ES (HTTP) |
| **RerankerModule** | Retrieval Worker | Search results + query + config | Reranked results | AIEP (HTTP call) |
| **LLMModule** | Retrieval Worker | Context chunks + query + config | Generated answer | AIEP (HTTP call) |

### C8: Scheduler (Cron Jobs)

| Field | Value |
|-------|-------|
| **Responsibility** | Auto-purge expired soft-deleted documents, rotate query logs (90d), flag dormant accounts (90d), archive audit logs (365d) |
| **Dependencies** | PostgreSQL, MinIO, Milvus, Elasticsearch |
| **Exposes** | None |
| **Consumes** | PostgreSQL SQL, MinIO delete, Milvus delete, ES delete |
| **Scaling** | Single instance (leader election) |
| **Data owned** | None (operates on existing tables) |

---

# Section 2: Module Details & Sequence Diagrams

## Flow 2.1: User Login (UF-001)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor User
    participant NGINX as API Gateway
    participant SSO as Keycloak (OIDC)
    participant MgmtSvc as Management Service
    participant PG as PostgreSQL

    User->>+NGINX: GET / (access system)
    NGINX->>NGINX: Check JWT cookie/header
    alt No valid JWT
        NGINX-->>User: 302 Redirect to SSO
        User->>+SSO: Login with credentials
        SSO->>SSO: Authenticate
        alt Auth success
            SSO-->>-User: 302 Redirect with auth code
            User->>+NGINX: GET /callback?code=xxx
            NGINX->>+MgmtSvc: Exchange code for token
            MgmtSvc->>+SSO: POST /token (code + client_secret)
            SSO-->>-MgmtSvc: {access_token, id_token, refresh_token}
            MgmtSvc->>+PG: Upsert user (from id_token claims)
            PG-->>-MgmtSvc: User record
            MgmtSvc->>MgmtSvc: Issue internal JWT (user_id, role, exp)
            MgmtSvc-->>-NGINX: JWT
            NGINX-->>-User: Set JWT cookie + Redirect to Dashboard
        else Auth failed
            SSO-->>User: Login error page
        end
    else Valid JWT
        NGINX-->>-User: Serve Dashboard
    end
```

### Step-by-step

| Step | From → To | Action | Input | Output | Error case |
|------|-----------|--------|-------|--------|------------|
| 1 | User → NGINX | Access system | URL | Check JWT | — |
| 2 | NGINX → SSO | Redirect to login | — | Login page | SSO down → 503 "He thong xac thuc khong kha dung" |
| 3 | User → SSO | Submit credentials | username, password | Auth code | Invalid creds → error page |
| 4 | SSO → MgmtSvc | Exchange auth code | code, client_secret | Tokens | Invalid code → 401 |
| 5 | MgmtSvc → PG | Upsert user record | id_token claims | User record | DB error → 500 |
| 6 | MgmtSvc → User | Issue JWT | user data | JWT cookie | — |

### Error Handling
- SSO khong kha dung: NGINX tra 503 voi error page "He thong xac thuc tam thoi khong kha dung"
- Account bi deactivate: MgmtSvc kiem tra user.active = FALSE → tra 403 "Tai khoan da bi vo hieu hoa"
- Token het han: NGINX redirect ve SSO de re-authenticate

### Side Effects
- Audit log: LOGIN action recorded (actor_id, timestamp, ip_address)
- User record: last_login updated
- Dormant flag: Cleared if user was flagged DORMANT

---

## Flow 2.2: Create Knowledge Base (UF-002)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor User
    participant NGINX as API Gateway
    participant MgmtSvc as Management Service
    participant PG as PostgreSQL

    User->>+NGINX: POST /api/v1/knowledge-bases {name, description, preset}
    NGINX->>NGINX: Validate JWT
    NGINX->>+MgmtSvc: Forward request + user context
    MgmtSvc->>MgmtSvc: Validate input (name required, max 255)
    MgmtSvc->>+PG: Check KB quota (SELECT COUNT WHERE owner_id = user)
    PG-->>-MgmtSvc: current_count
    alt Quota exceeded (>= 50)
        MgmtSvc-->>NGINX: 429 "KB quota exceeded"
        NGINX-->>User: 429
    else Quota OK
        MgmtSvc->>+PG: BEGIN transaction
        PG-->>-MgmtSvc: OK
        MgmtSvc->>+PG: INSERT knowledge_bases (id, name, desc, visibility=private, owner_id)
        PG-->>-MgmtSvc: KB record
        MgmtSvc->>+PG: INSERT ingestion_pipelines (kb_id, config=preset_defaults)
        PG-->>-MgmtSvc: Pipeline record
        MgmtSvc->>+PG: INSERT retrieval_pipelines (kb_id, config=preset_defaults)
        PG-->>-MgmtSvc: Pipeline record
        MgmtSvc->>+PG: INSERT audit_logs (action=CREATE, resource=KB)
        PG-->>-MgmtSvc: OK
        MgmtSvc->>+PG: COMMIT
        PG-->>-MgmtSvc: OK
        MgmtSvc-->>-NGINX: 201 {kb object}
        NGINX-->>-User: 201 Created
    end
```

### Step-by-step

| Step | From → To | Action | Input | Output | Error case |
|------|-----------|--------|-------|--------|------------|
| 1 | User → NGINX | POST create KB | `{name, description, preset}` | — | 401 if no JWT |
| 2 | MgmtSvc | Validate input | name, description | — | 400 if name empty or >255 |
| 3 | MgmtSvc → PG | Check quota | owner_id | count | DB error → 500 |
| 4 | MgmtSvc → PG | INSERT KB + pipelines | KB data + preset config | KB record | Unique constraint → 409 |
| 5 | MgmtSvc → PG | INSERT audit_log | action details | — | Non-blocking (log error, don't fail) |

### Error Handling
- Validation fail → 400 voi field-level errors
- Quota exceeded → 429 voi message ro rang
- DB error → 500, transaction rollback

### Side Effects
- Audit log: KB CREATE recorded
- Pipeline configs: Created from preset defaults (General/Technical Docs/Legal/Customer Support)

---

## Flow 2.3: Document Upload (UF-003)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor User
    participant NGINX as API Gateway
    participant UploadMW as Upload Middleware
    participant MinIO as MinIO
    participant PG as PostgreSQL
    participant Redis as Ingestion Queue

    User->>+NGINX: POST /api/v1/knowledge-bases/{kb_id}/documents/upload (multipart)
    NGINX->>NGINX: Validate JWT
    NGINX->>+UploadMW: Forward request
    UploadMW->>UploadMW: Validate file type & size
    alt Invalid file
        UploadMW-->>NGINX: 400 "Unsupported file type" or "File too large"
        NGINX-->>User: 400
    end
    UploadMW->>UploadMW: Generate doc_id = SHA-256(kb_id + ":" + filename)
    UploadMW->>+PG: SELECT uploaded_documents WHERE id = doc_id
    PG-->>-UploadMW: Result
    alt Not exists
        UploadMW->>+MinIO: PUT object rag-storage/{kb_id}/documents/{doc_id_hash}.{ext}
        MinIO-->>-UploadMW: OK
        UploadMW->>+PG: SELECT ... FOR UPDATE (quota check with lock)
        PG-->>-UploadMW: current_usage
        alt Quota exceeded
            UploadMW->>MinIO: DELETE uploaded object (cleanup)
            UploadMW-->>NGINX: 429 "Storage quota exceeded"
            NGINX-->>User: 429
        else Quota OK
            UploadMW->>+PG: INSERT uploaded_documents (status=UPLOADED, is_active=TRUE)
            PG-->>-UploadMW: doc record
            UploadMW->>+Redis: PUSH ingestion message {request_id, document_ids, kb_id, pipeline_config}
            Redis-->>-UploadMW: OK
            UploadMW-->>NGINX: 201 {doc_id, status: UPLOADED}
        end
    else Exists AND is_active = TRUE
        UploadMW-->>NGINX: 409 {doc_id, conflict: true, options: [SKIP, RENAME, REPLACE]}
    else Exists AND is_active = FALSE
        UploadMW->>+MinIO: PUT object (overwrite)
        MinIO-->>-UploadMW: OK
        UploadMW->>+PG: UPDATE uploaded_documents SET is_active=TRUE, deleted_at=NULL, status=UPLOADED
        PG-->>-UploadMW: OK
        UploadMW->>+Redis: PUSH ingestion message
        Redis-->>-UploadMW: OK
        UploadMW-->>NGINX: 200 {doc_id, status: REACTIVATED}
    end
    UploadMW->>+PG: INSERT audit_logs (action=UPLOAD)
    PG-->>-UploadMW: OK
    UploadMW-->>-NGINX: Response
    NGINX-->>-User: Response
```

### Step-by-step

| Step | From → To | Action | Input | Output | Error case |
|------|-----------|--------|-------|--------|------------|
| 1 | User → UploadMW | Upload file(s) | multipart form + kb_id | — | 401 no auth, 403 not owner |
| 2 | UploadMW | Validate file | file type, size | — | 400 invalid type/size |
| 3 | UploadMW | Generate doc_id | SHA-256(kb_id:filename) | doc_id | — |
| 4 | UploadMW → PG | Check existence | doc_id | exists/not | DB timeout → 500 |
| 5 | UploadMW → MinIO | Store file | file bytes | storage path | MinIO error → 500 (EC-011) |
| 6 | UploadMW → PG | Re-check quota with lock | owner_id | usage | Exceeded → 429, cleanup MinIO |
| 7 | UploadMW → PG | INSERT metadata | doc record | doc_id | Unique constraint → 409 |
| 8 | UploadMW → Redis | Push ingestion job | message | — | Queue error → 500, cleanup PG+MinIO |

### Error Handling
- MinIO upload fail: No PG record created (atomic: MinIO first, then PG)
- Quota race condition (EC-013): Optimistic check → upload MinIO → re-check with SELECT FOR UPDATE → commit or rollback+cleanup
- Concurrent upload same file (EC-001): First INSERT wins (unique constraint), second gets 409

### Side Effects
- Audit log: UPLOAD action
- Ingestion Queue: Message pushed for background processing
- MinIO: File stored at `rag-storage/{kb_id}/documents/{doc_id_hash}.{ext}`

---

## Flow 2.4: Conflict Resolution (UF-003 continued)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor User
    participant UploadMW as Upload Middleware
    participant MinIO as MinIO
    participant PG as PostgreSQL
    participant Redis as Ingestion Queue

    User->>+UploadMW: POST .../upload/resolve {doc_id, action, new_filename?}
    alt action = SKIP
        UploadMW-->>User: 200 {original doc info}
    else action = RENAME
        UploadMW->>UploadMW: Generate new doc_id from new_filename
        UploadMW->>+MinIO: PUT object with new path
        MinIO-->>-UploadMW: OK
        UploadMW->>+PG: INSERT new document record
        PG-->>-UploadMW: OK
        UploadMW->>+Redis: PUSH ingestion job
        Redis-->>-UploadMW: OK
        UploadMW-->>User: 201 {new_doc_id, status: UPLOADED}
    else action = REPLACE
        UploadMW->>+MinIO: PUT object (overwrite)
        MinIO-->>-UploadMW: OK
        UploadMW->>+PG: UPDATE old chunks SET is_active=FALSE
        PG-->>-UploadMW: OK
        UploadMW->>+PG: UPDATE document SET status=UPLOADED, uploaded_at=NOW()
        PG-->>-UploadMW: OK
        UploadMW->>+Redis: PUSH ingestion job
        Redis-->>-UploadMW: OK
        UploadMW-->>-User: 200 {doc_id, status: UPLOADED}
    end
```

---

## Flow 2.5: Ingestion Pipeline (UF-006 backend)

### Mermaid Diagram

```mermaid
sequenceDiagram
    participant Redis as Ingestion Queue
    participant Worker as Ingestion Worker
    participant PG as PostgreSQL
    participant MinIO as MinIO
    participant Parser as ParserModule
    participant Segmenter as ContentSegmenterModule
    participant Chunker as ChunkerModule
    participant Embedder as EmbedderModule
    participant AIEP as AIEP
    participant Indexer as IndexerModule
    participant Milvus as Milvus
    participant ES as Elasticsearch

    Redis->>+Worker: Consume message {request_id, document_ids, kb_id, pipeline_config}
    loop For each document_id
        Worker->>+PG: Check document.is_active AND status != CANCELLED
        PG-->>-Worker: Result
        alt Inactive or Cancelled
            Worker->>Worker: Skip, ack, log "skipped"
        else Active
            Worker->>+PG: UPDATE status=PROCESSING, current_step=PARSING
            PG-->>-Worker: OK

            Worker->>+Parser: parse(minio_path, parser_config)
            Parser->>MinIO: Read file
            Parser-->>-Worker: raw_content

            Worker->>+PG: UPDATE current_step=SEGMENTING
            PG-->>-Worker: OK
            Worker->>+Segmenter: segment(raw_content)
            Segmenter-->>-Worker: segments [{content, content_type, source_location}]

            Worker->>+PG: UPDATE current_step=CHUNKING
            PG-->>-Worker: OK
            Worker->>+Chunker: chunk(segments, chunking_config)
            Chunker-->>-Worker: chunks [{content, content_type, metadata}]

            Worker->>+PG: UPDATE current_step=EMBEDDING
            PG-->>-Worker: OK
            Worker->>+Embedder: embed(chunks, model_config)
            Embedder->>AIEP: POST /embeddings (batch)
            Embedder-->>-Worker: vectors [3072d each]

            Worker->>+PG: UPDATE current_step=INDEXING
            PG-->>-Worker: OK
            Worker->>+Indexer: index(chunks, vectors, metadata)
            Indexer->>Milvus: INSERT vectors
            Indexer->>ES: INDEX documents
            Indexer-->>-Worker: OK

            Worker->>+PG: INSERT chunks metadata + UPDATE status=COMPLETED, current_step=NULL
            PG-->>-Worker: OK
        end
    end
    Worker->>+PG: UPDATE pipeline_runs (status=COMPLETED, completed_at)
    PG-->>-Worker: OK
    Worker-->>-Redis: ACK message
```

### Step-by-step

| Step | From → To | Action | Input | Output | Error case |
|------|-----------|--------|-------|--------|------------|
| 0 | Worker → PG | Pre-check is_active, status | document_id | boolean | If FALSE → skip (EC-002, EC-012) |
| 1 | Worker → Parser | Extract content from file | MinIO path + config | raw content | Retry 3x → FAILED, current_step=PARSING |
| 2 | Worker → Segmenter | Detect content types | raw content | labeled segments | Retry 3x → fallback: treat all as TEXT |
| 3 | Worker → Chunker | Split into chunks | segments + config | chunks | Retry 3x → FAILED, current_step=CHUNKING |
| 4 | Worker → Embedder → AIEP | Generate vectors | chunks + model | vectors (3072d) | Retry 3x → FAILED/PARTIAL_FAILED (EC-007) |
| 5 | Worker → Indexer → Milvus+ES | Store vectors + fulltext | chunks + vectors | indexed | Retry 3x → FAILED/PARTIAL_FAILED |

### Error Handling
- Moi step: Retry 3x voi exponential backoff (2s → 4s → 8s)
- Step fail sau 3 retries → document status = FAILED, luu error_step + error_message
- Partial failure (EC-007): 95/100 chunks OK → status = PARTIAL_FAILED, luu failed chunk IDs
- DLQ: Document fail > 3 retries tong → push to DLQ, notify Admin (BR-025)
- AIEP down (EC-004): Circuit breaker opens → documents stay in queue, retry khi recover
- Giua cac steps: Check document.is_active = TRUE, neu FALSE → abort (EC-002)

### Side Effects
- PG: document.current_step updated moi step (UI polling dung gia tri nay)
- PG: chunks table populated
- Milvus: vectors indexed vao collections (kb_text, kb_table, kb_code)
- ES: fulltext indexed vao indices (kb_text_keyword, kb_table_keyword, kb_code_keyword)
- PG: pipeline_runs record updated

---

## Flow 2.6: Sync Query (UF-007)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor User
    participant NGINX as API Gateway
    participant QuerySvc as Query Service
    participant PG as PostgreSQL
    participant Worker as Retrieval Worker
    participant QProc as QueryProcessorModule
    participant Embedder as EmbedderModule
    participant AIEP as AIEP
    participant Searcher as SearcherModule
    participant Milvus as Milvus
    participant ES as Elasticsearch
    participant Reranker as RerankerModule
    participant LLM as LLMModule

    User->>+NGINX: POST /api/v1/knowledge-bases/{kb_id}/query {query}
    NGINX->>+QuerySvc: Forward + user context
    QuerySvc->>+PG: Check KB exists AND user has access
    PG-->>-QuerySvc: KB record + permission
    alt No access
        QuerySvc-->>NGINX: 403 Forbidden
        NGINX-->>User: 403
    else Has access
        QuerySvc->>+Worker: Execute sync (in-process or via Celery .delay().get())

        opt Query Processor enabled
            Worker->>+QProc: process(query, config)
            QProc->>AIEP: LLM rewrite/expand (optional)
            QProc-->>-Worker: processed_query
        end

        Worker->>+Embedder: embed(query, model_config)
        Embedder->>AIEP: POST /embeddings
        Embedder-->>-Worker: query_vector [3072d]

        Worker->>+Searcher: search(query_vector, query_text, search_config, permission_context)
        Searcher->>Milvus: Vector search (COSINE, top_k=20 per collection, filter kb_id+is_active+permissions)
        Searcher->>ES: Fulltext search (top_k=20 per index, filter kb_id+is_active+permissions)
        Searcher->>Searcher: RRF fusion (vector=0.6, text=0.4) + dedup + normalize
        Searcher-->>-Worker: search_results (max 100)

        opt Reranker enabled AND reranker service available
            Worker->>+Reranker: rerank(search_results, query, config)
            Reranker->>AIEP: POST /rerank (batch_size=32)
            Reranker-->>-Worker: reranked_results (top_k=10, threshold=0.3)
        end

        Worker->>+LLM: generate(context_chunks, query, config)
        LLM->>AIEP: POST /chat/completions (temperature=0.7, max_tokens=2048)
        LLM-->>-Worker: answer

        Worker->>+PG: INSERT query_logs (query, chunks, scores, answer, latency)
        PG-->>-Worker: OK

        Worker-->>-QuerySvc: {answer, sources, metadata}
        QuerySvc-->>-NGINX: 200 {answer, sources, metadata}
        NGINX-->>-User: 200 Response
    end
```

### Step-by-step

| Step | From → To | Action | Input | Output | Error case |
|------|-----------|--------|-------|--------|------------|
| 1 | QuerySvc → PG | Permission check | kb_id, user_id | access boolean | No access → 403 |
| 2 | Worker → QProc → AIEP | Query processing (optional) | query text | processed query | Timeout 5s → skip, use original |
| 3 | Worker → Embedder → AIEP | Generate query vector | query text | vector 3072d | Timeout 5s, retry 2x → error |
| 4 | Worker → Searcher → Milvus | Vector search | query vector, filters | vector results | Milvus down → fulltext only (BR-052) |
| 5 | Worker → Searcher → ES | Fulltext search | query text, filters | text results | ES down → vector only (BR-051) |
| 6 | Worker → Searcher | RRF fusion | vector + text results | merged results | — |
| 7 | Worker → Reranker → AIEP | Rerank (optional) | results + query | reranked | Timeout 5s → skip reranking (BR-053) |
| 8 | Worker → LLM → AIEP | Generate answer | chunks + query | answer text | Timeout 30s, retry 2x → return chunks only |
| 9 | Worker → PG | Log query | full query metadata | — | Non-blocking |

### Error Handling
- ES down → vector-only search, response includes `search_mode: "vector_only"` (BR-051)
- Milvus down → fulltext-only search (BR-052)
- Ca hai down → HTTP 503 "Search service unavailable" (BR-055)
- Reranker down → skip, return search results directly (BR-053)
- LLM down → return chunks without generated answer
- Timeout tong > 30s → return partial results if available

### Side Effects
- PG: query_logs record created (cho future evaluation module)
- If Admin queries private/custom KB → audit_logs ghi voi mandatory reason field (BR-015)

---

## Flow 2.7: KB Sharing & Permissions (UF-008)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor User
    participant MgmtSvc as Management Service
    participant PG as PostgreSQL

    User->>+MgmtSvc: PUT /api/v1/knowledge-bases/{kb_id} {visibility: "custom"}
    MgmtSvc->>+PG: Verify user is KB owner
    PG-->>-MgmtSvc: OK
    MgmtSvc->>+PG: UPDATE knowledge_bases SET visibility = 'custom'
    PG-->>-MgmtSvc: OK
    MgmtSvc->>+PG: INSERT audit_logs
    PG-->>-MgmtSvc: OK
    MgmtSvc-->>-User: 200 OK

    User->>+MgmtSvc: POST /api/v1/knowledge-bases/{kb_id}/share {user_ids: [...]}
    MgmtSvc->>+PG: Verify KB visibility = 'custom' AND user is owner
    PG-->>-MgmtSvc: OK
    MgmtSvc->>+PG: INSERT kb_access records (user_id, kb_id, granted_by, granted_at)
    PG-->>-MgmtSvc: OK
    MgmtSvc->>+PG: INSERT audit_logs (action=SHARE, details={user_ids})
    PG-->>-MgmtSvc: OK
    MgmtSvc-->>-User: 200 {shared_with: [...]}
```

---

## Flow 2.8: Document Delete & Restore (UF-005)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor User
    participant MgmtSvc as Management Service
    participant PG as PostgreSQL

    Note over User, PG: SOFT DELETE
    User->>+MgmtSvc: DELETE /api/v1/documents/{id}
    MgmtSvc->>+PG: Verify user is KB owner
    PG-->>-MgmtSvc: OK
    MgmtSvc->>+PG: BEGIN
    MgmtSvc->>PG: UPDATE uploaded_documents SET is_active=FALSE, deleted_at=NOW()
    MgmtSvc->>PG: UPDATE chunks SET is_active=FALSE WHERE document_id = id
    MgmtSvc->>PG: INSERT audit_logs (action=DELETE)
    MgmtSvc->>PG: COMMIT
    PG-->>-MgmtSvc: OK
    MgmtSvc-->>-User: 200 "Moved to trash"

    Note over User, PG: RESTORE
    User->>+MgmtSvc: POST /api/v1/knowledge-bases/{kb_id}/trash/restore {document_ids}
    MgmtSvc->>+PG: Verify ownership + within retention period
    PG-->>-MgmtSvc: OK
    MgmtSvc->>+PG: BEGIN
    MgmtSvc->>PG: UPDATE uploaded_documents SET is_active=TRUE, deleted_at=NULL
    MgmtSvc->>PG: UPDATE chunks SET is_active=TRUE WHERE document_id IN (ids)
    MgmtSvc->>PG: INSERT audit_logs (action=RESTORE)
    MgmtSvc->>PG: COMMIT
    PG-->>-MgmtSvc: OK
    MgmtSvc-->>-User: 200 "Restored"
```

### Side Effects
- Soft delete: Chunks deactivated in Milvus/ES via is_active filter (khong xoa vat ly)
- Restore: Chunks reactivated
- MinIO: File KHONG bi xoa khi soft delete (chi xoa khi purge)

---

## Flow 2.9: Pipeline Config Update (UF-006)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor User
    participant MgmtSvc as Management Service
    participant PG as PostgreSQL

    User->>+MgmtSvc: PUT /api/v1/knowledge-bases/{kb_id}/pipelines/ingestion {config}
    MgmtSvc->>+PG: Verify user is KB owner
    PG-->>-MgmtSvc: OK
    MgmtSvc->>MgmtSvc: Validate config params (chunk_size 64-2048, overlap <= 50%, etc.)
    alt Validation fail
        MgmtSvc-->>User: 400 {field errors}
    else Valid
        MgmtSvc->>+PG: UPDATE ingestion_pipelines SET config = new_config, updated_at = NOW()
        PG-->>-MgmtSvc: OK
        MgmtSvc->>+PG: INSERT audit_logs (action=CONFIG_CHANGE, details={before, after})
        PG-->>-MgmtSvc: OK
        MgmtSvc-->>-User: 200 {updated config}
    end
```

### Side Effects
- Config moi chi ap dung cho documents upload SAU khi config thay doi (EC-009)
- Documents dang ingestion van dung config cu (snapshot trong queue message)
- Audit log ghi before/after values

---

## Flow 2.10: Admin User Offboarding (UF-009)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor Admin
    participant MgmtSvc as Management Service
    participant PG as PostgreSQL

    Admin->>+MgmtSvc: DELETE /api/v1/admin/users/{id} {kb_resolutions: [...]}
    MgmtSvc->>+PG: Get user's owned KBs
    PG-->>-MgmtSvc: KB list
    alt Unresolved KBs exist
        MgmtSvc-->>Admin: 400 "Unresolved KB ownership"
    else All resolved
        MgmtSvc->>+PG: BEGIN transaction
        loop For each KB resolution
            alt action = TRANSFER
                MgmtSvc->>PG: UPDATE knowledge_bases SET owner_id = target_user
            else action = ARCHIVE
                MgmtSvc->>PG: UPDATE knowledge_bases SET status = ARCHIVED
            else action = DELETE
                MgmtSvc->>PG: Soft delete KB + all documents + deactivate chunks
            end
        end
        MgmtSvc->>PG: Revoke all kb_access WHERE user_id = target (as recipient)
        MgmtSvc->>PG: UPDATE users SET active = FALSE
        MgmtSvc->>PG: INSERT audit_logs for each action
        MgmtSvc->>PG: COMMIT
        PG-->>-MgmtSvc: OK
        MgmtSvc-->>-Admin: 200 "User deactivated"
    end
```

---

## Flow 2.11: Auto-Purge (Scheduler)

### Mermaid Diagram

```mermaid
sequenceDiagram
    participant Scheduler as Scheduler (Cron)
    participant PG as PostgreSQL
    participant MinIO as MinIO
    participant Milvus as Milvus
    participant ES as Elasticsearch

    Note over Scheduler: Runs daily at 02:00 UTC+7
    Scheduler->>+PG: SELECT documents WHERE deleted_at + 30 days < NOW() AND status = SOFT_DELETED
    PG-->>-Scheduler: expired_documents
    loop For each expired document
        Scheduler->>+MinIO: DELETE object rag-storage/{kb_id}/documents/{doc_id}.{ext}
        MinIO-->>-Scheduler: OK
        Scheduler->>+Milvus: DELETE vectors WHERE document_id = doc_id
        Milvus-->>-Scheduler: OK
        Scheduler->>+ES: DELETE records WHERE document_id = doc_id
        ES-->>-Scheduler: OK
        Scheduler->>+PG: DELETE chunks WHERE document_id = doc_id
        PG-->>-Scheduler: OK
        Scheduler->>+PG: UPDATE uploaded_documents SET status = PURGED
        PG-->>-Scheduler: OK
        Scheduler->>+PG: INSERT audit_logs (action=PURGE)
        PG-->>-Scheduler: OK
    end
```

---

## Flow 2.12: Async Query (SRS-RET-002)

### Mermaid Diagram

```mermaid
sequenceDiagram
    actor User
    participant QuerySvc as Query Service
    participant PG as PostgreSQL
    participant Redis as Retrieval Queue
    participant Worker as Retrieval Worker

    User->>+QuerySvc: POST /api/v1/knowledge-bases/{kb_id}/query/async {query}
    QuerySvc->>+PG: Permission check + INSERT query_jobs (status=PENDING)
    PG-->>-QuerySvc: job_id
    QuerySvc->>+Redis: PUSH retrieval message {job_id, kb_id, query, pipeline_config}
    Redis-->>-QuerySvc: OK
    QuerySvc-->>-User: 202 {job_id, status: PENDING}

    Note over User: Polling
    User->>+QuerySvc: GET /api/v1/jobs/{job_id}
    QuerySvc->>+PG: SELECT query_jobs WHERE id = job_id
    PG-->>-QuerySvc: {status, result}
    QuerySvc-->>-User: 200 {status, result (if completed)}

    Note over Worker: Background processing
    Redis->>+Worker: Consume message
    Worker->>Worker: Same steps as sync query (Flow 2.6 steps 2-9)
    Worker->>+PG: UPDATE query_jobs SET status=COMPLETED, result={...}
    PG-->>-Worker: OK
    Worker-->>-Redis: ACK
```

---

## Flow 2.13: DLQ Management (UF-010)

### Step-by-step

| Step | From → To | Action | Input | Output | Error case |
|------|-----------|--------|-------|--------|------------|
| 1 | Admin → MgmtSvc | GET /admin/dlq | filters | DLQ list | — |
| 2 | Admin → MgmtSvc | POST /admin/dlq/{id}/retry | dlq_item_id | — | Retry fails again → back to DLQ |
| 3 | Admin → MgmtSvc | DELETE /admin/dlq/{id} | dlq_item_id | — | — |

### Side Effects
- Retry: Push document back to Ingestion Queue, reset retry_count
- Audit log: DLQ actions recorded

---

# Section 3: Tech Stack Selection

## 3.1 Language & Runtime: Python 3.11+

| Criteria | Python 3.11+ | Node.js 20 | Go 1.21 |
|----------|-------------|------------|---------|
| Phu hop scope | Excellent — AI/ML ecosystem, FastAPI, Celery | Good — async, nhung AI libs kem | Good — performance, nhung AI libs kem |
| Performance | Good (async FastAPI, Celery workers) | Excellent (event loop) | Excellent (compiled) |
| Learning curve | Low (team da co Python skills) | Medium | High (new language for team) |
| Community/Docs | Excellent — largest AI/ML community | Good | Good |
| Cost | Free | Free | Free |

**Chon Python 3.11+ vi:** Team da co Python skills (project brief: FastAPI specified). Python ecosystem cho AI/RAG (langchain, milvus-sdk, elasticsearch-py) la mature nhat. Celery la standard cho background workers.
**Khong chon Node.js vi:** AI/ML libraries cho Node kem hon nhieu (pymilvus, langchain Python >> JS).
**Khong chon Go vi:** Khong co mature RAG/AI libraries, learning curve cao cho team hien tai.

**Overkill check:** Python 3.11+ cho POC scale (10-50 users) — khong overkill, dung muc.
**Scale check:** 10x users → Python + FastAPI + Celery van handle tot. Bottleneck se o AIEP/Milvus, khong o Python app.

## 3.2 Web Framework: FastAPI

| Criteria | FastAPI | Django REST | Flask |
|----------|---------|-------------|-------|
| Phu hop scope | Excellent — async native, auto docs, type-safe | Good — batteries included nhung heavy | Good — lightweight nhung thieu features |
| Performance | Excellent (async, Starlette) | Good | Good |
| Learning curve | Low (Pythonic, auto-docs) | Medium (ORM learning) | Low |
| Community/Docs | Excellent | Excellent | Excellent |
| Cost | Free | Free | Free |

**Chon FastAPI vi:** Project brief chi dinh FastAPI. Async native phu hop voi I/O-heavy workload (AIEP calls, DB queries). Auto-generated OpenAPI docs. Pydantic validation built-in.
**Khong chon Django vi:** ORM overhead khong can (dung raw SQL/SQLAlchemy). Too opinionated cho use case nay.
**Khong chon Flask vi:** Thieu async native, thieu auto validation, can nhieu boilerplate.

**Overkill check:** FastAPI cho POC — khong overkill, la right-sized framework.
**Scale check:** 10x → FastAPI handle tot, horizontal scale via Kubernetes pods.

## 3.3 Frontend Framework: React 18 + Tailwind CSS

| Criteria | React 18 | Vue 3 | Svelte |
|----------|---------|-------|--------|
| Phu hop scope | Excellent — component-based, large ecosystem | Excellent — simpler API | Good — lightweight |
| Performance | Good | Good | Excellent |
| Learning curve | Medium | Low | Low |
| Community/Docs | Excellent (largest) | Good | Growing |
| Cost | Free | Free | Free |

**Chon React 18 vi:** Largest ecosystem cho enterprise UI components (Radix UI, shadcn/ui). Phong phu libraries cho form handling, state management. Team familiarity. TypeScript support excellent.
**Khong chon Vue 3 vi:** Ecosystem nho hon cho enterprise-grade UI components.
**Khong chon Svelte vi:** Community con nho, fewer enterprise libraries.

**State management:** Zustand (lightweight, simple API, khong boilerplate nhu Redux)
**UI library:** shadcn/ui + Radix UI (accessible, customizable, khong locked-in nhu MUI)

**Overkill check:** React cho pipeline config UI — khong overkill, component complexity (sliders, forms, tabs) can React-level framework.
**Scale check:** 10x → React handle tot, no issues.

## 3.4 Database: PostgreSQL 15+

| Criteria | PostgreSQL 15+ | MySQL 8 | MongoDB 7 |
|----------|---------------|---------|-----------|
| Phu hop scope | Excellent — JSON support, complex queries, audit trails | Good | Medium — schema flexibility khong can |
| Performance | Excellent | Good | Good |
| Learning curve | Low (standard SQL) | Low | Medium (different paradigm) |
| Community/Docs | Excellent | Excellent | Good |
| Cost | Free | Free | Free (Community) |

**Chon PostgreSQL 15+ vi:** Project brief chi dinh. JSONB cho pipeline configs. Strong consistency cho audit logs (immutable). Complex permission queries. TDE encryption at rest.
**Khong chon MySQL vi:** JSONB support kem hon PostgreSQL. Partition/index features kem linh hoat hon.
**Khong chon MongoDB vi:** Data model co relationships ro rang (User → KB → Document → Chunk) — relational DB phu hop hon. Need ACID transactions cho quota management (EC-013).

**Overkill check:** PostgreSQL cho POC — khong overkill, la standard choice.
**Scale check:** 10x (50K documents) → PostgreSQL van handle tot. Partition theo created_at neu can.

## 3.5 Vector Database: Milvus 2.3+

| Criteria | Milvus 2.3+ | Pinecone | Weaviate |
|----------|------------|----------|----------|
| Phu hop scope | Excellent — on-premise, multi-collection, partition key | Good — managed | Good — hybrid search built-in |
| Performance | Excellent (billion-scale) | Excellent | Good |
| Learning curve | Medium | Low (managed) | Medium |
| Community/Docs | Good | Good | Good |
| Cost | Free (self-hosted) | Paid (SaaS) | Free (self-hosted) |

**Chon Milvus 2.3+ vi:** Project brief chi dinh. On-premise deployment (enterprise requirement). Multi-collection strategy (kb_text, kb_table, kb_code). Partition key support. COSINE similarity.
**Khong chon Pinecone vi:** SaaS only — khong phu hop on-premise requirement.
**Khong chon Weaviate vi:** Milvus da duoc chi dinh va team da co experience.

**Overkill check:** Milvus cho 50K-100K vectors — hoi overkill (Milvus designed for billion-scale), nhung la dung investment cho future scale.
**Scale check:** 10x (1M vectors) → Milvus handle tot, khong can thay doi architecture.

## 3.6 Fulltext Search: Elasticsearch 8.x

| Criteria | Elasticsearch 8.x | OpenSearch | PostgreSQL FTS |
|----------|-------------------|-----------|----------------|
| Phu hop scope | Excellent — Vietnamese analyzer, complex queries | Good — fork | Medium — basic FTS |
| Performance | Excellent | Excellent | Medium |
| Learning curve | Medium | Medium | Low |
| Community/Docs | Excellent | Good | Excellent |
| Cost | Free (self-hosted) | Free | Free |

**Chon Elasticsearch 8.x vi:** Project brief chi dinh. Vietnamese analyzer support. Complex fulltext queries voi boosting. Separate scaling tu PostgreSQL.
**Khong chon OpenSearch vi:** ES da duoc chi dinh, team familiarity.
**Khong chon PostgreSQL FTS vi:** Performance kem cho large-scale text search, thieu Vietnamese analyzer.

## 3.7 File Storage: MinIO

| Criteria | MinIO | AWS S3 | Local filesystem |
|----------|-------|--------|-----------------|
| Phu hop scope | Excellent — S3-compatible, on-premise | Good — cloud only | Poor — not scalable |
| Performance | Excellent | Excellent | Medium |
| Learning curve | Low (S3 API) | Low | Low |
| Cost | Free | Paid | Free |

**Chon MinIO vi:** Project brief chi dinh. S3-compatible API. On-premise. SSE-S3 encryption at rest.
**Khong chon AWS S3 vi:** On-premise requirement.

## 3.8 Message Queue & Workers: Redis 7+ & Celery

| Criteria | Redis + Celery | RabbitMQ + Celery | Kafka |
|----------|---------------|-------------------|-------|
| Phu hop scope | Excellent — simple, lightweight, fast | Good — more features | Overkill |
| Performance | Excellent | Good | Excellent |
| Learning curve | Low | Medium | High |
| Cost | Free | Free | Free |

**Chon Redis 7+ + Celery vi:** Project brief chi dinh. Simple setup. Celery native Redis support. Ephemeral queue phu hop (persistent state in PostgreSQL). Fast for POC scale.
**Khong chon RabbitMQ vi:** More complex setup, features khong can cho 2-queue architecture.
**Khong chon Kafka vi:** Overkill cho POC (10-50 users). Designed for event streaming, khong phai task queue.

## 3.9 Authentication: Keycloak (OIDC)

| Criteria | Keycloak (OIDC) | Auth0 | Self-built JWT |
|----------|-----------------|-------|----------------|
| Phu hop scope | Excellent — enterprise SSO, on-premise | Good — SaaS | Medium — effort cao |
| Performance | Good | Good | Good |
| Learning curve | Medium | Low | High (security risks) |
| Cost | Free | Paid | Free (dev time) |

**Chon Keycloak vi:** PRD chi dinh OIDC via Keycloak. Enterprise-grade. Support AD/LDAP/SAML upstream. On-premise compatible. RAG Service chi can implement OIDC client.
**Khong chon Auth0 vi:** SaaS only.
**Khong chon self-built vi:** Security risk cao, development effort lon.

## 3.10 Deployment: Kubernetes

**Chon vi:** Project brief chi dinh. HPA cho worker auto-scaling. StatefulSets cho data layer. Standard enterprise deployment.

## 3.11 CI/CD: GitLab CI (hoac GitHub Actions)

Pipeline: Push/MR → Lint → Unit Test → Build Docker Image → Deploy to Staging → Integration Test → Deploy to Production

## 3.12 Monitoring & Logging

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Metrics | Prometheus + Grafana | System metrics, custom metrics (ingestion rate, query latency) |
| Logging | ELK Stack (reuse Elasticsearch) | Structured JSON logs, correlation_id tracing |
| Alerting | Grafana Alerting | Circuit breaker open, DLQ size, error rate > 5%, storage > 80% |
| Tracing | OpenTelemetry | Distributed tracing across services |

---

# Section 4: API Contracts

## 4.1 Global Conventions

### Base URL
```
https://{domain}/api/v1
```

### Authentication
- All endpoints require JWT in `Authorization: Bearer {token}` header
- Exceptions: `GET /health`, `GET /ready`
- JWT payload: `{user_id, role, exp, iat}`

### Pagination
```json
// Request
GET /resource?page=1&page_size=20&sort=created_at&order=desc

// Response
{
  "success": true,
  "data": [...],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total_items": 150,
    "total_pages": 8
  }
}
```
- Default page_size: 20, Max page_size: 100
- Sort: `created_at` (default), field-specific options per endpoint
- Order: `desc` (default), `asc`

### Success Response Format
```json
{
  "success": true,
  "data": { ... },
  "meta": { ... }
}
```

### Error Response Format (RFC 7807 inspired)
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable message",
    "details": [
      {"field": "name", "issue": "required", "message": "Ten KB khong duoc de trong"}
    ]
  }
}
```

### Standard Error Codes

| HTTP Status | Error Code | Description |
|-------------|-----------|-------------|
| 400 | VALIDATION_ERROR | Input validation failed |
| 401 | UNAUTHORIZED | No valid JWT |
| 403 | FORBIDDEN | No permission |
| 404 | NOT_FOUND | Resource not found |
| 409 | CONFLICT | Resource conflict (upload same file) |
| 429 | QUOTA_EXCEEDED | Quota or rate limit exceeded |
| 500 | INTERNAL_ERROR | Server error |
| 503 | SERVICE_UNAVAILABLE | Dependency down (AIEP, Milvus, ES) |

### Rate Limiting
- Per user: 60 requests/minute (query endpoints)
- Headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`

### Content Type
- Request: `application/json` (except upload: `multipart/form-data`)
- Response: `application/json`

## 4.2 Knowledge Base APIs

### POST /api/v1/knowledge-bases — Create KB

| Field | Value |
|-------|-------|
| Auth | User (any authenticated user) |
| Ref | Section 2, Flow 2.2 |

**Request:**
```json
{
  "name": "string (required, max 255)",
  "description": "string (optional, max 2000)",
  "preset": "string (optional, enum: general|technical_docs|legal_compliance|customer_support, default: general)"
}
```

**Response 201:**
```json
{
  "success": true,
  "data": {
    "id": "uuid",
    "name": "string",
    "description": "string",
    "visibility": "private",
    "owner_id": "uuid",
    "document_count": 0,
    "created_at": "ISO 8601",
    "updated_at": "ISO 8601"
  }
}
```

**Errors:** 400 (validation), 429 (quota exceeded)

### GET /api/v1/knowledge-bases — List KBs

| Field | Value |
|-------|-------|
| Auth | User |
| Query params | `filter` (owned, shared, all), `page`, `page_size`, `sort`, `order` |

**Response 200:**
```json
{
  "success": true,
  "data": [
    {
      "id": "uuid",
      "name": "string",
      "description": "string",
      "visibility": "private|public|custom",
      "owner": {"id": "uuid", "name": "string"},
      "document_count": 42,
      "created_at": "ISO 8601"
    }
  ],
  "meta": {"page": 1, "page_size": 20, "total_items": 5, "total_pages": 1}
}
```

**Logic:** Return KBs where (owner_id = user) OR (visibility = public) OR (visibility = custom AND user in kb_access)

### GET /api/v1/knowledge-bases/{kb_id} — Get KB Detail

| Field | Value |
|-------|-------|
| Auth | User with access |

**Response 200:**
```json
{
  "success": true,
  "data": {
    "id": "uuid",
    "name": "string",
    "description": "string",
    "visibility": "private|public|custom",
    "owner": {"id": "uuid", "name": "string", "email": "string"},
    "document_count": 42,
    "total_chunks": 1200,
    "storage_used_mb": 350.5,
    "last_query_at": "ISO 8601",
    "created_at": "ISO 8601",
    "updated_at": "ISO 8601"
  }
}
```

### PUT /api/v1/knowledge-bases/{kb_id} — Update KB

| Field | Value |
|-------|-------|
| Auth | User (owner only) |

**Request:**
```json
{
  "name": "string (optional)",
  "description": "string (optional)",
  "visibility": "string (optional, enum: private|public|custom)"
}
```

**Errors:** 403 (not owner), 404 (not found)

### DELETE /api/v1/knowledge-bases/{kb_id} — Soft Delete KB

| Field | Value |
|-------|-------|
| Auth | User (owner only) |
| Ref | SRS-KB-003 |

**Process:** Soft-delete KB + all documents + deactivate chunks + revoke kb_access + cancel pending ingestion

**Response 200:**
```json
{"success": true, "data": {"message": "KB moved to trash"}}
```

### POST /api/v1/knowledge-bases/{kb_id}/restore — Restore KB

| Field | Value |
|-------|-------|
| Auth | User (owner only) |
| Ref | SRS-KB-004 |

**Response 200:** KB object + warning "Previous sharing permissions were removed. Please re-share if needed."

## 4.3 Document APIs

### POST /api/v1/knowledge-bases/{kb_id}/documents/upload — Upload

| Field | Value |
|-------|-------|
| Auth | User (KB owner) |
| Content-Type | multipart/form-data |
| Ref | Section 2, Flow 2.3 |

**Request:** `files` (multipart, 1+ files)
**Validation:** File type in [pdf, xlsx, xls, csv, docx, doc], size <= 200MB, KB exists, user is owner

**Response 201:**
```json
{
  "success": true,
  "data": {
    "results": [
      {"doc_id": "hash", "filename": "report.pdf", "status": "UPLOADED"},
      {"doc_id": "hash2", "filename": "data.xlsx", "status": "CONFLICT",
       "options": ["SKIP", "RENAME", "REPLACE"]}
    ]
  }
}
```

### POST /api/v1/knowledge-bases/{kb_id}/documents/upload/resolve — Resolve Conflict

**Request:**
```json
{
  "doc_id": "string",
  "action": "SKIP|RENAME|REPLACE",
  "new_filename": "string (required if RENAME)"
}
```

### GET /api/v1/knowledge-bases/{kb_id}/documents — List Documents

| Field | Value |
|-------|-------|
| Auth | User (owner or with access) |
| Query params | `status`, `file_type`, `page`, `page_size`, `sort`, `order` |

**Response 200:**
```json
{
  "success": true,
  "data": [
    {
      "id": "hash",
      "filename": "report.pdf",
      "file_type": "pdf",
      "file_size_bytes": 1048576,
      "status": "COMPLETED",
      "current_step": null,
      "chunk_count": 45,
      "uploaded_at": "ISO 8601",
      "uploaded_by": {"id": "uuid", "name": "string"}
    }
  ],
  "meta": { ... }
}
```

### GET /api/v1/documents/{id} — Document Detail

**Response 200:**
```json
{
  "success": true,
  "data": {
    "id": "hash",
    "filename": "string",
    "file_type": "string",
    "file_size_bytes": 1048576,
    "status": "COMPLETED|PROCESSING|FAILED|PARTIAL_FAILED|CANCELLED",
    "current_step": "PARSING|SEGMENTING|CHUNKING|EMBEDDING|INDEXING|null",
    "chunk_count": 45,
    "error_details": {
      "error_step": "EMBEDDING",
      "error_message": "AIEP timeout",
      "retry_count": 2,
      "failed_chunk_ids": ["chunk_1", "chunk_2"]
    },
    "uploaded_at": "ISO 8601",
    "uploaded_by": {"id": "uuid", "name": "string"},
    "kb_id": "uuid"
  }
}
```

### DELETE /api/v1/documents/{id} — Soft Delete

| Field | Value |
|-------|-------|
| Auth | User (KB owner) |

### POST /api/v1/documents/{id}/retry — Retry Failed

| Field | Value |
|-------|-------|
| Auth | User (KB owner) |
| Precondition | status IN [FAILED, PARTIAL_FAILED] |

### POST /api/v1/documents/{id}/cancel — Cancel Processing

| Field | Value |
|-------|-------|
| Auth | User (KB owner) |
| Precondition | status = UPLOADED (before worker picks up) |

### GET /api/v1/knowledge-bases/{kb_id}/trash — View Trash

**Response 200:**
```json
{
  "success": true,
  "data": [
    {
      "id": "hash",
      "filename": "string",
      "deleted_at": "ISO 8601",
      "days_until_purge": 25,
      "file_size_bytes": 1048576
    }
  ]
}
```

### POST /api/v1/knowledge-bases/{kb_id}/trash/restore — Restore from Trash

**Request:**
```json
{"document_ids": ["hash1", "hash2"]}
```

## 4.4 Query APIs

### POST /api/v1/knowledge-bases/{kb_id}/query — Sync Query

| Field | Value |
|-------|-------|
| Auth | User with KB access |
| Timeout | 30s |
| Ref | Section 2, Flow 2.6 |

**Request:**
```json
{
  "query": "string (required, max 10000 chars)"
}
```

**Response 200:**
```json
{
  "success": true,
  "data": {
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
        "metadata": {"page": 5, "source_location": "..."}
      }
    ],
    "metadata": {
      "total_results": 10,
      "search_mode": "hybrid|vector_only|fulltext_only",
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
}
```

**Errors:** 403 (no access), 503 (AIEP/search down)

### POST /api/v1/knowledge-bases/{kb_id}/query/async — Async Query

**Response 202:**
```json
{"success": true, "data": {"job_id": "uuid", "status": "PENDING"}}
```

### GET /api/v1/jobs/{job_id} — Get Job Status

**Response 200:**
```json
{
  "success": true,
  "data": {
    "job_id": "uuid",
    "status": "PENDING|PROCESSING|COMPLETED|FAILED",
    "created_at": "ISO 8601",
    "completed_at": "ISO 8601|null",
    "result": "null | (same as sync query response data)",
    "error": "null | {code, message}"
  }
}
```

## 4.5 Pipeline Config APIs

### GET /api/v1/knowledge-bases/{kb_id}/pipelines/ingestion

**Response 200:** Full ingestion pipeline config JSON (xem architecture.md Section 5.1)

### PUT /api/v1/knowledge-bases/{kb_id}/pipelines/ingestion

| Field | Value |
|-------|-------|
| Auth | User (KB owner) |
| Ref | Section 2, Flow 2.9 |

**Request:** Full or partial ingestion config JSON
**Validation:** chunk_size 64-2048, overlap <= 50% chunk_size, etc. (xem SRS-CFG-001)
**Errors:** 400 (validation), 403 (not owner)

### GET /api/v1/knowledge-bases/{kb_id}/pipelines/retrieval

**Response 200:** Full retrieval pipeline config JSON (xem architecture.md Section 5.2)

### PUT /api/v1/knowledge-bases/{kb_id}/pipelines/retrieval

**Request:** Full or partial retrieval config JSON
**Validation:** temperature 0.0-2.0, vector_weight + text_weight = 1.0, top_k 1-100, etc. (xem SRS-CFG-002)

## 4.6 Permission APIs

### POST /api/v1/knowledge-bases/{kb_id}/share

| Field | Value |
|-------|-------|
| Auth | User (KB owner) |
| Precondition | KB visibility = custom |

**Request:**
```json
{"user_ids": ["uuid1", "uuid2"]}
```

### DELETE /api/v1/knowledge-bases/{kb_id}/share

**Request:**
```json
{"user_ids": ["uuid1"]}
```

### GET /api/v1/knowledge-bases/{kb_id}/access

**Response 200:** List of users with access

## 4.7 Admin APIs

### GET /api/v1/admin/users — List Users

| Field | Value |
|-------|-------|
| Auth | Admin only |
| Query params | `role`, `status`, `search`, `page`, `page_size` |

### POST /api/v1/admin/users — Create User

**Request:**
```json
{"email": "string (required)", "name": "string", "role": "user|admin (default: user)"}
```

### PUT /api/v1/admin/users/{id} — Update User

**Request:**
```json
{"role": "string (optional)", "active": "boolean (optional)"}
```

### DELETE /api/v1/admin/users/{id} — Deactivate User (Offboarding)

| Field | Value |
|-------|-------|
| Ref | Section 2, Flow 2.10 |

**Request:**
```json
{
  "kb_resolutions": [
    {"kb_id": "uuid", "action": "TRANSFER|ARCHIVE|DELETE", "target_user_id": "uuid (if TRANSFER)"}
  ]
}
```

**Errors:** 400 "Unresolved KB ownership" if not all KBs resolved

### GET /api/v1/admin/audit-logs

| Field | Value |
|-------|-------|
| Auth | Admin only |
| Query params | `start_date`, `end_date`, `actor_id`, `action`, `resource_type`, `correlation_id`, `page`, `page_size` |

### GET /api/v1/admin/dlq — List DLQ Items

### POST /api/v1/admin/dlq/{id}/retry — Retry DLQ Item

### DELETE /api/v1/admin/dlq/{id} — Remove DLQ Item

### GET /api/v1/admin/dashboard/metrics

**Response 200:**
```json
{
  "success": true,
  "data": {
    "users": {"active_7d": 35, "active_30d": 42, "total": 50},
    "knowledge_bases": {"total": 128},
    "documents": {"total": 3456, "processing": 12, "failed": 3},
    "storage": {"used_gb": 67.5, "quota_gb": 100, "usage_percent": 67.5},
    "ingestion": {"success_rate": 98.5, "dlq_count": 3},
    "queries": {"today": 245, "p50_ms": 3200, "p95_ms": 8100},
    "alerts": [
      {"type": "WARNING", "message": "Storage at 67.5%"},
      {"type": "ERROR", "message": "DLQ has 3 items"}
    ]
  }
}
```

### GET /api/v1/admin/quotas — Get Quotas
### PUT /api/v1/admin/quotas — Update Quotas

## 4.8 Health APIs

### GET /health — Liveness
**Response 200:** `{"status": "ok"}`

### GET /ready — Readiness
**Response 200:** `{"status": "ready", "dependencies": {"postgresql": "ok", "redis": "ok", "milvus": "ok", "elasticsearch": "ok", "minio": "ok"}}`
**Response 503:** If any critical dependency down

---

# Section 5: Database Schema

## 5.1 ER Diagram

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : has
    users ||--o{ knowledge_bases : owns
    users ||--o{ kb_access : granted
    knowledge_bases ||--o{ kb_access : has
    knowledge_bases ||--o{ uploaded_documents : contains
    knowledge_bases ||--|| ingestion_pipelines : has_config
    knowledge_bases ||--|| retrieval_pipelines : has_config
    knowledge_bases ||--o{ pipeline_runs : has_runs
    uploaded_documents ||--o{ chunks : has
    pipeline_runs ||--o{ uploaded_documents : processes

    users {
        uuid id PK
        string email UK
        string name
        string password_hash
        boolean active
        timestamp last_login
        string status
        timestamp created_at
        timestamp updated_at
    }

    roles {
        uuid id PK
        string name UK
        string description
    }

    user_roles {
        uuid user_id FK
        uuid role_id FK
    }

    knowledge_bases {
        uuid id PK
        string name
        string description
        string visibility
        uuid owner_id FK
        boolean is_active
        timestamp deleted_at
        timestamp created_at
        timestamp updated_at
    }

    kb_access {
        uuid id PK
        uuid kb_id FK
        uuid user_id FK
        uuid granted_by FK
        timestamp granted_at
    }

    uploaded_documents {
        string id PK
        uuid kb_id FK
        string filename
        string file_type
        bigint file_size_bytes
        string storage_path
        string status
        string current_step
        string permission_type
        uuid uploaded_by FK
        boolean is_active
        integer retry_count
        jsonb error_details
        timestamp uploaded_at
        timestamp deleted_at
    }

    chunks {
        uuid id PK
        string document_id FK
        uuid kb_id FK
        string content_type
        text content
        integer chunk_index
        jsonb metadata
        boolean is_active
        string permission_type
        uuid owner_id FK
        jsonb allowed_users
        timestamp created_at
    }

    ingestion_pipelines {
        uuid id PK
        uuid kb_id FK
        jsonb config
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    retrieval_pipelines {
        uuid id PK
        uuid kb_id FK
        jsonb config
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    pipeline_runs {
        uuid id PK
        uuid kb_id FK
        uuid pipeline_id FK
        string status
        jsonb document_ids
        jsonb config_snapshot
        string error_message
        timestamp started_at
        timestamp completed_at
        timestamp created_at
    }

    audit_logs {
        uuid id PK
        timestamp timestamp
        uuid actor_id FK
        string actor_role
        string action
        string resource_type
        uuid resource_id
        jsonb details
        string ip_address
        uuid correlation_id
    }

    query_logs {
        uuid id PK
        uuid kb_id FK
        uuid user_id FK
        text query_text
        jsonb retrieved_chunks
        text final_answer
        jsonb latency_ms
        string search_mode
        boolean reranker_applied
        jsonb pipeline_config_snapshot
        timestamp created_at
    }

    query_jobs {
        uuid id PK
        uuid kb_id FK
        uuid user_id FK
        text query_text
        string status
        jsonb result
        jsonb error
        timestamp created_at
        timestamp completed_at
    }
```

## 5.2 Table Definitions

### users

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| email | VARCHAR(255) | NOT NULL, UNIQUE | — | PII, encrypt at rest |
| name | VARCHAR(255) | NOT NULL | — | |
| password_hash | VARCHAR(255) | NULL | — | bcrypt/argon2, NULL if SSO-only |
| active | BOOLEAN | NOT NULL | TRUE | FALSE = deactivated |
| status | VARCHAR(20) | NOT NULL | 'ACTIVE' | ACTIVE, DORMANT |
| last_login | TIMESTAMPTZ | NULL | — | Updated on each login |
| created_at | TIMESTAMPTZ | NOT NULL | NOW() | |
| updated_at | TIMESTAMPTZ | NOT NULL | NOW() | Auto-update trigger |

**Indexes:**
- `idx_users_email` UNIQUE on (email) — login lookup
- `idx_users_active` on (active) — filter active users
- `idx_users_last_login` on (last_login) — dormant account check

### roles

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| name | VARCHAR(50) | NOT NULL, UNIQUE | — | 'admin', 'user' |
| description | TEXT | NULL | — | |

**Seed data:** 2 rows: `{name: 'admin'}`, `{name: 'user'}`

### user_roles

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| user_id | UUID | FK → users(id) ON DELETE CASCADE | — | |
| role_id | UUID | FK → roles(id) ON DELETE RESTRICT | — | |

**PK:** (user_id, role_id)

### knowledge_bases

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| name | VARCHAR(255) | NOT NULL | — | |
| description | TEXT | NULL | — | max 2000 chars (app-level) |
| visibility | VARCHAR(20) | NOT NULL | 'private' | private, public, custom |
| owner_id | UUID | FK → users(id) ON DELETE RESTRICT | — | RESTRICT: must resolve before delete user |
| is_active | BOOLEAN | NOT NULL | TRUE | Soft delete flag |
| deleted_at | TIMESTAMPTZ | NULL | — | Set on soft delete |
| created_at | TIMESTAMPTZ | NOT NULL | NOW() | |
| updated_at | TIMESTAMPTZ | NOT NULL | NOW() | |

**Indexes:**
- `idx_kb_owner` on (owner_id, is_active) — list my KBs
- `idx_kb_visibility` on (visibility, is_active) — list public KBs
- `idx_kb_deleted_at` on (deleted_at) WHERE deleted_at IS NOT NULL — purge scheduler

### kb_access

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| kb_id | UUID | FK → knowledge_bases(id) ON DELETE CASCADE | — | |
| user_id | UUID | FK → users(id) ON DELETE CASCADE | — | |
| granted_by | UUID | FK → users(id) ON DELETE SET NULL | — | |
| granted_at | TIMESTAMPTZ | NOT NULL | NOW() | |

**Unique:** (kb_id, user_id) — prevent duplicate grants
**Index:** `idx_kb_access_user` on (user_id) — list KBs shared with me

### uploaded_documents

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | VARCHAR(64) | PK | — | SHA-256(kb_id:filename) |
| kb_id | UUID | FK → knowledge_bases(id) ON DELETE CASCADE | — | |
| filename | VARCHAR(500) | NOT NULL | — | Original filename |
| file_type | VARCHAR(20) | NOT NULL | — | pdf, xlsx, docx, etc. |
| file_size_bytes | BIGINT | NOT NULL | — | |
| storage_path | VARCHAR(500) | NOT NULL | — | MinIO path |
| status | VARCHAR(20) | NOT NULL | 'UPLOADED' | UPLOADED, PROCESSING, COMPLETED, FAILED, PARTIAL_FAILED, CANCELLED, SOFT_DELETED, PURGED |
| current_step | VARCHAR(20) | NULL | — | PARSING, SEGMENTING, CHUNKING, EMBEDDING, INDEXING |
| permission_type | VARCHAR(20) | NOT NULL | 'public' | public, private, custom |
| uploaded_by | UUID | FK → users(id) ON DELETE SET NULL | — | |
| is_active | BOOLEAN | NOT NULL | TRUE | |
| retry_count | INTEGER | NOT NULL | 0 | |
| error_details | JSONB | NULL | — | {error_step, error_message, error_timestamp, failed_chunk_ids} |
| uploaded_at | TIMESTAMPTZ | NOT NULL | NOW() | |
| deleted_at | TIMESTAMPTZ | NULL | — | |

**Indexes:**
- `idx_doc_kb_status` on (kb_id, status, is_active) — list documents by KB and status
- `idx_doc_kb_filename` UNIQUE on (kb_id, filename) WHERE is_active = TRUE — prevent duplicate filenames
- `idx_doc_deleted_at` on (deleted_at) WHERE deleted_at IS NOT NULL — purge scheduler
- `idx_doc_status` on (status) WHERE status IN ('FAILED', 'PARTIAL_FAILED') — DLQ query

### chunks

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| document_id | VARCHAR(64) | FK → uploaded_documents(id) ON DELETE CASCADE | — | |
| kb_id | UUID | NOT NULL | — | Denormalized for query performance |
| content_type | VARCHAR(20) | NOT NULL | — | TEXT, TABLE, CODE, IMAGE_TEXT |
| content | TEXT | NOT NULL | — | Chunk text content |
| chunk_index | INTEGER | NOT NULL | — | Order within document |
| metadata | JSONB | NULL | — | {page, source_location, context_before, context_after} |
| is_active | BOOLEAN | NOT NULL | TRUE | |
| permission_type | VARCHAR(20) | NOT NULL | 'public' | Inherited from document |
| owner_id | UUID | NOT NULL | — | Denormalized from document.uploaded_by |
| allowed_users | JSONB | NULL | — | Array of user_ids for custom permission |
| created_at | TIMESTAMPTZ | NOT NULL | NOW() | |

**Indexes:**
- `idx_chunks_document` on (document_id, is_active) — list chunks by document
- `idx_chunks_kb` on (kb_id, is_active) — count chunks per KB

### ingestion_pipelines

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| kb_id | UUID | FK → knowledge_bases(id) ON DELETE CASCADE, UNIQUE | — | 1 active per KB |
| config | JSONB | NOT NULL | — | Full ingestion config (xem architecture.md Section 5.1) |
| is_active | BOOLEAN | NOT NULL | TRUE | |
| created_at | TIMESTAMPTZ | NOT NULL | NOW() | |
| updated_at | TIMESTAMPTZ | NOT NULL | NOW() | |

### retrieval_pipelines

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| kb_id | UUID | FK → knowledge_bases(id) ON DELETE CASCADE, UNIQUE | — | 1 active per KB |
| config | JSONB | NOT NULL | — | Full retrieval config (xem architecture.md Section 5.2) |
| is_active | BOOLEAN | NOT NULL | TRUE | |
| created_at | TIMESTAMPTZ | NOT NULL | NOW() | |
| updated_at | TIMESTAMPTZ | NOT NULL | NOW() | |

### pipeline_runs

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| kb_id | UUID | FK → knowledge_bases(id) ON DELETE CASCADE | — | |
| pipeline_id | UUID | FK → ingestion_pipelines(id) ON DELETE SET NULL | — | |
| status | VARCHAR(20) | NOT NULL | 'PENDING' | PENDING, PROCESSING, COMPLETED, FAILED, CANCELLED |
| document_ids | JSONB | NOT NULL | — | Array of document IDs in this run |
| config_snapshot | JSONB | NOT NULL | — | Pipeline config at time of execution |
| error_message | TEXT | NULL | — | |
| started_at | TIMESTAMPTZ | NULL | — | |
| completed_at | TIMESTAMPTZ | NULL | — | |
| created_at | TIMESTAMPTZ | NOT NULL | NOW() | |

**Index:** `idx_pipeline_runs_kb` on (kb_id, status) — list runs by KB

### audit_logs

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| timestamp | TIMESTAMPTZ | NOT NULL | NOW() | |
| actor_id | UUID | NOT NULL | — | FK semantically but not enforced (immutable table) |
| actor_role | VARCHAR(20) | NOT NULL | — | admin, user |
| action | VARCHAR(50) | NOT NULL | — | CREATE, UPDATE, DELETE, SHARE, REVOKE, ACCESS, QUERY, CONFIG_CHANGE, EXPORT, RESTORE, PURGE |
| resource_type | VARCHAR(50) | NOT NULL | — | KB, DOCUMENT, USER, PIPELINE_CONFIG |
| resource_id | VARCHAR(100) | NOT NULL | — | UUID or hash |
| details | JSONB | NULL | — | {before, after} for updates |
| ip_address | VARCHAR(45) | NULL | — | IPv4 or IPv6 |
| correlation_id | UUID | NULL | — | Request trace ID |

**Immutability:** Application layer enforces write-only. No UPDATE or DELETE operations.
**Indexes:**
- `idx_audit_timestamp` on (timestamp DESC) — time-range queries
- `idx_audit_actor` on (actor_id, timestamp DESC) — filter by actor
- `idx_audit_resource` on (resource_type, resource_id) — filter by resource
- `idx_audit_correlation` on (correlation_id) — trace lookup

**Partition:** Consider range partition by month on `timestamp` for large-scale (>1M rows)

### query_logs

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| kb_id | UUID | NOT NULL | — | |
| user_id | UUID | NOT NULL | — | |
| query_text | TEXT | NOT NULL | — | |
| retrieved_chunks | JSONB | NOT NULL | — | [{chunk_id, search_score, reranker_score}] |
| final_answer | TEXT | NULL | — | |
| latency_ms | JSONB | NOT NULL | — | {total, query_processing, embedding, search, reranking, llm_generation} |
| search_mode | VARCHAR(20) | NOT NULL | — | hybrid, vector_only, fulltext_only |
| reranker_applied | BOOLEAN | NOT NULL | — | |
| pipeline_config_snapshot | JSONB | NULL | — | Config at time of query |
| created_at | TIMESTAMPTZ | NOT NULL | NOW() | |

**Retention:** 90 days, auto-rotate by scheduler
**Index:** `idx_query_logs_kb` on (kb_id, created_at DESC)

### query_jobs

| Column | Type | Constraints | Default | Notes |
|--------|------|------------|---------|-------|
| id | UUID | PK | gen_random_uuid() | |
| kb_id | UUID | NOT NULL | — | |
| user_id | UUID | NOT NULL | — | |
| query_text | TEXT | NOT NULL | — | |
| status | VARCHAR(20) | NOT NULL | 'PENDING' | PENDING, PROCESSING, COMPLETED, FAILED |
| result | JSONB | NULL | — | Same as sync query response |
| error | JSONB | NULL | — | {code, message} |
| created_at | TIMESTAMPTZ | NOT NULL | NOW() | |
| completed_at | TIMESTAMPTZ | NULL | — | |

**Index:** `idx_query_jobs_status` on (status) WHERE status IN ('PENDING', 'PROCESSING') — worker polling

## 5.3 Migration Strategy

- **Tool:** Alembic (SQLAlchemy migration framework)
- **File naming:** `{timestamp}_{description}.py` (e.g., `20260303_001_initial_schema.py`)
- **Convention:** Each migration file has `upgrade()` and `downgrade()` functions
- **Environment:** Migrations run automatically on deployment via init container (Kubernetes)
- **Data seeding:** Separate seed files for roles (admin, user) and default pipeline presets

---

# Section 6: Design Rules & Constraints

## 6.A Coding Conventions

### Naming

| Category | Convention | Example |
|----------|-----------|---------|
| Files | snake_case | `upload_middleware.py`, `query_service.py` |
| Directories | snake_case | `processing_modules/`, `api_services/` |
| Functions | snake_case | `create_knowledge_base()`, `validate_upload()` |
| Classes | PascalCase | `UploadMiddleware`, `IngestionWorker` |
| Constants | UPPER_SNAKE_CASE | `MAX_FILE_SIZE`, `DEFAULT_CHUNK_SIZE` |
| Variables | snake_case | `document_id`, `pipeline_config` |
| API routes | kebab-case, plural nouns | `/api/v1/knowledge-bases`, `/api/v1/audit-logs` |
| DB tables | snake_case, plural | `knowledge_bases`, `uploaded_documents` |
| DB columns | snake_case | `created_at`, `owner_id` |

### Folder Structure

```
rag-service/
├── src/
│   ├── api/                          # API layer (FastAPI routers)
│   │   ├── __init__.py
│   │   ├── deps.py                   # Shared dependencies (get_db, get_current_user)
│   │   ├── middleware/
│   │   │   ├── auth.py               # JWT validation middleware
│   │   │   ├── rate_limit.py         # Rate limiting
│   │   │   └── correlation.py        # Correlation ID injection
│   │   ├── v1/
│   │   │   ├── knowledge_bases.py    # KB CRUD endpoints
│   │   │   ├── documents.py          # Document upload/management endpoints
│   │   │   ├── query.py              # Query endpoints
│   │   │   ├── pipelines.py          # Pipeline config endpoints
│   │   │   ├── permissions.py        # Sharing endpoints
│   │   │   ├── admin.py              # Admin endpoints
│   │   │   └── health.py             # Health check endpoints
│   │   └── schemas/                  # Pydantic request/response models
│   │       ├── kb.py
│   │       ├── document.py
│   │       ├── query.py
│   │       ├── pipeline.py
│   │       └── admin.py
│   │
│   ├── services/                     # Business logic layer
│   │   ├── kb_service.py
│   │   ├── document_service.py
│   │   ├── query_service.py
│   │   ├── pipeline_service.py
│   │   ├── permission_service.py
│   │   ├── user_service.py
│   │   ├── audit_service.py
│   │   └── quota_service.py
│   │
│   ├── workers/                      # Celery workers
│   │   ├── __init__.py
│   │   ├── celery_app.py             # Celery configuration
│   │   ├── ingestion_worker.py       # Ingestion task orchestration
│   │   └── retrieval_worker.py       # Retrieval task orchestration
│   │
│   ├── processing/                   # Processing modules (called by workers)
│   │   ├── __init__.py
│   │   ├── parser/
│   │   │   ├── base.py               # ParserBase abstract class
│   │   │   ├── pdf_parser.py         # pypdf
│   │   │   ├── word_parser.py        # unstructured
│   │   │   ├── spreadsheet_parser.py # pandas
│   │   │   └── factory.py            # Parser factory (file_type → parser)
│   │   ├── segmenter/
│   │   │   ├── content_segmenter.py  # Rule-based content type detection
│   │   │   └── rules.py              # Detection rules
│   │   ├── chunker/
│   │   │   ├── base.py               # ChunkerBase abstract class
│   │   │   ├── recursive_chunker.py  # TEXT chunking
│   │   │   ├── table_chunker.py      # TABLE chunking
│   │   │   ├── code_chunker.py       # CODE chunking (AST)
│   │   │   └── factory.py            # Chunker factory
│   │   ├── embedder/
│   │   │   └── embedder.py           # AIEP embedding client
│   │   ├── indexer/
│   │   │   ├── milvus_indexer.py     # Milvus write operations
│   │   │   └── es_indexer.py         # Elasticsearch write operations
│   │   ├── searcher/
│   │   │   ├── milvus_searcher.py    # Vector search
│   │   │   ├── es_searcher.py        # Fulltext search
│   │   │   ├── rrf_fusion.py         # RRF merge logic
│   │   │   └── searcher.py           # Hybrid search orchestrator
│   │   ├── reranker/
│   │   │   └── reranker.py           # AIEP reranker client
│   │   ├── llm/
│   │   │   └── llm_service.py        # AIEP LLM client
│   │   └── query_processor/
│   │       └── query_processor.py    # Query expansion/rewrite
│   │
│   ├── models/                       # SQLAlchemy models
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── knowledge_base.py
│   │   ├── document.py
│   │   ├── chunk.py
│   │   ├── pipeline.py
│   │   ├── audit.py
│   │   └── query.py
│   │
│   ├── repositories/                 # Database access layer
│   │   ├── base.py                   # BaseRepository
│   │   ├── kb_repository.py
│   │   ├── document_repository.py
│   │   ├── chunk_repository.py
│   │   ├── pipeline_repository.py
│   │   ├── user_repository.py
│   │   ├── audit_repository.py
│   │   └── query_repository.py
│   │
│   ├── core/                         # Core infrastructure
│   │   ├── config.py                 # Environment config (pydantic Settings)
│   │   ├── database.py               # SQLAlchemy session factory
│   │   ├── minio_client.py           # MinIO client wrapper
│   │   ├── milvus_client.py          # Milvus client wrapper
│   │   ├── es_client.py              # Elasticsearch client wrapper
│   │   ├── aiep_client.py            # AIEP HTTP client (embedding, reranker, LLM)
│   │   ├── circuit_breaker.py        # Circuit breaker implementation
│   │   ├── exceptions.py             # Custom exception hierarchy
│   │   └── logging.py                # Structured logging setup
│   │
│   ├── scheduler/                    # Cron jobs
│   │   ├── purge_job.py              # Auto-purge expired documents
│   │   ├── rotate_logs_job.py        # Rotate query logs
│   │   └── dormant_check_job.py      # Flag dormant accounts
│   │
│   └── main.py                       # FastAPI app entry point
│
├── migrations/                       # Alembic migrations
│   ├── alembic.ini
│   ├── env.py
│   └── versions/
│
├── tests/
│   ├── unit/
│   │   ├── services/
│   │   ├── processing/
│   │   └── repositories/
│   ├── integration/
│   │   ├── api/
│   │   └── workers/
│   └── conftest.py
│
├── docker/
│   ├── Dockerfile
│   ├── Dockerfile.worker
│   └── docker-compose.yml
│
├── k8s/                              # Kubernetes manifests
│   ├── api-deployment.yaml
│   ├── worker-deployment.yaml
│   ├── scheduler-deployment.yaml
│   └── configmap.yaml
│
├── pyproject.toml
└── README.md
```

### Error Handling

```python
# Exception hierarchy
class AppException(Exception):
    """Base exception"""
    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

class ValidationError(AppException):
    status_code = 400
    error_code = "VALIDATION_ERROR"

class NotFoundError(AppException):
    status_code = 404
    error_code = "NOT_FOUND"

class ForbiddenError(AppException):
    status_code = 403
    error_code = "FORBIDDEN"

class ConflictError(AppException):
    status_code = 409
    error_code = "CONFLICT"

class QuotaExceededError(AppException):
    status_code = 429
    error_code = "QUOTA_EXCEEDED"

class ServiceUnavailableError(AppException):
    status_code = 503
    error_code = "SERVICE_UNAVAILABLE"
```

### Logging

- Format: Structured JSON
- Fields: `timestamp`, `level`, `correlation_id`, `service`, `module`, `message`, `extra`
- Levels:
  - `DEBUG`: Detailed processing info (development only)
  - `INFO`: Request/response, step completion, status changes
  - `WARNING`: Degraded mode (fallback search), approaching quota
  - `ERROR`: Step failures, external service errors
  - `CRITICAL`: Circuit breaker open, all search engines down

## 6.B API Design Rules

- URL pattern: `/api/v1/{resource}` (kebab-case, plural nouns)
- HTTP methods: GET=read, POST=create, PUT=full update, DELETE=remove
- Versioning: URL path (`/v1/`)
- Pagination: Offset-based, default page_size=20, max page_size=100
- Filtering: Query params `?status=COMPLETED&file_type=pdf`
- Sorting: `?sort=created_at&order=desc`
- Authentication: `Authorization: Bearer {jwt}`
- Rate limiting: 60 req/min per user (query endpoints)
- Response envelope: xem Section 4.1

## 6.C Database Rules

- Table naming: snake_case, plural (`users`, `knowledge_bases`)
- Column naming: snake_case (`created_at`, `owner_id`)
- Primary key: UUID v4 (gen_random_uuid()) — except `uploaded_documents` which uses SHA-256 hash
- Foreign key naming: `{referenced_table_singular}_id` (e.g., `owner_id`, `kb_id`)
- Audit columns: `created_at` (all tables), `updated_at` (mutable tables)
- Soft delete: `is_active` BOOLEAN + `deleted_at` TIMESTAMPTZ
- Index naming: `idx_{table}_{columns}`
- Migration: Alembic, file naming `{timestamp}_{description}.py`
- No raw SQL queries: Use SQLAlchemy ORM/Core, prevent SQL injection

## 6.D Security Constraints

- Input validation: ALL input validated at API layer (Pydantic models)
- SQL injection: SQLAlchemy only, NO raw SQL
- CORS: Allowed origins from config, methods GET/POST/PUT/DELETE, headers Authorization+Content-Type
- Secrets: Environment variables only, NEVER hardcode
- Password: bcrypt, 12 rounds (if password auth used alongside SSO)
- JWT: 1h expiry, refresh via SSO re-auth, audience+issuer validation
- File upload: Max 200MB, allowed MIME types validated
- Request body limit: 250MB (for file uploads)
- Audit: All critical actions logged (immutable)
- Data encryption: PostgreSQL TDE, MinIO SSE-S3, TLS 1.2+ in transit

## 6.E Performance Constraints

| Metric | Target | Notes |
|--------|--------|-------|
| Upload API (< 50MB) | < 2s | Exclude ingestion processing |
| Upload API (50-200MB) | < 5s | Exclude ingestion processing |
| Query P50 latency | < 5s | End-to-end |
| Query P95 latency | < 10s | End-to-end |
| Single DB query | < 100ms | No N+1 queries |
| Vector search | < 500ms | Per collection |
| Fulltext search | < 500ms | Per index |
| Reranking (top-100) | < 2s | Via AIEP |
| Ingestion throughput | >= 10 docs/min/worker | Average 10-page PDF |

### Caching Strategy

| Data | Cache | TTL | Invalidation |
|------|-------|-----|-------------|
| KB metadata | Redis | 5 min | On KB update/delete |
| Pipeline config | Redis | 5 min | On config update |
| User permissions | Redis | 2 min | On share/revoke |
| AIEP model list | Redis | 1 hour | Manual |

## 6.F Module-Specific Constraints

### Upload Middleware
- MUST validate file type and size BEFORE storing to MinIO
- MUST use atomic pattern: MinIO upload → quota re-check with lock → PG commit (or rollback + MinIO cleanup)
- MUST NOT call processing modules directly
- CAN call: MinIO, PostgreSQL, Redis (queue push)

### Ingestion Worker
- MUST check document.is_active before and between each step
- MUST update current_step before each processing step
- MUST handle partial failure (some chunks fail, others succeed)
- MUST use config snapshot from queue message (NOT current config)
- CAN call: All processing modules, PostgreSQL, MinIO (read), Milvus, ES, AIEP

### Retrieval Worker
- MUST respect permission filters at search time
- MUST implement graceful degradation (ES down → vector-only, Milvus down → fulltext-only)
- MUST log full query metadata for future evaluation module
- CAN call: All retrieval processing modules, PostgreSQL, Milvus, ES, AIEP

### Management Service
- MUST enforce ownership checks for KB modifications
- MUST log ALL state changes to audit_logs
- MUST NOT access MinIO, Milvus, or Elasticsearch directly
- CAN call: PostgreSQL only

### Processing Modules
- MUST be stateless — no shared state between calls
- MUST accept config as parameter (NOT read from DB)
- MUST return structured output matching defined interfaces
- MUST handle errors gracefully and return meaningful error messages

## 6.G Infrastructure & Deployment

### Environments

| Environment | Purpose | Differences |
|-------------|---------|-------------|
| Development | Local development | docker-compose, single instance each |
| Staging | Pre-production testing | Kubernetes, reduced replicas |
| Production | Live system | Kubernetes, full replicas, HPA enabled |

### Container Strategy

| Container | Base Image | Notes |
|-----------|-----------|-------|
| API services | python:3.11-slim | FastAPI + uvicorn |
| Workers | python:3.11-slim | Celery workers |
| Scheduler | python:3.11-slim | Celery beat |

### Kubernetes Resources

| Resource | Type | Replicas | HPA |
|----------|------|----------|-----|
| API (Upload MW + Query + Mgmt) | Deployment | 3 | No (fixed for POC) |
| Ingestion Worker | Deployment | 2-20 | Yes (CPU > 70%) |
| Retrieval Worker | Deployment | 2-10 | Yes (CPU > 70%) |
| Scheduler | Deployment | 1 | No (singleton) |
| PostgreSQL | StatefulSet | 1 (POC) | No |
| Milvus | StatefulSet | Per Milvus docs | No |
| Elasticsearch | StatefulSet | 3 (cluster) | No |
| MinIO | StatefulSet | 1 (POC) | No |
| Redis | StatefulSet | 1 (POC) | No |

### Health Checks

| Service | Liveness | Readiness |
|---------|----------|-----------|
| API | GET /health → 200 | GET /ready → checks PG, Redis |
| Workers | Celery inspect ping | Celery inspect active |
| Scheduler | Process alive | — |

### Secrets Management
- Kubernetes Secrets for credentials (PG password, MinIO keys, AIEP token, SSO client secret)
- Injected as environment variables
- NEVER in ConfigMaps or code

### Backup Strategy (xem project brief Section 5.1)
- PostgreSQL: Daily full + WAL archiving, RPO < 1h
- MinIO: Daily incremental, RPO < 24h
- Milvus/ES: Daily snapshot, rebuildable from source

### Alerting Rules

| Condition | Severity | Action |
|-----------|----------|--------|
| Circuit breaker OPEN (any dependency) | CRITICAL | Page on-call |
| DLQ size > 10 | WARNING | Notify admin Slack |
| Error rate > 5% in 5 min | CRITICAL | Page on-call |
| Storage > 80% quota | WARNING | Notify admin |
| Storage > 95% quota | CRITICAL | Page on-call |
| Worker queue backlog > 100 | WARNING | Notify admin |
| Query P95 > 15s (sustained 10 min) | WARNING | Notify admin |

---

# Section 7: Task Breakdown

> Moi task < 4h estimate. Dependencies ro rang. Reference sections cu the.
> Critical path: T-01 → T-02 → T-04 → T-08 → T-13 → T-18 → T-22 → T-26 → T-29

## Phase 1: Foundation (Week 1-2)

### T-01: Project Setup & Core Infrastructure (4h)

| Field | Value |
|-------|-------|
| **Description** | Khoi tao project FastAPI, folder structure (Section 6.A), Docker setup, pyproject.toml, core config |
| **Ref** | Section 6.A (Folder Structure), Section 6.G (Container Strategy) |
| **Dependencies** | None (first task) |
| **Acceptance criteria** | 1. Folder structure match Section 6.A. 2. FastAPI app starts. 3. Docker build succeeds. 4. Pydantic Settings loads env vars. 5. Structured logging configured. |
| **Assignee** | Backend Dev |

### T-02: Database Setup & Initial Migration (3h)

| Field | Value |
|-------|-------|
| **Description** | PostgreSQL connection, SQLAlchemy setup, Alembic init, initial migration (users, roles, user_roles tables), seed roles |
| **Ref** | Section 5.2 (users, roles, user_roles tables), Section 6.C (DB Rules) |
| **Dependencies** | T-01 |
| **Acceptance criteria** | 1. Alembic migration runs successfully. 2. Tables created with correct constraints. 3. Roles seeded (admin, user). 4. DB health check works. |
| **Assignee** | Backend Dev |

### T-03: Authentication & RBAC Middleware (4h)

| Field | Value |
|-------|-------|
| **Description** | JWT validation middleware, OIDC callback handler, user upsert from SSO claims, role-based permission decorators |
| **Ref** | Section 2 Flow 2.1 (Login), Section 4.1 (Auth conventions), Section 6.D (Security) |
| **Dependencies** | T-02 |
| **Acceptance criteria** | 1. JWT validation works. 2. OIDC callback exchanges code for token. 3. User auto-created from SSO claims. 4. Role decorator blocks unauthorized access. 5. Audit log on login. |
| **Assignee** | Backend Dev |

### T-04: Knowledge Base CRUD (4h)

| Field | Value |
|-------|-------|
| **Description** | KB model, repository, service, API endpoints (create, list, get, update, soft-delete, restore) |
| **Ref** | Section 2 Flow 2.2, Section 4.2 (KB APIs), Section 5.2 (knowledge_bases table) |
| **Dependencies** | T-03 |
| **Acceptance criteria** | 1. Create KB with preset defaults. 2. List KBs respects visibility+ownership. 3. Update KB (owner only). 4. Soft delete cascades to documents. 5. Restore from trash. 6. Quota check enforced. 7. Audit logs for all actions. |
| **Assignee** | Backend Dev |

### T-05: Pipeline Config CRUD (3h)

| Field | Value |
|-------|-------|
| **Description** | Ingestion/retrieval pipeline models, API endpoints, preset profiles, validation rules |
| **Ref** | Section 2 Flow 2.9, Section 4.5 (Pipeline APIs), Section 5.2 (pipeline tables), SRS-CFG-001/002 |
| **Dependencies** | T-04 |
| **Acceptance criteria** | 1. Default pipeline created when KB created. 2. GET returns current config. 3. PUT validates all params (chunk_size 64-2048, etc.). 4. Preset profiles apply correctly. 5. Audit log on config change. |
| **Assignee** | Backend Dev |

### T-06: KB Sharing & Permissions (3h)

| Field | Value |
|-------|-------|
| **Description** | kb_access model, share/revoke endpoints, permission checking service, visibility enforcement |
| **Ref** | Section 2 Flow 2.7, Section 4.6 (Permission APIs), Section 5.2 (kb_access table) |
| **Dependencies** | T-04 |
| **Acceptance criteria** | 1. Share KB with user_ids (custom visibility only). 2. Revoke access. 3. List users with access. 4. KB list filters by permission. 5. Audit log on share/revoke. |
| **Assignee** | Backend Dev |

### T-07: Audit Logging Infrastructure (2h)

| Field | Value |
|-------|-------|
| **Description** | Audit log model, repository, async write service, admin query endpoint with filters |
| **Ref** | Section 4.7 (Audit API), Section 5.2 (audit_logs table), SRS-AUDIT-001/002 |
| **Dependencies** | T-02 |
| **Acceptance criteria** | 1. Write-only (no update/delete). 2. All required fields captured. 3. Filter by time, actor, action, resource. 4. Correlation ID support. |
| **Assignee** | Backend Dev |

## Phase 2: Document & Upload (Week 3-4)

### T-08: MinIO Client & Document Upload (4h)

| Field | Value |
|-------|-------|
| **Description** | MinIO client wrapper, upload middleware (validate, generate doc_id, store file, check conflict, save metadata) |
| **Ref** | Section 2 Flow 2.3, Section 4.3 (Upload API), Section 5.2 (uploaded_documents) |
| **Dependencies** | T-04 |
| **Acceptance criteria** | 1. File validation (type, size). 2. doc_id = SHA-256(kb_id:filename). 3. Store to MinIO path. 4. Conflict detection (409). 5. Reactivate soft-deleted. 6. Quota check with lock (EC-013). |
| **Assignee** | Backend Dev |

### T-09: Conflict Resolution Endpoint (2h)

| Field | Value |
|-------|-------|
| **Description** | Implement SKIP/RENAME/REPLACE conflict resolution |
| **Ref** | Section 2 Flow 2.4, Section 4.3 (resolve endpoint) |
| **Dependencies** | T-08 |
| **Acceptance criteria** | 1. SKIP returns original. 2. RENAME generates new doc_id. 3. REPLACE overwrites file + deactivates old chunks. |
| **Assignee** | Backend Dev |

### T-10: Document Management (List, Detail, Delete, Restore, Trash) (3h)

| Field | Value |
|-------|-------|
| **Description** | Document list with filters, detail view, soft delete, trash view, restore from trash |
| **Ref** | Section 2 Flow 2.8, Section 4.3 (Document APIs), Section 5.2 |
| **Dependencies** | T-08 |
| **Acceptance criteria** | 1. List documents with status/type filters. 2. Detail shows error_details for failed docs. 3. Soft delete deactivates chunks. 4. Trash shows days_until_purge. 5. Restore reactivates chunks. |
| **Assignee** | Backend Dev |

### T-11: Celery Setup & Queue Infrastructure (3h)

| Field | Value |
|-------|-------|
| **Description** | Celery app config, Redis broker connection, 2 queues (ingestion, retrieval), worker task registration |
| **Ref** | Section 1.4 (C5, C6), Section 3.8 (Redis+Celery) |
| **Dependencies** | T-01 |
| **Acceptance criteria** | 1. Celery connects to Redis. 2. Two queues configured. 3. Worker starts and consumes test message. 4. Task retry policy configured (3x exponential backoff). |
| **Assignee** | Backend Dev |

## Phase 3: Ingestion Pipeline (Week 4-6)

### T-12: AIEP Client (Embedding, Reranker, LLM) (3h)

| Field | Value |
|-------|-------|
| **Description** | HTTP client for AIEP endpoints: embedding (batch), reranker, LLM chat. Circuit breaker wrapper. |
| **Ref** | Section 1.4 (C7 EmbedderModule, RerankerModule, LLMModule), SRS-ING-005, SRS-RET-004/005 |
| **Dependencies** | T-01 |
| **Acceptance criteria** | 1. Embedding: batch call, 3072d vectors. 2. Reranker: batch_size=32. 3. LLM: chat completions. 4. Circuit breaker (5 fails/30s → open 60s). 5. Timeout handling per service. |
| **Assignee** | Backend Dev |

### T-13: Parser Module (PDF, Word, Spreadsheet) (4h)

| Field | Value |
|-------|-------|
| **Description** | ParserBase interface, PDF parser (pypdf), Word parser (unstructured), Spreadsheet parser (pandas), parser factory |
| **Ref** | Section 1.4 (C7 ParserModule), SRS-ING-002, BR-030/031/032 |
| **Dependencies** | T-08 (MinIO client) |
| **Acceptance criteria** | 1. ParserBase interface defined. 2. PDF: extract text with page markers. 3. Word: extract text. 4. Spreadsheet: extract as JSON rows. 5. Factory returns correct parser by file type. 6. Error handling with retry. |
| **Assignee** | Backend Dev |

### T-14: Content Segmenter Module (3h)

| Field | Value |
|-------|-------|
| **Description** | Rule-based content type detection (TEXT, TABLE, CODE), boundary handling with overlap context |
| **Ref** | Section 1.4 (C7 ContentSegmenterModule), SRS-ING-003, project brief Section 7 |
| **Dependencies** | T-13 |
| **Acceptance criteria** | 1. Detect HTML table tags → TABLE. 2. Detect code patterns → CODE. 3. Default → TEXT. 4. Boundary overlap (1-2 sentences context). 5. Output: [{content, content_type, source_location, context_before, context_after}]. |
| **Assignee** | Backend Dev |

### T-15: Chunker Module (Text, Table, Code) (4h)

| Field | Value |
|-------|-------|
| **Description** | ChunkerBase, recursive semantic (TEXT), row group (TABLE), AST semantic (CODE), adaptive (MIXED) |
| **Ref** | Section 1.4 (C7 ChunkerModule), SRS-ING-004 |
| **Dependencies** | T-14 |
| **Acceptance criteria** | 1. TEXT: recursive split 512 tokens, 50 overlap. 2. TABLE: row groups of 20, header included. 3. CODE: AST function-level split. 4. MIXED: adaptive detection. 5. Factory routes by content_type. |
| **Assignee** | Backend Dev |

### T-16: Embedder Module (3h)

| Field | Value |
|-------|-------|
| **Description** | Multi-model embedding: TEXT→jina, TABLE→cohere, CODE→voyage. Batch processing. |
| **Ref** | Section 1.4 (C7 EmbedderModule), SRS-ING-005 |
| **Dependencies** | T-12 (AIEP client) |
| **Acceptance criteria** | 1. Route to correct model by content_type. 2. Batch embedding (batch_size=100). 3. Output: 3072d vectors. 4. Table prefix applied. |
| **Assignee** | Backend Dev |

### T-17: Indexer Module (Milvus + Elasticsearch) (4h)

| Field | Value |
|-------|-------|
| **Description** | Milvus client (3 collections), ES client (3 indices), indexer module writes to both |
| **Ref** | Section 1.4 (C7 IndexerModule), SRS-ING-006, Section 5.2 |
| **Dependencies** | T-16 |
| **Acceptance criteria** | 1. Milvus: insert vectors to kb_text/kb_table/kb_code collections. 2. ES: index documents to kb_text_keyword/kb_table_keyword/kb_code_keyword. 3. Permission fields stored. 4. is_active field stored. |
| **Assignee** | Backend Dev |

### T-18: Ingestion Worker Orchestration (4h)

| Field | Value |
|-------|-------|
| **Description** | Celery task: consume queue → pre-check → Parser → Segmenter → Chunker → Embedder → Indexer → update status |
| **Ref** | Section 2 Flow 2.5, Section 1.4 (C5) |
| **Dependencies** | T-11, T-13, T-14, T-15, T-16, T-17 |
| **Acceptance criteria** | 1. Pre-check is_active/cancelled before processing. 2. Sequential step execution. 3. current_step updated per step. 4. Retry 3x per step. 5. PARTIAL_FAILED for partial chunk failures. 6. DLQ push after 3 total retries. 7. Inter-step is_active check. |
| **Assignee** | Backend Dev |

### T-19: Document Retry & Cancel (2h)

| Field | Value |
|-------|-------|
| **Description** | Retry failed/partial_failed documents (resume from failed step/chunks). Cancel before worker pickup. |
| **Ref** | Section 4.3 (retry, cancel endpoints), SRS-DOC-007, EC-012 |
| **Dependencies** | T-18 |
| **Acceptance criteria** | 1. Retry FAILED: resume from error_step. 2. Retry PARTIAL_FAILED: only failed chunks. 3. Cancel: set status=CANCELLED, worker skips. |
| **Assignee** | Backend Dev |

## Phase 4: Retrieval Pipeline (Week 7-8)

### T-20: Searcher Module (Hybrid Search) (4h)

| Field | Value |
|-------|-------|
| **Description** | Milvus vector search, ES fulltext search, RRF fusion, deduplication, permission filter |
| **Ref** | Section 1.4 (C7 SearcherModule), SRS-RET-003 |
| **Dependencies** | T-17 (Milvus/ES clients) |
| **Acceptance criteria** | 1. Vector search: COSINE, top_k=20/collection, score_threshold=0.5. 2. Fulltext search: top_k=20/index. 3. RRF fusion (k=60, weights 0.6/0.4). 4. Dedup by content_hash (0.95 threshold). 5. Permission filter enforced. 6. Graceful degradation (ES down → vector only, Milvus down → fulltext only). |
| **Assignee** | Backend Dev |

### T-21: Reranker Module (2h)

| Field | Value |
|-------|-------|
| **Description** | AIEP reranker client, batch processing, score threshold filtering, skip-on-failure |
| **Ref** | Section 1.4 (C7 RerankerModule), SRS-RET-004 |
| **Dependencies** | T-12 (AIEP client) |
| **Acceptance criteria** | 1. Rerank top-100 results. 2. Return top_k=10 above threshold 0.3. 3. Skip gracefully if AIEP down. |
| **Assignee** | Backend Dev |

### T-22: LLM Generation Module (2h)

| Field | Value |
|-------|-------|
| **Description** | AIEP LLM client for answer generation from context chunks + query |
| **Ref** | Section 1.4 (C7 LLMModule), SRS-RET-005 |
| **Dependencies** | T-12 (AIEP client) |
| **Acceptance criteria** | 1. Generate answer from top-k chunks + query. 2. Temperature configurable. 3. Language auto-detect (default Vietnamese). 4. Timeout 30s. 5. Fallback: return chunks without answer if LLM fails. |
| **Assignee** | Backend Dev |

### T-23: Retrieval Worker Orchestration (3h)

| Field | Value |
|-------|-------|
| **Description** | Celery task: consume queue → Query Processor → Embedder → Searcher → Reranker → LLM → store result |
| **Ref** | Section 2 Flow 2.6, Section 1.4 (C6) |
| **Dependencies** | T-11, T-16, T-20, T-21, T-22 |
| **Acceptance criteria** | 1. Permission check at start. 2. Sequential step execution. 3. Graceful degradation at each step. 4. Full latency tracking per step. 5. Query log written. |
| **Assignee** | Backend Dev |

### T-24: Sync & Async Query Endpoints (3h)

| Field | Value |
|-------|-------|
| **Description** | POST /query (sync), POST /query/async, GET /jobs/{id} |
| **Ref** | Section 2 Flow 2.6/2.12, Section 4.4 (Query APIs) |
| **Dependencies** | T-23 |
| **Acceptance criteria** | 1. Sync: blocking, returns result in response. 2. Async: returns job_id, poll for result. 3. Permission check before both. 4. Proper error responses (403, 503). |
| **Assignee** | Backend Dev |

## Phase 5: Admin & Governance (Week 8-9)

### T-25: Admin User Management (3h)

| Field | Value |
|-------|-------|
| **Description** | List users, create user, update role, deactivate user with offboarding wizard |
| **Ref** | Section 2 Flow 2.10, Section 4.7 (Admin APIs), SRS-ADMIN-001 |
| **Dependencies** | T-03 |
| **Acceptance criteria** | 1. List users with filters. 2. Create user. 3. Change role. 4. Offboarding: resolve all owned KBs (transfer/archive/delete). 5. Revoke shared access. 6. Deactivate. |
| **Assignee** | Backend Dev |

### T-26: DLQ Management (2h)

| Field | Value |
|-------|-------|
| **Description** | DLQ list, detail, retry, delete endpoints |
| **Ref** | Section 2 Flow 2.13, Section 4.7 (DLQ APIs), SRS-ADMIN-003 |
| **Dependencies** | T-18 (ingestion worker) |
| **Acceptance criteria** | 1. List DLQ items with filters. 2. View error detail. 3. Retry pushes back to queue. 4. Delete removes permanently. |
| **Assignee** | Backend Dev |

### T-27: Admin Dashboard Metrics (3h)

| Field | Value |
|-------|-------|
| **Description** | Aggregate metrics endpoint: user counts, KB counts, document stats, storage usage, ingestion health, query metrics |
| **Ref** | Section 4.7 (dashboard/metrics API), UX Design Section 1 UF-012 |
| **Dependencies** | T-04, T-08 |
| **Acceptance criteria** | 1. All metrics from API contract returned. 2. Alerts generated for storage>80%, DLQ>0, circuit breaker open. |
| **Assignee** | Backend Dev |

### T-28: Quota Management (2h)

| Field | Value |
|-------|-------|
| **Description** | GET/PUT quota endpoints, quota enforcement in upload and KB creation |
| **Ref** | Section 4.7 (Quota APIs), SRS-ADMIN-002 |
| **Dependencies** | T-04, T-08 |
| **Acceptance criteria** | 1. View current quotas. 2. Update quotas (admin). 3. Enforcement at upload (storage) and KB creation (count). |
| **Assignee** | Backend Dev |

### T-29: Scheduler Jobs (3h)

| Field | Value |
|-------|-------|
| **Description** | Celery beat: auto-purge (30d), query log rotation (90d), dormant account check (90d), audit archive (365d) |
| **Ref** | Section 2 Flow 2.11, Section 1.4 (C8), Section 5.2 retention policies |
| **Dependencies** | T-11, T-08 |
| **Acceptance criteria** | 1. Purge: delete MinIO + Milvus + ES + PG for expired documents. 2. Query log: rotate/delete > 90 days. 3. Dormant: flag accounts > 90 days no login. 4. Audit: flag > 365 days for archival. |
| **Assignee** | Backend Dev |

## Phase 6: Frontend (Week 8-10)

### T-30: Frontend Setup & Layout (4h)

| Field | Value |
|-------|-------|
| **Description** | React 18 + TypeScript + Tailwind + shadcn/ui setup. App layout, sidebar navigation, routing, auth context |
| **Ref** | UX Design Section 4 (Navigation), Section 5 (Design System), Section 3.3 (React) |
| **Dependencies** | T-03 (auth endpoints) |
| **Acceptance criteria** | 1. Project builds. 2. Sidebar navigation works (User/Admin). 3. Auth flow (SSO redirect, JWT storage). 4. Protected routes. |
| **Assignee** | Frontend Dev |

### T-31: Dashboard & KB List Pages (3h)

| Field | Value |
|-------|-------|
| **Description** | User dashboard, KB list (grid/table), KB card component, create KB modal |
| **Ref** | UX Design S-02, S-04, C-01, UF-002 |
| **Dependencies** | T-30, T-04 (KB APIs) |
| **Acceptance criteria** | 1. Dashboard shows KB overview. 2. KB list with filter (owned/shared/all). 3. Create KB modal with preset selection. 4. KB cards with metadata. |
| **Assignee** | Frontend Dev |

### T-32: KB Detail — Document Tab (4h)

| Field | Value |
|-------|-------|
| **Description** | KB detail page, document table, upload zone (drag & drop), status badges, conflict dialog, trash tab |
| **Ref** | UX Design S-06, S-10, C-02, C-05, C-06, C-09, UF-003/004/005 |
| **Dependencies** | T-31, T-08 (upload API) |
| **Acceptance criteria** | 1. Document table with sort/filter. 2. Drag & drop upload. 3. Upload progress bars. 4. Conflict resolution dialog. 5. Status badges (all states). 6. Trash tab with restore. 7. Polling for PROCESSING status (3s interval). |
| **Assignee** | Frontend Dev |

### T-33: KB Detail — Pipeline Config Tab (4h)

| Field | Value |
|-------|-------|
| **Description** | Pipeline config panel: preset cards, ingestion config (sliders, dropdowns), retrieval config, save/reset |
| **Ref** | UX Design S-07, C-03 (Pipeline Config Panel), UF-006 |
| **Dependencies** | T-31, T-05 (pipeline APIs) |
| **Acceptance criteria** | 1. 4 preset cards selectable. 2. Ingestion: chunking sliders, embedding model display. 3. Retrieval: search mode radio, weight sliders, reranker toggle, LLM config. 4. Real-time validation. 5. Auto-adjust vector+text weights to sum 1.0. 6. Save/reset buttons. 7. Unsaved changes warning. |
| **Assignee** | Frontend Dev |

### T-34: KB Detail — Query Tab (3h)

| Field | Value |
|-------|-------|
| **Description** | Query input, answer display (markdown), sources list, metadata bar, loading states |
| **Ref** | UX Design S-08, C-04, UF-007 |
| **Dependencies** | T-31, T-24 (query API) |
| **Acceptance criteria** | 1. Query input with character counter. 2. Loading skeleton. 3. Answer rendered as markdown. 4. Sources with scores and expand. 5. Metadata bar (latency, mode, reranker). 6. Empty/error states. 7. Degraded mode indicator. |
| **Assignee** | Frontend Dev |

### T-35: KB Detail — Sharing Tab (2h)

| Field | Value |
|-------|-------|
| **Description** | Visibility radio, user search, access list, share/revoke |
| **Ref** | UX Design S-09, UF-008 |
| **Dependencies** | T-31, T-06 (permission APIs) |
| **Acceptance criteria** | 1. Visibility toggle (private/public/custom). 2. User search for custom sharing. 3. Add/remove users. 4. Save changes. |
| **Assignee** | Frontend Dev |

### T-36: Admin Pages (Users, Audit, DLQ, Dashboard) (4h)

| Field | Value |
|-------|-------|
| **Description** | Admin dashboard metrics, user management table, audit log viewer, DLQ management |
| **Ref** | UX Design S-03, S-12, S-13, S-14, UF-009/010/011/012 |
| **Dependencies** | T-30, T-25, T-26, T-27 (admin APIs) |
| **Acceptance criteria** | 1. Dashboard: metric cards, alerts. 2. Users: list, create, role change, offboarding wizard. 3. Audit: table with filters, detail modal. 4. DLQ: list, retry, delete. 5. Polling for dashboard metrics (30s). |
| **Assignee** | Frontend Dev |

## Phase 7: Integration & Testing (Week 9-10)

### T-37: Integration Testing (4h)

| Field | Value |
|-------|-------|
| **Description** | End-to-end tests: upload → ingestion → query. Permission tests. Error handling tests. |
| **Dependencies** | T-18, T-24 |
| **Acceptance criteria** | 1. Upload PDF → ingestion completes → query returns answer. 2. Permission denied for unauthorized query. 3. Graceful degradation when ES down. 4. Retry failed document works. |
| **Assignee** | QA |

### T-38: Performance Testing (3h)

| Field | Value |
|-------|-------|
| **Description** | Load test: upload throughput, query latency P50/P95, concurrent users |
| **Ref** | Section 6.E (Performance Constraints) |
| **Dependencies** | T-37 |
| **Acceptance criteria** | 1. Upload < 2s (< 50MB). 2. Query P50 < 5s, P95 < 10s. 3. 50 concurrent users stable. |
| **Assignee** | QA |

### T-39: Kubernetes Deployment Manifests (3h)

| Field | Value |
|-------|-------|
| **Description** | K8s manifests: deployments, services, HPA, configmaps, secrets, ingress |
| **Ref** | Section 6.G (K8s Resources) |
| **Dependencies** | T-01 (Docker) |
| **Acceptance criteria** | 1. All services deployable to K8s. 2. HPA configured for workers. 3. Health checks configured. 4. Secrets injected. |
| **Assignee** | DevOps |

### T-40: Monitoring & Alerting Setup (3h)

| Field | Value |
|-------|-------|
| **Description** | Prometheus metrics, Grafana dashboards, alerting rules |
| **Ref** | Section 3.12 (Monitoring), Section 6.G (Alerting Rules) |
| **Dependencies** | T-39 |
| **Acceptance criteria** | 1. Prometheus scrapes all services. 2. Grafana dashboard: ingestion rate, query latency, error rate, storage usage. 3. Alerts configured per Section 6.G. |
| **Assignee** | DevOps |

## Task Dependency Graph

```
T-01 ──→ T-02 ──→ T-03 ──→ T-04 ──→ T-05
  │         │        │        │        │
  │         │        │        ├──→ T-06
  │         │        │        ├──→ T-08 ──→ T-09
  │         │        │        │     │    ──→ T-10
  │         │        │        │     │
  │         │        └──→ T-25     │
  │         └──→ T-07              │
  │                                │
  ├──→ T-11 ──────────────────────┤
  │                                │
  ├──→ T-12 ──→ T-16 ──→ T-17 ──→ T-18 ──→ T-19
  │              │                  │
  │              └──→ T-20 ──→ T-23 ──→ T-24
  │                                │
  ├──→ T-13 ──→ T-14 ──→ T-15 ──→ T-18
  │
  ├──→ T-12 ──→ T-21 ──→ T-23
  │         ──→ T-22 ──→ T-23
  │
  ├──→ T-30 ──→ T-31 ──→ T-32, T-33, T-34, T-35
  │         ──→ T-36
  │
  ├──→ T-39 ──→ T-40
  │
  └──→ T-26, T-27, T-28, T-29 (depend on earlier tasks as noted)

CRITICAL PATH: T-01 → T-02 → T-04 → T-08 → T-13 → T-14 → T-15 → T-18 → T-20 → T-23 → T-24 → T-37
```

## Effort Summary

| Phase | Tasks | Total Hours |
|-------|-------|-------------|
| Phase 1: Foundation | T-01 to T-07 | 23h |
| Phase 2: Document & Upload | T-08 to T-11 | 12h |
| Phase 3: Ingestion Pipeline | T-12 to T-19 | 27h |
| Phase 4: Retrieval Pipeline | T-20 to T-24 | 14h |
| Phase 5: Admin & Governance | T-25 to T-29 | 13h |
| Phase 6: Frontend | T-30 to T-36 | 24h |
| Phase 7: Integration & Testing | T-37 to T-40 | 13h |
| **TOTAL** | **40 tasks** | **126h** |

---

## Gate Checklist: G2B — Architecture Approved

- [x] Moi user flow tu UX co sequence diagram tuong ung (Flow 2.1-2.13)
- [x] Moi component co: responsibility, dependencies, interfaces, scaling (Section 1.4)
- [x] Moi tech choice co: comparison table, rationale, overkill check, scale check (Section 3)
- [x] Design rules cover: naming, errors, API format, DB rules, security, performance (Section 6)
- [x] Module-specific constraints defined cho moi module (Section 6.F)
- [x] API contracts consistent voi sequence diagrams (Section 4)
- [x] Database schema supports tat ca data trong sequences (Section 5)
- [x] Task breakdown covers tat ca components (Section 7)
- [x] KHONG co placeholder "TBD"
- [x] Folder structure defined cu the (Section 6.A)

---

*Document Version: 1.0*
*Generated from: 01_prd.md v1.2, 02_srs.md v1.2, 02a_ux_design.md v1.0, architecture.md v4.1.0, 00-project-brief-v2.md*
