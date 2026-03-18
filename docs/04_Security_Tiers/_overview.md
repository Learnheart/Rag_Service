# 04 — Security Tiers

[CẬP NHẬT: 15/03/2026]

---

## Mục đích

Thư mục này chứa toàn bộ tài liệu về bảo mật, phân quyền và quản trị hệ thống của dự án **RAG Service QuickWin**, bao gồm:

- **RBAC & Permission Model:** Hệ thống 2 role (Admin, User) với KB-level permissions — share, inherit, visibility control.
- **Data Governance:** Quản lý vòng đời dữ liệu (ACTIVE → ARCHIVED → SOFT_DELETED → PURGED), data classification (PUBLIC, INTERNAL, CONFIDENTIAL), retention policy.
- **Audit Logging:** Ghi nhận immutable audit log cho mọi action quan trọng — format chuẩn, correlation ID xuyên suốt.
- **Quota & Rate Limiting:** Giới hạn tài nguyên per user/hệ thống (KB count, storage, document size, query rate).
- **Error Handling & Retry:** Chiến lược retry (exponential backoff), circuit breaker, graceful degradation, DLQ.
- **User Lifecycle:** Onboarding, offboarding, dormant account management.

## Mô hình phân quyền

```
Admin ─── Quản trị hệ thống, user, governance
  │
User ──── Tạo/quản lý KB, upload docs, config pipeline, truy vấn
  │
  └── KB Permission: Owner | Shared (per KB)
       └── Document Permission: Kế thừa từ KB (public/private/custom)
```

## Data Classification

| Level | Label | Mô tả |
|-------|-------|-------|
| 1 | PUBLIC | Mọi user trong hệ thống đều truy cập |
| 2 | INTERNAL | Chỉ user được share |
| 3 | CONFIDENTIAL | Yêu cầu explicit permission + audit mọi access |

## Tài liệu gốc tham chiếu

- `00-project-brief-v2.md` — Section 5 (Governance), Section 6 (Error Handling)
- `architecture.md` — Section 10 (Permission Model)

## Trạng thái

| Tài liệu | Trạng thái |
|-----------|------------|
| RBAC & Permission Model | [x] Hoàn thành (`01_rbac_permission.md`) |
| Data Governance Policy | [x] Hoàn thành (`02_data_governance.md`) |
| Audit Logging Spec | [x] Hoàn thành (`03_audit_logging.md`) |
| Quota & Rate Limiting | [x] Hoàn thành (`04_quota_rate_limiting.md`) |
| Error Handling & Retry Strategy | [x] Hoàn thành (`05_error_handling.md`) |
| User Lifecycle Management | [x] Hoàn thành (`06_user_lifecycle.md`) |
