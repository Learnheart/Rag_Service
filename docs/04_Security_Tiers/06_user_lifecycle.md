# User Lifecycle Management — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.2) · `architecture.md` (v4.1.0)

---

## 1. Tổng quan

Tài liệu này đặc tả toàn bộ vòng đời người dùng (User Lifecycle) trong RAG Service QuickWin — từ lúc đăng ký (onboarding), sử dụng hệ thống, quản lý tài khoản không hoạt động (dormant), đến khi bị vô hiệu hóa hoặc cấm (offboarding). Đồng thời mô tả Admin Monitoring Dashboard cung cấp visibility cho Admin trong việc giám sát hệ thống.

**Mô hình:** B2C — self-registration. Không cần phê duyệt từ Admin để tạo tài khoản.

---

## 2. User States

### 2.1 Sơ đồ trạng thái

```
                                        Admin ban
Self-register ──▶ ┌──────────┐ ─────────────────────────▶ ┌──────────┐
  hoặc             │  ACTIVE  │                            │  BANNED  │
  Admin tạo        │          │◀─── Admin activate ────────│          │
                   └──────────┘     (chỉ nếu policy        └──────────┘
                     │     ▲         cho phép unban)
                     │     │
         Không login │     │ Admin activate
         90 ngày     │     │
                     ▼     │
                   ┌──────────────┐
                   │   DORMANT    │
                   │              │──── Admin deactivate ──▶ ┌───────────────┐
                   └──────────────┘                          │ DEACTIVATED   │
                                                             │               │
                   ┌──────────┐                              └───────────────┘
                   │  ACTIVE  │◀─── Admin activate ──────────       │
                   └──────────┘                                     │
                                                              Admin ban
                                                                    │
                                                                    ▼
                                                             ┌──────────┐
                                                             │  BANNED  │
                                                             └──────────┘
```

### 2.2 Chi tiết trạng thái

| Trạng thái | Mô tả | Khả năng đăng nhập | Sessions | Dữ liệu |
|------------|-------|-------------------|----------|----------|
| `ACTIVE` | Hoạt động bình thường. User có đầy đủ quyền theo role | Có | Hoạt động | Không ảnh hưởng |
| `DORMANT` | Không đăng nhập trong 90 ngày. Tự động flag bởi hệ thống | Có (nếu login → tự động chuyển về ACTIVE) | Hoạt động (nếu có) | Không ảnh hưởng |
| `DEACTIVATED` | Admin chủ động vô hiệu hóa. Tạm thời — có thể reactivate | **Không** | **Tất cả bị revoke** | Tùy chọn Admin (transfer/archive/delete KB) |
| `BANNED` | Admin cấm vĩnh viễn. Dành cho vi phạm nghiêm trọng | **Không** | **Tất cả bị revoke** | Tùy chọn Admin (transfer/archive/delete KB) |

---

## 3. Onboarding (Đăng ký & Tạo tài khoản)

### 3.1 Self-registration (B2C)

User tự đăng ký tài khoản qua 2 phương thức:

#### Email/Password

```
User truy cập trang đăng ký
    │
    ▼
Nhập email + mật khẩu
    │
    ▼
Hệ thống validate:
    ├── Email format hợp lệ?
    ├── Email chưa tồn tại?
    ├── Mật khẩu đáp ứng policy? (min 8 ký tự)
    │
    ├── FAIL → Hiển thị lỗi cụ thể
    │
    └── PASS
         │
         ▼
    Tạo user record:
    - role = "user" (mặc định)
    - status = "ACTIVE"
    - auth_provider = "email"
    - password_hash = bcrypt(password)
         │
         ▼
    Ghi audit log: USER_CREATE
         │
         ▼
    Trả về access token + refresh token
```

#### OAuth2 (Google / GitHub)

