# PLAYBOOK — RAG Service QuickWin

[CẬP NHẬT: 09/03/2026]

---

## Mục đích

File này ghi chép lại các lệnh, quy trình và workflow chuẩn để cập nhật và vận hành dự án RAG Service QuickWin. Mọi thành viên trong team đều tham chiếu file này khi thực hiện các tác vụ lặp lại.

---

## 1. Quy trình tạo tài liệu mới

### Bước thực hiện

1. Xác định tài liệu thuộc folder nào trong cấu trúc `docs/01-05`.
2. Tạo file `.md` trong folder tương ứng, đặt tên theo format: `<số-thứ-tự>_<tên-tài-liệu>.md`.
3. Đảm bảo dòng đầu tiên sau tiêu đề là `[CẬP NHẬT: DD/MM/YYYY]`.
4. Viết nội dung bằng **tiếng Việt có dấu chuẩn 100%**.
5. Cập nhật bảng trạng thái trong `_overview.md` của folder đó.
6. Cập nhật checklist trong `PROGRESS.md`.

### Ví dụ

```bash
# Tạo tài liệu PRD trong folder Business Logic
# File: docs/01_Business_Logic/01_prd.md
# Cập nhật: docs/01_Business_Logic/_overview.md (đánh dấu [x])
# Cập nhật: docs/PROGRESS.md (đánh dấu [x])
```

---

## 2. Quy trình cập nhật tài liệu

1. Mở file cần cập nhật.
2. Thay đổi nội dung cần thiết.
3. Cập nhật ngày ở dòng `[CẬP NHẬT: DD/MM/YYYY]`.
4. Commit với message mô tả thay đổi.

---

## 3. Quy trình Git

### Commit tài liệu

```bash
# Stage file cụ thể
git add docs/01_Business_Logic/01_prd.md

# Commit với message tiếng Việt
git commit -m "Tạo PRD chi tiết cho RAG Service QuickWin"

# Push lên remote
git push origin main
```

### Tạo branch cho feature mới

```bash
git checkout -b feature/ingestion-pipeline
# ... làm việc ...
git add .
git commit -m "Thiết kế ingestion pipeline"
git push -u origin feature/ingestion-pipeline
```

---

## 4. Quy trình review tài liệu

1. Tạo Pull Request trên GitHub với tiêu đề mô tả nội dung.
2. Assign reviewer (ít nhất 1 người từ Solution Architect Team).
3. Reviewer kiểm tra:
   - Nội dung chính xác và đầy đủ.
   - Tiếng Việt có dấu chuẩn 100%.
   - Có dòng `[CẬP NHẬT: DD/MM/YYYY]`.
   - Nhất quán với các tài liệu liên quan.
4. Merge sau khi được approve.

---

## 5. Cấu trúc thư mục — Tham chiếu nhanh

```
docs/
├── 01_Business_Logic/       # PRD, personas, use cases, metrics
│   └── _overview.md
├── 02_System_Architecture/  # Kiến trúc, component, API, deployment
│   └── _overview.md
├── 03_Data_Integration/     # Data model, pipeline, storage, segmentation
│   └── _overview.md
├── 04_Security_Tiers/       # RBAC, governance, audit, quota, error handling
│   └── _overview.md
├── 05_POC_&_Roadmap/        # Phase planning, sprint, POC, risk, release
│   └── _overview.md
├── 99_References/           # Tài liệu tham khảo gốc (read-only)
│   └── _overview.md
├── PROGRESS.md              # ← Bạn đang đọc playbook, progress ở đây
└── PLAYBOOK.md              # ← File này
```

---

## 6. Quy ước đặt tên file

| Loại | Format | Ví dụ |
|------|--------|-------|
| Tài liệu chính | `<số>_<tên>.md` | `01_prd.md`, `02_api_design.md` |
| Overview | `_overview.md` | Mỗi folder có 1 file |
| Diagram | `<tên>_diagram.md` | `ingestion_pipeline_diagram.md` |
| ADR | `adr_<số>_<tên>.md` | `adr_001_queue_architecture.md` |

---

## 7. Workflow với Claude Code

### Tạo tài liệu mới bằng Claude

```
# Yêu cầu Claude tạo tài liệu cụ thể
> Tạo PRD chi tiết dựa trên 00-project-brief-v2.md, lưu vào docs/01_Business_Logic/01_prd.md

# Yêu cầu Claude cập nhật progress
> Cập nhật PROGRESS.md: đánh dấu hoàn thành task "Tạo PRD chi tiết"
```

### Review tài liệu bằng Claude

```
# Yêu cầu Claude review tài liệu
> Review docs/02_System_Architecture/01_high_level_architecture.md — kiểm tra tính nhất quán với architecture.md

# Yêu cầu Claude tìm gap
> So sánh PROGRESS.md với _overview.md của từng folder — liệt kê các task còn thiếu
```

---

## 8. Checklist trước khi kết thúc mỗi phase

- [ ] Tất cả tài liệu của phase đã được tạo và review.
- [ ] `PROGRESS.md` đã được cập nhật — tất cả task đánh dấu `[x]`.
- [ ] `_overview.md` của các folder liên quan đã cập nhật trạng thái.
- [ ] Không còn task nào bị block (`⚠️ BLOCKER`).
- [ ] Commit và push toàn bộ thay đổi lên repository.
