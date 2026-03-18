# Release Plan — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

---

## Tổng quan

Tài liệu này định nghĩa tiêu chí release, quy trình go/no-go, smoke test, rollback strategy, và release notification cho mỗi phase của dự án **RAG Service QuickWin**.

Mỗi phase kết thúc bằng một **Release Gate** — tất cả tiêu chí trong checklist phải pass trước khi chuyển sang phase tiếp theo.

### Release Strategy

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô hình** | Phased release — mỗi phase là một release milestone |
| **Môi trường** | Development → Staging → Production |
| **Approval** | Tech Lead approve technical criteria, PM approve business criteria |
| **Rollback** | Mỗi release có rollback plan, max rollback time < 30 phút |
| **Notification** | Stakeholders, QA team, và end users (nếu applicable) được thông báo |

### Tổng quan Release Timeline

| Release | Phase | Tuần | Loại |
|---------|-------|------|------|
| R1.0 | Phase 1 — Core Foundation | Cuối Week 2 | Internal (dev/staging) |
| R2.0 | Phase 2 — Ingestion Pipeline | Cuối Week 4 | Internal (dev/staging) |
| R3.0 | Phase 3 — Extended Ingestion | Cuối Week 6 | Internal (staging) |
| R4.0 | Phase 4 — Retrieval Pipeline | Cuối Week 8 | Internal (staging) |
| R5.0 | Phase 5 — Integration & Polish | Cuối Week 10 | Production (GA) |

---

## Release R1.0 — Phase 1: Core Foundation

### Thời điểm: Cuối Week 2

### Mục tiêu Release

Hệ thống nền tảng hoạt động: users đăng ký/đăng nhập, tạo/quản lý Knowledge Base, upload/quản lý documents, audit logging và quota enforcement.

### Go/No-Go Checklist

#### Tiêu chí kỹ thuật bắt buộc (Technical — Must Pass)

- [ ] **Auth — Email/Password**: User đăng ký, đăng nhập, nhận JWT token thành công
- [ ] **Auth — OAuth2 Google**: User đăng nhập bằng Google OAuth2 thành công
- [ ] **Auth — OAuth2 GitHub**: User đăng nhập bằng GitHub OAuth2 thành công
- [ ] **Auth — JWT**: Access token refresh hoạt động, expired token bị reject
- [ ] **Auth — RBAC**: Admin/User role check hoạt động đúng trên mọi endpoint
- [ ] **KB — CRUD**: Tạo, đọc, cập nhật, xóa Knowledge Base hoạt động
- [ ] **KB — Visibility**: Public/private/custom visibility enforcement đúng
- [ ] **Document — Upload**: Single/batch upload hoạt động, file lưu vào MinIO
- [ ] **Document — Conflict**: Skip/rename/replace conflict handling hoạt động
- [ ] **Document — Soft Delete**: Chuyển vào Trash thành công
- [ ] **Document — Restore**: Restore từ Trash thành công
- [ ] **Audit — Logging**: Mọi action quan trọng (KB CRUD, Document upload/delete, Auth events) được ghi log
- [ ] **Audit — Immutable**: Audit logs không thể UPDATE/DELETE
- [ ] **Quota — Enforcement**: Hard limit block khi vượt quota
- [ ] **Quota — Warning**: Soft warning ở 80% quota
- [ ] **PostgreSQL**: Schema migrate thành công, connection pooling hoạt động
- [ ] **MinIO**: Object storage hoạt động, presigned URLs hoạt động
- [ ] **Redis**: Session store hoạt động
- [ ] **API — Errors**: Structured error responses với error code trên mọi endpoint
- [ ] **API — Health**: `/health` endpoint trả về status 200

#### Tiêu chí chất lượng (Quality)

- [ ] **Unit tests**: Coverage ≥ 80% cho core modules (auth, KB, document)
- [ ] **API docs**: Swagger/OpenAPI documentation đầy đủ cho tất cả endpoints
- [ ] **No critical bugs**: Không có bugs severity Critical/Blocker mở

#### Tiêu chí vận hành (Operational)

- [ ] **Deployment**: Deploy thành công trên staging environment
- [ ] **Logs**: Application logs structured (JSON format), correlation_id hoạt động
- [ ] **Monitoring**: Health check endpoints hoạt động

