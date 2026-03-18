# Data Governance Policy — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.2) · `architecture.md` (v4.1.0)

---

## 1. Tổng quan

Chính sách Data Governance của RAG Service QuickWin định nghĩa các quy tắc quản lý vòng đời dữ liệu, phân loại độ nhạy cảm, chính sách lưu giữ (retention), khả năng xuất dữ liệu (data portability), và chiến lược sao lưu & phục hồi (backup & recovery). Mọi quy tắc được thiết kế để đảm bảo tính toàn vẹn, khả năng truy vết, và tuân thủ yêu cầu quản trị dữ liệu.

---

## 2. Data Lifecycle Management

### 2.1 Sơ đồ trạng thái

```
                    ┌──────────────────────────────────────────┐
                    │                                          │
                    │              ┌──────────┐                │
                    │    ┌────────▶│ ARCHIVED │────────┐       │
                    │    │         └──────────┘        │       │
                    │    │ archive     │ restore       │       │
                    │    │             ▼               │       │
  Tạo mới ───▶ ┌────────┐       ┌──────────┐    soft_delete   │
               │ ACTIVE  │◀─────│ (restore) │         │       │
               └────────┘       └──────────┘         │       │
                    │                                  │       │
                    │ soft_delete                       │       │
                    ▼                                  ▼       │
               ┌──────────────┐                               │
               │ SOFT_DELETED │◀──────────────────────────────┘
               └──────────────┘
                    │
                    │ auto purge (sau retention period)
                    │ hoặc force purge (Admin)
                    ▼
               ┌──────────┐
               │  PURGED  │  ← Không thể phục hồi
               └──────────┘
```

### 2.2 Chi tiết trạng thái

| Trạng thái | Mô tả | Chuyển tiếp cho phép |
|------------|-------|----------------------|
| `ACTIVE` | Document đang được sử dụng trong KB, tham gia search/retrieval. Đây là trạng thái mặc định sau khi ingestion hoàn tất | → `ARCHIVED` (manual hoặc policy) · → `SOFT_DELETED` (user xóa) |
| `ARCHIVED` | Document không tham gia search nhưng vẫn được lưu trữ. File gốc vẫn nằm trên MinIO. Metadata vẫn nằm trên PostgreSQL. Có thể restore về `ACTIVE` bất cứ lúc nào | → `ACTIVE` (restore) · → `SOFT_DELETED` (xóa từ archive) |
| `SOFT_DELETED` | Document nằm trong Trash, chờ purge. User có thể restore trong thời gian retention period. Chunks bị đánh dấu `is_active = FALSE` (không tham gia search) | → `ACTIVE` (restore trước khi hết retention) · → `PURGED` (auto sau retention period hoặc Admin force purge) |
| `PURGED` | Xóa vĩnh viễn khỏi **tất cả** storage: file gốc (MinIO), metadata (PostgreSQL), vector embeddings (Milvus), fulltext index (Elasticsearch) | **Không thể phục hồi** |

### 2.3 Quy tắc chuyển trạng thái

| Hành động | Ai thực hiện | Điều kiện |
|-----------|-------------|-----------|
| Archive | KB owner | Document đang `ACTIVE` |
| Restore từ Archive | KB owner | Document đang `ARCHIVED` |
| Soft Delete | KB owner | Document đang `ACTIVE` hoặc `ARCHIVED` |
| Restore từ Trash | KB owner | Document đang `SOFT_DELETED`, còn trong retention period |
| Auto Purge | Hệ thống (scheduled job) | Document `SOFT_DELETED` quá retention period |
| Force Purge | Admin | Document đang `SOFT_DELETED` |

### 2.4 Xử lý khi Soft Delete

Khi một document bị soft delete, hệ thống thực hiện:

1. **PostgreSQL:** Cập nhật `is_active = FALSE`, `deleted_at = NOW()`, `status = 'SOFT_DELETED'`
2. **Milvus:** Chunks được đánh dấu `is_active = FALSE` → không xuất hiện trong kết quả search
3. **Elasticsearch:** Chunks được đánh dấu `is_active = FALSE` → không xuất hiện trong kết quả search
4. **MinIO:** Không xóa file gốc (vẫn lưu để có thể restore)