```
User chọn "Đăng nhập bằng Google" / "Đăng nhập bằng GitHub"
    │
    ▼
Redirect tới OAuth2 provider
    │
    ▼
User authorize → Callback với authorization code
    │
    ▼
Hệ thống exchange code lấy user info (email, name, avatar)
    │
    ▼
Kiểm tra email đã tồn tại?
    │
    ├── Chưa tồn tại → Tạo user mới
    │   - role = "user"
    │   - status = "ACTIVE"
    │   - auth_provider = "google" / "github"
    │   - password_hash = NULL
    │   - Ghi audit log: USER_CREATE
    │
    └── Đã tồn tại
         ├── Cùng auth_provider → Login (cập nhật last_login_at)
         └── Khác auth_provider → Link account (nếu policy cho phép)
              hoặc trả lỗi "Email đã được sử dụng"
```

### 3.2 Admin tạo user thủ công

Admin có thể tạo user thủ công qua API:

```yaml
POST /api/v1/admin/users
```

**Request:**

```json
{
  "email": "newuser@example.com",
  "role": "user",
  "groups": ["finance", "data-team"],
  "send_invite": true
}
```

**Hành vi:**

1. Tạo user record với `status = ACTIVE`, `role = user`.
2. Nếu `send_invite = true`, gửi email mời đặt mật khẩu.
3. Thêm user vào các groups được chỉ định.
4. Ghi audit log: `USER_CREATE` (actor = Admin).

### 3.3 Group Management

- Admin có thể tạo groups và thêm users vào groups.
- Groups được sử dụng cho KB sharing (share KB cho cả group thay vì từng user).
- User có thể thuộc nhiều groups.

```yaml
POST   /api/v1/admin/groups                      # Tạo group
GET    /api/v1/admin/groups                      # Liệt kê groups
PUT    /api/v1/admin/groups/{group_id}           # Cập nhật group
DELETE /api/v1/admin/groups/{group_id}           # Xóa group
POST   /api/v1/admin/groups/{group_id}/members   # Thêm user vào group
DELETE /api/v1/admin/groups/{group_id}/members/{user_id}  # Xóa user khỏi group
```

### 3.4 Onboarding Checklist

Sau khi tạo tài khoản thành công, user mới có thể ngay lập tức:

- [x] Tạo Knowledge Base đầu tiên
- [x] Upload documents
- [x] Sử dụng smart defaults cho pipeline config
- [x] Query trên KB của mình
- [x] Được thêm vào groups bởi Admin
- [x] Được share KB từ users khác

> Không cần bước phê duyệt hay activation thêm — self-service hoàn toàn.

---

## 4. Dormant Account Management

### 4.1 Định nghĩa

| Thuộc tính | Giá trị |
|------------|---------|
| Điều kiện | User không đăng nhập trong **90 ngày** liên tục |
| Detection | Scheduled job chạy daily, kiểm tra `last_login_at` |
| Hành động | Flag user `status = DORMANT` |
| Tự động deactivate? | **Không** — chỉ flag, không auto-deactivate (tránh mất dữ liệu) |

### 4.2 Quy trình xử lý

```
Scheduled Job (daily)
    │
    ▼
Tìm users có last_login_at < NOW() - 90 ngày
AND status = 'ACTIVE'
    │
    ▼
Cập nhật status = 'DORMANT'
    │
    ▼
Ghi audit log cho mỗi user
    │
    ▼
Gửi notification cho Admin:
"X users đã không đăng nhập trong 90 ngày. Vui lòng review."
```

### 4.3 Hành vi khi user DORMANT đăng nhập lại

```
User DORMANT đăng nhập
    │
    ▼
Authentication thành công
    │
    ▼
Tự động cập nhật:
- status = 'ACTIVE'
- last_login_at = NOW()
    │
    ▼
Ghi audit log: USER_REACTIVATED_FROM_DORMANT
    │
    ▼
User tiếp tục sử dụng bình thường
(KB, documents, permissions không bị ảnh hưởng)
```

