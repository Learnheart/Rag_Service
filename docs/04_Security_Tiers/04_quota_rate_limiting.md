# Quota & Rate Limiting — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.2) · `architecture.md` (v4.1.0)

---

## 1. Tổng quan

Hệ thống quota và rate limiting của RAG Service QuickWin kiểm soát việc sử dụng tài nguyên trên **2 chiều**:

- **Quota (Resource Limits):** Giới hạn lượng tài nguyên mỗi user có thể sử dụng (số KB, dung lượng lưu trữ, số documents, v.v.).
- **Rate Limiting:** Giới hạn tần suất gọi API trong một khoảng thời gian (queries/phút, exports/ngày).

Mọi quota đều có giá trị **mặc định hệ thống** và có thể được **Admin tùy chỉnh** cho từng user cụ thể khi cần thiết.

---

## 2. Bảng Quota mặc định

### 2.1 Resource Quotas (per user)

| Resource | Giá trị mặc định | Khả năng cấu hình | Loại enforcement | Mô tả |
|----------|------------------|-------------------|------------------|-------|
| Số KB tối đa | **50** | Có (Admin) | **Hard limit** | Block tạo KB mới khi đạt quota |
| Tổng dung lượng lưu trữ (documents gốc) | **100 GB** | Có (Admin) | **Soft 80% + Hard 100%** | Cảnh báo ở 80%, block upload ở 100% |
| Số documents per KB | **10,000** | Có (Admin) | **Hard limit** | Block upload document mới vào KB khi đạt quota |
| Kích thước file tối đa | **200 MB** per file | Có (Admin) | **Hard limit** | Reject upload ngay lập tức |
| Ingestion concurrency | **10** documents đồng thời | Có (Admin) | **Queue-based throttling** | Documents vượt quá concurrency limit sẽ được xếp hàng |
| Query rate limit | **60** queries/phút per user | Có (Admin) | **Rate limiter** | HTTP 429 khi vượt |
| Export | **5** exports/ngày per user | Có (Admin) | **Soft limit** | Cảnh báo nhưng không block cứng |

### 2.2 Giải thích loại enforcement

| Loại | Hành vi |
|------|---------|
| **Hard limit** | Block hoàn toàn khi đạt quota — trả về error response, không cho phép thao tác |
| **Soft limit** | Cảnh báo user khi gần đạt quota (80%) hoặc đạt quota, nhưng không block cứng trong mọi trường hợp |
| **Queue-based throttling** | Không reject request mà xếp vào hàng đợi, xử lý tuần tự theo capacity |
| **Rate limiter** | Giới hạn số request per time window, trả HTTP 429 khi vượt |

---

## 3. Chi tiết từng loại Quota

### 3.1 Số KB tối đa (Max Knowledge Bases)

| Thuộc tính | Giá trị |
|------------|---------|
| Default | 50 KB per user |
| Enforcement | Hard limit |
| Kiểm tra tại | API level — khi user gọi `POST /api/v1/knowledge-bases` |
| Error response | HTTP 403 với `error_code: "KB_QUOTA_EXCEEDED"` |

**Hành vi:**

```
User có 50 KB (đã đạt quota)
    │
    ├── Tạo KB mới → HTTP 403: "Đã đạt giới hạn số Knowledge Base (50/50).
    │                           Vui lòng xóa KB không sử dụng hoặc liên hệ Admin
    │                           để tăng quota."
    │
    └── Xóa 1 KB cũ → Quota còn 49/50 → Có thể tạo KB mới
```

**Error Response:**

```json
{
  "error_code": "KB_QUOTA_EXCEEDED",
  "message": "Đã đạt giới hạn số Knowledge Base (50/50).",
  "details": {
    "current": 50,
    "limit": 50
  },
  "suggestion": "Vui lòng xóa KB không sử dụng hoặc liên hệ Admin để tăng quota."
}
```

### 3.2 Tổng dung lượng lưu trữ (Total Storage)

| Thuộc tính | Giá trị |
|------------|---------|
| Default | 100 GB per user |
| Warning threshold | 80% (80 GB) |
| Hard limit | 100% (100 GB) |
| Tính toán | Tổng kích thước documents gốc trên MinIO |

**Hành vi 2 ngưỡng:**

```
Storage usage: 0% ──────── 80% ─────────── 100%
                    Normal    Warning zone    Blocked
                              (cảnh báo)      (block upload)
```

| Ngưỡng | Hành vi |
|--------|---------|
| < 80% | Hoạt động bình thường |
| 80% – 99% | **Warning zone:** Upload vẫn được phép, nhưng UI hiển thị cảnh báo. Admin nhận notification |
| 100% | **Blocked:** Upload bị reject với HTTP 403. User phải xóa documents hoặc liên hệ Admin |

**Warning Response (trong upload response):**

```json
{
  "uploaded": [...],
  "warnings": [
    {
      "type": "STORAGE_WARNING",
      "message": "Dung lượng lưu trữ đã sử dụng 85.2/100 GB (85.2%). Vui lòng cân nhắc dọn dẹp."
    }
  ]
}
```

