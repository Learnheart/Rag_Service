# RBAC & Permission Model — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.2) · `architecture.md` (v4.1.0)

---

## 1. Tổng quan

RAG Service QuickWin áp dụng mô hình **Simplified RBAC** (Role-Based Access Control) kết hợp với **KB-level Permission** để kiểm soát truy cập. Hệ thống chỉ có **2 system role** duy nhất, đảm bảo tính đơn giản theo nguyên tắc thiết kế No-Code First. Phân quyền chi tiết được thực hiện thông qua cơ chế chia sẻ (sharing) ở cấp Knowledge Base và Document.

**Mô hình xác thực:** B2C — self-registration qua Email/Password hoặc OAuth2 (Google, GitHub).

---

## 2. System Roles

Hệ thống chỉ định nghĩa **2 role** duy nhất. Mọi user sau khi đăng ký mặc định nhận role `User`.

### 2.1 Admin (System Administrator)

| Nhóm quyền | Chi tiết |
|-------------|----------|
| **Quản lý người dùng** | Tạo user thủ công, deactivate/ban user, thay đổi role, review dormant accounts |
| **Cấu hình hệ thống** | Thay đổi system config, retention policy, classification policy |
| **Governance** | Review audit logs, enforce data retention, enforce data classification |
| **Giám sát** | Usage dashboard, ingestion health, query metrics, resource utilization |
| **Dead Letter Queue** | Review documents trong DLQ, retry hoặc dismiss |
| **Quota** | Thiết lập và điều chỉnh quota per user, xem usage vs quota |
| **Dữ liệu** | Force purge documents đã soft-delete, export audit logs |
| **Offboarding** | Xử lý user deactivation: transfer KB ownership, archive KB, delete KB |

> **Lưu ý:** Admin không tự động có quyền truy cập nội dung các KB private của user khác. Admin quản trị hệ thống, không quản trị nội dung.

### 2.2 User (Knowledge Worker)

| Nhóm quyền | Chi tiết |
|-------------|----------|
| **Knowledge Base** | Tạo KB mới, quản lý KB của mình (CRUD), thiết lập visibility |
| **Document** | Upload documents, soft delete, restore từ Trash, retry document lỗi |
| **Pipeline Config** | Cấu hình Ingestion Pipeline và Retrieval Pipeline cho KB của mình qua UI |
| **Chia sẻ** | Share KB cho user/group khác, revoke share, thay đổi permission level |
| **Truy vấn** | Query trên KB mình sở hữu hoặc KB được share |
| **Export** | Export KB (documents gốc + metadata + pipeline config) dưới dạng ZIP |

> **Lưu ý:** Mọi user đều có thể tạo KB — không cần Admin phê duyệt. Đây là thiết kế self-service.

---

## 3. Authentication

### 3.1 Phương thức xác thực

| Phương thức | Mô tả |
|-------------|-------|
| **Email/Password** | Đăng ký tự do, xác thực qua email. Mật khẩu được hash (bcrypt) |
| **OAuth2 — Google** | Đăng nhập qua tài khoản Google, auto-create user nếu chưa tồn tại |
| **OAuth2 — GitHub** | Đăng nhập qua tài khoản GitHub, auto-create user nếu chưa tồn tại |

### 3.2 Token Management

| Thuộc tính | Giá trị |
|------------|---------|
| Token type | JWT (JSON Web Token) |
| Truyền tải | Bearer token trong header `Authorization` |
| Access token TTL | Configurable (mặc định 30 phút) |
| Refresh token TTL | Configurable (mặc định 7 ngày) |
| Nội dung token | `user_id`, `role`, `groups[]`, `issued_at`, `expires_at` |

### 3.3 Session Management

- Mỗi user có thể có nhiều active sessions (multi-device).
- Khi user bị deactivate/ban, **tất cả sessions bị revoke ngay lập tức**.
- Refresh token bị invalidate khi user thay đổi mật khẩu.

---

## 4. KB-level Permission Model

### 4.1 Visibility Types

Mỗi Knowledge Base có một thuộc tính `visibility` xác định phạm vi truy cập mặc định.

| Visibility | Mô tả | Mặc định |
|------------|-------|----------|
| `public` | Mọi user trong hệ thống đều có thể truy cập (query) KB này | Không |
| `private` | Chỉ KB owner mới có thể truy cập | **Có** (default khi tạo KB) |
| `custom` | Chỉ những user/group được chỉ định mới có thể truy cập | Không |

### 4.2 Sharing Mechanism

KB owner có thể share KB cho user hoặc group khác thông qua API:

```
POST /api/v1/knowledge-bases/{kb_id}/share
```

**Request body:**

```json
{
  "target_type": "user",
  "target_id": "user_002",
  "permission_level": "query"
}
```

| Tham số | Giá trị | Mô tả |
|---------|---------|-------|
| `target_type` | `user` / `group` | Chia sẻ cho user hoặc group |
| `target_id` | ID của user/group | Đối tượng nhận quyền |
| `permission_level` | `query` | Quyền truy vấn trên KB (mở rộng thêm level trong tương lai nếu cần) |