### 4.4 Admin Review

Admin nhận notification về dormant accounts và có thể:

| Hành động | Mô tả |
|-----------|-------|
| **Giữ nguyên** | Không làm gì — user vẫn ở trạng thái DORMANT |
| **Deactivate** | Chuyển sang DEACTIVATED (xem mục 5) |
| **Liên hệ user** | Gửi email nhắc nhở user đăng nhập |

---

## 5. Offboarding (Vô hiệu hóa & Cấm)

### 5.1 Deactivation Flow

Admin deactivate user khi: user rời tổ chức, không còn cần truy cập, hoặc theo yêu cầu quản lý.

```
Admin gọi POST /api/v1/admin/users/{user_id}/deactivate
    │
    ▼
Request body:
{
  "reason": "User rời công ty",
  "kb_action": "transfer",
  "transfer_to": "user_003"
}
    │
    ▼
┌──────────────────────────────────────────────┐
│  Bước 1: Revoke tất cả sessions             │
│  - Invalidate access token                    │
│  - Invalidate refresh token                   │
│  - User không thể login ngay lập tức         │
└──────────────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────────────┐
│  Bước 2: Xử lý KB mà user là owner          │
│  (Admin chọn 1 trong 3 options)              │
│                                               │
│  Option 1: Transfer ownership                │
│  - Chuyển tất cả KB sang user khác            │
│  - Documents, configs, permissions giữ nguyên │
│  - Owner ID được cập nhật                     │
│                                               │
│  Option 2: Archive tất cả KB                 │
│  - Tất cả KB → status = ARCHIVED             │
│  - Documents không tham gia search            │
│  - Dữ liệu vẫn tồn tại trên storage         │
│                                               │
│  Option 3: Delete tất cả KB                  │
│  - Tất cả KB → soft delete                    │
│  - Documents → SOFT_DELETED                   │
│  - Auto purge sau retention period            │
└──────────────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────────────┐
│  Bước 3: Revoke KB sharing                  │
│  - Tất cả KB mà user được share              │
│  - Xóa records trong kb_access               │
│  - User không còn access vào KB nào của       │
│    người khác                                 │
└──────────────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────────────┐
│  Bước 4: Cập nhật trạng thái                │
│  - user.status = 'DEACTIVATED'               │
│  - Ghi audit log: USER_DEACTIVATE            │
│  - Ghi chi tiết: reason, kb_action,          │
│    affected KBs, affected documents          │
└──────────────────────────────────────────────┘
```

### 5.2 Ban Flow

Ban là hành động nghiêm trọng hơn deactivation — dành cho trường hợp vi phạm.

```
Admin gọi POST /api/v1/admin/users/{user_id}/ban
    │
    ▼
Request body:
{
  "reason": "Vi phạm điều khoản sử dụng",
  "kb_action": "archive"
}
    │
    ▼
Quy trình tương tự Deactivation (Bước 1-4)
    │
    ▼
user.status = 'BANNED'
    │
    ▼
Ghi audit log: USER_BAN
```

**Khác biệt giữa DEACTIVATED và BANNED:**

| Thuộc tính | DEACTIVATED | BANNED |
|------------|-------------|--------|
| Mục đích | Tạm thời, quản lý | Vĩnh viễn, vi phạm |
| Reactivate | Admin có thể reactivate | Cần review đặc biệt |
| Audit | Ghi lý do deactivate | Ghi lý do ban + vi phạm |
| Hành vi hệ thống | Giống nhau | Giống nhau |

### 5.3 Reactivation Flow

Admin có thể reactivate user đã bị deactivated (và trong một số trường hợp đặc biệt, unban).

