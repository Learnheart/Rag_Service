# User Personas & Use Cases — RAG Service QuickWin

[CẬP NHẬT: 10/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` — Section 3 (Người dùng mục tiêu)

---

## 1. Tổng quan nhóm người dùng

Hệ thống có **2 nhóm người dùng** chính với 2 system role tương ứng:

| Nhóm | Role | Mô tả ngắn |
|------|------|------------|
| System Administrator | Admin | Quản trị hệ thống, user, governance |
| Knowledge Worker | User | Tạo KB, upload docs, config pipeline, truy vấn |

---

## 2. Persona 1 — Admin (System Administrator)

### 2.1 Hồ sơ

| Thuộc tính | Mô tả |
|-----------|-------|
| Tên role | Admin |
| Mô tả | Quản trị viên hệ thống, chịu trách nhiệm quản lý user, cấu hình hệ thống tổng thể, giám sát governance |
| Background | IT Operations, System Administrator, DevOps |
| Tần suất sử dụng | Hàng ngày — giám sát hệ thống; theo yêu cầu — xử lý sự cố, onboarding/offboarding |

### 2.2 Nhu cầu chính

| # | Nhu cầu | Mô tả chi tiết |
|---|---------|----------------|
| A1 | Quản lý user | Tạo/deactivate user, assign role (Admin/User), assign vào group |
| A2 | Phân quyền role | Gán role Admin hoặc User cho từng user, quản lý group membership |
| A3 | Giám sát system-wide | Dashboard tổng quan: active users, KB usage, ingestion health, query metrics, resource utilization |
| A4 | Review DLQ | Xem danh sách documents fail liên tục (>3 retries), xử lý thủ công hoặc retry |
| A5 | Quản lý quota | Thiết lập và điều chỉnh quota hệ thống/per user (KB count, storage, document limit, query rate) |
| A6 | Quản lý tài khoản | Deactivate/ban user với transfer/archive/delete KB options; tạo user thủ công nếu cần; assign group cho user |
| A7 | Review audit logs | Xem immutable audit logs theo thời gian, actor, action type, resource |
| A8 | Usage dashboard | Xem real-time metrics: usage vs quota, queue backlog, worker utilization |
| A9 | Enforce policies | Thiết lập data retention policy, minimum classification level hệ thống, auto-purge schedule |
| A10 | Force purge | Xóa vĩnh viễn documents trong Trash trước khi hết retention period |

### 2.3 Use Cases — Admin

#### UC-A1: Quản lý user mới (B2C — self-registration)

**Mô tả:** User tự đăng ký tài khoản. Admin chỉ can thiệp khi cần assign group hoặc xử lý tài khoản bất thường.

**Luồng chính (user tự đăng ký):**
1. User đăng ký qua email/password hoặc OAuth2 (Google, GitHub).
2. Default role = User.
3. Hệ thống ghi audit log: action=CREATE, resource_type=User.

**Luồng thay thế (Admin tạo thủ công):**
1. Admin truy cập User Management → tạo user mới.
2. Nhập thông tin, default role = User.
3. Thêm user vào groups phù hợp nếu cần.

---

#### UC-A2: Offboarding user

**Mô tả:** Admin xử lý khi user rời tổ chức.

**Luồng chính:**
1. Admin deactivate user → user không thể login, mọi active session bị revoke.
2. Với mỗi KB mà user là owner, Admin chọn 1 trong 3 option:
   - (1) Transfer ownership sang user khác.
   - (2) Archive toàn bộ KB.
   - (3) Delete toàn bộ KB.
3. KB mà user được share → permission tự động bị revoke.
4. Hệ thống ghi audit log cho toàn bộ offboarding actions.

---

#### UC-A3: Giám sát sức khỏe hệ thống

**Mô tả:** Admin theo dõi tình trạng hoạt động hệ thống hàng ngày.

**Luồng chính:**
1. Admin truy cập Admin Monitoring Dashboard.
2. Xem các metrics:
   - Active users (7/30 ngày).
   - KB usage: số KB, tổng documents, tổng storage hệ thống.
   - Ingestion health: documents đang process, success rate, fail rate, DLQ size.
   - Query metrics: queries/day, P50/P95 latency, top queried KBs.
   - Resource utilization: storage vs quota, queue backlog, worker utilization.
   - Audit highlights: recent permission changes, CONFIDENTIAL access, config changes.
3. Khi metric vượt ngưỡng → hệ thống alert tự động.

---

#### UC-A4: Xử lý documents trong DLQ

**Mô tả:** Admin review và xử lý documents fail liên tục.

**Luồng chính:**
1. Admin nhận alert hoặc truy cập DLQ dashboard.
2. Xem danh sách documents fail (>3 retries) với thông tin: step fail, error type, timestamp.
3. Admin quyết định:
   - Retry lại document.
   - Liên hệ user để upload lại file khác.
   - Mark as permanently failed.

---

#### UC-A5: Quản lý quota

**Mô tả:** Admin điều chỉnh giới hạn tài nguyên hệ thống.

**Luồng chính:**
1. Admin truy cập Quota Management.
2. Xem usage hiện tại vs quota hệ thống.
3. Điều chỉnh quota (KB count, storage, documents/KB, document size, query rate, export limit).
4. Hệ thống alert khi đạt 80% bất kỳ quota nào.

---

#### UC-A6: Enforce data governance

**Mô tả:** Admin thiết lập chính sách quản trị dữ liệu cho hệ thống.

**Luồng chính:**
1. Thiết lập data retention policy (configurable hệ thống):
   - Soft-deleted documents: 30 ngày (default).
   - Query logs: 90 ngày.
   - Pipeline logs: 30 ngày.
   - Audit logs: 365 ngày (immutable).
2. Enforce minimum classification level hệ thống (ví dụ: bắt buộc tối thiểu INTERNAL cho một số nhóm).
3. Export audit logs theo time range → CSV/JSON.

---

## 3. Persona 2 — User (Knowledge Worker)

### 3.1 Hồ sơ

| Thuộc tính | Mô tả |
|-----------|-------|
| Tên role | User |
| Mô tả | Người dùng có hiểu biết cơ bản về RAG concepts (chunking, embedding, search) nhưng không cần viết code. Có thể vừa là người tạo KB (owner), vừa là người truy vấn KB của người khác. |
| Background | Data Analysts, Technical PMs, AI-savvy Business Users đã được training |
| Tần suất sử dụng | Hàng ngày — truy vấn KB; hàng tuần — upload tài liệu mới, điều chỉnh pipeline |

### 3.2 Nhu cầu chính

| # | Nhu cầu | Mô tả chi tiết |
|---|---------|----------------|
| U1 | Tự tạo Knowledge Base | Tạo KB mới, đặt tên, chọn visibility (public/private/custom) |
| U2 | Upload & quản lý tài liệu | Upload nhiều loại file, xem trạng thái xử lý, xóa/restore từ Trash |
| U3 | Cấu hình pipeline qua UI | Chọn chunking strategy, embedding model, search mode, reranker, LLM với smart defaults |
| U4 | Smart defaults | Bắt đầu nhanh với config mặc định phù hợp cho loại document, điều chỉnh nâng cao khi cần |
| U5 | Share KB | Share KB cho user/group khác bằng cách cấp permission |
| U6 | Truy vấn KB | Nhập câu hỏi → nhận câu trả lời dựa trên tài liệu, chỉ thấy KB mình có quyền |
| U7 | Retry document lỗi | Chọn document FAILED trên UI → retry từ step bị lỗi |
| U8 | Export KB | Export toàn bộ KB: documents gốc + metadata + pipeline config → ZIP |
| U9 | Gắn data classification | Gắn label CONFIDENTIAL cho KB/document khi chứa tài liệu nhạy cảm |

### 3.3 Use Cases — User (KB Owner)

#### UC-U1: Tạo Knowledge Base mới

**Mô tả:** User tạo KB để lưu trữ và truy vấn tài liệu của mình.

**Luồng chính:**
1. User truy cập dashboard → "Tạo KB mới".
2. Nhập tên KB, mô tả.
3. Chọn visibility: public / private / custom.
4. Nếu custom → chọn users/groups được truy cập.
5. Hệ thống tạo KB với pipeline config mặc định (smart defaults).
6. Audit log: action=CREATE, resource_type=KB.

**Điều kiện tiên quyết:**
- User đã đăng nhập.
- Hệ thống chưa đạt quota KB tối đa cho user.

---

#### UC-U2: Upload tài liệu vào KB

**Mô tả:** User upload files vào KB, hệ thống tự động xử lý qua ingestion pipeline.

**Luồng chính:**
1. User chọn KB → "Upload Documents".
2. Drag & drop hoặc browse files.
3. Hệ thống validate: file type, size (≤200MB), KB exists.
4. Generate document ID: `hash(kb_id + ":" + filename)`.
5. Kiểm tra conflict:
   - **Không tồn tại** → CREATE: tạo record + upload MinIO + push Ingestion Queue.
   - **Đã tồn tại, active** → CONFLICT: return 409 với options (SKIP/RENAME/REPLACE).
   - **Đã tồn tại, inactive** → REACTIVATE: kích hoạt lại + update content.
6. User chọn document permission (public/private/custom, default: inherit từ KB).
7. Document vào Ingestion Queue → Worker xử lý sequential: Parser → Content Segmenter → Chunker → Embedder → Indexer.
8. User theo dõi tiến độ qua UI (progress bar).

**Xử lý lỗi:**
- Mỗi step retry tối đa 3 lần (exponential backoff: 2s → 4s → 8s).
- Fail sau 3 lần → document status = `FAILED` với error message chi tiết.
- Fail >3 retries → đẩy vào DLQ.
- Partial failure (95/100 chunks OK) → status = `PARTIAL_FAILED`, cho phép retry chỉ chunks lỗi.

---

#### UC-U3: Cấu hình Ingestion Pipeline

**Mô tả:** User tùy chỉnh cách xử lý tài liệu cho KB.

**Luồng chính:**
1. User truy cập KB → "Pipeline Config".
2. Hệ thống hiển thị config hiện tại với smart defaults.
3. User có thể điều chỉnh từng bước:
   - **Chunking**: strategy (recursive_semantic / row_group / ast_semantic / adaptive), chunk_size (128–2048), overlap (0–200).
   - **Embedding**: model tự động theo content type, hoặc override.
   - **Indexing**: method (Auto/HNSW/IVF Flat/Flat), target DB (Milvus/ES/Both).
4. Lưu config → áp dụng cho documents upload sau.
5. Tùy chọn: re-process documents hiện có với config mới.

---

#### UC-U4: Cấu hình Retrieval Pipeline

**Mô tả:** User tùy chỉnh cách truy vấn KB.

**Luồng chính:**
1. User truy cập KB → "Retrieval Config".
2. Chọn search strategy: Semantic / Text / Hybrid (recommended).
3. Nếu Hybrid → config vector weight (default 0.6).
4. Optional: bật query expansion, query rewrite, language detection.
5. Chọn Top K (default 10).
6. Optional: bật Reranking (BGE Reranker v2 M3).
7. Chọn LLM (GPT-4 default).
8. Lưu config.

---

#### UC-U5: Share KB cho user/group khác

**Mô tả:** KB owner chia sẻ quyền truy cập KB.

**Luồng chính:**
1. User truy cập KB → "Sharing & Permissions".
2. Thêm users hoặc groups được phép truy cập.
3. Chọn permission level cho từng user/group.
4. Lưu → users được share có thể thấy và truy vấn KB.
5. Audit log: action=SHARE, resource_type=KB, details=users/groups granted.

---

#### UC-U6: Xóa và khôi phục tài liệu

**Mô tả:** User xóa tài liệu (soft delete) và khôi phục từ Trash.

**Luồng xóa:**
1. User chọn document → "Xóa".
2. Hệ thống soft delete: `is_active = FALSE`, `deleted_at = NOW()`.
3. Document chuyển vào Trash, chunks đánh dấu `is_active = FALSE`.
4. File vẫn còn trong MinIO.

**Luồng khôi phục:**
1. User truy cập Trash → chọn document → "Restore".
2. Set `is_active = TRUE`, chunks được reactivate.
3. Không cần upload lại hay re-process.

**Auto-purge:**
- Sau retention period (30 ngày, configurable hệ thống) → auto purge: xóa vĩnh viễn khỏi MinIO, Milvus, ES, PostgreSQL.

---

### 3.4 Use Cases — User (Người truy vấn)

#### UC-U7: Truy vấn Knowledge Base

**Mô tả:** User đặt câu hỏi và nhận câu trả lời dựa trên tài liệu.

**Luồng chính (Sync):**
1. User chọn KB mình có quyền truy cập.
2. Nhập câu hỏi vào ô query.
3. Hệ thống kiểm tra KB permission (Layer 1).
4. Request vào Retrieval Queue → Worker xử lý sequential:
   - Query Processor (optional: expansion, rewrite).
   - Embedder: embed query.
   - Searcher: Milvus (vector) + ES (fulltext) + RRF fusion + permission filter + is_active filter.
   - Reranker (optional).
   - LLM: sinh câu trả lời từ context.
5. Trả về: câu trả lời + source documents + relevance scores.
6. Log metadata: retrieved chunks, scores, answer, latency.

**Luồng thay thế (Async):**
1. User gửi query async → nhận job_id.
2. Polling `GET /api/v1/jobs/{job_id}` để kiểm tra trạng thái.
3. Khi hoàn thành → lấy kết quả.

**Xử lý lỗi:**
- Embedding timeout: 5s, retry 2 lần.
- Vector Search timeout: 3s.
- Fulltext Search timeout: 3s.
- Reranker timeout: 5s, skip nếu down.
- LLM timeout: 30s.
- Graceful degradation: nếu 1 search engine down → fallback sang engine còn lại.
- Trả structured error (error code + message + suggestion), không fail im lặng.

---

#### UC-U8: Retry document lỗi

**Mô tả:** User retry document bị FAILED từ UI.

**Luồng chính:**
1. User xem danh sách documents, thấy document status = `FAILED`.
2. Xem chi tiết lỗi: step nào fail, error type, timestamp.
3. Nhấn "Retry" → hệ thống trigger retry từ step bị lỗi (không chạy lại từ đầu).
4. Nếu PARTIAL_FAILED → chỉ retry chunks lỗi.

---

#### UC-U9: Export Knowledge Base

**Mô tả:** KB owner export toàn bộ KB.

**Luồng chính:**
1. User chọn KB → "Export".
2. Hệ thống đóng gói: documents gốc + metadata + pipeline config → ZIP.
3. Export **không** bao gồm vector embeddings và search index (sẽ re-generate khi import).
4. User download file ZIP.

**Giới hạn:** 5 exports/ngày per user (soft limit).

---

## 4. Ma trận Use Case × Role

| Use Case | Admin | User (Owner) | User (Shared) |
|----------|-------|-------------|---------------|
| UC-A1: Onboarding user | ✅ | — | — |
| UC-A2: Offboarding user | ✅ | — | — |
| UC-A3: Giám sát hệ thống | ✅ | — | — |
| UC-A4: Xử lý DLQ | ✅ | — | — |
| UC-A5: Quản lý quota | ✅ | — | — |
| UC-A6: Enforce governance | ✅ | — | — |
| UC-U1: Tạo KB | — | ✅ | — |
| UC-U2: Upload tài liệu | — | ✅ | — |
| UC-U3: Config Ingestion | — | ✅ | — |
| UC-U4: Config Retrieval | — | ✅ | — |
| UC-U5: Share KB | — | ✅ | — |
| UC-U6: Xóa/Restore docs | — | ✅ | — |
| UC-U7: Truy vấn KB | — | ✅ | ✅ |
| UC-U8: Retry document lỗi | — | ✅ | — |
| UC-U9: Export KB | — | ✅ | — |

---

## Changelog

| Version | Ngày | Thay đổi |
|---------|------|----------|
| 1.0 | 09/03/2026 | Tạo mới — 2 personas, 15 use cases chi tiết dựa trên project brief v2.1 |
| 1.1 | 10/03/2026 | Cập nhật B2C: UC-A1 từ SSO-provision → self-registration flow, Admin A6 từ onboarding/offboarding → quản lý tài khoản |
