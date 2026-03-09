# CLAUDE.md — Quy tắc dự án RAG Service QuickWin

[CẬP NHẬT: 09/03/2026]

---

## Quy tắc ngôn ngữ

- **Bắt buộc sử dụng tiếng Việt có dấu chuẩn 100%** trong mọi file tài liệu được tạo ra.
- Tên biến, tên hàm, tên API trong code giữ nguyên tiếng Anh — chỉ comment và tài liệu viết tiếng Việt.
- Không viết tiếng Việt không dấu trong bất kỳ trường hợp nào.

## Quy tắc định dạng file

- Mọi file nội dung tài liệu phải là định dạng `.md` (Markdown).
- Đầu mỗi file phải có dòng `[CẬP NHẬT: DD/MM/YYYY]` ngay sau tiêu đề chính.
- Sử dụng Github-flavored Markdown (GFM) — hỗ trợ bảng, task list, code block.

## Cấu trúc thư mục tài liệu

```
docs/
├── 01_Business_Logic/       # PRD, personas, use cases, success metrics
├── 02_System_Architecture/  # Kiến trúc hệ thống, component design, API
├── 03_Data_Integration/     # Data models, pipeline, storage, content segmentation
├── 04_Security_Tiers/       # RBAC, governance, audit, quota
├── 05_POC_&_Roadmap/        # Phase planning, timeline, POC
├── 99_References/           # Tài liệu tham khảo gốc
├── PROGRESS.md              # Checklist tracking tiến độ
└── PLAYBOOK.md              # Hướng dẫn workflow cập nhật dự án
```

## Quy tắc commit & branching

- Commit message viết tiếng Việt, mô tả ngắn gọn thay đổi.
- Branch naming: `feature/<tên-tính-năng>`, `fix/<tên-lỗi>`, `docs/<tên-tài-liệu>`.

## Tech stack (tham chiếu nhanh)

| Component | Technology |
|-----------|------------|
| API Framework | FastAPI (Python) |
| Database | PostgreSQL 15+ |
| Vector DB | Milvus 2.3+ |
| Fulltext Search | Elasticsearch 8.x |
| File Storage | MinIO |
| Message Queue | Redis 7+ |
| Task Workers | Celery |
| Container | Kubernetes |

## Tài liệu gốc

- Project Brief: `00-project-brief-v2.md`
- Solution Architecture: `architecture.md`
- User Workflow: `user_workflow.md`