### Smoke Tests

| # | Test Case | Expected Result |
|---|-----------|-----------------|
| ST1-01 | Đăng ký user mới bằng email/password | User được tạo, nhận JWT token |
| ST1-02 | Đăng nhập bằng email/password | Nhận access token + refresh token |
| ST1-03 | Tạo Knowledge Base mới | KB được tạo, trả về KB ID |
| ST1-04 | Upload 1 file PDF vào KB | File lưu vào MinIO, document record tạo trong DB |
| ST1-05 | List documents trong KB | Trả về danh sách documents |
| ST1-06 | Xóa document | Document chuyển vào Trash |
| ST1-07 | Restore document từ Trash | Document restore thành công |
| ST1-08 | Kiểm tra audit log | Log entry tồn tại cho các actions trên |
| ST1-09 | Upload khi vượt quota | Nhận HTTP 429 hoặc quota exceeded error |
| ST1-10 | Truy cập API không có token | Nhận HTTP 401 Unauthorized |

### Rollback Plan

| Hạng mục | Chi tiết |
|----------|----------|
| **Trigger** | >3 critical bugs phát hiện trong 24h sau deploy, hoặc data corruption |
| **Quy trình** | (1) Kubernetes rollback: `kubectl rollout undo deployment/api-service`, (2) Database: Alembic downgrade nếu cần, (3) MinIO: không cần rollback (dữ liệu compatible) |
| **Thời gian** | < 15 phút |
| **Owner** | DevOps + Backend Lead |
| **Notification** | Notify team qua Slack channel `#rag-releases` |

---

## Release R2.0 — Phase 2: Ingestion Pipeline

### Thời điểm: Cuối Week 4

### Mục tiêu Release

Ingestion pipeline hoạt động end-to-end: upload document → parse → segment → chunk → embed → index vào Milvus + Elasticsearch. Error handling và retry hoạt động.

### Go/No-Go Checklist

#### Tiêu chí kỹ thuật bắt buộc (Technical — Must Pass)

- [ ] **Parser — PDF**: Parse PDF trích xuất đúng text, tables, image references
- [ ] **Parser — Word**: Parse DOCX trích xuất đúng content và structure
- [ ] **Parser — Excel**: Parse XLSX/CSV trích xuất đúng data per sheet
- [ ] **Segmenter — Detection**: Content Segmenter phát hiện đúng TEXT, TABLE, CODE, IMAGE_TEXT (POC-1 accuracy ≥ 90%)
- [ ] **Segmenter — Boundary**: Overlap context hoạt động đúng ở ranh giới content types
- [ ] **Chunker — Text**: Recursive semantic chunking hoạt động, chunk size configurable
- [ ] **Chunker — Table**: Row group chunking giữ header đúng
- [ ] **Embedder — Single Model**: jinaai-v3 qua AIEP tạo vectors 3072-dimension thành công
- [ ] **Embedder — Batch**: Batch embedding hoạt động, batch size configurable
- [ ] **Indexer — Milvus**: Vectors indexed thành công, COSINE similarity search hoạt động
- [ ] **Indexer — Elasticsearch**: Fulltext indexed thành công, Vietnamese analyzer hoạt động
- [ ] **Indexer — Dual Write**: Đồng thời index vào cả Milvus và Elasticsearch
- [ ] **Workers — Celery**: Ingestion workers xử lý tasks từ Redis queue
- [ ] **Workers — Auto-scale**: HPA scale workers dựa trên queue size
- [ ] **Pipeline — End-to-End**: Upload → PROCESSING → INDEXED flow hoàn chỉnh
- [ ] **Error — Retry**: 3 retries với exponential backoff hoạt động
- [ ] **Error — DLQ**: Documents fail >3 lần vào Dead Letter Queue
- [ ] **Error — Partial**: Partial failure handling (retry chỉ failed chunks)
- [ ] **Classification**: Data classification labels (PUBLIC/INTERNAL/CONFIDENTIAL) gắn đúng

#### Tiêu chí chất lượng (Quality)

- [ ] **Ingestion error rate**: < 5% trên test corpus (50+ documents)
- [ ] **Integration tests**: End-to-end pipeline tests pass cho PDF, Word, Excel
- [ ] **No critical bugs**: Không có bugs severity Critical/Blocker mở

