# Mô hình Dữ liệu & Lược đồ Cơ sở dữ liệu

[CẬP NHẬT: 15/03/2026]

---

## Mục lục

- [1. Tổng quan](#1-tổng-quan)
- [2. PostgreSQL — Lược đồ quan hệ](#2-postgresql--lược-đồ-quan-hệ)
  - [2.1 Nhóm bảng Quản lý Người dùng](#21-nhóm-bảng-quản-lý-người-dùng)
  - [2.2 Nhóm bảng Dữ liệu RAG](#22-nhóm-bảng-dữ-liệu-rag)
  - [2.3 Nhóm bảng Pipeline](#23-nhóm-bảng-pipeline)
  - [2.4 Nhóm bảng Kiểm toán](#24-nhóm-bảng-kiểm-toán)
- [3. Milvus — Bộ sưu tập Vector](#3-milvus--bộ-sưu-tập-vector)
- [4. Elasticsearch — Chỉ mục Fulltext](#4-elasticsearch--chỉ-mục-fulltext)
- [5. Mối quan hệ giữa các hệ thống lưu trữ](#5-mối-quan-hệ-giữa-các-hệ-thống-lưu-trữ)
- [6. Quy ước & Ràng buộc chung](#6-quy-ước--ràng-buộc-chung)

---

## 1. Tổng quan

Hệ thống RAG Service QuickWin sử dụng **4 hệ thống lưu trữ dữ liệu** với vai trò bổ trợ cho nhau:

| Hệ thống | Vai trò chính | Loại dữ liệu |
|---|---|---|
| **PostgreSQL 15+** | Cơ sở dữ liệu quan hệ chính | Metadata, cấu hình, quản lý người dùng, kiểm toán |
| **Milvus 2.3+** | Cơ sở dữ liệu vector | Embedding vectors của các chunk |
| **Elasticsearch 8.x** | Chỉ mục tìm kiếm fulltext | Nội dung văn bản của các chunk |
| **MinIO** | Lưu trữ file gốc | File tài liệu gốc do người dùng tải lên |

Mối liên kết chính giữa các hệ thống dựa trên các khóa: `chunk_id`, `document_id`, `kb_id`, `user_id` — đảm bảo tính nhất quán xuyên suốt các tầng lưu trữ.

---

## 2. PostgreSQL — Lược đồ quan hệ

### 2.1 Nhóm bảng Quản lý Người dùng

#### Bảng `users`

Lưu trữ thông tin tất cả người dùng hệ thống. Hỗ trợ đăng nhập bằng email/password và OAuth2 (Google, GitHub).

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY`, `DEFAULT gen_random_uuid()` | Định danh duy nhất người dùng |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE` | Địa chỉ email, dùng làm username đăng nhập |
| `password_hash` | `VARCHAR(255)` | `NULLABLE` | Mật khẩu đã hash (NULL nếu dùng OAuth) |
| `display_name` | `VARCHAR(100)` | `NOT NULL` | Tên hiển thị của người dùng |
| `role` | `VARCHAR(20)` | `NOT NULL`, `DEFAULT 'user'` | Vai trò hệ thống: `admin` hoặc `user` |
| `status` | `VARCHAR(20)` | `NOT NULL`, `DEFAULT 'ACTIVE'` | Trạng thái tài khoản |
| `oauth_provider` | `VARCHAR(50)` | `NULLABLE` | Nhà cung cấp OAuth: `google`, `github`, hoặc `NULL` (email/password) |
| `oauth_id` | `VARCHAR(255)` | `NULLABLE` | ID từ nhà cung cấp OAuth |
| `avatar_url` | `VARCHAR(500)` | `NULLABLE` | URL ảnh đại diện |
| `last_login_at` | `TIMESTAMP WITH TIME ZONE` | `NULLABLE` | Thời điểm đăng nhập gần nhất |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm tạo tài khoản |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm cập nhật gần nhất |

**Giá trị enum cho `status`:**

| Giá trị | Mô tả |
|---|---|
| `ACTIVE` | Tài khoản hoạt động bình thường |
| `DORMANT` | Tài khoản không đăng nhập trong 90 ngày, đang chờ Admin review |
| `DEACTIVATED` | Tài khoản đã bị vô hiệu hóa bởi Admin |
| `BANNED` | Tài khoản bị cấm truy cập hệ thống |

**Chỉ mục (Indexes):**

```sql
CREATE UNIQUE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_status ON users(status);
CREATE INDEX idx_users_oauth ON users(oauth_provider, oauth_id);
CREATE INDEX idx_users_last_login ON users(last_login_at);
```

---

#### Bảng `roles`

Định nghĩa các vai trò trong hệ thống. Phiên bản hiện tại chỉ sử dụng 2 vai trò: `admin` và `user`.

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY` | Định danh duy nhất vai trò |
| `name` | `VARCHAR(50)` | `NOT NULL`, `UNIQUE` | Tên vai trò: `admin`, `user` |
| `description` | `TEXT` | `NULLABLE` | Mô tả chi tiết vai trò |
| `permissions` | `JSONB` | `NOT NULL`, `DEFAULT '{}'` | Danh sách quyền hạn dạng JSON |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm tạo |

---

#### Bảng `user_roles`

Bảng trung gian liên kết giữa `users` và `roles` (quan hệ nhiều-nhiều).

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `user_id` | `UUID` | `NOT NULL`, `FK → users(id)` | Tham chiếu đến người dùng |
| `role_id` | `UUID` | `NOT NULL`, `FK → roles(id)` | Tham chiếu đến vai trò |
| `assigned_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm gán vai trò |
| `assigned_by` | `UUID` | `NULLABLE`, `FK → users(id)` | Người gán vai trò (Admin) |

**Khóa chính:** `PRIMARY KEY (user_id, role_id)`

---

#### Bảng `groups`

Quản lý nhóm người dùng, phục vụ phân quyền truy cập Knowledge Base theo nhóm.

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY` | Định danh duy nhất nhóm |
| `name` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE` | Tên nhóm |
| `description` | `TEXT` | `NULLABLE` | Mô tả nhóm |
| `created_by` | `UUID` | `NOT NULL`, `FK → users(id)` | Người tạo nhóm (Admin) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm tạo |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm cập nhật |

---

#### Bảng `user_groups`

Bảng trung gian liên kết giữa `users` và `groups` (quan hệ nhiều-nhiều).

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `user_id` | `UUID` | `NOT NULL`, `FK → users(id)` | Tham chiếu đến người dùng |
| `group_id` | `UUID` | `NOT NULL`, `FK → groups(id)` | Tham chiếu đến nhóm |
| `joined_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm tham gia nhóm |
| `added_by` | `UUID` | `NULLABLE`, `FK → users(id)` | Người thêm vào nhóm |

**Khóa chính:** `PRIMARY KEY (user_id, group_id)`

---

### 2.2 Nhóm bảng Dữ liệu RAG

#### Bảng `knowledge_bases`

Lưu trữ thông tin các Knowledge Base do người dùng tạo. Mỗi KB là một đơn vị quản lý tài liệu và pipeline riêng biệt.

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY` | Định danh duy nhất KB |
| `user_id` | `UUID` | `NOT NULL`, `FK → users(id)` | Owner — người tạo KB |
| `name` | `VARCHAR(255)` | `NOT NULL` | Tên Knowledge Base |
| `description` | `TEXT` | `NULLABLE` | Mô tả mục đích và nội dung KB |
| `visibility` | `VARCHAR(20)` | `NOT NULL`, `DEFAULT 'private'` | Phạm vi hiển thị |
| `classification_level` | `VARCHAR(20)` | `NOT NULL`, `DEFAULT 'INTERNAL'` | Mức phân loại bảo mật dữ liệu |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | Trạng thái hoạt động |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm tạo |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm cập nhật |

**Giá trị enum cho `visibility`:**

| Giá trị | Mô tả |
|---|---|
| `public` | Mọi người dùng trong hệ thống đều có thể truy cập |
| `private` | Chỉ owner mới có thể truy cập |
| `custom` | Chỉ các user/group được cấp quyền rõ ràng mới truy cập được |

**Giá trị enum cho `classification_level`:**

| Giá trị | Mô tả | Quy tắc áp dụng |
|---|---|---|
| `PUBLIC` | Tài liệu công khai | Mặc định cho KB có `visibility = public` |
| `INTERNAL` | Tài liệu nội bộ | Mặc định cho KB có `visibility = private` hoặc `custom` |
| `CONFIDENTIAL` | Tài liệu nhạy cảm | Owner gắn thủ công; mọi truy cập đều được ghi audit log |

**Chỉ mục:**

```sql
CREATE INDEX idx_kb_user_id ON knowledge_bases(user_id);
CREATE INDEX idx_kb_visibility ON knowledge_bases(visibility);
CREATE INDEX idx_kb_classification ON knowledge_bases(classification_level);
CREATE INDEX idx_kb_is_active ON knowledge_bases(is_active);
```

---

#### Bảng `uploaded_documents`

Quản lý tài liệu đã tải lên. ID được sinh bằng hash xác định (deterministic) từ `kb_id + filename` để phát hiện trùng lặp.

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `VARCHAR(64)` | `PRIMARY KEY` | `hash(kb_id + ":" + filename)` — deterministic ID |
| `kb_id` | `UUID` | `NOT NULL`, `FK → knowledge_bases(id)` | Knowledge Base chứa tài liệu |
| `filename` | `VARCHAR(500)` | `NOT NULL` | Tên file gốc |
| `file_type` | `VARCHAR(50)` | `NOT NULL` | Loại file: `pdf`, `docx`, `xlsx`, `png`, `mp3`, `html`, `py`, v.v. |
| `file_size` | `BIGINT` | `NOT NULL` | Dung lượng file (bytes) |
| `minio_path` | `VARCHAR(1000)` | `NOT NULL` | Đường dẫn lưu trữ trên MinIO |
| `status` | `VARCHAR(30)` | `NOT NULL`, `DEFAULT 'PENDING'` | Trạng thái xử lý trong pipeline |
| `content_type_detected` | `VARCHAR(30)` | `NULLABLE` | Loại nội dung phát hiện tự động: `TEXT`, `TABLE`, `CODE`, `IMAGE_TEXT`, `MIXED` |
| `error_message` | `TEXT` | `NULLABLE` | Thông tin lỗi chi tiết khi xử lý thất bại |
| `error_step` | `VARCHAR(50)` | `NULLABLE` | Bước xử lý bị lỗi: `parse`, `segment`, `chunk`, `embed`, `index` |
| `retry_count` | `INTEGER` | `NOT NULL`, `DEFAULT 0` | Số lần đã retry |
| `chunk_count` | `INTEGER` | `NOT NULL`, `DEFAULT 0` | Tổng số chunk đã tạo thành công |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | `FALSE` khi bị soft delete |
| `deleted_at` | `TIMESTAMP WITH TIME ZONE` | `NULLABLE` | Thời điểm soft delete (nằm trong Trash) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm upload |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm cập nhật |

**Giá trị enum cho `status`:**

| Giá trị | Mô tả | Chuyển tiếp |
|---|---|---|
| `PENDING` | Đang chờ xử lý trong queue | → `PROCESSING` |
| `PROCESSING` | Đang được worker xử lý | → `COMPLETED` / `FAILED` / `PARTIAL_FAILED` |
| `COMPLETED` | Xử lý hoàn tất, mọi chunk đã được index | Trạng thái cuối (thành công) |
| `FAILED` | Xử lý thất bại sau tối đa 3 lần retry | → `PENDING` (manual retry) |
| `PARTIAL_FAILED` | Một phần chunk thất bại, phần còn lại thành công | → `PENDING` (retry chỉ chunk lỗi) |
| `ARCHIVED` | Tài liệu đã lưu trữ, không tham gia tìm kiếm | → `COMPLETED` (restore) |
| `SOFT_DELETED` | Nằm trong Trash, chờ purge | → `COMPLETED` (restore) / `PURGED` (auto) |

**Ràng buộc UNIQUE:** `UNIQUE (kb_id, filename)` — mỗi file chỉ tồn tại một lần trong một KB.

**Chỉ mục:**

```sql
CREATE INDEX idx_docs_kb_id ON uploaded_documents(kb_id);
CREATE INDEX idx_docs_status ON uploaded_documents(status);
CREATE INDEX idx_docs_is_active ON uploaded_documents(is_active);
CREATE INDEX idx_docs_deleted_at ON uploaded_documents(deleted_at) WHERE deleted_at IS NOT NULL;
CREATE INDEX idx_docs_file_type ON uploaded_documents(file_type);
```

---

#### Bảng `chunks`

Lưu trữ các chunk đã được tách từ tài liệu. Mỗi chunk tương ứng với một bản ghi trong Milvus (vector) và Elasticsearch (fulltext).

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY` | Định danh duy nhất chunk |
| `document_id` | `VARCHAR(64)` | `NOT NULL`, `FK → uploaded_documents(id)` | Tài liệu nguồn |
| `kb_id` | `UUID` | `NOT NULL`, `FK → knowledge_bases(id)` | Knowledge Base chứa chunk (denormalized để tối ưu query) |
| `content` | `TEXT` | `NOT NULL` | Nội dung văn bản của chunk |
| `content_type` | `VARCHAR(20)` | `NOT NULL` | Loại nội dung: `TEXT`, `TABLE`, `CODE`, `IMAGE_TEXT`, `MIXED` |
| `chunk_index` | `INTEGER` | `NOT NULL` | Thứ tự chunk trong tài liệu (bắt đầu từ 0) |
| `metadata` | `JSONB` | `NOT NULL`, `DEFAULT '{}'` | Metadata mở rộng (xem chi tiết bên dưới) |
| `token_count` | `INTEGER` | `NULLABLE` | Số lượng token trong chunk |
| `embedding_model` | `VARCHAR(100)` | `NULLABLE` | Model embedding đã sử dụng |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | `FALSE` khi tài liệu bị soft delete hoặc chunk bị vô hiệu |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm tạo |

**Cấu trúc trường `metadata` (JSONB):**

```json
{
  "source_page": 5,
  "source_position": { "start": 1200, "end": 1850 },
  "context_before": "Đoạn văn bản trước chunk...",
  "context_after": "Đoạn văn bản sau chunk...",
  "title": "Tiêu đề section chứa chunk",
  "language": "vi",
  "chunking_method": "recursive_semantic",
  "original_filename": "bao_cao_q3.pdf"
}
```

**Chỉ mục:**

```sql
CREATE INDEX idx_chunks_document_id ON chunks(document_id);
CREATE INDEX idx_chunks_kb_id ON chunks(kb_id);
CREATE INDEX idx_chunks_content_type ON chunks(content_type);
CREATE INDEX idx_chunks_is_active ON chunks(is_active);
CREATE INDEX idx_chunks_doc_index ON chunks(document_id, chunk_index);
CREATE INDEX idx_chunks_metadata ON chunks USING GIN(metadata);
```

---

### 2.3 Nhóm bảng Pipeline

#### Bảng `ingestion_pipelines`

Lưu trữ cấu hình pipeline xử lý dữ liệu đầu vào (ingestion). Mỗi KB có thể liên kết với một ingestion pipeline riêng.

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY` | Định danh duy nhất pipeline |
| `kb_id` | `UUID` | `NOT NULL`, `FK → knowledge_bases(id)` | KB sử dụng pipeline này |
| `name` | `VARCHAR(255)` | `NOT NULL` | Tên pipeline |
| `config` | `JSONB` | `NOT NULL` | Cấu hình đầy đủ: parser, chunking, embedding, indexing |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | Pipeline đang được sử dụng hay không |
| `created_by` | `UUID` | `NOT NULL`, `FK → users(id)` | Người tạo |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm tạo |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm cập nhật |

**Cấu trúc trường `config` (JSONB):**

Xem chi tiết cấu hình tại tài liệu [02_ingestion_pipeline.md](./02_ingestion_pipeline.md).

---

#### Bảng `retrieval_pipelines`

Lưu trữ cấu hình pipeline truy vấn (retrieval). Mỗi KB có thể có cấu hình retrieval riêng.

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY` | Định danh duy nhất pipeline |
| `kb_id` | `UUID` | `NOT NULL`, `FK → knowledge_bases(id)` | KB sử dụng pipeline này |
| `name` | `VARCHAR(255)` | `NOT NULL` | Tên pipeline |
| `config` | `JSONB` | `NOT NULL` | Cấu hình: query processing, embedding, search, reranking, LLM |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | Pipeline đang được sử dụng hay không |
| `created_by` | `UUID` | `NOT NULL`, `FK → users(id)` | Người tạo |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm tạo |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm cập nhật |

**Cấu trúc trường `config` (JSONB):**

Xem chi tiết cấu hình tại tài liệu [03_retrieval_pipeline.md](./03_retrieval_pipeline.md).

---

#### Bảng `pipeline_runs`

Theo dõi lịch sử thực thi pipeline (cả ingestion và retrieval).

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY` | Định danh duy nhất của lần chạy |
| `pipeline_id` | `UUID` | `NOT NULL` | Tham chiếu đến pipeline (ingestion hoặc retrieval) |
| `pipeline_type` | `VARCHAR(20)` | `NOT NULL` | Loại pipeline: `ingestion` hoặc `retrieval` |
| `status` | `VARCHAR(20)` | `NOT NULL`, `DEFAULT 'PENDING'` | Trạng thái: `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED` |
| `request_payload` | `JSONB` | `NOT NULL` | Nội dung request gốc |
| `result` | `JSONB` | `NULLABLE` | Kết quả thực thi |
| `error_message` | `TEXT` | `NULLABLE` | Thông tin lỗi (nếu có) |
| `started_at` | `TIMESTAMP WITH TIME ZONE` | `NULLABLE` | Thời điểm bắt đầu xử lý |
| `completed_at` | `TIMESTAMP WITH TIME ZONE` | `NULLABLE` | Thời điểm hoàn thành |
| `duration_ms` | `INTEGER` | `NULLABLE` | Tổng thời gian xử lý (milliseconds) |
| `correlation_id` | `UUID` | `NOT NULL` | ID liên kết xuyên suốt pipeline, phục vụ tracing |
| `user_id` | `UUID` | `NOT NULL`, `FK → users(id)` | Người dùng khởi tạo |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm tạo bản ghi |

**Chỉ mục:**

```sql
CREATE INDEX idx_runs_pipeline_id ON pipeline_runs(pipeline_id);
CREATE INDEX idx_runs_status ON pipeline_runs(status);
CREATE INDEX idx_runs_user_id ON pipeline_runs(user_id);
CREATE INDEX idx_runs_correlation ON pipeline_runs(correlation_id);
CREATE INDEX idx_runs_created_at ON pipeline_runs(created_at DESC);
```

---

### 2.4 Nhóm bảng Kiểm toán

#### Bảng `audit_logs`

Ghi nhật ký kiểm toán bất biến (immutable) cho mọi thao tác quan trọng trong hệ thống. Bảng này **không cho phép UPDATE hoặc DELETE** — chỉ INSERT.

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY` | Định danh duy nhất bản ghi audit |
| `timestamp` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, `DEFAULT NOW()` | Thời điểm xảy ra hành động |
| `actor_id` | `UUID` | `NOT NULL`, `FK → users(id)` | Người dùng thực hiện hành động |
| `actor_role` | `VARCHAR(20)` | `NOT NULL` | Vai trò của người thực hiện: `admin` hoặc `user` |
| `action` | `VARCHAR(50)` | `NOT NULL` | Loại hành động |
| `resource_type` | `VARCHAR(50)` | `NOT NULL` | Loại tài nguyên bị tác động |
| `resource_id` | `VARCHAR(255)` | `NOT NULL` | ID của tài nguyên bị tác động |
| `details` | `JSONB` | `NOT NULL`, `DEFAULT '{}'` | Chi tiết thay đổi (before/after cho UPDATE, permissions cho SHARE, v.v.) |
| `ip_address` | `INET` | `NULLABLE` | Địa chỉ IP của người thực hiện |
| `correlation_id` | `UUID` | `NULLABLE` | ID liên kết với request (trace xuyên suốt pipeline) |

**Giá trị cho `action`:**

| Nhóm | Các hành động |
|---|---|
| Knowledge Base | `CREATE`, `UPDATE`, `DELETE`, `ARCHIVE`, `RESTORE`, `VISIBILITY_CHANGE`, `EXPORT` |
| Document | `UPLOAD`, `DELETE`, `RESTORE`, `PURGE`, `RETRY_FAILED`, `ACCESS_CONFIDENTIAL`, `DOWNLOAD` |
| Permission | `SHARE_KB`, `REVOKE_SHARE`, `PERMISSION_CHANGE` |
| Pipeline Config | `CONFIG_CHANGE` (chunking strategy, embedding model, search config, reranker config) |
| User Management | `USER_CREATE`, `USER_DEACTIVATE`, `USER_BAN`, `ROLE_CHANGE`, `USER_OFFBOARD` |
| Query | `QUERY_CONFIDENTIAL` (ghi query text + danh sách tài liệu trả về cho KB CONFIDENTIAL) |
| System | `RETENTION_POLICY_CHANGE`, `SYSTEM_CONFIG_CHANGE`, `FORCE_PURGE` |

**Giá trị cho `resource_type`:**

`KB`, `Document`, `User`, `Pipeline_Config`, `Group`, `System`

**Chỉ mục:**

```sql
CREATE INDEX idx_audit_timestamp ON audit_logs(timestamp DESC);
CREATE INDEX idx_audit_actor ON audit_logs(actor_id);
CREATE INDEX idx_audit_action ON audit_logs(action);
CREATE INDEX idx_audit_resource ON audit_logs(resource_type, resource_id);
CREATE INDEX idx_audit_correlation ON audit_logs(correlation_id);
```

**Chính sách retention:** 365 ngày (có thể cấu hình). Bản ghi audit **không được phép xóa hoặc sửa** trong thời gian retention, đảm bảo tuân thủ yêu cầu compliance.

---

## 3. Milvus — Bộ sưu tập Vector

Hệ thống sử dụng chiến lược **multi-collection**: mỗi loại nội dung (text, table, code) được lưu trong một collection riêng, tối ưu cho việc sử dụng embedding model khác nhau.

### Collection `kb_text`

Lưu trữ embedding vector cho chunk loại `TEXT` và `IMAGE_TEXT`.

| Trường | Kiểu dữ liệu | Mô tả |
|---|---|---|
| `chunk_id` | `VARCHAR(36)` | **Primary Key** — tương ứng với `chunks.id` trong PostgreSQL |
| `embedding` | `FLOAT_VECTOR(3072)` | Vector embedding 3072 chiều (model: jinaai-v3) |
| `document_id` | `VARCHAR(64)` | Tham chiếu đến tài liệu nguồn |
| `kb_id` | `VARCHAR(36)` | Tham chiếu đến Knowledge Base |
| `user_id` | `VARCHAR(36)` | Owner của KB, phục vụ permission filter |
| `is_active` | `BOOL` | Trạng thái hoạt động — dùng để filter khi search |

**Cấu hình collection:**

| Thuộc tính | Giá trị |
|---|---|
| Index Type | `AUTOINDEX` |
| Metric Type | `COSINE` |
| Partition Key | `source_id` (cho phép tìm kiếm trong phạm vi KB cụ thể) |
| Consistency Level | `Bounded Staleness` |

---

### Collection `kb_table`

Lưu trữ embedding vector cho chunk loại `TABLE` (dữ liệu có cấu trúc, bảng biểu).

| Trường | Kiểu dữ liệu | Mô tả |
|---|---|---|
| `chunk_id` | `VARCHAR(36)` | **Primary Key** |
| `embedding` | `FLOAT_VECTOR(3072)` | Vector embedding 3072 chiều (model: embed-multilingual-v3.0) |
| `document_id` | `VARCHAR(64)` | Tham chiếu đến tài liệu nguồn |
| `kb_id` | `VARCHAR(36)` | Tham chiếu đến Knowledge Base |
| `user_id` | `VARCHAR(36)` | Owner của KB |
| `is_active` | `BOOL` | Trạng thái hoạt động |

**Cấu hình collection:**

| Thuộc tính | Giá trị |
|---|---|
| Index Type | `AUTOINDEX` |
| Metric Type | `COSINE` |
| Partition Key | `source_id` |
| Consistency Level | `Bounded Staleness` |

---

### Collection `kb_code`

Lưu trữ embedding vector cho chunk loại `CODE` (mã nguồn).

| Trường | Kiểu dữ liệu | Mô tả |
|---|---|---|
| `chunk_id` | `VARCHAR(36)` | **Primary Key** |
| `embedding` | `FLOAT_VECTOR(3072)` | Vector embedding 3072 chiều (model: voyage_code) |
| `document_id` | `VARCHAR(64)` | Tham chiếu đến tài liệu nguồn |
| `kb_id` | `VARCHAR(36)` | Tham chiếu đến Knowledge Base |
| `user_id` | `VARCHAR(36)` | Owner của KB |
| `is_active` | `BOOL` | Trạng thái hoạt động |

**Cấu hình collection:**

| Thuộc tính | Giá trị |
|---|---|
| Index Type | `AUTOINDEX` |
| Metric Type | `COSINE` |
| Partition Key | `language` (ngôn ngữ lập trình: `python`, `javascript`, `java`, v.v.) |
| Consistency Level | `Bounded Staleness` |

---

### Tổng hợp Milvus Collections

| Collection | Embedding Model | Dimension | Partition Key | Nội dung |
|---|---|---|---|---|
| `kb_text` | jinaai-v3 | 3072 | `source_id` | Văn bản thuần, chú thích ảnh (IMAGE_TEXT) |
| `kb_table` | embed-multilingual-v3.0 | 3072 | `source_id` | Dữ liệu bảng, dữ liệu có cấu trúc |
| `kb_code` | voyage_code | 3072 | `language` | Mã nguồn |

---

## 4. Elasticsearch — Chỉ mục Fulltext

Mỗi loại nội dung có một index riêng trên Elasticsearch, với analyzer phù hợp.

### Index `kb_text_keyword`

Chỉ mục fulltext cho chunk loại `TEXT` và `IMAGE_TEXT`, sử dụng Vietnamese analyzer.

| Trường | Kiểu dữ liệu | Analyzer | Mô tả |
|---|---|---|---|
| `chunk_id` | `keyword` | — | **Document ID** (tương ứng `chunks.id`) |
| `content` | `text` | `vietnamese` | Nội dung văn bản, hỗ trợ tìm kiếm tiếng Việt |
| `document_id` | `keyword` | — | Tham chiếu tài liệu nguồn |
| `kb_id` | `keyword` | — | Tham chiếu Knowledge Base |
| `user_id` | `keyword` | — | Owner của KB |
| `is_active` | `boolean` | — | Trạng thái hoạt động |
| `metadata` | `object` | — | Metadata mở rộng (title, page, v.v.) |

**Cấu hình index mapping:**

```json
{
  "settings": {
    "analysis": {
      "analyzer": {
        "vietnamese": {
          "type": "custom",
          "tokenizer": "icu_tokenizer",
          "filter": ["icu_folding", "lowercase"]
        }
      }
    },
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "chunk_id": { "type": "keyword" },
      "content": { "type": "text", "analyzer": "vietnamese" },
      "document_id": { "type": "keyword" },
      "kb_id": { "type": "keyword" },
      "user_id": { "type": "keyword" },
      "is_active": { "type": "boolean" },
      "metadata": {
        "type": "object",
        "properties": {
          "title": { "type": "text", "analyzer": "vietnamese", "boost": 1.5 }
        }
      }
    }
  }
}
```

---

### Index `kb_table_keyword`

Chỉ mục fulltext cho chunk loại `TABLE`, sử dụng standard analyzer.

| Trường | Kiểu dữ liệu | Analyzer | Mô tả |
|---|---|---|---|
| `chunk_id` | `keyword` | — | **Document ID** |
| `content` | `text` | `standard` | Nội dung bảng (dạng Markdown table) |
| `document_id` | `keyword` | — | Tham chiếu tài liệu nguồn |
| `kb_id` | `keyword` | — | Tham chiếu Knowledge Base |
| `user_id` | `keyword` | — | Owner của KB |
| `is_active` | `boolean` | — | Trạng thái hoạt động |

---

### Index `kb_code_keyword`

Chỉ mục fulltext cho chunk loại `CODE`, sử dụng standard analyzer.

| Trường | Kiểu dữ liệu | Analyzer | Mô tả |
|---|---|---|---|
| `chunk_id` | `keyword` | — | **Document ID** |
| `content` | `text` | `standard` | Nội dung mã nguồn |
| `document_id` | `keyword` | — | Tham chiếu tài liệu nguồn |
| `kb_id` | `keyword` | — | Tham chiếu Knowledge Base |
| `user_id` | `keyword` | — | Owner của KB |
| `is_active` | `boolean` | — | Trạng thái hoạt động |

---

### Tổng hợp Elasticsearch Indices

| Index | Analyzer | Nội dung | Ghi chú |
|---|---|---|---|
| `kb_text_keyword` | `vietnamese` | Văn bản thuần, chú thích ảnh | Hỗ trợ tìm kiếm tiếng Việt có dấu |
| `kb_table_keyword` | `standard` | Dữ liệu bảng | Standard tokenizer cho dữ liệu có cấu trúc |
| `kb_code_keyword` | `standard` | Mã nguồn | Standard tokenizer cho code |

---

## 5. Mối quan hệ giữa các hệ thống lưu trữ

```
┌─────────────────────────────────────────────────────────────────────┐
│                    LIÊN KẾT DỮ LIỆU GIỮA CÁC HỆ THỐNG            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  PostgreSQL (Nguồn chân lý - Source of Truth)                       │
│  ├── users ──┐                                                      │
│  ├── knowledge_bases ← user_id ──┘                                  │
│  ├── uploaded_documents ← kb_id ──┘                                 │
│  └── chunks ← document_id, kb_id ──┘                               │
│         │                                                            │
│         │  chunk.id ═══════════════════╗                             │
│         │                              ║                             │
│         ▼                              ▼                             │
│  Milvus (Vector)              Elasticsearch (Fulltext)              │
│  ├── kb_text.chunk_id         ├── kb_text_keyword.chunk_id          │
│  ├── kb_table.chunk_id        ├── kb_table_keyword.chunk_id         │
│  └── kb_code.chunk_id         └── kb_code_keyword.chunk_id          │
│                                                                      │
│  MinIO (File Storage)                                               │
│  └── rag-storage/{kb_id}/documents/{doc_id_hash}.{ext}             │
│         ▲                                                            │
│         └── uploaded_documents.minio_path                           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

**Nguyên tắc nhất quán:**

1. **PostgreSQL là nguồn chân lý (Source of Truth)** — mọi metadata, trạng thái, và cấu hình đều nằm trong PostgreSQL.
2. **Milvus và Elasticsearch có thể rebuild** — từ dữ liệu chunk trong PostgreSQL và file gốc trong MinIO. Nếu mất dữ liệu Milvus/ES, hệ thống có thể tái tạo bằng cách chạy lại pipeline embedding + indexing.
3. **Soft delete đồng bộ** — khi `is_active = FALSE` trên PostgreSQL, Milvus và Elasticsearch cũng filter ra khi tìm kiếm (thông qua trường `is_active` trên mỗi bản ghi).
4. **`chunk_id` là khóa liên kết** — giá trị `chunk_id` giống nhau trên PostgreSQL, Milvus, và Elasticsearch, cho phép join dữ liệu liền mạch.

---

## 6. Quy ước & Ràng buộc chung

### Quy ước đặt tên

| Đối tượng | Quy ước | Ví dụ |
|---|---|---|
| Bảng PostgreSQL | `snake_case`, số nhiều | `uploaded_documents`, `audit_logs` |
| Cột PostgreSQL | `snake_case` | `user_id`, `created_at`, `is_active` |
| Milvus collection | `snake_case`, prefix `kb_` | `kb_text`, `kb_table`, `kb_code` |
| Elasticsearch index | `snake_case`, suffix `_keyword` | `kb_text_keyword`, `kb_table_keyword` |
| MinIO path | Lowercase, dùng `/` phân cách | `rag-storage/{kb_id}/documents/{hash}.pdf` |

### Ràng buộc toàn cục

| Ràng buộc | Chi tiết |
|---|---|
| Timezone | Mọi trường thời gian đều dùng `TIMESTAMP WITH TIME ZONE` (UTC) |
| ID mặc định | UUID v4 cho hầu hết các bảng; hash deterministic cho `uploaded_documents` |
| Soft delete | Sử dụng cặp `is_active` + `deleted_at` thay vì xóa vật lý |
| Vector dimension | Tất cả embedding đều sử dụng 3072 chiều, thống nhất across models |
| JSONB | Sử dụng cho trường cần linh hoạt: `metadata`, `config`, `details`, `permissions` |
| Audit immutability | Bảng `audit_logs` chỉ cho phép INSERT, không UPDATE/DELETE |

### Giới hạn dung lượng

| Tham số | Giới hạn |
|---|---|
| Dung lượng file tối đa | 200 MB / file |
| Số document tối đa / KB | 10.000 |
| Số KB tối đa / user | 50 |
| Tổng storage / user | 100 GB |
| Batch size embedding | 100 chunk / batch |
| Max tokens / chunk | 8.191 |