### 2.5 Xử lý khi Purge

Khi một document bị purge (auto hoặc force), hệ thống xóa **vĩnh viễn**:

1. **MinIO:** Xóa file gốc khỏi object storage
2. **Milvus:** Xóa toàn bộ vector embeddings của document
3. **Elasticsearch:** Xóa toàn bộ fulltext index entries của document
4. **PostgreSQL:** Xóa chunks records, cập nhật document status = `PURGED`
5. **Audit Log:** Ghi lại hành động purge (bao gồm document ID, filename, purge reason)

---

## 3. Data Retention Policy

### 3.1 Bảng retention

| Loại dữ liệu | Thời gian lưu giữ | Chính sách | Khả năng cấu hình |
|---------------|-------------------|------------|-------------------|
| Active documents | **Không giới hạn** | Lưu trữ cho đến khi user xóa hoặc archive | N/A |
| Soft-deleted documents (Trash) | **30 ngày** (mặc định) | Auto purge sau retention period. Admin có thể force purge sớm hơn | Có — Admin thiết lập |
| Query logs & metadata | **90 ngày** (mặc định) | Phục vụ audit trail và future evaluation module. Auto rotate sau retention period | Có — Admin thiết lập |
| Ingestion pipeline logs | **30 ngày** | Structured logs phục vụ debugging. Auto rotate | Không |
| User activity audit logs | **365 ngày** (mặc định) | Compliance requirement. **Immutable** — không cho phép xóa hay sửa | Có — Admin thiết lập (chỉ tăng, không giảm) |

### 3.2 Auto Purge Mechanism

- **Scheduled Job:** Chạy daily (có thể cấu hình tần suất)
- **Logic:**
  1. Tìm tất cả documents có `status = 'SOFT_DELETED'` và `deleted_at + retention_period < NOW()`
  2. Thực hiện purge cho từng document (xem mục 2.5)
  3. Ghi audit log cho mỗi document bị purge
- **Batch size:** Xử lý tối đa 1000 documents per batch để tránh lock database
- **Alerting:** Ghi log tổng hợp sau mỗi lần chạy: số documents purged, errors (nếu có)

### 3.3 Log Rotation

| Loại log | Chiến lược rotation | Lưu trữ sau rotation |
|----------|--------------------|-----------------------|
| Query logs | Chuyển sang cold storage sau 90 ngày, xóa sau 180 ngày | Cold storage (nếu có) |
| Pipeline logs | Xóa sau 30 ngày | Không lưu |
| Audit logs | Chuyển sang cold storage sau 365 ngày | Giữ vĩnh viễn trong cold storage |

---

## 4. Data Classification & Sensitivity

### 4.1 Các mức phân loại

Hệ thống hỗ trợ 3 mức phân loại độ nhạy cảm cho dữ liệu, áp dụng ở cấp KB (kế thừa xuống document) hoặc override ở cấp document.

| Level | Label | Mô tả | Quy tắc áp dụng |
|-------|-------|-------|-----------------|
| Level 1 | `PUBLIC` | Tài liệu công khai, mọi user trong hệ thống đều truy cập được | Default cho KB có `visibility = public` |
| Level 2 | `INTERNAL` | Tài liệu nội bộ, chỉ user được share mới truy cập được | Default cho KB có `visibility = private` hoặc `custom` |
| Level 3 | `CONFIDENTIAL` | Tài liệu nhạy cảm, yêu cầu explicit permission và **audit mọi access** | KB owner gắn label thủ công |

### 4.2 Quy tắc kế thừa

```
KB classification = INTERNAL
    │
    ├── document_1.pdf → INTERNAL (kế thừa từ KB)
    ├── document_2.pdf → CONFIDENTIAL (override bởi owner)
    └── document_3.pdf → INTERNAL (kế thừa từ KB)
```

- **Mặc định:** Document kế thừa classification từ KB.
- **Override:** KB owner có thể gắn classification cao hơn cho từng document riêng lẻ.
- **Quy tắc nâng cấp:** Có thể nâng cấp (INTERNAL → CONFIDENTIAL) nhưng không nên hạ cấp thấp hơn KB level.