#### Tiêu chí vận hành (Operational)

- [ ] **Milvus**: Collection schema đúng, health check pass
- [ ] **Elasticsearch**: Index mapping đúng, Vietnamese analyzer configured
- [ ] **Flower**: Celery monitoring dashboard hoạt động
- [ ] **Alerting**: Alert khi DLQ size > 10, worker error rate > 5%

### Smoke Tests

| # | Test Case | Expected Result |
|---|-----------|-----------------|
| ST2-01 | Upload PDF (5 trang, mixed text + table) | Parse → segment → chunk → embed → index thành công, status = INDEXED |
| ST2-02 | Upload Word document | Pipeline end-to-end thành công |
| ST2-03 | Upload Excel spreadsheet | Pipeline end-to-end thành công |
| ST2-04 | Upload corrupt file | Status = FAILED, error message chi tiết |
| ST2-05 | Kiểm tra Milvus | Vectors tồn tại với đúng metadata |
| ST2-06 | Kiểm tra Elasticsearch | Fulltext content indexed, searchable |
| ST2-07 | Simulate AIEP timeout | Retry 3 lần, rồi mark FAILED |
| ST2-08 | Upload batch 10 documents | Tất cả 10 được xử lý (serial hoặc parallel) |
| ST2-09 | Kiểm tra DLQ | Document fail >3 lần xuất hiện trong DLQ |
| ST2-10 | User retry FAILED document | Retry từ step bị lỗi thành công |

### Rollback Plan

| Hạng mục | Chi tiết |
|----------|----------|
| **Trigger** | Ingestion error rate > 20%, data corruption trong Milvus/ES, hoặc pipeline crash loop |
| **Quy trình** | (1) Stop Celery workers: `kubectl scale deployment/ingestion-worker --replicas=0`, (2) Kubernetes rollback API service, (3) Milvus: drop và recreate collection nếu corrupted, (4) Elasticsearch: delete và recreate index nếu corrupted, (5) Re-index documents từ MinIO nếu cần |
| **Thời gian** | < 30 phút (không tính re-indexing) |
| **Owner** | DevOps + Backend Lead |

---

## Release R3.0 — Phase 3: Extended Ingestion

### Thời điểm: Cuối Week 6

### Mục tiêu Release

Hỗ trợ 6+ loại document, multi-model embedding hoạt động, data lifecycle management (archive, restore, purge) hoàn chỉnh.

### Go/No-Go Checklist

#### Tiêu chí kỹ thuật bắt buộc (Technical — Must Pass)

- [ ] **Parser — Image/OCR**: Trích xuất text từ PNG/JPG qua OCR thành công
- [ ] **Parser — Audio/Whisper**: Transcribe audio (MP3/WAV) thành text thành công
- [ ] **Parser — HTML**: Clean extraction từ HTML (loại bỏ scripts/styles, giữ text/tables/code)
- [ ] **Parser — Code**: AST parsing cho Python, JavaScript, Java thành công
- [ ] **Chunker — AST Semantic**: Code chunking theo function/class boundaries
- [ ] **Chunker — Adaptive**: Mixed content chunking tự chọn strategy đúng
- [ ] **Embedding — Multi-Model**: TEXT → jinaai-v3, TABLE → embed-multilingual-v3.0, CODE → voyage_code
- [ ] **Embedding — Fallback**: Khi model specific down → fallback về jinaai-v3
- [ ] **Embedding — POC-3**: Multi-model cải thiện retrieval quality (POC-3 pass)
- [ ] **Segmenter — v2**: Cải thiện edge cases so với v1
- [ ] **Segmenter — Confidence**: Confidence scoring hoạt động
- [ ] **Lifecycle — Archive**: Archive document → remove từ search, giữ trong storage
- [ ] **Lifecycle — Restore**: Restore archived document → re-add vào search
- [ ] **Lifecycle — Retention**: Configurable retention period hoạt động
- [ ] **Lifecycle — Auto-Purge**: Scheduled job purge documents quá retention period
- [ ] **Lifecycle — Purge**: Xóa hoàn toàn từ MinIO, Milvus, Elasticsearch, PostgreSQL

#### Tiêu chí chất lượng (Quality)

