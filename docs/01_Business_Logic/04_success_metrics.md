# Success Metrics — RAG Service QuickWin

[CẬP NHẬT: 09/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` — Section 8 (Đo lường thành công)

---

## 1. Chỉ số thành công chính (KPIs)

### 1.1 Product Metrics

| # | Metric | Baseline hiện tại | Mục tiêu | Deadline | Ghi chú |
|---|--------|-------------------|----------|----------|---------|
| M1 | Thời gian triển khai 1 RAG use case | Hàng tuần (cần dev) | < 1 giờ (self-service qua UI) | Phase 5 (Week 10) | Đo từ lúc user bắt đầu tạo KB đến khi query được |
| M2 | Số loại document hỗ trợ | N/A | 6+ loại (PDF, Excel, Word, Image, Audio, HTML, Code) | Phase 3 (Week 6) | Count document types parse thành công |
| M3 | Knowledge worker tự build pipeline | Không thể | 100% qua UI, không cần viết code | Phase 5 (Week 10) | Mọi tính năng config accessible qua UI |

### 1.2 Quality Metrics

| # | Metric | Baseline hiện tại | Mục tiêu | Deadline | Ghi chú |
|---|--------|-------------------|----------|----------|---------|
| M4 | Search relevancy | N/A | Hybrid search + reranking hoạt động ổn định | Phase 4 (Week 8) | Đánh giá qua manual testing; automated evaluation ở future module |
| M5 | Ingestion error rate | N/A | < 2% documents fail sau retry | Phase 3 (Week 6) | (Documents FAILED / Total documents uploaded) × 100 |
| M6 | Query P95 latency | N/A | < 10s end-to-end | Phase 4 (Week 8) | Search + Reranking + LLM generation |

### 1.3 Governance Metrics

| # | Metric | Baseline hiện tại | Mục tiêu | Deadline | Ghi chú |
|---|--------|-------------------|----------|----------|---------|
| M7 | Audit log coverage | N/A | 100% critical actions được log | Phase 2 (Week 4) | Theo danh sách actions trong Section 5.2 của project brief |
| M8 | User offboarding completeness | N/A | 100% data & permissions xử lý khi offboard | Phase 5 (Week 10) | KB transfer/archive/delete + shared permissions revoked |
| M9 | Admin visibility | Không có | Dashboard với real-time metrics | Phase 5 (Week 10) | Monitoring dashboard hoạt động |

---

## 2. Phương pháp đo lường

### M1 — Thời gian triển khai RAG use case

| Thuộc tính | Chi tiết |
|-----------|---------|
| Cách đo | Đo thời gian từ khi user tạo KB mới đến khi thực hiện query đầu tiên thành công |
| Công cụ | Timestamp tracking trong audit logs (CREATE KB → first successful QUERY) |
| Tần suất | Báo cáo hàng tháng |
| Ngưỡng cảnh báo | > 2 giờ cho 1 use case mới |

### M2 — Số loại document hỗ trợ

| Thuộc tính | Chi tiết |
|-----------|---------|
| Cách đo | Count distinct file types được parse thành công (status = COMPLETED) |
| Danh sách target | PDF, Word (.docx/.doc), Excel (.xlsx/.xls/.csv), Image (.png/.jpg/.jpeg/.webp), Audio (.mp3/.wav/.m4a), HTML (.html/.htm), Code (source files) |
| Tần suất | Verify mỗi cuối phase |
| Phase 2 target | PDF, Word, Excel |
| Phase 3 target | + Image, Audio, HTML, Code |

### M3 — Knowledge worker tự build pipeline

| Thuộc tính | Chi tiết |
|-----------|---------|
| Cách đo | Kiểm tra tất cả pipeline config options có thể thay đổi qua UI, không có tính năng nào yêu cầu viết code |
| Công cụ | UI testing checklist, user acceptance testing (UAT) |
| Tần suất | Verify ở Phase 5 |

### M4 — Search relevancy

| Thuộc tính | Chi tiết |
|-----------|---------|
| Cách đo | Manual evaluation: đánh giá top-K results có chứa thông tin đúng cho câu hỏi test không |
| Bộ test | Tạo 50+ test queries với expected answers từ tài liệu thật |
| Tần suất | Cuối Phase 4, trước release |
| Future | Automated evaluation module sẽ dùng ground truth dataset + metrics (retrieval recall/precision, answer faithfulness/relevance) |

### M5 — Ingestion error rate

| Thuộc tính | Chi tiết |
|-----------|---------|
| Cách đo | `(FAILED documents sau 3 retries) / (Total documents uploaded) × 100` |
| Nguồn dữ liệu | PostgreSQL: `uploaded_documents` table, status field |
| Tần suất | Giám sát liên tục trên Admin Dashboard |
| Ngưỡng cảnh báo | > 5% → alert Admin |
| Mục tiêu | < 2% |

### M6 — Query P95 latency

| Thuộc tính | Chi tiết |
|-----------|---------|
| Cách đo | Percentile 95 của end-to-end query time (từ nhận request đến trả response) |
| Breakdown | Per-step latency cũng được log: Embedding (≤5s) + Vector Search (≤3s) + Fulltext Search (≤3s) + Reranker (≤5s) + LLM (≤30s) |
| Nguồn dữ liệu | Query metadata logs (correlation_id, per-step latency) |
| Tần suất | Giám sát liên tục, báo cáo hàng ngày |
| Ngưỡng cảnh báo | P95 > 15s → alert |

### M7 — Audit log coverage

| Thuộc tính | Chi tiết |
|-----------|---------|
| Cách đo | Checklist verification: mỗi action trong danh sách bắt buộc audit phải có log entry tương ứng |
| Danh sách actions | KB (tạo/xóa/archive/restore/visibility/export), Document (upload/delete/restore/purge/retry/access CONFIDENTIAL), Permission (share/revoke), Pipeline Config (thay đổi), User Management (tạo/deactivate/role change), Query CONFIDENTIAL KB, System (tenant config/retention/force purge) |
| Công cụ | Integration test: thực hiện từng action → verify audit log entry |
| Tần suất | Verify mỗi cuối phase |

### M8 — User offboarding completeness

| Thuộc tính | Chi tiết |
|-----------|---------|
| Cách đo | Sau offboarding, verify: (1) user không thể login, (2) sessions revoked, (3) owned KBs đã transfer/archive/delete, (4) shared permissions revoked, (5) audit log ghi đủ |
| Công cụ | End-to-end test cho offboarding flow |
| Tần suất | Verify ở Phase 5 |

### M9 — Admin visibility (Dashboard)

| Thuộc tính | Chi tiết |
|-----------|---------|
| Cách đo | Dashboard hiển thị đầy đủ metrics: active users, KB usage, ingestion health, query metrics, resource utilization, audit highlights |
| Công cụ | UAT với Admin role |
| Tần suất | Verify ở Phase 5 |

---

## 3. Metrics theo Phase

| Phase | Metrics cần đạt | Deadline |
|-------|-----------------|----------|
| Phase 1 (Week 1–2) | — | Foundation, chưa có metrics target |
| Phase 2 (Week 3–4) | M7 (Audit log coverage 100%) | Week 4 |
| Phase 3 (Week 5–6) | M2 (6+ document types), M5 (Error rate < 2%) | Week 6 |
| Phase 4 (Week 7–8) | M4 (Search relevancy ổn định), M6 (P95 < 10s) | Week 8 |
| Phase 5 (Week 9–10) | M1 (< 1 giờ deploy), M3 (100% UI), M8 (Offboarding 100%), M9 (Dashboard) | Week 10 |

---

## 4. Error Handling Metrics (bổ sung)

Các metrics liên quan đến error handling và system resilience:

| Metric | Mô tả | Ngưỡng |
|--------|-------|--------|
| Ingestion retry success rate | % documents thành công sau retry (trong 3 lần) | > 95% |
| DLQ size | Số documents trong Dead Letter Queue | Alert khi > threshold (configurable) |
| Circuit breaker open events | Số lần circuit breaker mở (external deps down) | Alert khi xảy ra |
| Retrieval degraded mode events | Số lần hệ thống chạy ở degraded mode (1 search engine down) | Giám sát, không có target cụ thể |
| Error rate tổng | % requests lỗi trong 5 phút | < 5% (alert khi vượt) |
| Queue backlog | Số messages chờ xử lý trong queue | Alert khi > threshold |
| Worker utilization | % sử dụng workers | Alert khi > 80% sustained |

---

## 5. Quota Metrics (giám sát)

| Resource | Default Quota | Soft Warning | Hard Limit | Đối tượng |
|----------|--------------|-------------|------------|-----------|
| Số KB tối đa | 50 | — | Block tạo mới | Per tenant |
| Storage tổng | 100 GB | 80% (80 GB) | 100% (block upload) | Per tenant |
| Documents per KB | 10,000 | — | Block upload | Per KB |
| Document size | 200 MB | — | Reject upload | Per file |
| Ingestion concurrency | 10 | — | Queue throttling | Per tenant |
| Query rate | 60/phút | — | HTTP 429 | Per user |
| Export | 5/ngày | — | Soft limit | Per user |

---

## Changelog

| Version | Ngày | Thay đổi |
|---------|------|----------|
| 1.0 | 09/03/2026 | Tạo mới — 9 KPIs, phương pháp đo lường chi tiết, error handling & quota metrics |