### 3.3 Số documents per KB

| Thuộc tính | Giá trị |
|------------|---------|
| Default | 10,000 documents per KB |
| Enforcement | Hard limit |
| Kiểm tra tại | Upload middleware — trước khi lưu file vào MinIO |
| Đếm | Chỉ đếm documents có `is_active = TRUE` |

### 3.4 Kích thước file tối đa (Max Document Size)

| Thuộc tính | Giá trị |
|------------|---------|
| Default | 200 MB per file |
| Enforcement | Hard limit |
| Kiểm tra tại | Upload middleware — validate ngay khi nhận file |
| Error | HTTP 400 với `error_code: "DOCUMENT_SIZE_EXCEEDED"` |

**Error Response:**

```json
{
  "error_code": "DOCUMENT_SIZE_EXCEEDED",
  "message": "File vượt quá kích thước tối đa cho phép (200 MB).",
  "details": {
    "max_size_mb": 200,
    "actual_size_mb": 256.3,
    "filename": "large-report.pdf"
  },
  "suggestion": "Vui lòng chia nhỏ file hoặc liên hệ Admin để tăng quota."
}
```

### 3.5 Ingestion Concurrency

| Thuộc tính | Giá trị |
|------------|---------|
| Default | 10 documents đồng thời per user |
| Enforcement | Queue-based throttling |
| Cơ chế | Celery worker giới hạn số tasks đồng thời per user |

**Hành vi:**

- User upload 15 documents cùng lúc.
- 10 documents đầu tiên được đẩy vào Ingestion Queue và xử lý ngay.
- 5 documents còn lại được **xếp hàng** — không bị reject.
- Khi 1 document xử lý xong, document tiếp theo trong hàng đợi được xử lý.

### 3.6 Query Rate Limit

| Thuộc tính | Giá trị |
|------------|---------|
| Default | 60 queries/phút per user |
| Enforcement | Rate limiter (sliding window) |
| Kiểm tra tại | API Gateway level |
| Error | HTTP 429 Too Many Requests |
| Algorithm | Sliding window counter (Redis) |

**Error Response:**

```json
{
  "error_code": "RATE_LIMIT_EXCEEDED",
  "message": "Vượt quá giới hạn truy vấn (60 queries/phút).",
  "details": {
    "limit": 60,
    "window": "1m",
    "retry_after_seconds": 15
  },
  "suggestion": "Vui lòng thử lại sau 15 giây."
}
```

**Response Headers khi bị rate limit:**

```
HTTP/1.1 429 Too Many Requests
Retry-After: 15
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1710500415
```

**Response Headers bình thường (mỗi request):**

```
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 45
X-RateLimit-Reset: 1710500400
```

### 3.7 Export Limit

| Thuộc tính | Giá trị |
|------------|---------|
| Default | 5 exports/ngày per user |
| Enforcement | Soft limit |
| Reset | Daily, 00:00 UTC |

---

## 4. Admin Quota Management

### 4.1 Xem Quota & Usage hệ thống

```yaml
GET /api/v1/admin/quota
```

**Response:**

```json
{
  "system_defaults": {
    "max_knowledge_bases": 50,
    "max_storage_gb": 100,
    "max_documents_per_kb": 10000,
    "max_document_size_mb": 200,
    "ingestion_concurrency": 10,
    "query_rate_per_minute": 60,
    "exports_per_day": 5
  },
  "system_usage": {
    "total_users": 150,
    "total_kbs": 423,
    "total_documents": 28500,
    "total_storage_gb": 2340.5,
    "users_at_80_pct_storage": 12,
    "users_at_100_pct_storage": 2
  }
}
```

### 4.2 Xem Quota & Usage per user

```yaml
GET /api/v1/admin/users/{user_id}/quota
```

**Response:**

```json
{
  "user_id": "user_001",
  "email": "user001@example.com",
  "quotas": {
    "max_knowledge_bases": { "limit": 50, "used": 12 },
    "max_storage_gb": { "limit": 100, "used": 45.2, "warning_threshold_pct": 80 },
    "max_documents_per_kb": { "limit": 10000 },
    "max_document_size_mb": { "limit": 200 },
    "ingestion_concurrency": { "limit": 10, "active": 3 },
    "query_rate_per_minute": { "limit": 60 },
    "exports_per_day": { "limit": 5, "used_today": 1 }
  },
  "custom_overrides": {
    "max_storage_gb": 200
  }
}
```

### 4.3 Cập nhật Quota hệ thống

```yaml
PUT /api/v1/admin/quota
```

**Request:**

```json
{
  "max_knowledge_bases": 100,
  "max_storage_gb": 200,
  "query_rate_per_minute": 120
}
```

> Chỉ cần gửi fields muốn thay đổi. Các fields khác giữ nguyên.

### 4.4 Cập nhật Quota cho user cụ thể

```yaml
PUT /api/v1/admin/users/{user_id}/quota
```

**Request:**

```json
{
  "max_storage_gb": 500,
  "max_knowledge_bases": 100
}
```

> Override quota mặc định cho user cụ thể. Giá trị override được ưu tiên hơn system default.