- [ ] **Document types**: ≥ 6 loại document hỗ trợ (PDF, Word, Excel, Image, Audio, HTML)
- [ ] **Ingestion error rate**: < 2% trên diverse test corpus
- [ ] **Performance**: Ingestion throughput benchmark đạt chấp nhận được
- [ ] **Integration tests**: Pass cho tất cả document types + data lifecycle flows
- [ ] **No critical bugs**: Không có bugs severity Critical/Blocker mở

#### Tiêu chí vận hành (Operational)

- [ ] **Auto-purge job**: Scheduled job chạy đúng schedule (daily)
- [ ] **Monitoring**: Storage usage tracking hoạt động
- [ ] **Alerting**: Alert khi storage > 80% quota

### Smoke Tests

| # | Test Case | Expected Result |
|---|-----------|-----------------|
| ST3-01 | Upload image PNG có text | OCR trích xuất text → index thành công |
| ST3-02 | Upload audio MP3 (1 phút) | Whisper transcribe → index thành công |
| ST3-03 | Upload HTML page | Clean extraction → index thành công |
| ST3-04 | Upload Python file | AST parse → function-level chunking → index thành công |
| ST3-05 | Upload mixed PDF (text + table + code) | Multi-model embedding: text→jinaai-v3, table→embed-multilingual |
| ST3-06 | Archive document | Document không xuất hiện trong search results |
| ST3-07 | Restore archived document | Document xuất hiện lại trong search results |
| ST3-08 | Delete document (soft) | Chuyển vào Trash, retention timer bắt đầu |
| ST3-09 | Trigger auto-purge | Purge job xóa documents quá retention period |
| ST3-10 | Verify purge completeness | Data bị xóa từ MinIO, Milvus, ES, PostgreSQL |

### Rollback Plan

| Hạng mục | Chi tiết |
|----------|----------|
| **Trigger** | Extended parsers crash liên tục, multi-model embedding gây data inconsistency |
| **Quy trình** | (1) Rollback API service + workers, (2) Nếu multi-model gây issues: switch về single-model (jinaai-v3) cho tất cả, (3) Re-index affected documents, (4) Disable auto-purge job nếu purge logic có bug |
| **Thời gian** | < 30 phút |
| **Owner** | DevOps + Backend Lead |

---

## Release R4.0 — Phase 4: Retrieval Pipeline

### Thời điểm: Cuối Week 8

### Mục tiêu Release

Retrieval pipeline hoạt động hoàn chỉnh: user gửi query → hybrid search → RRF fusion → reranking → LLM generation → answer với source citations. Graceful degradation cho mọi failure scenario.

### Go/No-Go Checklist

#### Tiêu chí kỹ thuật bắt buộc (Technical — Must Pass)

- [ ] **Search — Vector**: Milvus COSINE similarity search trả về relevant chunks
- [ ] **Search — Fulltext**: Elasticsearch BM25 search trả về relevant chunks
- [ ] **Search — Permission**: Query-time permission filter đúng (user chỉ thấy KBs có quyền)
- [ ] **Fusion — RRF**: Reciprocal Rank Fusion merge + deduplicate kết quả đúng
- [ ] **Fusion — Weights**: Configurable weights (0.6/0.4 default) hoạt động
- [ ] **Reranker**: BGE Reranker v2 M3 cải thiện thứ tự kết quả
- [ ] **Reranker — Threshold**: Score threshold 0.3 loại chunks không liên quan
- [ ] **Reranker — Timeout**: Timeout 5s → skip reranking nếu quá
- [ ] **LLM — Generation**: Answer sinh từ context chunks thành công
- [ ] **LLM — Citations**: Source citations (document_id, chunk_id, score) trong response
- [ ] **LLM — Timeout**: Timeout 30s xử lý đúng
- [ ] **Degradation — ES Down**: Fallback sang Vector Search only, `degradation_info` có
- [ ] **Degradation — Milvus Down**: Fallback sang Fulltext only, `degradation_info` có
- [ ] **Degradation — Reranker Down**: Skip reranking, kết quả vẫn trả về
- [ ] **Degradation — LLM Down**: Trả top chunks kèm snippets
- [ ] **Degradation — Both Down**: Structured error message
- [ ] **Circuit Breaker**: Hoạt động đúng (5 fail/30s → open 60s → half-open)
- [ ] **Query Audit**: CONFIDENTIAL KB queries logged đầy đủ (query text, retrieved docs)
- [ ] **Retrieval Workers**: Celery workers cho retrieval queue hoạt động

