# Project Brief — RAG Service QuickWin (v2)

> File này là đầu vào DUY NHẤT mà con người cần viết. Mọi agent trong pipeline sẽ dựa trên file này để tạo tài liệu.

---

## Thông tin cơ bản

| Field | Value |
|---|---|
| Tên dự án | RAG Service QuickWin |
| Ngày tạo | 2025-01-27 |
| Cập nhật | 2025-03-03 |
| Người tạo | Solution Architect Team |
| Loại dự án | [ ] Web App/SaaS · [ ] Mobile App · [x] AI Product · [x] LLM App · [ ] Data Platform · [ ] Khác |
| Preset sử dụng | AI Product + LLM App |

---

## 1. Vấn đề cần giải quyết

> Mô tả vấn đề bạn đang cố giải quyết. Viết từ góc nhìn người dùng.

**Vấn đề:**
Người dùng doanh nghiệp có hiểu biết cơ bản về RAG concepts (chunking, embedding, search) muốn tự xây dựng và vận hành hệ thống tìm kiếm — hỏi đáp dựa trên tài liệu nội bộ, nhưng bị chặn bởi rào cản triển khai: cần viết code, dựng infrastructure, config vector database, build pipeline xử lý dữ liệu phức tạp. Kết quả là phải phụ thuộc hoàn toàn vào team kỹ thuật, thời gian triển khai kéo dài, và không thể tự điều chỉnh khi cần.

**Ai gặp vấn đề này?**
Knowledge workers có kiến thức về xây dựng Knowledge Base và hiểu concept RAG nhưng không muốn hoặc không cần viết code để triển khai — bao gồm data analysts, technical PMs, AI-savvy business users đã được training. Đồng thời, team kỹ thuật bị quá tải khi phải build và maintain từng RAG pipeline riêng cho mỗi phòng ban / use case.

**Hậu quả nếu không giải quyết:**
- Thời gian triển khai RAG pipeline cho mỗi use case mất hàng tuần đến hàng tháng
- Team kỹ thuật trở thành bottleneck, không scale được
- Tri thức nội bộ bị phân tán, nhân viên mất thời gian tìm kiếm thủ công
- Không tận dụng được AI/LLM cho nghiệp vụ dù đã có dữ liệu sẵn

---

## 2. Giải pháp mong muốn

> Mô tả ở mức high-level — bạn muốn sản phẩm làm gì, KHÔNG cần nói HOW.

**Tầm nhìn sản phẩm (1-2 câu):**
No-Code RAG Platform cho phép knowledge workers tự xây dựng và vận hành hệ thống RAG hoàn chỉnh chỉ thông qua giao diện cấu hình trực quan — từ upload tài liệu, cấu hình pipeline xử lý, đến truy vấn hỏi đáp — mà không cần viết bất kỳ dòng code nào. Hệ thống cung cấp smart defaults để bắt đầu nhanh, đồng thời expose đầy đủ config nâng cao cho power users.

**Các tính năng chính mong muốn:**

1. **No-Code Pipeline Builder** — Xây dựng RAG pipeline (ingestion + retrieval) hoàn toàn bằng UI config, hỗ trợ tùy chỉnh chunking strategy, embedding model, search mode, reranker, LLM. Cung cấp smart defaults cho mỗi loại document để user mới có thể bắt đầu nhanh.
2. **Multi-Type Document Processing** — Hỗ trợ upload và tự động xử lý nhiều loại dữ liệu: PDF, Excel, Word, Image (OCR/VLM), Audio (Whisper), HTML, Code — với parser và chunking strategy phù hợp cho từng loại.
3. **Content Type Detection & Segmentation** — Module tự động nhận diện và tách mixed content trong document (text blocks, table blocks, code blocks, image captions...), gắn label cho từng segment trước khi đưa vào Chunker/Embedder, đảm bảo mỗi segment được xử lý bằng strategy và model phù hợp.
4. **Hybrid Search + Reranking** — Tìm kiếm kết hợp Vector Search (Milvus) + Fulltext Search (Elasticsearch) với RRF fusion, reranking bằng cross-encoder, và sinh câu trả lời bằng LLM. Hỗ trợ graceful degradation khi một search engine không khả dụng.
5. **Document Management** — Upload với conflict handling (skip/rename/replace), soft delete & restore từ Trash, quản lý trạng thái document xuyên suốt pipeline.
6. **Simplified RBAC + KB-level Permissions** — Chỉ 2 role: Admin (quản trị hệ thống) và User (mọi thao tác còn lại). Mọi user đều có thể tự tạo KB, upload tài liệu, cấu hình pipeline. Phân quyền truy cập dựa trên KB-level sharing: KB owner share KB cho user/group khác, ai có permission thì truy cập được. Document permission kế thừa từ KB (public/private/custom).
7. **Self-service Knowledge Base** — Mọi user tự tạo và quản lý KB của riêng mình, share KB cho user/group khác bằng cách cấp permission. Mỗi KB có pipeline config riêng, data isolation per user.