### 4.3 Hành vi theo mức phân loại

| Hành vi | PUBLIC | INTERNAL | CONFIDENTIAL |
|---------|--------|----------|-------------|
| Hiển thị trong search | Theo KB visibility | Theo KB visibility + permission | Theo explicit permission |
| Audit khi truy cập | Không bắt buộc | Không bắt buộc | **Bắt buộc** — mọi access (view, search, download) |
| Audit khi query | Không | Không | **Có** — log query text + retrieved docs |
| Download tracking | Không | Không | **Có** — ghi lại ai download, khi nào |
| Admin notification | Không | Không | Tùy chọn — thông báo khi có CONFIDENTIAL access |

### 4.4 Admin Enforcement

- Admin có thể **enforce minimum classification level** cho toàn hệ thống hoặc cho một số nhóm KB nhạy cảm.
- Ví dụ: Tất cả KB trong group "Legal" phải có classification tối thiểu là `INTERNAL`.
- Enforcement được kiểm tra khi:
  - Tạo KB mới
  - Thay đổi classification của KB/document
  - Import KB từ file export

---

## 5. Data Export & Portability

### 5.1 KB Export (User)

KB owner có thể export toàn bộ KB thành package ZIP để backup hoặc di chuyển.

**Nội dung export bao gồm:**

| Thành phần | Mô tả | Format |
|-----------|-------|--------|
| Documents gốc | File gốc từ MinIO (PDF, DOCX, v.v.) | Original format |
| Metadata | Thông tin KB, document metadata, permissions | JSON |
| Pipeline Config | Cấu hình Ingestion Pipeline và Retrieval Pipeline | JSON |
| Classification | Label phân loại cho KB và từng document | JSON (trong metadata) |

**Nội dung export KHÔNG bao gồm:**

| Thành phần | Lý do |
|-----------|-------|
| Vector embeddings | Sẽ được re-generate khi import (phụ thuộc vào model version) |
| Search index (ES) | Sẽ được rebuild khi import |
| Chunks | Sẽ được tạo lại qua ingestion pipeline khi import |
| Audit logs | Thuộc về hệ thống, không thuộc KB |

**API:**

```yaml
POST /api/v1/knowledge-bases/{kb_id}/export
```

**Response:** File ZIP (async — trả về `job_id`, download khi hoàn tất)

**Giới hạn:** 5 exports/ngày per user (configurable — xem `04_quota_rate_limiting.md`)

### 5.2 Audit Log Export (Admin)

Admin có thể export audit logs theo time range.

**API:**

```yaml
POST /api/v1/admin/audit-logs/export
```

**Request:**

```json
{
  "from_date": "2026-01-01T00:00:00Z",
  "to_date": "2026-03-15T23:59:59Z",
  "format": "csv",
  "filters": {
    "action": ["CREATE", "DELETE", "SHARE"],
    "resource_type": "KB"
  }
}
```

**Supported formats:** `csv`, `json`

---

## 6. Backup & Recovery

### 6.1 Chiến lược sao lưu

| Component | Chiến lược Backup | RPO (Recovery Point Objective) | RTO (Recovery Time Objective) |
|-----------|-------------------|-------------------------------|-------------------------------|
| **PostgreSQL** (metadata, config, audit logs) | Daily full backup + WAL continuous archiving | < 1 giờ | < 2 giờ |
| **MinIO** (documents gốc) | Daily incremental backup + cross-site replication (nếu multi-DC) | < 24 giờ | < 4 giờ |
| **Milvus** (vector index) | Daily snapshot. Có thể rebuild hoàn toàn từ documents gốc | Rebuild from source | < 8 giờ (rebuild) |
| **Elasticsearch** (fulltext index) | Daily snapshot. Có thể rebuild hoàn toàn từ documents gốc | Rebuild from source | < 4 giờ (rebuild) |
| **Redis** (queue state) | **Ephemeral** — không backup. Tasks sẽ retry từ persistent state (PostgreSQL) | N/A | N/A |

### 6.2 Chi tiết từng component

#### PostgreSQL