#### Tiêu chí hiệu năng (Performance — Must Pass)

- [ ] **Query P95 latency**: < 10s end-to-end (embedding + search + fusion + rerank + LLM)
- [ ] **Query P50 latency**: < 5s end-to-end
- [ ] **Concurrent queries**: Hệ thống handle ≥ 20 concurrent queries ổn định

#### Tiêu chí chất lượng (Quality)

- [ ] **Hybrid > Single-mode**: POC-2 confirm hybrid search tốt hơn (hoặc giải thích nếu không)
- [ ] **Graceful Degradation**: POC-4 pass cho tất cả scenarios
- [ ] **End-to-end tests**: Retrieval pipeline tests pass (happy path + degradation)
- [ ] **No critical bugs**: Không có bugs severity Critical/Blocker mở

### Smoke Tests

| # | Test Case | Expected Result |
|---|-----------|-----------------|
| ST4-01 | Query đơn giản trên KB có documents indexed | Nhận answer + source citations |
| ST4-02 | Query trên KB private mà user không có quyền | Không trả kết quả, access denied |
| ST4-03 | Query trên CONFIDENTIAL KB | Answer trả về + audit log ghi lại |
| ST4-04 | Stop Elasticsearch container, query | Fallback sang vector search, `degradation_info` present |
| ST4-05 | Stop Milvus container, query | Fallback sang fulltext search, `degradation_info` present |
| ST4-06 | Mock Reranker timeout, query | Skip reranking, kết quả trả về bình thường |
| ST4-07 | Mock LLM error, query | Trả top chunks kèm snippets, không có answer |
| ST4-08 | 20 concurrent queries | Tất cả trả về kết quả, latency < 10s |
| ST4-09 | Query expansion on/off | Cả 2 modes hoạt động |
| ST4-10 | Kiểm tra circuit breaker | Open sau 5 failures, recovery sau 60s |

### Rollback Plan

| Hạng mục | Chi tiết |
|----------|----------|
| **Trigger** | Query latency P95 > 30s, circuit breaker stuck open, LLM hallucination nghiêm trọng |
| **Quy trình** | (1) Scale down retrieval workers nếu cần, (2) Rollback API service, (3) Nếu Milvus/ES issues: restart instances, (4) Nếu AIEP issues: enable full degradation mode (chỉ trả search results, không LLM), (5) Disable query expansion nếu gây latency |
| **Thời gian** | < 15 phút |
| **Owner** | DevOps + Backend Lead |

---

## Release R5.0 — Phase 5: Integration & Polish (General Availability)

### Thời điểm: Cuối Week 10

### Mục tiêu Release

**Production release (GA)** — hệ thống hoàn chỉnh sẵn sàng cho end users: No-Code Pipeline Builder UI, KB sharing, admin dashboard, user lifecycle management, đầy đủ testing và performance tuning.

### Go/No-Go Checklist

#### Tiêu chí giao diện người dùng (UI — Must Pass)

- [ ] **Pipeline Builder — Ingestion**: User cấu hình chunking strategy, chunk size, overlap, embedding model qua UI
- [ ] **Pipeline Builder — Retrieval**: User cấu hình search mode, fusion weights, reranker, LLM, temperature qua UI
- [ ] **Smart Defaults**: Pre-configured profiles (General Text, Technical Docs, Code Repository) hoạt động
- [ ] **Advanced Mode**: Expose đầy đủ config options cho power users
- [ ] **KB Sharing UI**: Share KB cho user/group, manage permissions qua UI
- [ ] **Document Management UI**: Upload, list, delete, restore, retry failed documents
- [ ] **Query Interface**: Gửi query, nhận answer + sources, xem history

#### Tiêu chí kỹ thuật bắt buộc (Technical — Must Pass)