**Điều gì KHÔNG nằm trong scope:**
1. Không hỗ trợ document versioning (user tự quản lý version, dùng replace khi cần cập nhật)
2. Không có real-time streaming response ở phiên bản đầu (hỗ trợ sync và async query)
3. Không tích hợp trực tiếp với external tools/CRM/ticketing systems
4. Không có conversation memory / multi-turn chat (mỗi query là độc lập)

**Out of scope nhưng designed for extensibility:**
1. **RAG Evaluation Module** — Core service sẽ log đầy đủ metadata cho mỗi query (retrieved chunks, relevance scores, reranker scores, final answer, latency) để evaluation module tương lai có thể consume mà không cần modify core. Evaluation module (hệ thống tách riêng) sẽ cho phép user upload ground truth dataset (question + expected answer + relevant doc IDs), chạy metrics (retrieval recall/precision, answer faithfulness, answer relevance), và trả về report.

---

## 3. Người dùng mục tiêu

> Liệt kê các nhóm người dùng chính.

**Nhóm người dùng 1:**
- Tên: Admin (System Administrator)
- Mô tả: Quản trị viên hệ thống, quản lý user, cấu hình hệ thống tổng thể, giám sát governance
- Nhu cầu chính: Quản lý user, phân quyền role, giám sát system-wide, review DLQ (dead letter queue) cho documents fail, quản lý quota per user, xử lý user deactivation/ban, review audit logs, giám sát usage dashboard, enforce data retention và classification policies

**Nhóm người dùng 2:**
- Tên: User (Knowledge Worker)
- Mô tả: Người dùng có hiểu biết cơ bản về RAG concepts (chunking, embedding, search) nhưng không cần viết code. Bao gồm data analysts, technical PMs, AI-savvy business users. Có thể vừa là người tạo KB (owner), vừa là người truy vấn KB của người khác — tùy thuộc vào permission được cấp trên từng KB.
- Nhu cầu chính: Tự tạo KB, upload/quản lý tài liệu, cấu hình pipeline qua UI (với smart defaults và advanced options), share KB cho user/group khác. Đồng thời truy vấn các KB mình được share, nhận câu trả lời từ tài liệu, chỉ thấy KB mình có quyền truy cập. Retry document bị lỗi từ UI.

---

## 4. Ràng buộc & Bối cảnh

**Tech stack ưu tiên (nếu có):**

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

**Ràng buộc kỹ thuật:**
- Deploy trên Kubernetes (on-premise hoặc cloud)
- Kiến trúc microservices: mỗi processing service (Parser, Content Segmenter, Chunker, Embedder, Indexer, Searcher, Reranker, LLM) là stateless và scale độc lập
- Queue architecture: chỉ 2 queue (Ingestion Queue + Retrieval Queue), config đi kèm trong request, xử lý sequential trong worker (không có queue giữa các step)
- Auto-scale workers qua HPA: Ingestion Workers (min 2, max 20), Retrieval Workers (min 2, max 10)
- Data isolation per user
- LLM/Embedding gọi qua internal AI Endpoint Platform (AIEP)

**Ràng buộc business:**
- Timeline: 10 tuần (5 phases)
- Ưu tiên simplicity: No-Code First, smart defaults, auto-detect khi có thể, expose advanced config cho power users

**Hệ thống hiện có cần tích hợp:**
- AI Endpoint Platform (AIEP) — cung cấp LLM, embedding model, reranker model
- Auth nội bộ (Email/Password + OAuth2 — Google, GitHub)

---

## 5. Governance

### 5.1 Data Governance

**Data Lifecycle Management:**