```
Admin gọi POST /api/v1/admin/users/{user_id}/activate
    │
    ▼
Kiểm tra user status:
    ├── DEACTIVATED → Cho phép reactivate
    ├── BANNED → Yêu cầu confirmation đặc biệt
    └── ACTIVE / DORMANT → Không cần hành động
    │
    ▼
Cập nhật:
- user.status = 'ACTIVE'
- Ghi audit log: USER_ACTIVATE
    │
    ▼
Lưu ý:
- KB đã transfer → KHÔNG tự động transfer lại
- KB đã archive → CÓ THỂ restore (Admin quyết định)
- KB đã delete → Phụ thuộc vào retention (nếu chưa purge → có thể restore)
- KB sharing → CẦN cấp lại thủ công (permissions đã bị revoke)
```

### 5.4 Offboarding Checklist

Khi offboarding một user, Admin cần đảm bảo:

- [ ] Tất cả sessions đã bị revoke
- [ ] KB ownership đã được xử lý (transfer/archive/delete)
- [ ] KB sharing permissions đã bị revoke
- [ ] Document permissions (nếu user được chỉ định custom access) đã bị revoke
- [ ] Group memberships đã bị xóa
- [ ] Audit log đã ghi lại đầy đủ
- [ ] Admin đã xác nhận hành động

> **Success Metric:** 100% data & permissions được xử lý khi offboard — không có orphan data.

---

## 6. API Endpoints

### 6.1 Authentication

```yaml
POST   /api/v1/auth/register             # Self-register (email/password)
POST   /api/v1/auth/login                # Login
POST   /api/v1/auth/oauth2/google        # OAuth2 Google
POST   /api/v1/auth/oauth2/github        # OAuth2 GitHub
POST   /api/v1/auth/refresh              # Refresh token
POST   /api/v1/auth/logout               # Logout
```

### 6.2 User Management (Admin)

```yaml
GET    /api/v1/admin/users                          # Liệt kê users (filter by status, role)
POST   /api/v1/admin/users                          # Tạo user thủ công
PUT    /api/v1/admin/users/{user_id}                # Cập nhật user info
POST   /api/v1/admin/users/{user_id}/deactivate     # Deactivate user
POST   /api/v1/admin/users/{user_id}/ban            # Ban user
POST   /api/v1/admin/users/{user_id}/activate       # Reactivate user
GET    /api/v1/admin/users/{user_id}/quota           # Xem quota & usage
PUT    /api/v1/admin/users/{user_id}/quota           # Cập nhật quota
```

### 6.3 Group Management (Admin)

```yaml
POST   /api/v1/admin/groups                              # Tạo group
GET    /api/v1/admin/groups                              # Liệt kê groups
PUT    /api/v1/admin/groups/{group_id}                   # Cập nhật group
DELETE /api/v1/admin/groups/{group_id}                   # Xóa group
POST   /api/v1/admin/groups/{group_id}/members           # Thêm user vào group
DELETE /api/v1/admin/groups/{group_id}/members/{user_id} # Xóa user khỏi group
GET    /api/v1/admin/groups/{group_id}/members           # Liệt kê members
```

---

## 7. Admin Monitoring Dashboard

Admin monitoring dashboard cung cấp real-time visibility vào tình trạng hệ thống.

### 7.1 Active Users

| Metric | Mô tả | Hiển thị |
|--------|-------|----------|
| Active users (7 ngày) | Số user đã đăng nhập trong 7 ngày gần nhất | Số + trend |
| Active users (30 ngày) | Số user đã đăng nhập trong 30 ngày gần nhất | Số + trend |
| New registrations | Số user đăng ký mới trong 7/30 ngày | Số + trend |
| Dormant users | Số user ở trạng thái DORMANT | Số + danh sách |
| Deactivated users | Số user ở trạng thái DEACTIVATED | Số |
| Banned users | Số user ở trạng thái BANNED | Số |

### 7.2 KB Usage