- [ ] **KB Sharing APIs**: Share với permission levels (Read/Write/Manage) hoạt động
- [ ] **KB Visibility**: Public/private/custom enforcement end-to-end (API + UI)
- [ ] **Permission Revoke**: Revoke permission hoạt động, effect ngay lập tức
- [ ] **Query Logging**: Metadata logging đầy đủ (chunks, scores, latency) cho future evaluation
- [ ] **Query Log Retention**: Auto-rotate sau 90 ngày
- [ ] **Onboarding**: Self-registration → tạo KB → upload → query hoạt động flow
- [ ] **Offboarding**: Deactivate user → revoke sessions → handle KBs (transfer/archive/delete) hoạt động
- [ ] **Dormant Detection**: 90-day inactivity → flag `DORMANT` → Admin notification
- [ ] **Data Export — KB**: Export ZIP (docs + metadata + pipeline config) hoạt động
- [ ] **Data Export — Audit**: Export CSV/JSON theo time range hoạt động

#### Tiêu chí Admin (Admin — Must Pass)

- [ ] **Dashboard — Users**: Active users (7d/30d) hiển thị chính xác
- [ ] **Dashboard — KB Usage**: Số KB, documents, storage hiển thị chính xác
- [ ] **Dashboard — Ingestion**: Success/fail rate, DLQ size, queue backlog real-time
- [ ] **Dashboard — Query**: Queries/day, P50/P95 latency, top queried KBs
- [ ] **Dashboard — Resources**: Storage vs quota, worker utilization
- [ ] **Dashboard — Audit**: Recent permission changes, CONFIDENTIAL access highlights

#### Tiêu chí hiệu năng (Performance — Must Pass)

- [ ] **Query P95 latency**: < 10s end-to-end
- [ ] **Query P50 latency**: < 5s end-to-end
- [ ] **Concurrent queries**: ≥ 50 concurrent queries ổn định
- [ ] **Ingestion throughput**: ≥ 10 documents/phút (tùy document size)
- [ ] **HPA response**: Auto-scale workers < 30s
- [ ] **UI load time**: Dashboard load < 3s, Pipeline Builder load < 2s

#### Tiêu chí chất lượng (Quality — Must Pass)

- [ ] **E2E tests**: Pass rate ≥ 95%
- [ ] **Cross-browser**: Chrome, Firefox, Edge, Safari — no blocking issues
- [ ] **No critical bugs**: Không có bugs severity Critical/Blocker mở
- [ ] **No high bugs**: ≤ 3 bugs severity High mở (với workaround documented)
- [ ] **Security**: No open vulnerabilities (OWASP Top 10 scan pass)

#### Tiêu chí vận hành (Operational — Must Pass)

- [ ] **Kubernetes**: HPA, health checks, liveness/readiness probes hoạt động
- [ ] **Monitoring**: Prometheus metrics + Grafana dashboards configured
- [ ] **Alerting**: Alert rules configured cho critical scenarios
- [ ] **Logging**: Structured logs aggregated, correlation_id searchable
- [ ] **Backup**: PostgreSQL WAL archiving, MinIO backup verified
- [ ] **Documentation**: User guide, admin guide, API docs hoàn chỉnh

### Smoke Tests

| # | Test Case | Expected Result |
|---|-----------|-----------------|
| ST5-01 | Full onboarding flow: đăng ký → tạo KB → cấu hình pipeline → upload PDF → query | End-to-end thành công trong < 1 giờ |
| ST5-02 | Pipeline Builder: chọn Smart Defaults "General Text" | Config tự động fill, ingestion + query hoạt động |
| ST5-03 | Pipeline Builder: Advanced mode — thay đổi mọi config | Config lưu thành công, pipeline hoạt động theo config mới |
| ST5-04 | Share KB: owner share cho user B (Read) | User B thấy KB, query được, không upload được |
| ST5-05 | Share KB: owner share cho user B (Write) | User B upload document thành công |
| ST5-06 | Revoke share | User B không thấy KB nữa |
| ST5-07 | Admin dashboard | Tất cả metrics hiển thị, refresh real-time |
| ST5-08 | Admin offboard user | Sessions revoke, KBs xử lý, permissions cleanup |
| ST5-09 | Export KB → ZIP | ZIP chứa documents + metadata + pipeline config |
| ST5-10 | Export audit logs → CSV | CSV chứa logs đúng theo time range |
| ST5-11 | 50 concurrent queries | Tất cả trả kết quả, P95 < 10s |
| ST5-12 | Upload 6 loại document types | Tất cả 6 loại process thành công |

### Rollback Plan