| Trạng thái | Mô tả | Chuyển tiếp |
|---|---|---|
| `ACTIVE` | Document đang được sử dụng trong KB, tham gia search/retrieval | → `ARCHIVED` (manual hoặc policy) · → `SOFT_DELETED` (user xóa) |
| `ARCHIVED` | Document không tham gia search nhưng vẫn lưu trữ, có thể restore về ACTIVE | → `ACTIVE` (restore) · → `SOFT_DELETED` |
| `SOFT_DELETED` | Document nằm trong Trash, chờ purge. User có thể restore trong retention period | → `ACTIVE` (restore) · → `PURGED` (auto sau retention period) |
| `PURGED` | Xóa vĩnh viễn khỏi mọi storage (MinIO, Milvus, Elasticsearch, PostgreSQL) | Không thể phục hồi |

**Data Retention Policy:**

| Loại dữ liệu | Retention | Policy |
|---|---|---|
| Active documents | Không giới hạn | Lưu trữ cho đến khi user xóa hoặc archive |
| Soft-deleted documents (Trash) | 30 ngày (configurable) | Auto purge sau retention period. Admin có thể force purge sớm hơn |
| Query logs & metadata | 90 ngày (configurable) | Phục vụ audit trail và future evaluation module. Auto rotate sau retention period |
| Ingestion pipeline logs | 30 ngày | Structured logs phục vụ debugging. Auto rotate |
| User activity audit logs | 365 ngày (configurable) | Compliance requirement. Immutable — không cho phép xóa hay sửa |

**Data Classification & Sensitivity:**

| Level | Label | Mô tả | Quy tắc |
|---|---|---|---|
| Level 1 | `PUBLIC` | Tài liệu công khai, mọi user trong hệ thống đều truy cập được | Default cho KB có visibility = public |
| Level 2 | `INTERNAL` | Tài liệu nội bộ, chỉ user được share mới truy cập | Default cho KB có visibility = private hoặc custom |
| Level 3 | `CONFIDENTIAL` | Tài liệu nhạy cảm, yêu cầu explicit permission và audit mọi access | KB owner gắn label thủ công. Mọi access (view, search, download) đều được audit log |

- Classification label được gắn ở KB level (kế thừa xuống document) hoặc override ở document level.
- Admin có thể enforce minimum classification level hệ thống (ví dụ: bắt buộc tối thiểu `INTERNAL` cho một số nhóm KB nhạy cảm).

**Data Export & Portability:**
- KB owner có thể export toàn bộ KB: documents gốc + metadata + pipeline config → package dạng ZIP
- Export không bao gồm vector embeddings và search index (sẽ được re-generate khi import)
- Admin có thể export audit logs theo time range → CSV/JSON

**Backup & Recovery:**

| Component | Backup Strategy | RPO | RTO |
|---|---|---|---|
| PostgreSQL (metadata, config) | Daily full + WAL continuous archiving | < 1 giờ | < 2 giờ |
| MinIO (documents gốc) | Daily incremental backup + cross-site replication (nếu multi-DC) | < 24 giờ | < 4 giờ |
| Milvus (vector index) | Daily snapshot. Có thể rebuild từ documents nếu mất | Rebuild from source | < 8 giờ (rebuild) |
| Elasticsearch (fulltext index) | Daily snapshot. Có thể rebuild từ documents nếu mất | Rebuild from source | < 4 giờ (rebuild) |
| Redis (queue state) | Ephemeral — không backup. Tasks sẽ retry từ persistent state (PostgreSQL) | N/A | N/A |

### 5.2 User & Admin Governance

**Audit Logging:**

Mọi action quan trọng đều được ghi immutable audit log với format:

| Field | Mô tả |
|---|---|
| `timestamp` | Thời điểm action |
| `actor_id` | User thực hiện |
| `actor_role` | Admin / User |
| `action` | Loại action (CREATE, UPDATE, DELETE, SHARE, ACCESS, QUERY, CONFIG_CHANGE, EXPORT...) |
| `resource_type` | KB / Document / User / Pipeline Config |
| `resource_id` | ID của resource bị tác động |
| `details` | JSON chi tiết thay đổi (before/after cho UPDATE, permission granted cho SHARE...) |
| `ip_address` | IP của actor |
| `correlation_id` | Trace ID liên kết với request |

Các action bắt buộc audit:

| Category | Actions |
|---|---|
| Knowledge Base | Tạo, xóa, archive, restore, thay đổi visibility, export |
| Document | Upload, delete, restore, purge, retry failed, access/download CONFIDENTIAL docs |
| Permission | Share KB, revoke share, thay đổi permission level |
| Pipeline Config | Thay đổi chunking strategy, embedding model, search config, reranker config |
| User Management | Tạo user, deactivate user, thay đổi role, offboard user |
| Query | Truy vấn trên KB có label CONFIDENTIAL (log query text + retrieved docs) |
| System | Thay đổi retention policy, thay đổi system config, force purge |