### 4.3 Quyền của KB Owner

| Hành động | Quyền |
|-----------|-------|
| Upload/delete documents | Chỉ KB owner |
| Cấu hình pipeline | Chỉ KB owner |
| Share/revoke access | Chỉ KB owner |
| Thay đổi visibility | Chỉ KB owner |
| Export KB | Chỉ KB owner |
| Delete/archive KB | Chỉ KB owner |

### 4.4 Quyền của User được Share

| Hành động | Quyền |
|-----------|-------|
| Query trên KB | Được phép |
| Xem danh sách documents | Được phép (chỉ xem metadata) |
| Upload/delete documents | **Không** được phép |
| Cấu hình pipeline | **Không** được phép |
| Share tiếp cho user khác | **Không** được phép |

---

## 5. Document-level Permission

### 5.1 Permission Types

Document permission **kế thừa từ KB** theo mặc định, nhưng có thể được override.

| Permission Type | Mô tả | Hành vi |
|----------------|-------|---------|
| `public` (default) | Kế thừa từ KB | Ai có quyền truy cập KB thì query được document này |
| `private` (override) | Chỉ document owner | Ghi đè KB permission — chỉ owner mới thấy document trong kết quả search |
| `custom` (override) | Danh sách user/group cụ thể | Ghi đè KB permission — chỉ user/group được chỉ định mới thấy |

### 5.2 Ví dụ thực tế

```
KB "Finance Reports" (visibility = custom, shared to: Finance Group)
├── report-q1.pdf    (permission = public)     → Finance Group truy cập được
├── report-q2.pdf    (permission = public)     → Finance Group truy cập được
├── salary-data.xlsx (permission = private)    → Chỉ KB owner thấy
└── bonus-plan.docx  (permission = custom,     → Chỉ CFO và HR Lead thấy
                       allowed: [cfo, hr_lead])
```

---

## 6. Permission Filter Flow (2 Layers)

Khi user thực hiện query, hệ thống kiểm tra quyền qua **2 lớp tuần tự**:

### Layer 1: KB Permission Check (API Level)

Thực hiện tại tầng API Gateway trước khi query đi vào pipeline.

```
User gửi query tới KB {kb_id}
    │
    ├── KB.visibility = 'public'   → PASS (mọi user authenticated)
    ├── KB.visibility = 'private'  → CHECK: user_id == KB.owner_id
    └── KB.visibility = 'custom'   → CHECK: user_id IN kb_access table
                                     HOẶC user_groups ∩ kb_access_groups ≠ ∅

    ❌ Không có quyền → HTTP 403 Forbidden (KB không hiển thị cho user này)
    ✅ Có quyền → Chuyển sang Layer 2
```

### Layer 2: Document Filter (Search Level — Milvus/Elasticsearch)

Thực hiện tại tầng Search khi truy vấn Milvus và Elasticsearch. Filter được inject vào search query.

```
Filter conditions (AND):
    ┌─────────────────────────────────────────────┐
    │  MUST: is_active = TRUE                      │
    └─────────────────────────────────────────────┘
                        AND
    ┌─────────────────────────────────────────────┐
    │  Document Permission (ít nhất 1 điều kiện): │
    │                                              │
    │  • permission_type = 'public'  → OK          │
    │    (đã pass KB check ở Layer 1)              │
    │                                              │
    │  • permission_type = 'private' →             │
    │    owner_id = current_user_id                │
    │                                              │
    │  • permission_type = 'custom'  →             │
    │    user_id IN allowed_users                  │
    │    HOẶC user_groups ∩ allowed_groups ≠ ∅    │
    └─────────────────────────────────────────────┘
```

### Sơ đồ tổng hợp

```
User Query
    │
    ▼
┌──────────────────────────────┐
│  Layer 1: KB Permission      │
│  (API Level)                 │
│                              │
│  public  → PASS              │
│  private → owner only        │
│  custom  → check kb_access   │
└──────────────┬───────────────┘
               │ PASS
               ▼
┌──────────────────────────────┐
│  Layer 2: Document Filter    │
│  (Search Level)              │
│                              │
│  is_active = TRUE            │
│  AND document permission     │
│  check (public/private/      │
│  custom)                     │
└──────────────┬───────────────┘
               │
               ▼
        Search Results
```

---

## 7. Data Model (Permission-related)

### 7.1 Bảng `users`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | UUID | Primary key |
| `email` | VARCHAR | Email đăng nhập (unique) |
| `password_hash` | VARCHAR | Mật khẩu đã hash (NULL nếu OAuth2) |
| `auth_provider` | ENUM | `email`, `google`, `github` |
| `role` | ENUM | `admin`, `user` |
| `status` | ENUM | `ACTIVE`, `DORMANT`, `DEACTIVATED`, `BANNED` |
| `last_login_at` | TIMESTAMP | Lần đăng nhập gần nhất |
| `created_at` | TIMESTAMP | Ngày tạo |
| `updated_at` | TIMESTAMP | Ngày cập nhật |