---

## 5. Alerting & Monitoring

### 5.1 Cảnh báo Quota

| Sự kiện | Mức độ | Thông báo |
|---------|--------|-----------|
| User đạt **80%** bất kỳ resource quota nào | Warning | Thông báo Admin + hiển thị cảnh báo cho user |
| User đạt **100%** hard limit | Critical | Thông báo Admin + block user thao tác |
| Nhiều users cùng đạt 80%+ storage | Warning | Thông báo Admin cần review system capacity |
| Rate limit bị trigger > 10 lần/giờ cho 1 user | Warning | Có thể là abuse — Admin cần review |

### 5.2 Dashboard Metrics

Admin monitoring dashboard hiển thị:

| Metric | Mô tả | Hiển thị |
|--------|-------|----------|
| Storage usage distribution | Phân bố usage storage của tất cả users | Histogram |
| Users near quota | Danh sách users đạt > 80% bất kỳ quota nào | Table |
| KB count per user | Số KB mỗi user đang sở hữu | Bar chart |
| Rate limit triggers | Số lần rate limit bị trigger per user per hour | Time series |
| Queue backlog | Số documents đang chờ trong Ingestion Queue | Gauge |
| Active ingestion tasks | Số documents đang được xử lý đồng thời per user | Gauge |

### 5.3 API Quota Status trong Response

Mọi API response liên quan đến quota đều trả về thông tin usage hiện tại trong response body hoặc headers, giúp user/client biết trạng thái quota:

**Ví dụ trong upload response:**

```json
{
  "uploaded": [...],
  "quota_status": {
    "storage": {
      "used_gb": 85.2,
      "limit_gb": 100,
      "percentage": 85.2,
      "status": "warning"
    },
    "documents_in_kb": {
      "used": 3500,
      "limit": 10000,
      "status": "ok"
    }
  }
}
```

---

## 6. Triển khai kỹ thuật

### 6.1 Rate Limiter

| Thuộc tính | Giá trị |
|------------|---------|
| Algorithm | **Sliding Window Counter** |
| Backend | Redis 7+ |
| Key pattern | `rate_limit:{user_id}:{endpoint}:{window}` |
| Window size | 1 phút (cho query rate limit) |
| Precision | Giây |

**Cơ chế Sliding Window Counter:**

```
Chia 1 phút thành các bucket 1 giây.
Mỗi request → increment counter tại bucket hiện tại.
Tổng requests = sum(counters trong 60 giây gần nhất).
Nếu tổng >= limit → reject (HTTP 429).
```

**Ưu điểm so với Fixed Window:**

- Không có burst traffic ở ranh giới window.
- Smooth hơn trong việc phân bổ requests.

### 6.2 Quota Storage

| Loại quota | Lưu trữ | Caching |
|-----------|---------|---------|
| User quotas (limits) | PostgreSQL | Redis cache (TTL 5 phút) |
| User usage (current) | PostgreSQL | Redis cache (TTL 1 phút) |
| Rate limit counters | Redis | N/A (already in Redis) |
| Custom overrides | PostgreSQL | Redis cache (TTL 5 phút) |

### 6.3 Quota Check Flow

```
User Request
    │
    ▼
┌───────────────────────────┐
│  API Gateway              │
│                           │
│  1. Rate Limit Check      │──→ Redis: sliding window counter
│     (query rate limit)    │    → 429 nếu vượt
│                           │
│  2. Quota Check           │──→ Redis cache (fallback: PostgreSQL)
│     (KB count, storage,   │    → 403 nếu vượt hard limit
│      doc count, file size)│    → Warning nếu > 80%
│                           │
│  3. Pass → Route request  │
└───────────────────────────┘
```

### 6.4 Thứ tự ưu tiên Quota

Khi có nhiều nguồn quota:

```
1. User-specific override (Admin set cho user cụ thể)
    ↓ (nếu không có)
2. System default (giá trị mặc định hệ thống)
```

---

## 7. Quota khi Offboarding

Khi user bị deactivate/ban:

- **Quota released:** Tùy thuộc vào hành động Admin chọn cho KB:
  - Transfer ownership → Quota chuyển sang user mới
  - Archive KB → Storage vẫn tính (dữ liệu vẫn tồn tại trên MinIO)
  - Delete KB → Storage được giải phóng sau khi purge

- **Rate limit:** Không còn áp dụng (user không thể login)

---

## 8. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_rbac_permission.md](01_rbac_permission.md) | RBAC — quyền Admin quản lý quota |
| [02_data_governance.md](02_data_governance.md) | Data Governance — storage retention ảnh hưởng quota |
| [03_audit_logging.md](03_audit_logging.md) | Audit — ghi log khi thay đổi quota |
| [05_error_handling.md](05_error_handling.md) | Error Handling — error response format cho quota exceeded |
| [06_user_lifecycle.md](06_user_lifecycle.md) | User Lifecycle — quota khi offboarding |
| [../02_System_Architecture/03_api_design.md](../02_System_Architecture/03_api_design.md) | API Design — quota endpoints |