**Usage Quota & Rate Limiting:**

| Resource | Default Quota (hệ thống/per user) | Configurable | Enforcement |
|---|---|---|---|
| Số KB tối đa | 50 | Có (Admin set) | Hard limit — block tạo mới khi đạt quota |
| Storage tổng (documents gốc) | 100 GB | Có | Soft limit ở 80% (warning) → Hard limit ở 100% (block upload) |
| Số documents per KB | 10,000 | Có | Hard limit |
| Document size tối đa | 200 MB per file | Có | Hard limit — reject upload |
| Ingestion concurrency | 10 documents đồng thời | Có | Queue-based throttling |
| Query rate limit | 60 queries/phút per user | Có | Rate limiter → HTTP 429 |
| Export | 5 exports/ngày per user | Có | Soft limit |

- Admin có dashboard xem usage hiện tại vs quota per user.
- Alert khi đạt 80% quota bất kỳ resource nào.

**User Onboarding / Offboarding:**

| Flow | Process |
|---|---|
| Onboarding | User tự đăng ký qua email/password hoặc OAuth2 (Google, GitHub). Default role = User. Có thể được add vào groups bởi Admin. Admin cũng có thể tạo user thủ công nếu cần. |
| Offboarding | Admin deactivate/ban user → User không thể login, mọi active session bị revoke. KB mà user là owner: Admin chọn 1 trong 3 option — (1) Transfer ownership sang user khác, (2) Archive toàn bộ KB, (3) Delete toàn bộ KB. KB mà user được share: permission tự động bị revoke. Audit log ghi lại toàn bộ actions. |
| Dormant account | Account không login trong 90 ngày → flag `DORMANT`. Admin nhận notification để review. Không auto-deactivate (tránh mất data). |

**Admin Monitoring Dashboard:**

Admin cần có visibility vào:

| Metric | Mô tả |
|---|---|
| Active users | Số user active trong 7 / 30 ngày |
| KB usage | Số KB, tổng documents, tổng storage hệ thống |
| Ingestion health | Số documents đang process, success rate, fail rate, DLQ size |
| Query metrics | Queries per day, P50/P95 latency, top queried KBs |
| Resource utilization | Storage usage vs quota, queue backlog, worker utilization |
| Audit highlights | Recent permission changes, CONFIDENTIAL access, config changes |

---

## 6. Error Handling & Retry Strategy

### 6.1 Ingestion Pipeline

| Aspect | Policy |
|---|---|
| Retry | Tối đa 3 lần, exponential backoff (2s → 4s → 8s) cho mỗi step (parse, segment, chunk, embed, index) |
| Failure | Sau 3 lần fail → mark document status = `FAILED` với error message chi tiết (step nào fail, error type, timestamp) |
| Manual Retry | User chọn document `FAILED` trên UI → trigger retry từ step bị lỗi (không cần chạy lại từ đầu) |
| Dead Letter Queue | Document fail liên tục (>3 retries) được đẩy vào DLQ để Admin review và xử lý thủ công |
| Partial Failure | Nếu document có 100 chunks, 95 embed thành công, 5 fail → mark document `PARTIAL_FAILED`, cho phép retry chỉ 5 chunks lỗi |

### 6.2 Retrieval Pipeline

| Aspect | Policy |
|---|---|
| Retry | Tối đa 2 lần cho external calls (embedding, reranker, LLM) |
| Timeout | Embedding: 5s, Vector Search: 3s, Fulltext Search: 3s, Reranker: 5s, LLM Generation: 30s |
| Graceful Degradation | Nếu Elasticsearch down → fallback sang chỉ dùng Milvus (vector search only). Nếu Milvus down → fallback sang Elasticsearch (fulltext only). Nếu Reranker down → skip reranking, trả kết quả search trực tiếp |
| Error Response | Trả về structured error message cho user (error code + human-readable message + suggestion), không fail im lặng |

### 6.3 Infrastructure Resilience

| Aspect | Policy |
|---|---|
| Circuit Breaker | Áp dụng cho tất cả external dependencies (AIEP, Milvus, Elasticsearch). Threshold: 5 failures trong 30s → open circuit 60s → half-open → test → close/re-open |
| Correlation ID | Mỗi request (document upload hoặc query) được gắn unique correlation ID, trace xuyên suốt mọi step trong pipeline |
| Structured Logging | Tất cả logs theo format structured (JSON), bao gồm: correlation_id, step, status, duration_ms, error_type, error_message |
| Health Checks | Mỗi service expose `/health` endpoint. Kubernetes liveness/readiness probes dựa trên health của dependencies |
| Alerting | Alert khi: circuit breaker open, DLQ size > threshold, worker queue backlog > threshold, error rate > 5% trong 5 phút |

