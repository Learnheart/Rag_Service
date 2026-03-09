# 04 — Security Tiers

[CẬP NHẬT: 09/03/2026]

---

## Mục đích

Thư mục này chứa toàn bộ tài liệu về bảo mật, phân quyền và quản trị hệ thống của dự án **RAG Service QuickWin**, bao gồm:

- **RBAC & Permission Model:** Hệ thống 2 role (Admin, User) với KB-level permissions — share, inherit, visibility control.
- **Data Governance:** Quản lý vòng đời dữ liệu (ACTIVE → ARCHIVED → SOFT_DELETED → PURGED), data classification (PUBLIC, INTERNAL, CONFIDENTIAL), retention policy.
- **Audit Logging:** Ghi nhận immutable audit log cho mọi action quan trọng — format chuẩn, correlation ID xuyên suốt.
- **Quota & Rate Limiting:** Giới hạn tài nguyên per tenant/user (KB count, storage, document size, query rate).
- **Error Handling & Retry:** Chiến lược retry (exponential backoff), circuit breaker, graceful degradation, DLQ.
- **User Lifecycle:** Onboarding, offboarding, dormant account management.

## Mô hình phân quyền

```
Admin ─── Quản trị hệ thống, tenant, user, governance
  │
User ──── Tạo/quản lý KB, upload docs, config pipeline, truy vấn
  │
  └── KB Permission: Owner | Shared (per KB)
       └── Document Permission: Kế thừa từ KB (public/private/custom)
```

## Data Classification

| Level | Label | Mô tả |
|-------|-------|-------|
| 1 | PUBLIC | Mọi user trong tenant đều truy cập |
| 2 | INTERNAL | Chỉ user được share |
| 3 | CONFIDENTIAL | Yêu cầu explicit permission + audit mọi access |

## Tài liệu gốc tham chiếu

- `00-project-brief-v2.md` — Section 5 (Governance), Section 6 (Error Handling)
- `architecture.md` — Section 10 (Permission Model)

## Trạng thái

| Tài liệu | Trạng thái |
|-----------|------------|
| RBAC & Permission Model | [ ] Chưa tạo |
| Data Governance Policy | [ ] Chưa tạo |
| Audit Logging Spec | [ ] Chưa tạo |
| Quota & Rate Limiting | [ ] Chưa tạo |
| Error Handling & Retry Strategy | [ ] Chưa tạo |
| User Lifecycle Management | [ ] Chưa tạo |
