# User Stories & Acceptance Criteria — RAG Service QuickWin

[CẬP NHẬT: 10/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md`, mapping với use cases trong `02_user_personas.md`

---

## Quy ước

- **Format:** "Là [role], tôi muốn [hành động], để [mục đích]."
- **Priority:** P0 = Must have (Phase 1–2), P1 = Should have (Phase 3–4), P2 = Nice to have (Phase 5).
- **Size:** S = Small (1–2 ngày), M = Medium (3–5 ngày), L = Large (1–2 tuần).
- **AC:** Acceptance Criteria — tiêu chí chấp nhận.

---

## Epic 1 — Knowledge Base Management

### US-1.1: Tạo Knowledge Base

**Là** User, **tôi muốn** tạo một Knowledge Base mới, **để** lưu trữ và tổ chức tài liệu của mình.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P0 |
| Size | M |
| Phase | 1 |
| Use Case | UC-U1 |

**AC:**
- [ ] User nhập tên KB (bắt buộc) và mô tả (tùy chọn).
- [ ] User chọn visibility: public / private / custom.
- [ ] Nếu custom → user chọn được users/groups cụ thể.
- [ ] KB được tạo với smart defaults cho pipeline config.
- [ ] Hệ thống kiểm tra quota KB tối đa per user (default 50) → block nếu đạt quota.
- [ ] Audit log được ghi: action=CREATE, resource_type=KB.

---

### US-1.2: Quản lý danh sách KB

**Là** User, **tôi muốn** xem danh sách KB mình sở hữu và KB được share cho mình, **để** truy cập nhanh.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P0 |
| Size | S |
| Phase | 1 |
| Use Case | UC-U1 |

**AC:**
- [ ] Hiển thị danh sách KB mà user là owner.
- [ ] Hiển thị danh sách KB mà user được share (phân biệt rõ).
- [ ] KB mà user không có quyền → không hiển thị.
- [ ] Mỗi KB hiển thị: tên, mô tả, số documents, visibility, ngày tạo.

---

### US-1.3: Xóa Knowledge Base

**Là** User, **tôi muốn** xóa KB mình sở hữu, **để** dọn dẹp dữ liệu không còn cần thiết.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P0 |
| Size | S |
| Phase | 1 |
| Use Case | UC-U6 |

**AC:**
- [ ] Chỉ KB owner mới có thể xóa KB.
- [ ] Xóa KB → soft delete toàn bộ documents trong KB.
- [ ] Audit log được ghi: action=DELETE, resource_type=KB.

---

## Epic 2 — Document Management

### US-2.1: Upload tài liệu

**Là** User, **tôi muốn** upload nhiều files vào KB, **để** hệ thống tự động xử lý và lập index.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P0 |
| Size | L |
| Phase | 1 |
| Use Case | UC-U2 |

**AC:**
- [ ] Hỗ trợ drag & drop và browse files.
- [ ] Validate file type (PDF, Word, Excel, Image, Audio, HTML, Code).
- [ ] Validate file size ≤ 200MB.
- [ ] Auto-detect file type.
- [ ] Document ID = `hash(kb_id + ":" + filename)`.
- [ ] Kiểm tra conflict:
  - Không tồn tại → CREATE.
  - Tồn tại + active → return 409 với options SKIP/RENAME/REPLACE.
  - Tồn tại + inactive → REACTIVATE.
- [ ] Upload file vào MinIO, lưu metadata vào PostgreSQL.
- [ ] Push request vào Ingestion Queue.
- [ ] Kiểm tra ingestion concurrency quota (10 đồng thời hệ thống).
- [ ] Kiểm tra storage quota hệ thống (warning 80%, block 100%).
- [ ] Kiểm tra documents per KB quota (default 10,000).

---

### US-2.2: Theo dõi trạng thái xử lý document

**Là** User, **tôi muốn** xem tiến độ xử lý từng document, **để** biết khi nào tài liệu sẵn sàng truy vấn.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P0 |
| Size | M |
| Phase | 1 |
| Use Case | UC-U2 |

**AC:**
- [ ] Hiển thị trạng thái document: PENDING, PROCESSING, COMPLETED, FAILED, PARTIAL_FAILED.
- [ ] Hiển thị progress per step (Parser → Segmenter → Chunker → Embedder → Indexer).
- [ ] Khi FAILED → hiển thị error message chi tiết (step nào fail, error type, timestamp).
- [ ] Khi PARTIAL_FAILED → hiển thị số chunks thành công / thất bại.

---

### US-2.3: Soft delete & Restore document

**Là** User, **tôi muốn** xóa document không cần thiết và khôi phục khi xóa nhầm, **để** quản lý tài liệu an toàn.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P0 |
| Size | M |
| Phase | 1 |
| Use Case | UC-U6 |

**AC:**
- [ ] Xóa: set `is_active = FALSE`, `deleted_at = NOW()`, chunks đánh dấu inactive.
- [ ] File vẫn còn trong MinIO sau khi xóa.
- [ ] Trash UI hiển thị danh sách documents đã xóa với ngày xóa.
- [ ] Restore: set `is_active = TRUE`, chunks reactivate, không cần re-upload/re-process.
- [ ] Auto-purge sau retention period (30 ngày default) → xóa vĩnh viễn khỏi mọi storage.
- [ ] Audit log cho cả delete và restore.

---

### US-2.4: Retry document lỗi

**Là** User, **tôi muốn** retry document bị FAILED từ UI, **để** không phải upload lại từ đầu.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | M |
| Phase | 2 |
| Use Case | UC-U8 |

**AC:**
- [ ] User thấy nút "Retry" trên document FAILED.
- [ ] Retry trigger từ step bị lỗi (không chạy lại từ đầu).
- [ ] Nếu PARTIAL_FAILED → chỉ retry chunks lỗi.
- [ ] Retry tối đa 3 lần với exponential backoff (2s → 4s → 8s).
- [ ] Fail >3 retries → đẩy vào DLQ.

---

## Epic 3 — Ingestion Pipeline

### US-3.1: Cấu hình Chunking Strategy

**Là** User, **tôi muốn** chọn cách chia nhỏ tài liệu, **để** phù hợp với loại dữ liệu của mình.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | L |
| Phase | 2 |
| Use Case | UC-U3 |

**AC:**
- [ ] Chọn strategy: recursive_semantic (text), row_group (table), ast_semantic (code), adaptive (mixed).
- [ ] Config chunk_size: 128–2048 tokens (default 512).
- [ ] Config overlap: 0–200 tokens (default 50).
- [ ] Smart defaults: hệ thống gợi ý strategy dựa trên loại document chủ yếu trong KB.
- [ ] Config được lưu per KB, áp dụng cho mọi document upload sau.

---

### US-3.2: Content Type Detection & Segmentation

**Là** hệ thống, **tôi cần** tự động nhận diện và tách mixed content trong document, **để** mỗi segment được xử lý bằng strategy phù hợp.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | L |
| Phase | 2 |
| Use Case | — (System) |

**AC:**
- [ ] Nhận diện 5 content types: TEXT, TABLE, CODE, MIXED, IMAGE_TEXT.
- [ ] Phase 1: rule-based detection từ structural cues (HTML tags, PDF layout, file metadata).
- [ ] Boundary handling: giữ overlap context giữa segments liền kề.
- [ ] Mỗi segment output: content, content_type label, source_location, context_before, context_after.
- [ ] MIXED content được tách thành segments riêng, mỗi segment được gắn label chính xác.

---

### US-3.3: Multi-model Embedding

**Là** hệ thống, **tôi cần** sử dụng embedding model phù hợp cho từng content type, **để** tối ưu chất lượng vector representation.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | L |
| Phase | 2–3 |
| Use Case | — (System) |

**AC:**
- [ ] TEXT → jinaai-v3 (dim 3072, batch 100, max tokens 8191).
- [ ] TABLE → embed-multilingual-v3.0 (prefix: "Represent this table for retrieval: ").
- [ ] CODE → voyage_code.
- [ ] Model chọn tự động dựa trên `content_type` label từ Content Segmenter.
- [ ] Tất cả gọi qua AIEP, không gọi trực tiếp external API.

---

### US-3.4: Parse nhiều loại document

**Là** User, **tôi muốn** upload nhiều loại file khác nhau, **để** hệ thống tự xử lý mà không cần quan tâm format.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 (PDF, Word, Excel ở Phase 2; Image, Audio, HTML, Code ở Phase 3) |
| Size | L |
| Phase | 2–3 |
| Use Case | UC-U2 |

**AC:**
- [ ] PDF → pypdf, lang Vietnamese, output text.
- [ ] Word (.docx, .doc) → unstructured, output text.
- [ ] Excel (.xlsx, .xls, .csv) → pandas, output JSON.
- [ ] Image (.png, .jpg, .jpeg, .webp) → VLM (gpt-4-vision) hoặc OCR, output text.
- [ ] Audio (.mp3, .wav, .m4a) → Whisper (whisper-large-v3), output text.
- [ ] HTML (.html, .htm) → unstructured, output text.
- [ ] Code → treesitter, output AST.

---

### US-3.5: Indexing vào Milvus & Elasticsearch

**Là** hệ thống, **tôi cần** lưu chunks vào cả vector DB và fulltext search, **để** hỗ trợ hybrid search.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | M |
| Phase | 2 |
| Use Case | — (System) |

**AC:**
- [ ] Milvus: 3 collections (kb_text, kb_table, kb_code), AUTOINDEX, COSINE, partition by source_id.
- [ ] Elasticsearch: 3 indices (kb_text_keyword với Vietnamese analyzer, kb_table_keyword, kb_code_keyword).
- [ ] Chunks lưu kèm metadata: document_id, kb_id, is_active, permissions.
- [ ] Index cả vector và fulltext cho mỗi chunk.

---

## Epic 4 — Retrieval Pipeline

### US-4.1: Truy vấn KB (Sync)

**Là** User, **tôi muốn** đặt câu hỏi và nhận câu trả lời ngay, **để** tìm thông tin nhanh từ tài liệu.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | L |
| Phase | 4 |
| Use Case | UC-U7 |

**AC:**
- [ ] User nhập query → nhận response chứa answer + source documents + scores.
- [ ] Pipeline: Query Processor → Embedder → Searcher → Reranker → LLM.
- [ ] Permission filter áp dụng: Layer 1 (KB level) + Layer 2 (Document level).
- [ ] Chỉ search trên documents có `is_active = TRUE`.
- [ ] P95 latency < 10s end-to-end.
- [ ] Rate limit: 60 queries/phút per user → HTTP 429 khi vượt.

---

### US-4.2: Hybrid Search + RRF Fusion

**Là** hệ thống, **tôi cần** kết hợp vector search và fulltext search, **để** tăng chất lượng kết quả tìm kiếm.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | L |
| Phase | 4 |
| Use Case | UC-U7 |

**AC:**
- [ ] Vector search: Milvus, COSINE, top_k=20 per collection, threshold 0.5.
- [ ] Fulltext search: Elasticsearch, Vietnamese analyzer, boost title 1.5x.
- [ ] RRF fusion: k=60, vector weight 0.6, text weight 0.4.
- [ ] Search trên tất cả collections (text, table, code).
- [ ] Deduplication: content_hash, similarity threshold 0.95.
- [ ] Max results trước rerank: 100.

---

### US-4.3: Reranking

**Là** User, **tôi muốn** kết quả tìm kiếm được xếp hạng lại chính xác hơn, **để** câu trả lời chất lượng hơn.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | M |
| Phase | 4 |
| Use Case | UC-U4 |

**AC:**
- [ ] BGE Reranker v2 M3 (cross-encoder), gọi qua AIEP.
- [ ] Top K sau rerank: 10, batch 32.
- [ ] Score threshold: 0.3 — loại bỏ chunks dưới ngưỡng.
- [ ] Optional: user có thể bật/tắt reranking trong Retrieval Config.
- [ ] Nếu Reranker service down → skip reranking, trả kết quả search trực tiếp.

---

### US-4.4: Graceful Degradation

**Là** hệ thống, **tôi cần** tiếp tục hoạt động khi một thành phần bị lỗi, **để** user luôn nhận được kết quả tốt nhất có thể.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | M |
| Phase | 4 |
| Use Case | UC-U7 |

**AC:**
- [ ] Elasticsearch down → fallback sang Milvus only (vector search).
- [ ] Milvus down → fallback sang Elasticsearch only (fulltext search).
- [ ] Reranker down → skip reranking, trả search results trực tiếp.
- [ ] Circuit breaker cho mọi external dependencies: threshold 5 failures/30s → open 60s → half-open → test.
- [ ] User nhận thông báo rõ ràng khi hệ thống đang chạy ở chế độ degraded.

---

### US-4.5: Truy vấn Async

**Là** User, **tôi muốn** gửi query async cho các câu hỏi phức tạp, **để** không bị chờ đợi lâu.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P1 |
| Size | M |
| Phase | 4 |
| Use Case | UC-U7 |

**AC:**
- [ ] POST async → trả về job_id ngay lập tức.
- [ ] GET job status để check progress.
- [ ] Khi hoàn thành → lấy full response.

---

## Epic 5 — Permissions & Sharing

### US-5.1: Share KB cho user/group

**Là** User (KB owner), **tôi muốn** share KB cho đồng nghiệp, **để** họ có thể truy vấn tài liệu của tôi.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P2 |
| Size | M |
| Phase | 5 |
| Use Case | UC-U5 |

**AC:**
- [ ] KB owner thêm/xóa users hoặc groups vào sharing list.
- [ ] Users được share thấy KB trong danh sách "KB được share".
- [ ] Users được share chỉ có thể query, không thể upload/config.
- [ ] Revoke share → user mất quyền ngay lập tức.
- [ ] Audit log cho mọi share/revoke action.

---

### US-5.2: Data Classification

**Là** User (KB owner), **tôi muốn** gắn label bảo mật cho KB/document, **để** đảm bảo dữ liệu nhạy cảm được bảo vệ.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P2 |
| Size | S |
| Phase | 5 |
| Use Case | UC-U9 |

**AC:**
- [ ] 3 levels: PUBLIC, INTERNAL (default cho private/custom KB), CONFIDENTIAL.
- [ ] Label gắn ở KB level, kế thừa xuống document. Có thể override ở document level.
- [ ] CONFIDENTIAL: mọi access (view, search, download) đều được audit log.
- [ ] Admin có thể enforce minimum classification hệ thống.

---

## Epic 6 — Admin & Governance

### US-6.1: Quản lý User

**Là** Admin, **tôi muốn** tạo, deactivate, và quản lý user, **để** kiểm soát ai được truy cập hệ thống.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P0 |
| Size | M |
| Phase | 1 |
| Use Case | UC-A1, UC-A2 |

**AC:**
- [ ] User tự đăng ký (email/OAuth2) — Admin cũng có thể tạo thủ công, default role = User, assign groups.
- [ ] Deactivate/ban user: revoke sessions, xử lý KBs (transfer/archive/delete), revoke shared permissions.
- [ ] Dormant detection: account không login 90 ngày → flag DORMANT, notify Admin.
- [ ] Audit log cho mọi user management action.

---

### US-6.2: Audit Logging

**Là** Admin, **tôi muốn** xem log cho mọi action quan trọng, **để** đảm bảo compliance và truy vết sự cố.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P0 |
| Size | L |
| Phase | 1 |
| Use Case | UC-A7 |

**AC:**
- [ ] Log format: timestamp, actor_id, actor_role, action, resource_type, resource_id, details (JSON), ip_address, correlation_id.
- [ ] Immutable — không cho phép xóa hay sửa.
- [ ] Retention: 365 ngày (configurable).
- [ ] Bao phủ: KB (tạo/xóa/archive/restore/visibility/export), Document (upload/delete/restore/purge/retry/access CONFIDENTIAL), Permission (share/revoke), Pipeline Config (thay đổi config), User Management (tạo/deactivate/role change), Query CONFIDENTIAL KB, System (cấu hình hệ thống, retention policy, force purge).
- [ ] Có thể filter theo thời gian, actor, action type, resource.

---

### US-6.3: Quota Management

**Là** Admin, **tôi muốn** thiết lập giới hạn tài nguyên hệ thống, **để** đảm bảo hệ thống hoạt động ổn định.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P0 |
| Size | M |
| Phase | 1 |
| Use Case | UC-A5 |

**AC:**
- [ ] Các quota configurable: KB tối đa (50), storage (100GB), documents/KB (10,000), document size (200MB), ingestion concurrency (10), query rate (60/phút), export (5/ngày).
- [ ] Hard limit: block action khi đạt quota (KB count, documents, document size, ingestion concurrency).
- [ ] Soft limit: warning khi đạt 80% (storage) → hard limit ở 100%.
- [ ] Dashboard hiển thị usage vs quota hệ thống/per user.
- [ ] Alert khi đạt 80% bất kỳ quota nào.

---

### US-6.4: Admin Monitoring Dashboard

**Là** Admin, **tôi muốn** có dashboard tổng quan, **để** giám sát sức khỏe hệ thống real-time.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P2 |
| Size | L |
| Phase | 5 |
| Use Case | UC-A3 |

**AC:**
- [ ] Metrics: active users (7/30 ngày), KB usage (hệ thống), ingestion health (process/success/fail/DLQ), query metrics (per day, P50/P95 latency, top KBs), resource utilization (storage vs quota, queue backlog, worker).
- [ ] Audit highlights: recent permission changes, CONFIDENTIAL access, config changes.
- [ ] Real-time hoặc near real-time refresh.

---

### US-6.5: User Account Management (B2C)

**Là** Admin, **tôi muốn** quản lý tài khoản user (deactivate/ban, gán group), **để** kiểm soát truy cập và đảm bảo không có data leak khi cần xử lý tài khoản.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P2 |
| Size | M |
| Phase | 5 |
| Use Case | UC-A1, UC-A2 |

**AC:**
- [ ] User tự đăng ký qua email/password hoặc OAuth2 (Google, GitHub) — default role = User.
- [ ] Admin có thể tạo user thủ công, assign group nếu cần.
- [ ] Deactivate/ban: revoke sessions → KB owner handling (transfer/archive/delete) → revoke shared permissions.
- [ ] 100% data & permissions được xử lý khi deactivate user.
- [ ] Audit log cho toàn bộ flow.

---

## Epic 7 — No-Code UI & Smart Defaults

### US-7.1: No-Code Pipeline Builder UI

**Là** User, **tôi muốn** cấu hình pipeline hoàn toàn qua giao diện, **để** không cần viết code.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P2 |
| Size | L |
| Phase | 5 |
| Use Case | UC-U3, UC-U4 |

**AC:**
- [ ] Ingestion pipeline: 6 steps wizard với UI trực quan.
- [ ] Retrieval pipeline: 6 steps wizard.
- [ ] Mỗi step hiển thị options, mô tả, và recommended default.
- [ ] Preview config trước khi save.
- [ ] 100% tính năng accessible qua UI, không cần code.

---

### US-7.2: Smart Defaults

**Là** User mới, **tôi muốn** bắt đầu nhanh mà không cần hiểu hết mọi option, **để** tiết kiệm thời gian.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P2 |
| Size | M |
| Phase | 5 |
| Use Case | UC-U3 |

**AC:**
- [ ] Mỗi config option có default value hợp lý.
- [ ] Gợi ý strategy dựa trên loại document chủ yếu.
- [ ] "Quick Start" mode: dùng toàn bộ defaults, chỉ cần upload files.
- [ ] "Advanced" mode: mở rộng toàn bộ options cho power users.

---

### US-7.3: Export Knowledge Base

**Là** User, **tôi muốn** export KB, **để** backup hoặc migrate dữ liệu.

| Thuộc tính | Giá trị |
|-----------|---------|
| Priority | P2 |
| Size | M |
| Phase | 5 |
| Use Case | UC-U9 |

**AC:**
- [ ] Export: documents gốc + metadata + pipeline config → ZIP.
- [ ] Không bao gồm vector embeddings và search index.
- [ ] Limit: 5 exports/ngày per user (soft limit).
- [ ] Admin có thể export audit logs → CSV/JSON.

---

## Tổng hợp theo Phase

| Phase | User Stories | Priority |
|-------|-------------|----------|
| **Phase 1** (Week 1–2) | US-1.1, US-1.2, US-1.3, US-2.1, US-2.2, US-2.3, US-6.1, US-6.2, US-6.3 | P0 |
| **Phase 2** (Week 3–4) | US-2.4, US-3.1, US-3.2, US-3.3, US-3.4 (PDF/Word/Excel), US-3.5 | P1 |
| **Phase 3** (Week 5–6) | US-3.3 (extended), US-3.4 (Image/Audio/HTML/Code) | P1 |
| **Phase 4** (Week 7–8) | US-4.1, US-4.2, US-4.3, US-4.4, US-4.5 | P1 |
| **Phase 5** (Week 9–10) | US-5.1, US-5.2, US-6.4, US-6.5, US-7.1, US-7.2, US-7.3 | P2 |

---

## Changelog

| Version | Ngày | Thay đổi |
|---------|------|----------|
| 1.0 | 09/03/2026 | Tạo mới — 7 epics, 24 user stories với acceptance criteria, mapping phase |
| 1.1 | 10/03/2026 | Cập nhật B2C: US-6.1 và US-6.5 đổi từ SSO provision → self-registration, Admin role tập trung deactivate/ban thay vì onboard thủ công |