---

## 7. Content Type Detection & Segmentation

> Module nằm giữa Parser và Chunker trong Ingestion Pipeline.

**Pipeline flow cập nhật:**
```
Document → Parser → Content Segmenter → Chunker → Embedder → Indexer
```

**Supported content types:**

| Content Type | Label | Áp dụng Chunking Strategy | Áp dụng Embedding Model |
|---|---|---|---|
| Pure Text | `TEXT` | Recursive semantic | jinaai-v3 |
| Table / Structured Data | `TABLE` | Row group | embed-multilingual-v3.0 |
| Code | `CODE` | AST semantic | voyage_code |
| Mixed (text + table) | `MIXED` | Adaptive | Theo segment sau khi tách |
| Image Caption / OCR Text | `IMAGE_TEXT` | Recursive semantic | jinaai-v3 |

**Detection approach:**
- **Phase 1 (Rule-based):** Dựa vào structural cues từ parser output — HTML tags (`<table>`, `<code>`), PDF layout analysis (bounding boxes, font patterns), file metadata. Ưu tiên rule-based vì cost thấp, latency thấp, deterministic.
- **Phase 2 (ML-enhanced, optional):** Bổ sung lightweight classifier cho edge cases mà rule-based không handle tốt (ví dụ: table được format bằng spaces/tabs thay vì HTML tags).

**Boundary handling:**
- Khi một segment nằm ở ranh giới giữa 2 loại content (ví dụ: đoạn text giải thích ngay trên một bảng), giữ overlap context: text segment bao gồm 1-2 câu cuối trước bảng, table segment bao gồm caption/header text phía trên.
- Mỗi segment output bao gồm: `content`, `content_type` label, `source_location` (page, position), `context_before`, `context_after`.

---

## 8. Đo lường thành công

> Bạn sẽ biết sản phẩm thành công khi nào?

| Metric | Hiện tại (baseline) | Mục tiêu | Thời gian |
|---|---|---|---|
| Thời gian triển khai 1 RAG use case | Hàng tuần (cần dev) | < 1 giờ (self-service qua UI) | Phase 5 (Week 10) |
| Số loại document hỗ trợ | N/A | 6+ loại (PDF, Excel, Word, Image, Audio, HTML, Code) | Phase 3 (Week 6) |
| Search relevancy (retrieval quality) | N/A | Hybrid search + reranking hoạt động ổn định | Phase 4 (Week 8) |
| Knowledge worker có thể tự build pipeline | Không thể | 100% qua UI, không cần viết code | Phase 5 (Week 10) |
| Ingestion error rate | N/A | < 2% documents fail sau retry | Phase 3 (Week 6) |
| Query P95 latency | N/A | < 10s end-to-end (search + reranking + LLM generation) | Phase 4 (Week 8) |
| Audit log coverage | N/A | 100% critical actions được log (xem danh sách Section 5.2) | Phase 2 (Week 4) |
| User offboarding completeness | N/A | 100% data & permissions được xử lý khi offboard | Phase 5 (Week 10) |
| Admin có visibility vào system usage | Không có | Dashboard với real-time metrics | Phase 5 (Week 10) |

---

## 9. Phân chia Phases (gợi ý)

> Mapping features vào 5 phases / 10 tuần.

| Phase | Tuần | Focus | Features chính |
|---|---|---|---|
| Phase 1 | Week 1–2 | Core Foundation | Auth/RBAC, KB CRUD, Document upload/management, PostgreSQL + MinIO setup, Audit logging infrastructure, Quota framework |
| Phase 2 | Week 3–4 | Ingestion Pipeline | Parser (PDF, Word, Excel), Content Segmenter (rule-based), Chunker, Embedder (single model trước), Indexer (Milvus + ES), Celery workers, Error handling + retry, Data classification labels |
| Phase 3 | Week 5–6 | Extended Ingestion | Thêm document types (Image/OCR, Audio/Whisper, HTML, Code), Multi-model embedding, Content Segmenter improvements, Data lifecycle management (archive, retention, auto-purge) |
| Phase 4 | Week 7–8 | Retrieval Pipeline | Hybrid search (Vector + Fulltext), RRF fusion, Reranker, LLM generation, Query expansion/rewrite (optional), Graceful degradation, Query audit logging cho CONFIDENTIAL KBs |
| Phase 5 | Week 9–10 | Integration & Polish | No-Code Pipeline Builder UI, KB sharing/permissions, Smart defaults, Query logging (cho future evaluation module), Admin monitoring dashboard, User onboarding/offboarding flows, Data export/portability, End-to-end testing, Performance tuning |