### 7.2 Bảng `groups`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | UUID | Primary key |
| `name` | VARCHAR | Tên group |
| `description` | TEXT | Mô tả |
| `created_by` | UUID | Admin tạo group |
| `created_at` | TIMESTAMP | Ngày tạo |

### 7.3 Bảng `user_groups`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `user_id` | UUID | FK → users.id |
| `group_id` | UUID | FK → groups.id |
| `added_at` | TIMESTAMP | Ngày thêm vào group |
| `added_by` | UUID | Admin thêm user |

### 7.4 Bảng `knowledge_bases` (permission fields)

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | UUID | Primary key |
| `owner_id` | UUID | FK → users.id |
| `visibility` | ENUM | `public`, `private`, `custom` |
| `classification` | ENUM | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` |

### 7.5 Bảng `kb_access`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | UUID | Primary key |
| `kb_id` | UUID | FK → knowledge_bases.id |
| `target_type` | ENUM | `user`, `group` |
| `target_id` | UUID | ID của user hoặc group |
| `permission_level` | VARCHAR | `query` (mở rộng thêm trong tương lai) |
| `granted_by` | UUID | KB owner thực hiện share |
| `granted_at` | TIMESTAMP | Thời điểm cấp quyền |

### 7.6 Bảng `uploaded_documents` (permission fields)

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | VARCHAR | `hash(kb_id + ":" + filename)` |
| `kb_id` | UUID | FK → knowledge_bases.id |
| `owner_id` | UUID | FK → users.id |
| `permission_type` | ENUM | `public` (default), `private`, `custom` |
| `is_active` | BOOLEAN | Soft delete flag |

### 7.7 Bảng `document_access` (cho custom permission)

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | UUID | Primary key |
| `document_id` | VARCHAR | FK → uploaded_documents.id |
| `target_type` | ENUM | `user`, `group` |
| `target_id` | UUID | ID của user hoặc group |
| `granted_by` | UUID | Document owner |
| `granted_at` | TIMESTAMP | Thời điểm cấp quyền |

---

## 8. API Endpoints liên quan

### 8.1 Authentication

```yaml
POST   /api/v1/auth/register           # Đăng ký bằng email/password
POST   /api/v1/auth/login              # Đăng nhập
POST   /api/v1/auth/oauth2/google      # OAuth2 Google callback
POST   /api/v1/auth/oauth2/github      # OAuth2 GitHub callback
POST   /api/v1/auth/refresh            # Refresh access token
POST   /api/v1/auth/logout             # Đăng xuất (revoke session)
```

### 8.2 KB Sharing & Permissions

```yaml
POST   /api/v1/knowledge-bases/{kb_id}/share              # Share KB cho user/group
DELETE /api/v1/knowledge-bases/{kb_id}/share/{share_id}    # Revoke share
GET    /api/v1/knowledge-bases/{kb_id}/permissions          # Xem danh sách permissions
```

### 8.3 Admin — User Management

```yaml
GET    /api/v1/admin/users                          # Liệt kê users
POST   /api/v1/admin/users                          # Tạo user thủ công
PUT    /api/v1/admin/users/{user_id}                # Cập nhật user
POST   /api/v1/admin/users/{user_id}/deactivate     # Deactivate user
POST   /api/v1/admin/users/{user_id}/activate       # Reactivate user
```

---

## 9. Nguyên tắc bảo mật

| Nguyên tắc | Mô tả |
|------------|-------|
| **Principle of Least Privilege** | User chỉ thấy KB mình sở hữu hoặc được share. Không có implicit access |
| **Defense in Depth** | 2 lớp kiểm tra quyền: API level (KB) + Search level (Document) |
| **Fail Secure** | Nếu không xác định được quyền → deny access (403) |
| **Audit Everything** | Mọi thay đổi permission đều được ghi audit log (xem `03_audit_logging.md`) |
| **Token-based Auth** | Stateless authentication bằng JWT, không lưu session trên server |
| **Password Security** | Bcrypt hash, minimum 8 ký tự, không lưu plaintext |
| **OAuth2 Security** | Sử dụng Authorization Code flow, validate state parameter |

---

## 10. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [02_data_governance.md](02_data_governance.md) | Chính sách quản trị dữ liệu, phân loại, retention |
| [03_audit_logging.md](03_audit_logging.md) | Đặc tả audit logging — ghi lại mọi thay đổi permission |
| [04_quota_rate_limiting.md](04_quota_rate_limiting.md) | Quota và giới hạn tốc độ |
| [06_user_lifecycle.md](06_user_lifecycle.md) | Vòng đời người dùng: onboarding, offboarding, dormant |
| [../02_System_Architecture/03_api_design.md](../02_System_Architecture/03_api_design.md) | Thiết kế API chi tiết |