| Metric | Mô tả | Hiển thị |
|--------|-------|----------|
| Tổng số KB | Tổng Knowledge Bases trong hệ thống | Số |
| Tổng documents | Tổng documents đã upload | Số |
| Tổng dung lượng | Tổng storage sử dụng (GB) | Số + bar chart |
| KB per user distribution | Phân bố số KB mỗi user | Histogram |
| Top users by storage | Users sử dụng nhiều storage nhất | Table (top 10) |

### 7.3 Ingestion Health

| Metric | Mô tả | Hiển thị |
|--------|-------|----------|
| Documents đang xử lý | Số documents hiện tại trong processing pipeline | Gauge |
| Success rate | Tỷ lệ ingestion thành công (7 ngày) | Percentage + trend |
| Fail rate | Tỷ lệ ingestion thất bại (7 ngày) | Percentage + trend |
| DLQ size | Số documents trong Dead Letter Queue | Số (cảnh báo nếu > threshold) |
| Processing time (P50/P95) | Thời gian xử lý document trung bình | Latency chart |
| Queue backlog | Số documents đang chờ trong Ingestion Queue | Gauge |
| Worker utilization | Mức sử dụng workers (%) | Gauge per worker |

### 7.4 Query Metrics

| Metric | Mô tả | Hiển thị |
|--------|-------|----------|
| Queries per day | Số queries mỗi ngày (7/30 ngày) | Time series chart |
| P50 latency | Latency trung bình (median) | Số (ms) |
| P95 latency | Latency percentile 95 | Số (ms) |
| Top queried KBs | KB được query nhiều nhất | Table (top 10) |
| Search mode distribution | Phân bố hybrid/vector/fulltext | Pie chart |
| Degraded queries | Số queries chạy trong degraded mode | Số + trend |

### 7.5 Resource Utilization

| Metric | Mô tả | Hiển thị |
|--------|-------|----------|
| Storage usage vs total capacity | Tổng storage đã dùng / capacity | Progress bar |
| Storage per user vs quota | Usage vs quota per user | Table (highlight > 80%) |
| Queue backlog | Số tasks đang chờ trong queue | Gauge |
| Worker utilization | CPU/Memory usage per worker | Gauge charts |
| Database connections | Số connections PostgreSQL | Gauge |
| Milvus collection size | Tổng vectors trong Milvus | Số |
| ES index size | Tổng index size trong Elasticsearch | Số (GB) |

### 7.6 Audit Highlights

| Metric | Mô tả | Hiển thị |
|--------|-------|----------|
| Recent permission changes | Thay đổi quyền truy cập gần đây | Table (10 gần nhất) |
| CONFIDENTIAL access | Truy cập tài liệu CONFIDENTIAL gần đây | Table (10 gần nhất) |
| Config changes | Thay đổi pipeline/system config gần đây | Table (10 gần nhất) |
| User management actions | Deactivate, ban, role change gần đây | Table (10 gần nhất) |
| Failed actions | Hành động thất bại gần đây (upload fail, permission denied) | Table (10 gần nhất) |

### 7.7 Dashboard API

```yaml
GET /api/v1/admin/dashboard/metrics              # Tổng hợp tất cả metrics
GET /api/v1/admin/dashboard/active-users          # Active users breakdown
GET /api/v1/admin/dashboard/ingestion-health      # Ingestion pipeline health
GET /api/v1/admin/dashboard/query-metrics         # Query performance metrics
GET /api/v1/admin/dashboard/resource-utilization  # Resource usage
GET /api/v1/admin/dashboard/audit-highlights      # Recent audit events
```

**Ví dụ Response (metrics tổng hợp):**