| Hạng mục | Chi tiết |
|----------|----------|
| **Trigger** | Critical bug ảnh hưởng > 20% users, data corruption, security vulnerability |
| **Quy trình** | (1) Traffic routing: switch traffic về previous stable version (blue-green deployment), (2) Kubernetes: rollback tất cả deployments, (3) Database: Alembic downgrade nếu schema change gây issue, (4) Frontend: rollback static assets, (5) Notify users qua email/in-app notification |
| **Thời gian** | < 30 phút |
| **Owner** | DevOps + Tech Lead + PM |
| **Communication** | Notify stakeholders ngay lập tức, publish post-mortem trong 24h |

---

## Quy trình chung

### Quy trình Go/No-Go Meeting

```
1. Schedule meeting 1 ngày trước target release date
2. Attendees: Tech Lead, PM, QA Lead, DevOps Lead
3. Review checklist — đánh dấu từng item Pass/Fail
4. Nếu có items Fail:
   a. Đánh giá severity: blocking vs non-blocking
   b. Blocking items → No-Go, fix rồi re-evaluate
   c. Non-blocking items → Go với known issues documented
5. Quyết định: Go / No-Go / Conditional Go (Go với conditions)
6. Document quyết định trong release notes
```

### Quy trình Smoke Test

```
1. Deploy lên staging environment
2. Chạy automated smoke test suite (nếu có)
3. Manual verification cho UI-related tests
4. Ghi lại kết quả: Pass / Fail / Skip
5. Tất cả Must-Pass tests phải pass trước khi Go
6. Nếu Fail: fix → re-deploy → re-test
7. Sign-off bởi QA Lead
```

### Quy trình Rollback

```
1. Phát hiện issue → Tech Lead quyết định rollback
2. Notify team qua Slack #rag-releases: "Rolling back R[X].0 — [lý do]"
3. Execute rollback steps (xem rollback plan per release)
4. Verify rollback thành công (health checks, smoke test subset)
5. Notify stakeholders: "Rollback completed — [next steps]"
6. Root cause analysis → fix → re-release
```

### Release Notification Template

**Trước release (1 ngày):**

```
📋 [RAG Service QuickWin] Release R[X].0 — Scheduled
- Date: DD/MM/YYYY
- Time: HH:MM UTC+7
- Scope: [mô tả ngắn]
- Expected downtime: [None / X minutes]
- Go/No-Go meeting: DD/MM/YYYY HH:MM
```

**Sau release:**

```
✅ [RAG Service QuickWin] Release R[X].0 — Completed
- Date: DD/MM/YYYY HH:MM UTC+7
- Status: Successful / Successful with known issues
- Key changes:
  1. [Tính năng/fix 1]
  2. [Tính năng/fix 2]
- Known issues: [None / list]
- Documentation: [link to release notes]
- Contact: [Tech Lead name] for questions
```

**Khi rollback:**

```
⚠️ [RAG Service QuickWin] Release R[X].0 — Rolled Back
- Date: DD/MM/YYYY HH:MM UTC+7
- Reason: [mô tả ngắn]
- Current version: R[X-1].0
- Impact: [mô tả ảnh hưởng]
- Next steps: [fix plan, re-release date]
- Post-mortem: [scheduled date]
```

---

## Tổng hợp Release Dependencies

```
R1.0 (Core Foundation)
  │   Prerequisites: PostgreSQL, MinIO, Redis, OAuth2 credentials
  │
  ▼
R2.0 (Ingestion Pipeline)
  │   Prerequisites: R1.0 + Milvus, Elasticsearch, AIEP, Celery
  │
  ▼
R3.0 (Extended Ingestion)
  │   Prerequisites: R2.0 + OCR, Whisper, multi-model endpoints
  │
  ▼
R4.0 (Retrieval Pipeline)
  │   Prerequisites: R2.0 (tối thiểu) + Reranker, LLM endpoints
  │
  ▼
R5.0 (GA)
      Prerequisites: R1.0–R4.0 + Frontend, Monitoring stack, K8s production
```

## Ghi chú

- Mỗi release checklist được cập nhật trạng thái (checked/unchecked) khi review.
- Release notes cho mỗi release được lưu tại `docs/99_References/release_notes/`.
- Post-mortem (nếu có rollback) được lưu tại `docs/99_References/post_mortems/`.
- File này được cập nhật sau mỗi release với kết quả thực tế.
