# PRD — RAG Service QuickWin

**Version:** 1.2
**Date:** 2025-03-03
**Author:** Product Strategist Agent
**Input:** `00-project-brief-v2.md`
**Status:** Draft — Pending Human Review

---

## Table of Contents

- [Phase 1 — Product Owner Mindset](#phase-1--product-owner-mindset)
  - [Section 1: Problem Statement](#section-1-problem-statement)
  - [Section 2: Target Users & Personas](#section-2-target-users--personas)
  - [Section 3: Success Metrics](#section-3-success-metrics)
  - [Section 4: Scope & Priorities](#section-4-scope--priorities)
  - [Section 5: Risks & Dependencies](#section-5-risks--dependencies)
- [Phase 2 — Business Context & Traceability](#phase-2--business-context--traceability)
  - [Section 6: Requirements Traceability](#section-6-requirements-traceability)
  - [Section 7: Business Rules & Logic](#section-7-business-rules--logic)
  - [Section 8: Data Model Overview](#section-8-data-model-overview)
  - [Section 9: Edge Cases & Exception Handling](#section-9-edge-cases--exception-handling)
  - [Section 10: Non-Functional Requirements Summary](#section-10-non-functional-requirements-summary)
- [Open Questions](#open-questions)

---

# Phase 1 — Product Owner Mindset

> Trả lời: WHY, WHAT, FOR WHOM, HOW MUCH

---

## Section 1: Problem Statement

### 1.1 Vấn đề cụ thể

Knowledge workers trong doanh nghiệp (data analysts, technical PMs, AI-savvy business users) hiểu concept RAG (chunking, embedding, search) nhưng **không thể tự triển khai** vì rào cản kỹ thuật: cần viết code, dựng infrastructure, config vector database, build pipeline xử lý dữ liệu phức tạp. Kết quả là **phụ thuộc hoàn toàn vào team kỹ thuật**, mỗi use case mất hàng tuần đến hàng tháng để triển khai.

### 1.2 Impact nếu không giải quyết

| Impact | Mô tả |
|---|---|
| **Thời gian triển khai** | Mỗi RAG use case mất 2–6 tuần, cần developer involvement toàn trình |
| **Bottleneck kỹ thuật** | Team kỹ thuật bị quá tải, không scale được khi số lượng phòng ban/use case tăng |
| **Tri thức phân tán** | Tài liệu nội bộ nằm rải rác, nhân viên mất thời gian tìm kiếm thủ công |
| **Lãng phí AI investment** | Doanh nghiệp đã có data + đã đầu tư AI platform (AIEP) nhưng chưa tận dụng được cho nghiệp vụ |

### 1.3 Tại sao giải quyết BÂY GIỜ

- AI Endpoint Platform (AIEP) đã sẵn sàng, cung cấp LLM/embedding/reranker — chỉ thiếu lớp **orchestration & self-service** trên cùng.
- Nhu cầu RAG đang tăng nhanh từ nhiều phòng ban, team kỹ thuật không thể đáp ứng từng request riêng lẻ.
- Đối thủ cạnh tranh nội bộ (manual search, Confluence, shared drives) đang tạo trải nghiệm kém và duplicate effort.

---

## Section 2: Target Users & Personas

### Persona 1: Admin (System Administrator) — SECONDARY

| Attribute | Detail |
|---|---|
| **Role** | Quản trị viên hệ thống |
| **Goals** | Quản lý tenant/user, đảm bảo governance & compliance, giám sát system health |
| **Pain points** | Thiếu visibility vào usage, khó enforce data policies, user onboarding/offboarding thủ công |
| **Current workaround** | Quản lý qua spreadsheet, manual provisioning, không có audit trail tập trung |
| **Key tasks** | Quản lý tenant & user, phân quyền role, review DLQ, quản lý quota, xử lý onboarding/offboarding, review audit logs, giám sát usage dashboard, enforce data retention & classification policies |

### Persona 2: User (Knowledge Worker) — PRIMARY

| Attribute | Detail |
|---|---|
| **Role** | Data analysts, technical PMs, AI-savvy business users |
| **Goals** | Tự xây dựng và vận hành RAG pipeline cho phòng ban/dự án mà không cần viết code. Truy vấn KB của người khác để tìm câu trả lời nhanh. |
| **Pain points** | Hiểu concept RAG nhưng không thể tự triển khai. Phải mở ticket cho team kỹ thuật, đợi hàng tuần. Không thể tự điều chỉnh khi config không phù hợp. |
| **Current workaround** | Gửi request cho dev team, đợi build custom pipeline, không thể tự iterate |
| **Key tasks** | Tạo KB, upload/quản lý tài liệu, cấu hình pipeline (với smart defaults), share KB, truy vấn KB, retry document lỗi |

**Primary persona khi có xung đột requirements:** User (Knowledge Worker) — vì đây là người tạo ra giá trị trực tiếp trên platform.

### User Journey Overview (High-level)

```
[User] → Tạo KB → Upload documents → (Auto) Ingestion pipeline chạy
                                           → Cấu hình pipeline (optional, có smart defaults)
                                           → Share KB cho colleagues
[Shared User] → Thấy KB được share → Query → Nhận answer từ LLM
[Admin] → Monitor system → Manage users → Review audit logs → Enforce policies
```

---

## Section 3: Success Metrics

### 3.1 Primary Metrics (North Star)

| ID | Metric | Baseline | Target | Timeframe | Cách đo |
|---|---|---|---|---|---|
| PM-001 | Thời gian triển khai 1 RAG use case (từ upload đến query) | 2–6 tuần (cần dev) | < 1 giờ (self-service) | Week 10 | Đo từ lúc user tạo KB đến lúc query thành công đầu tiên |
| PM-002 | % knowledge workers tự build pipeline không cần dev support | 0% | 100% | Week 10 | Survey + tracking user actions (không có dev intervention) |

### 3.2 Secondary Metrics (Health Indicators)

| ID | Metric | Baseline | Target | Timeframe | Cách đo |
|---|---|---|---|---|---|
| SM-001 | Số loại document được hỗ trợ | 0 | 6+ (PDF, Excel, Word, Image, Audio, HTML, Code) | Week 6 | Feature checklist |
| SM-002 | Ingestion error rate (sau retry) | N/A | < 2% | Week 6 | Failed documents / total documents uploaded |
| SM-003 | Query P95 latency (end-to-end) | N/A | < 10s | Week 8 | P95 latency từ query submit đến answer returned |
| SM-004 | Audit log coverage | 0% | 100% critical actions | Week 4 | Critical actions logged / total critical actions defined |
| SM-005 | Admin có visibility vào system usage | Không có | Dashboard real-time | Week 10 | Dashboard deployed + metrics flowing |

### 3.3 Guardrail Metrics (KHÔNG ĐƯỢC giảm)

| ID | Metric | Threshold | Cách đo |
|---|---|---|---|
| GM-001 | System availability | >= 99.5% uptime | Uptime monitoring |
| GM-002 | Data security — không có unauthorized access | 0 incidents | Security audit logs + penetration test |
| GM-003 | Document integrity — không mất data sau upload | 0 data loss incidents | Checksum verification MinIO vs source |
| GM-004 | User offboarding completeness | 100% data & permissions xử lý | Audit trail verification |

---

## Section 4: Scope & Priorities

### 4.1 MVP (P0) — Ship đợt 1

| ID | Feature | Justification |
|---|---|---|
| MVP-001 | **Authentication & RBAC** (Admin / User) | Nền tảng bảo mật, không thể vận hành platform multi-user mà không có auth |
| MVP-002 | **Knowledge Base CRUD** | Core entity — mọi feature khác đều xoay quanh KB |
| MVP-003 | **Document Upload & Management** (conflict handling, soft delete, restore) | Không có document → không có data để RAG |
| MVP-004 | **Ingestion Pipeline** (Parser → Content Segmenter → Chunker → Embedder → Indexer) | Chuyển raw documents thành searchable data — không có bước này thì search không hoạt động |
| MVP-005 | **Multi-type Document Processing** (PDF, Excel, Word ở MVP; Image, Audio, HTML, Code ở V2) | Cover 80% use cases phổ biến nhất |
| MVP-006 | **Hybrid Search + Reranking** (Vector + Fulltext + RRF + Reranker) | Core retrieval quality — lý do chính users chọn platform này |
| MVP-007 | **LLM Answer Generation** | Trải nghiệm cuối cùng — user cần answer, không chỉ chunks |
| MVP-008 | **KB Sharing & Permissions** (KB-level: public/private/custom) | Cho phép collaboration — KB chỉ có giá trị khi người khác cũng access được |
| MVP-009 | **Pipeline Configuration UI** (smart defaults + advanced options) | Differentiation chính — "No-Code" promise |
| MVP-010 | **Error Handling & Retry** (auto retry 3x, manual retry từ UI, DLQ) | Đảm bảo reliability — documents fail không được "mất im lặng" |
| MVP-011 | **Audit Logging** | Governance requirement — compliance không thể thiếu |
| MVP-012 | **Quota & Rate Limiting** | Bảo vệ shared resources, ngăn abuse |

### 4.2 V2 (P1) — Ship đợt 2

| ID | Feature |
|---|---|
| V2-001 | Extended document types: Image (OCR/VLM), Audio (Whisper), HTML, Code |
| V2-002 | Content Segmenter improvements (ML-enhanced detection) |
| V2-003 | Query expansion & query rewrite (LLM-powered) |
| V2-004 | Admin monitoring dashboard (usage metrics, ingestion health, query metrics) |
| V2-005 | User onboarding/offboarding flows (SSO integration, ownership transfer) |
| V2-006 | Data export & portability (KB export as ZIP) |
| V2-007 | Data lifecycle management (archive, retention policies, auto-purge) |
| V2-008 | Data classification labels (PUBLIC, INTERNAL, CONFIDENTIAL) |

### 4.3 Out of Scope

| ID | Item | Lý do |
|---|---|---|
| OOS-001 | Document versioning | Simplicity — user dùng replace khi cần update |
| OOS-002 | Real-time streaming response | Phức tạp, sync + async đã đủ cho v1 |
| OOS-003 | External tool integration (CRM, ticketing) | Mở rộng scope quá lớn, để sau |
| OOS-004 | Conversation memory / multi-turn chat | Mỗi query độc lập, conversation context phức tạp |
| OOS-005 | RAG Evaluation Module | Designed for extensibility — core service log metadata đầy đủ, evaluation module build riêng sau |
| OOS-006 | Cross-KB search (query across multiple KBs) | Complexity cao, mỗi KB có pipeline config riêng. Future plan. |

---

## Section 5: Risks & Dependencies

### 5.1 Risks

| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| R-001 | **AIEP downtime** ảnh hưởng embedding, reranking, LLM generation | High — toàn bộ ingestion & retrieval bị block | Medium | Circuit breaker + graceful degradation (skip reranker, fallback search mode). Cache embeddings đã compute. |
| R-002 | **Milvus performance** dưới high-load ingestion (batch embedding + indexing) | Medium — ingestion chậm, user phải chờ lâu | Medium | Auto-scale workers (HPA max 20), batch processing, queue-based throttling per tenant |
| R-003 | **Mixed content detection** accuracy thấp → chunking sai strategy → retrieval quality kém | High — ảnh hưởng trực tiếp answer quality | Medium | Phase 1 dùng rule-based (deterministic, testable). Bổ sung ML-enhanced ở V2. Fallback = treat as text. |
| R-004 | **[FUTURE] Multi-tenant data isolation** bị breach | Critical — security incident | Low | Tenant ID filter bắt buộc ở mọi query layer (PostgreSQL, Milvus, Elasticsearch). Automated security testing. ⚠️ Không thuộc scope POC — sẽ triển khai khi enable multi-tenant. |
| R-005 | **10-week timeline** không đủ cho full MVP | Medium — phải cut scope | Medium | Strict MVP scope, daily priority review, parallel development tracks (ingestion vs retrieval) |
| R-006 | **Knowledge worker adoption** — users không quen RAG concepts dù đã training | Medium — low usage | Medium | Smart defaults cho mọi config, tooltips & documentation, onboarding tutorial |

### 5.2 Dependencies

| ID | Dependency | Owner | Required by |
|---|---|---|---|
| D-001 | **AI Endpoint Platform (AIEP)** — LLM, embedding, reranker APIs available & stable | AI Platform Team | Week 3 (ingestion pipeline start) |
| D-002 | **Kubernetes cluster** provisioned & configured | Infrastructure Team | Week 1 (deployment) |
| D-003 | **SSO/Authentication system** integration endpoint available | Identity Team | Week 1 (auth setup) |
| D-004 | **MinIO, PostgreSQL, Milvus, Elasticsearch, Redis** instances provisioned | Infrastructure Team | Week 1 (foundation) |

### 5.3 Assumptions

| ID | Assumption | Impact nếu sai |
|---|---|---|
| A-001 | AIEP đã support các models cần thiết (jinaai-v3, embed-multilingual-v3.0, voyage_code, BGE Reranker v2 M3, GPT-4) | Phải switch models hoặc self-host → delay 2-4 tuần |
| A-002 | Knowledge workers đã được training cơ bản về RAG concepts | Cần thêm training/documentation → delay adoption |
| A-003 | Milvus 2.3+ có thể handle multi-collection setup với partition key per KB | Phải redesign indexing strategy |
| A-004 | Tối đa 50 KBs per tenant, 10,000 documents per KB là đủ cho phase 1 | Cần capacity planning lại + potential re-architecture |

---

# Phase 2 — Business Context & Traceability

> Phần này cung cấp **business context**, **business rules**, và **edge cases** cho team phát triển.
> Chi tiết kỹ thuật (functional specs, API design, data model, NFRs) xem **SRS** ([02_srs.md](02_srs.md)).

---

## Section 6: Requirements Traceability

> Mapping giữa PRD features (Section 4) và SRS requirements.
> Mỗi requirement được định nghĩa chi tiết trong SRS — PRD chỉ giữ traceability.

### 6.1 MVP (P0) → SRS Mapping

| PRD Feature ID | Feature | SRS Requirements | Notes |
|---|---|---|---|
| MVP-001 | Authentication & RBAC | SRS-AUTH-001, SRS-AUTH-002 | Permission matrix chi tiết trong SRS |
| MVP-002 | Knowledge Base CRUD | SRS-KB-001→005 | Bao gồm create, update, delete, restore, list |
| MVP-003 | Document Upload & Management | SRS-DOC-001→007 | Upload, conflict resolve, list, delete, trash, restore, retry |
| MVP-004 | Ingestion Pipeline | SRS-ING-001→006 | Processing steps, parser, segmenter, chunker, embedder, indexer |
| MVP-005 | Multi-type Document Processing | SRS-ING-002 | Parser specs per file type |
| MVP-006 | Hybrid Search + Reranking | SRS-RET-001, SRS-RET-003, SRS-RET-004 | Search flow, RRF fusion, reranker specs |
| MVP-007 | LLM Answer Generation | SRS-RET-005 | Model config, response format |
| MVP-008 | KB Sharing & Permissions | SRS-PERM-001→003 | Visibility levels, share, document-level permission |
| MVP-009 | Pipeline Configuration UI | SRS-CFG-001→002 | Ingestion + retrieval config parameters |
| MVP-010 | Error Handling & Retry | SRS-ING-001 (failure handling), SRS-ADMIN-003 (DLQ) | Retry policy, DLQ management |
| MVP-011 | Audit Logging | SRS-AUDIT-001→003 | Schema, tracked actions, query logging |
| MVP-012 | Quota & Rate Limiting | SRS-ADMIN-002 | Per-resource quotas, enforcement |

### 6.2 V2 (P1) → SRS Mapping

| PRD Feature ID | Feature | SRS References | Status |
|---|---|---|---|
| V2-001 | Extended document types | SRS-ING-002 (extend parser table) | SRS đã có parser specs sẵn |
| V2-002 | Content Segmenter improvements | SRS-ING-003 (add ML detection) | SRS cần bổ sung ML specs |
| V2-003 | Query expansion & rewrite | SRS-RET-001 step 2 | SRS đã mark optional |
| V2-004 | Admin monitoring dashboard | Cần bổ sung SRS | Chưa có SRS requirement |
| V2-005 | User onboarding/offboarding flows | SRS-ADMIN-001 (extend) | SRS có basic, cần mở rộng |
| V2-006 | Data export & portability | Cần bổ sung SRS | Chưa có SRS requirement |
| V2-007 | Data lifecycle management | Cần bổ sung SRS | Archive, retention, auto-purge |
| V2-008 | Data classification labels | Cần bổ sung SRS | PUBLIC, INTERNAL, CONFIDENTIAL |

### 6.3 Coverage Matrix

| SRS Section | PRD Source |
|---|---|
| SRS Section 4 (Functional Requirements) | ← Derived from PRD Section 4 (Scope) + Section 7 (Business Rules) |
| SRS Section 5 (External Interfaces) | ← SRS-unique: API design, system interfaces |
| SRS Section 6 (Data Requirements) | ← Derived from PRD Section 8 (Data Model Overview) |
| SRS Section 7 (NFRs) | ← Derived from PRD Section 10 (NFR Summary) |
| SRS Section 8 (System Constraints) | ← Derived from Project Brief Section 4 (Ràng buộc) |
| SRS Section 9 (State Diagrams) | ← Derived from PRD Section 7 (BR-020→026) |

---

## Section 7: Business Rules & Logic

> **Canonical source** cho business-level rules. SRS implements nhưng PRD defines.
> Các rules dưới đây là business policy — SRS translate thành technical specs.

### Validation Rules

| ID | Rule |
|---|---|
| BR-001 | IF file.type NOT IN [pdf, xlsx, xls, csv, docx, doc, png, jpg, jpeg, mp3, wav, html, py, js, ts, java, go, rs] THEN reject upload AND return error "Unsupported file type: {type}" |
| BR-002 | IF file.size > 200MB THEN reject upload AND return error "File exceeds maximum size limit" |
| BR-003 | IF kb.name is empty OR kb.name length > 255 chars THEN reject KB creation |
| BR-004 | IF query.text is empty OR query.text length > 10,000 chars THEN reject query |

### Authorization Rules

| ID | Rule |
|---|---|
| BR-010 | IF user.role = 'Admin' THEN allow access to user management, system config, all KB read-only view (⚠️ POC: no tenant management; future: tenant management khi enable multi-tenant) |
| BR-011 | IF user.role = 'User' THEN allow: create KB, manage own KBs (upload/delete/config), query KBs with access, share own KBs |
| BR-012 | IF user != kb.owner AND action IN [upload, delete, config_pipeline, share, change_visibility] THEN deny AND return 403 |
| BR-013 | IF kb.visibility = 'public' THEN all users can query ELSE IF kb.visibility = 'private' THEN only kb.owner can query ELSE IF kb.visibility = 'custom' THEN only users in kb_access can query (⚠️ POC: no tenant scope; future: scope within tenant khi enable multi-tenant) |
| BR-014 | IF document.permission_type = 'public' THEN inherit KB permission ELSE IF 'private' THEN only document.uploaded_by can search ELSE IF 'custom' THEN only specified users/groups can search |
| BR-015 | IF user.role = 'Admin' THEN allow read-only access to ALL KBs (view metadata + query) AND log every access to private/custom KB with mandatory reason field. Admin CANNOT modify KB config, upload, or delete documents on KBs they don't own. |

### Workflow Rules (Document State Machine)

> State diagram visual xem SRS Section 9.1.

| ID | Rule |
|---|---|
| BR-020 | IF document.status = 'UPLOADED' AND ingestion job picked up THEN status → 'PROCESSING' |
| BR-021 | IF document.status = 'PROCESSING' AND all steps succeed THEN status → 'COMPLETED' |
| BR-022 | IF document.status = 'PROCESSING' AND step fails after 3 retries THEN status → 'FAILED' AND store error_step, error_message, error_timestamp |
| BR-023 | IF document.status = 'PROCESSING' AND partial chunks fail (>= 1 chunk fail, others succeed) THEN status → 'PARTIAL_FAILED' |
| BR-024 | IF document.status IN ['FAILED', 'PARTIAL_FAILED'] AND user clicks retry THEN status → 'PROCESSING' AND resume from failed step/chunks only |
| BR-025 | IF document.status = 'FAILED' AND retry_count > 3 THEN push to DLQ AND notify Admin |
| BR-026 | IF document is_active changes FALSE→TRUE (restore from trash) THEN reactivate all associated chunks AND status unchanged |

### Ingestion Pipeline Rules

> Technical specs (parser methods, chunker configs, embedder models) xem SRS Section 4.4.

> ⚠️ Các parser rules dưới đây (BR-030 → BR-036) là **system defaults**.
> Trong phiên bản hiện tại, hệ thống sử dụng các defaults này tự động
> dựa trên file type. Trong các phiên bản sau, user có thể override
> parser method qua Pipeline Configuration UI (FR-006) khi có thêm
> parser options.

| ID | Rule |
|---|---|
| BR-030 | IF file.type IN [pdf] THEN parser.method = 'pypdf' (default, extensible trong future versions) |
| BR-031 | IF file.type IN [docx, doc] THEN parser.method = 'unstructured' (default, extensible trong future versions) |
| BR-032 | IF file.type IN [xlsx, xls, csv] THEN parser.method = 'pandas' AND output_format = 'json' (default, extensible trong future versions) |
| BR-033 | IF file.type IN [png, jpg, jpeg] THEN parser.method = 'vlm' AND llm_id = configured VLM model (default, extensible trong future versions) |
| BR-034 | IF file.type IN [mp3, wav] THEN parser.method = 'whisper' (default, extensible trong future versions) |
| BR-035 | IF file.type IN [html] THEN parser.method = 'unstructured' (default, extensible trong future versions) |
| BR-036 | IF file.type IN [py, js, ts, java, go, rs] THEN parser.method = 'treesitter' AND output_format = 'ast' (default, extensible trong future versions) |
| BR-037 | IF user đã override parser.method trong pipeline config THEN sử dụng user config ELSE sử dụng default rules (BR-030 → BR-036). (Rule này chỉ có hiệu lực khi Pipeline Config UI hỗ trợ parser selection — planned for future versions) |
| BR-040 | IF segment.content_type = 'TEXT' THEN chunking.method = 'recursive_semantic' AND embedding.model = 'jinaai-v3' |
| BR-041 | IF segment.content_type = 'TABLE' THEN chunking.method = 'row_group' AND embedding.model = 'embed-multilingual-v3.0' |
| BR-042 | IF segment.content_type = 'CODE' THEN chunking.method = 'ast_semantic' AND embedding.model = 'voyage_code' |
| BR-043 | IF segment.content_type = 'MIXED' THEN chunking.method = 'adaptive' AND detect_boundaries = TRUE AND fallback = 'text' |
| BR-044 | IF content_type cannot be determined THEN treat as TEXT (fallback) |

### Search & Retrieval Rules

> Technical specs (RRF params, search flow, reranker config) xem SRS Section 4.5.

| ID | Rule |
|---|---|
| BR-050 | IF search.mode = 'hybrid' THEN execute vector search (Milvus) AND fulltext search (Elasticsearch) AND merge via RRF (default weights: vector=0.6, text=0.4) |
| BR-051 | IF Elasticsearch is down AND search.mode = 'hybrid' THEN fallback to vector-only search (Milvus) AND log warning |
| BR-052 | IF Milvus is down AND search.mode = 'hybrid' THEN fallback to fulltext-only search (Elasticsearch) AND log warning |
| BR-053 | IF reranker.enabled = TRUE AND reranker service is available THEN rerank merged results ELSE skip reranking AND return search results directly |
| BR-054 | IF search result.score < score_threshold (vector: 0.5, reranker: 0.3) THEN exclude from final results |
| BR-055 | IF Milvus.circuit_breaker = OPEN AND Elasticsearch.circuit_breaker = OPEN THEN reject ALL queries with HTTP 503 AND return message "Search service temporarily unavailable" AND trigger CRITICAL alert to system Admin |

### Notification Rules

| ID | Rule |
|---|---|
| BR-060 | IF system.storage_usage >= 80% of quota THEN alert Admin (⚠️ POC: system-wide quota; future: per-tenant quota) |
| BR-061 | IF document.status = 'FAILED' AND retry_count > 3 (DLQ) THEN notify Admin |
| BR-062 | IF circuit_breaker.state = 'OPEN' for any external dependency THEN alert system Admin |
| BR-063 | IF error_rate > 5% trong 5 phút THEN alert system Admin |

### Time-based Rules

| ID | Rule |
|---|---|
| BR-070 | IF document.deleted_at + retention_period (default 30 days) < NOW() THEN auto-purge (permanent delete from all storages) |
| BR-071 | IF query_log.created_at + 90 days < NOW() THEN auto-rotate (archive or delete) |
| BR-072 | IF user.last_login + 90 days < NOW() THEN flag account as DORMANT AND notify Admin |
| BR-073 | IF audit_log.created_at + 365 days < NOW() THEN eligible for archival (NOT delete — compliance) |

---

## Section 8: Data Model Overview

> Conceptual data model. Chi tiết tables, constraints, storage architecture xem **SRS Section 6** ([02_srs.md](02_srs.md#6-data-requirements)).

### 8.1 Core Entities & Relationships

```
User   (1) ──→ (N) KnowledgeBase     [as owner]
User   (N) ←──→ (N) KnowledgeBase    [via kb_access — shared]

KnowledgeBase (1) ──→ (N) UploadedDocument
KnowledgeBase (1) ──→ (1) IngestionPipeline   [active config]
KnowledgeBase (1) ──→ (1) RetrievalPipeline   [active config]

UploadedDocument (1) ──→ (N) Chunk
UploadedDocument (1) ──→ (1) MinIO file        [physical storage]

Chunk (1) ──→ (1) Milvus record       [vector embedding]
Chunk (1) ──→ (1) Elasticsearch record [fulltext index]

PipelineRun (N) ──→ (1) KnowledgeBase
PipelineRun (N) ──→ (N) UploadedDocument

AuditLog — standalone, immutable, references any entity
```

> ⚠️ Multi-tenant và Group management không nằm trong scope POC.
> Data model giữ đơn giản: User → KB → Document → Chunk.
> Tenant layer và Group entity sẽ được bổ sung khi mở rộng sang
> multi-tenant trong future versions.

### 8.2 Data Sensitivity

| Entity | Field | Sensitivity | Treatment |
|---|---|---|---|
| **User** | email | PII | Encrypt at rest, mask in logs |
| **User** | password_hash | Credential | bcrypt/argon2, never log, never expose |
| **Document** | content | Business-sensitive | Encrypted at rest (MinIO encryption), access-controlled |
| **AuditLog** | ip_address | PII | Retain per policy, mask in non-admin views |
| **Query** | query_text | Potentially sensitive | Log for audit/evaluation, access-controlled |
| **Chunk** | content | Business-sensitive | Access-controlled via KB + document permissions |

> **Note:** Data lifecycle, data constraints, database tables, storage architecture, external data interfaces — xem SRS Sections 5 và 6.

---

## Section 9: Edge Cases & Exception Handling

> **Canonical source** cho business-level edge cases. SRS implements nhưng PRD defines expected behavior.

### EC-001: Concurrent Upload — Same File to Same KB

- **Trigger:** 2 users upload file "report.pdf" to KB "finance" simultaneously
- **Expected behavior:** First request wins (DB insert with unique constraint on kb_id+filename). Second request receives HTTP 409 CONFLICT with options (skip/rename/replace).
- **User sees:** Second user sees conflict dialog with options

### EC-002: KB Owner Deletes KB While Ingestion In Progress

- **Trigger:** Owner deletes KB while 5 documents are still being ingested
- **Expected behavior:** KB soft-deleted. Ingestion workers check document is_active before each step. If is_active = FALSE, worker skips remaining steps, acks message, logs "skipped — document deactivated".
- **User sees:** KB moves to Trash. In-progress documents stop processing gracefully.

### EC-003: Permission Revoked During Active Query

- **Trigger:** KB owner revokes user's access while user's query is being processed by Retrieval Worker
- **Expected behavior:** Permission check happens at search-time (Milvus/ES filter). If permission was revoked after search but before LLM generation, the query completes with already-retrieved results (eventual consistency acceptable). Next query will respect new permissions.
- **User sees:** Current query may return results. Next query will return empty/different results.

### EC-004: AIEP Service Completely Unavailable

- **Trigger:** AIEP is down for all models (embedding, reranker, LLM)
- **Expected behavior:** Circuit breaker opens after 5 failures in 30s. Ingestion: documents stay in queue, status remains 'PENDING', will be retried when AIEP recovers. Retrieval: return error to user "Service temporarily unavailable, please retry later" with HTTP 503.
- **User sees:** Upload succeeds (stored in MinIO) but ingestion status stays "Processing/Pending". Query returns friendly error with retry suggestion.

### EC-005: Empty Search Results

- **Trigger:** User queries KB but no chunks match above threshold
- **Expected behavior:** If vector search returns 0 results above score_threshold AND fulltext returns 0 results → skip reranker and LLM → return empty results with message "No relevant documents found for your query."
- **User sees:** Friendly message: "No relevant documents found. Try rephrasing your query or uploading more relevant documents."

### EC-006: Document With Only Unsupported Content

- **Trigger:** User uploads a PDF that contains only images (scanned PDF) but Image parser is not yet available (MVP phase)
- **Expected behavior:** Parser extracts empty/minimal text. Content Segmenter produces 0 segments. Ingestion completes but document has 0 indexed chunks. Status = 'COMPLETED' but with warning metadata: "0 chunks indexed — document may contain unsupported content types."
- **User sees:** Document shows as "Completed" with warning icon and message explaining low/zero chunk count.

### EC-007: Partial Ingestion Failure

- **Trigger:** Document has 100 chunks. 95 embed successfully. 5 fail due to AIEP timeout.
- **Expected behavior:** System marks document status = 'PARTIAL_FAILED'. Stores list of failed chunk IDs. 95 successful chunks are searchable. User can retry and system only re-processes the 5 failed chunks.
- **User sees:** Document shows "Partial failure — 95/100 chunks processed. Click Retry to process remaining chunks."

### EC-008: Unicode & Special Characters in Filename/Content

- **Trigger:** User uploads file named "báo_cáo_tài_chính_2025_📊.pdf"
- **Expected behavior:** System normalizes filename for storage (URL-safe encoding for MinIO path). Original filename preserved in metadata. Content with Vietnamese, emoji, special chars processed correctly by parser and chunker.
- **User sees:** Original filename displayed in UI. Search works correctly for Vietnamese content.

### EC-009: Concurrent Config Change & Ingestion

- **Trigger:** KB owner changes pipeline config while 10 documents are being ingested
- **Expected behavior:** In-progress ingestion uses the config snapshot taken when job was created (config stored in queue message). New config applies only to new uploads after the change.
- **User sees:** Currently processing documents use old config. New uploads use new config. No re-processing of existing documents.

### EC-010: User Offboarded While Owning KBs

- **Trigger:** Admin deactivates a user who owns 5 KBs shared with 20 other users
- **Expected behavior:** Admin presented with 3 options: (1) Transfer ownership to another user, (2) Archive all KBs, (3) Delete all KBs. Admin must resolve all KBs before offboarding completes. All shared permissions for KBs the user was a recipient (not owner) are auto-revoked.
- **User sees:** Admin sees offboarding wizard. Shared users lose access to KBs owned by offboarded user unless ownership transferred.

### EC-011: Network Failure During File Upload to MinIO

- **Trigger:** Upload of 100MB file fails at 80% due to network issue
- **Expected behavior:** MinIO upload is atomic (multipart upload with finalization). If not finalized, partial data is cleaned up by MinIO. No metadata record created in PostgreSQL (atomic transaction: MinIO upload success → then DB insert).
- **User sees:** Upload fails with error "Upload failed — please retry." No partial document in their list.

### EC-012: Queue Message Processed After User Cancels

- **Trigger:** User uploads document, then immediately cancels before worker picks up job
- **Expected behavior:** Cancel API sets document status = 'CANCELLED' in DB. Worker picks up request_id from queue, queries DB, sees status = 'CANCELLED' → skips processing, acks message.
- **User sees:** Document shows as "Cancelled." Can re-upload if needed.

### EC-013: Concurrent Uploads Hit Quota Limit

- **Trigger:** Quota còn 50MB. User A upload file 40MB, User B upload file 30MB gần như đồng thời.
- **Expected behavior:** Quota check dùng optimistic locking: cả 2 uploads đều pass initial check (50MB available). User A commit trước → quota còn 10MB. User B commit sau → quota check lại → vượt limit → reject upload, file đã upload lên MinIO được cleanup. Sequence: validate → upload MinIO → re-check quota with lock → commit DB (hoặc rollback + cleanup MinIO).
- **User sees:** User A: upload thành công. User B: "Storage quota exceeded. Available: 10MB, required: 30MB."

> ⚠️ Trong giai đoạn POC (không có multi-tenant), quota check
> đơn giản hơn — chỉ cần check system-wide hoặc per-user.
> Edge case này sẽ quan trọng hơn khi enable multi-tenant.

---

## Section 10: Non-Functional Requirements Summary

> Bảng tóm tắt NFR targets. Chi tiết đầy đủ và breakdown xem **SRS Section 7** ([02_srs.md](02_srs.md#7-non-functional-requirements)).

| Category | Key Metrics | Target |
|---|---|---|
| **Performance** | Upload API (< 50MB) | < 2s |
| | Upload API (50–200MB) | < 5s |
| | Ingestion throughput per worker | >= 10 docs/min |
| | Query P50 latency | < 5s |
| | Query P95 latency | < 10s |
| **Scalability (POC)** | Concurrent users | 10–50 |
| | Total documents (all KBs) | 1,000–5,000 |
| | Total vector records | 50,000–100,000 |
| | Concurrent ingestion jobs | 5–10 |
| **Availability** | System uptime | >= 99.5% |
| | RTO | < 4 hours |
| | RPO (PostgreSQL) | < 1 hour |
| **Security** | Authentication | JWT via SSO (OIDC / Keycloak) |
| | Encryption at rest | PostgreSQL TDE, MinIO SSE-S3 |
| | Multi-tenant isolation | [FUTURE] tenant_id filter enforced — không thuộc scope POC |
| **Resilience** | Graceful degradation | ES/Milvus/Reranker independent fallback |
| | Retry policy | 3x ingestion, 2x retrieval |
| | DLQ | Documents fail > 3 retries |
| **Localization** | Primary language | Vietnamese |
| | Timezone | Asia/Ho_Chi_Minh (UTC+7) |

> **Chi tiết đầy đủ:** SRS Section 7 — NFR-P01→P08 (Performance), NFR-S01→S07 (Scalability), NFR-A01→A06 (Availability), NFR-SEC01→SEC08 (Security), NFR-R01→R07 (Resilience).

---

## Open Questions

| ID | Question | Impact | Decision | Rationale | Status |
|---|---|---|---|---|---|
| OQ-001 | SSO provider cụ thể? (OIDC, SAML, LDAP?) | Auth module design | **OIDC (OpenID Connect)**. Sử dụng Keycloak làm identity broker, connect với upstream provider (AD/LDAP/SAML). RAG Service chỉ implement OIDC client. | OIDC là standard phổ biến nhất, native với JWT, hầu hết enterprise IdP đều support. | CLOSED |
| OQ-002 | Có cần support bulk upload (ZIP)? | Upload middleware design | **V2, không phải MVP.** MVP focus single file upload ổn định. Design upload API sẵn cho batch (accept array of files) để sau thêm ZIP extraction layer. | Bulk upload là convenience, không phải core. Cần single upload hoạt động tốt trước. | CLOSED |
| OQ-003 | Smart defaults cho pipeline config cụ thể ra sao? Ai define initial defaults? | UX + pipeline config | **2 tầng: System defaults + Preset profiles.** Do Solution Architect team define ban đầu, iterate dựa trên usage data. Xem bảng chi tiết bên dưới. | User mới cần bắt đầu nhanh (system defaults). Power user cần presets phù hợp use case. | CLOSED |
| OQ-004 | Admin có quyền view/query tất cả KB (kể cả private)? | Permission model | **Có, read-only, mọi access được audit log.** Admin xem metadata + query tất cả KB. Admin KHÔNG thể modify config hay upload/delete. Audit log ghi reason cho mỗi admin access vào private/custom KB. | Admin cần visibility để troubleshoot và enforce governance. Audit trail đảm bảo accountability. | CLOSED |
| OQ-005 | Khi Milvus VÀ Elasticsearch đều down? | Graceful degradation boundary | **HTTP 503, không cố fallback.** Reject tất cả queries. Trigger critical alert cho Admin. Ingestion: documents vẫn upload được (MinIO + PostgreSQL) nhưng indexing fail → retry khi recover. | Không có search engine → không thể search. Fallback giả cho kết quả kém, tạo false expectation. | CLOSED |
| OQ-006 | Document types MVP: chỉ PDF, Excel, Word hay bao gồm cả HTML? | Phase 1 scope | **Chỉ PDF, Excel/CSV, Word.** HTML cùng nhóm với Image/Audio/Code → V2. Design Parser interface extensible (`ParserBase` → `parse(file) → ParsedContent`). | PDF + Excel + Word cover ~80-90% tài liệu doanh nghiệp. HTML có nhiều edge case tốn effort. | CLOSED |

### OQ-003 Chi tiết — Smart Defaults

**System defaults** (áp dụng khi user không chọn preset và không tùy chỉnh):

| Config | Default | Rationale |
|---|---|---|
| Chunking method | Auto-detect by content type | Leverage Content Segmenter |
| Chunk size | 512 tokens | Balance context richness / retrieval precision |
| Chunk overlap | 50 tokens (~10%) | Context continuity |
| Embedding model | Auto-detect by content type | TEXT→jina, TABLE→cohere, CODE→voyage |
| Search mode | Hybrid | Best retrieval quality |
| Vector weight | 0.6 | Proven effective |
| Text weight | 0.4 | Complement vector |
| Reranker | Enabled | Significant quality boost |
| Top K retrieval | 20 | Enough candidates for reranker |
| Top K final | 5 | Reasonable LLM context window |
| LLM temperature | 0.7 | Balance creativity / accuracy |

**Preset profiles** (user chọn từ UI, override system defaults):

| Profile | Use case | Key differences |
|---|---|---|
| General (default) | Hầu hết documents | System defaults |
| Technical Docs | Code, API docs, technical writing | Chunk size 768, code-aware chunking |
| Legal / Compliance | Contracts, regulations, policies | Chunk size 256, overlap 20%, temperature 0.3 |
| Customer Support | FAQ, knowledge articles | Chunk size 384, fulltext weight 0.5 |

---

*Document Version: 1.2*
*Generated from: 00-project-brief-v2.md*
*Changelog v1.1: Tách biệt PO (PRD) và BA (SRS). Loại bỏ duplicate functional requirements, data constraints, NFR details — giữ traceability matrix và reference sang SRS. Business Rules và Edge Cases giữ lại làm canonical source trong PRD.*
*Changelog v1.2: Bỏ multi-tenant/Group entity (scope POC). Đóng 6 Open Questions. Thêm BR-015, BR-037, BR-055. Parser rules → extensible defaults. Thêm OOS-006, EC-013. NFR Scalability → POC targets. Smart defaults & preset profiles. Single-KB query constraint.*