---

## 10. Thông tin bổ sung cho AI/ML

> Chỉ điền nếu dự án có yếu tố AI/ML.

**Bài toán AI:**
RAG / QA — Retrieval-Augmented Generation: tìm kiếm tài liệu liên quan và sinh câu trả lời dựa trên context

**Dữ liệu hiện có:**
- Đa dạng loại: PDF, Excel/CSV, Word/DOCX, Image (PNG/JPG), Audio, HTML, source code
- Dữ liệu do user tự upload vào Knowledge Base qua UI
- Hỗ trợ tiếng Việt (Vietnamese analyzer cho Elasticsearch, parser lang = Vietnamese)

**Yêu cầu đặc biệt về AI:**
- **Multi-model embedding**: sử dụng model khác nhau cho text (jinaai-v3), table (embed-multilingual-v3.0), code (voyage_code) — dimension 3072. Model được chọn tự động dựa trên content_type label từ Content Segmenter.
- **Hybrid Search**: Vector search (Milvus, COSINE) + Fulltext search (Elasticsearch) kết hợp qua RRF fusion (vector weight 0.6, text weight 0.4). Hỗ trợ fallback khi một engine down.
- **Reranking**: BGE Reranker v2 M3 (cross-encoder) với score threshold 0.3. Skip-able khi reranker service không khả dụng.
- **LLM Generation**: Sử dụng GPT-4 (hoặc model tương đương qua AIEP) với temperature 0.7
- **Query processing**: Hỗ trợ query expansion và query rewrite bằng LLM (optional, configurable)
- **Chunking strategies**: Recursive semantic (text), Row group (table), AST semantic (code), Adaptive (mixed content)
- **Query Logging**: Mỗi query log đầy đủ metadata: retrieved chunks (IDs + scores), reranker scores, final answer, total latency, per-step latency — phục vụ future evaluation module
- Tất cả model AI được gọi qua AI Endpoint Platform (AIEP) — không gọi trực tiếp external API

---

## 11. Stakeholders & Decision Makers

| Người | Vai trò | Quyền quyết định |
|---|---|---|
| Solution Architect Team | Thiết kế kiến trúc & solution | Approve Architecture |
| [HUMAN_REQUIRED] | Product Owner | Approve PRD / Release |
| [HUMAN_REQUIRED] | Tech Lead | Approve Implementation / Code Review |

---

## 12. Tài liệu tham khảo

> Attach hoặc link tới bất kỳ tài liệu nào giúp agents hiểu context tốt hơn.

- [architecture.md](architecture.md) — Solution Design Document v4.1.0 (chi tiết kiến trúc, pipeline flow, data model, API design, deployment)
- [schema_design.sql](schema_design.sql) — Database schema chi tiết (referenced trong architecture.md)

---

## Changelog

| Version | Ngày | Thay đổi |
|---|---|---|
| v1.0 | 2025-01-27 | Initial brief |
| v2.0 | 2025-03-03 | Redefine user persona (knowledge worker thay vì non-technical user). Thêm Content Type Detection & Segmentation module. Thêm Error Handling & Retry Strategy. Thêm evaluation module extensibility hook. Thêm phase mapping. Thêm success metrics cho error rate và latency. Cập nhật pipeline flow. |
| v2.1 | 2025-03-03 | Thêm full Governance (Section 5): Data Governance (lifecycle, retention, classification, export, backup) + User/Admin Governance (audit logging, quota/rate limiting, onboarding/offboarding, admin monitoring dashboard). Cập nhật phase mapping để include governance tasks. Thêm governance-related success metrics. |
| v2.2 | 10/03/2026 | Chuyển hướng sang B2C single-tenant: bỏ toàn bộ multi-tenant references, đổi SSO doanh nghiệp → Email/Password + OAuth2 (Google, GitHub), cập nhật Admin persona từ onboarding B2B sang B2C self-registration flow. |

---

*Sau khi điền xong, file này sẽ được sử dụng làm input cho Agent 01 — Product Strategist.*