```json
{
  "timestamp": "2026-03-15T12:00:00Z",
  "users": {
    "active_7d": 120,
    "active_30d": 145,
    "dormant": 5,
    "deactivated": 3,
    "banned": 1,
    "total": 154
  },
  "knowledge_bases": {
    "total": 423,
    "total_documents": 28500,
    "total_storage_gb": 2340.5
  },
  "ingestion": {
    "processing_now": 12,
    "success_rate_7d": 98.5,
    "fail_rate_7d": 1.5,
    "dlq_size": 3,
    "queue_backlog": 25
  },
  "queries": {
    "today": 1250,
    "p50_latency_ms": 2800,
    "p95_latency_ms": 8500,
    "degraded_today": 2
  },
  "alerts": [
    {
      "type": "STORAGE_WARNING",
      "message": "User user_007 đã sử dụng 92% storage quota",
      "timestamp": "2026-03-15T11:30:00Z"
    },
    {
      "type": "DLQ_WARNING",
      "message": "DLQ có 3 documents cần review",
      "timestamp": "2026-03-15T10:00:00Z"
    }
  ]
}
```

---

## 8. Data Model (User-related)

### 8.1 Bảng `users`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | UUID | Primary key |
| `email` | VARCHAR(255) | Email (unique, not null) |
| `password_hash` | VARCHAR(255) | Bcrypt hash (NULL nếu OAuth2) |
| `display_name` | VARCHAR(255) | Tên hiển thị |
| `avatar_url` | VARCHAR(512) | URL avatar (từ OAuth2 hoặc upload) |
| `auth_provider` | ENUM | `email`, `google`, `github` |
| `role` | ENUM | `admin`, `user` |
| `status` | ENUM | `ACTIVE`, `DORMANT`, `DEACTIVATED`, `BANNED` |
| `last_login_at` | TIMESTAMP | Lần đăng nhập gần nhất |
| `deactivated_at` | TIMESTAMP | Thời điểm bị deactivate/ban |
| `deactivated_by` | UUID | Admin thực hiện deactivate/ban |
| `deactivation_reason` | TEXT | Lý do deactivate/ban |
| `created_at` | TIMESTAMP | Ngày tạo tài khoản |
| `updated_at` | TIMESTAMP | Ngày cập nhật gần nhất |

### 8.2 Bảng `user_sessions`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | UUID | Primary key |
| `user_id` | UUID | FK → users.id |
| `refresh_token_hash` | VARCHAR | Hash của refresh token |
| `device_info` | VARCHAR | User-Agent / device info |
| `ip_address` | VARCHAR | IP address khi tạo session |
| `created_at` | TIMESTAMP | Thời điểm tạo session |
| `expires_at` | TIMESTAMP | Thời điểm hết hạn |
| `revoked_at` | TIMESTAMP | Thời điểm bị revoke (NULL nếu active) |

### 8.3 Bảng `groups`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | UUID | Primary key |
| `name` | VARCHAR(255) | Tên group (unique) |
| `description` | TEXT | Mô tả group |
| `created_by` | UUID | FK → users.id (Admin) |
| `created_at` | TIMESTAMP | Ngày tạo |
| `updated_at` | TIMESTAMP | Ngày cập nhật |

### 8.4 Bảng `user_groups`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `user_id` | UUID | FK → users.id |
| `group_id` | UUID | FK → groups.id |
| `added_by` | UUID | FK → users.id (Admin thêm user) |
| `added_at` | TIMESTAMP | Ngày thêm vào group |
| Primary key | (`user_id`, `group_id`) | Composite key |

---

## 9. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_rbac_permission.md](01_rbac_permission.md) | RBAC — roles, authentication, permission model |
| [02_data_governance.md](02_data_governance.md) | Data Governance — xử lý dữ liệu khi offboarding |
| [03_audit_logging.md](03_audit_logging.md) | Audit Logging — ghi lại mọi user lifecycle events |
| [04_quota_rate_limiting.md](04_quota_rate_limiting.md) | Quota — quota per user, xử lý khi offboarding |
| [05_error_handling.md](05_error_handling.md) | Error Handling — monitoring dashboard metrics |
| [../02_System_Architecture/03_api_design.md](../02_System_Architecture/03_api_design.md) | API Design — user management endpoints |