| Thuộc tính | Giá trị |
|------------|---------|
| Full backup | Daily, 02:00 UTC |
| WAL archiving | Continuous — mọi transaction đều được archive |
| Retention | 7 ngày full backup + continuous WAL |
| Recovery | Point-in-time recovery (PITR) từ WAL |
| Tool | `pg_basebackup` + WAL archiving |

#### MinIO

| Thuộc tính | Giá trị |
|------------|---------|
| Incremental backup | Daily, 03:00 UTC |
| Cross-site replication | Nếu có multi-DC, replicate real-time |
| Retention | 7 ngày incremental backup |
| Recovery | Restore từ backup hoặc failover sang replica |
| Tool | MinIO `mc mirror` hoặc built-in replication |

#### Milvus

| Thuộc tính | Giá trị |
|------------|---------|
| Snapshot | Daily, 04:00 UTC |
| Rebuild strategy | Nếu snapshot bị hỏng, rebuild toàn bộ vector index từ documents gốc qua ingestion pipeline |
| Retention | 3 ngày snapshot |
| Estimated rebuild time | < 8 giờ (phụ thuộc vào số lượng documents) |

#### Elasticsearch

| Thuộc tính | Giá trị |
|------------|---------|
| Snapshot | Daily, 04:30 UTC |
| Rebuild strategy | Nếu snapshot bị hỏng, rebuild toàn bộ fulltext index từ documents gốc |
| Retention | 3 ngày snapshot |
| Estimated rebuild time | < 4 giờ |

### 6.3 Recovery Procedure

| Scenario | Procedure | Thời gian ước tính |
|----------|-----------|-------------------|
| PostgreSQL failure | Restore từ latest full backup + replay WAL đến thời điểm cần | < 2 giờ |
| MinIO failure | Restore từ incremental backup hoặc failover sang replica | < 4 giờ |
| Milvus failure | Restore từ snapshot. Nếu không có snapshot → rebuild từ documents | < 8 giờ |
| Elasticsearch failure | Restore từ snapshot. Nếu không có snapshot → rebuild từ documents | < 4 giờ |
| Redis failure | Không cần restore — tasks sẽ retry từ PostgreSQL state | Vài phút |
| Full disaster | Restore PostgreSQL → Restore MinIO → Rebuild Milvus & ES | < 16 giờ |

### 6.4 Backup Monitoring

- **Alerting:** Thông báo khi backup job fail hoặc chạy quá thời gian dự kiến.
- **Verification:** Weekly test restore để đảm bảo backup integrity.
- **Dashboard:** Admin dashboard hiển thị backup status, last successful backup time, backup size.

---

## 7. Data Integrity

### 7.1 Consistency Checks

| Kiểm tra | Tần suất | Hành động khi phát hiện lỗi |
|----------|----------|----------------------------|
| Document metadata (PostgreSQL) vs file (MinIO) | Daily | Cảnh báo Admin nếu file bị mất trên MinIO |
| Document metadata vs chunks (Milvus/ES) | Daily | Tự động rebuild chunks cho documents thiếu |
| Orphan chunks (chunks không có document) | Weekly | Tự động xóa orphan chunks |
| Audit log integrity | Continuous | Phát hiện tampering → cảnh báo ngay lập tức |

### 7.2 Immutability Rules

| Loại dữ liệu | Quy tắc |
|---------------|---------|
| Audit logs | **Immutable** — không cho phép UPDATE hoặc DELETE. Chỉ INSERT |
| Document ID | **Immutable** — `hash(kb_id + ":" + filename)`, không thay đổi sau khi tạo |
| Purge records | **Immutable** — ghi lại document nào bị purge, không xóa record này |

---

## 8. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_rbac_permission.md](01_rbac_permission.md) | RBAC và Permission Model — quy định ai có quyền gì |
| [03_audit_logging.md](03_audit_logging.md) | Đặc tả audit logging — ghi lại mọi thay đổi dữ liệu |
| [04_quota_rate_limiting.md](04_quota_rate_limiting.md) | Quota và giới hạn lưu trữ |
| [05_error_handling.md](05_error_handling.md) | Xử lý lỗi và retry — liên quan đến data integrity |
| [06_user_lifecycle.md](06_user_lifecycle.md) | Vòng đời user — xử lý dữ liệu khi offboarding |
