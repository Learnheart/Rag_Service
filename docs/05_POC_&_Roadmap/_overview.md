# 05 — POC & Roadmap

[CẬP NHẬT: 15/03/2026]

---

## Mục đích

Thư mục này chứa toàn bộ tài liệu về lộ trình triển khai và kế hoạch POC của dự án **RAG Service QuickWin**, bao gồm:

- **Phase Planning:** Chi tiết 5 phases / 10 tuần — tính năng, deliverables, dependencies cho mỗi phase.
- **Sprint Backlog:** Breakdown công việc theo sprint, ước lượng effort, assign ownership.
- **POC Plan:** Kế hoạch Proof of Concept cho các component rủi ro cao (Content Segmentation, Hybrid Search, Multi-model Embedding).
- **Risk Register:** Danh sách rủi ro, đánh giá impact/probability, mitigation plan.
- **Release Plan:** Tiêu chí release cho mỗi phase, checklist go/no-go.

## Tổng quan 5 Phases

| Phase | Tuần | Focus |
|-------|------|-------|
| Phase 1 | Week 1–2 | Core Foundation — Auth, RBAC, KB CRUD, Document management, Audit infrastructure |
| Phase 2 | Week 3–4 | Ingestion Pipeline — Parser, Segmenter, Chunker, Embedder, Indexer, Error handling |
| Phase 3 | Week 5–6 | Extended Ingestion — Thêm document types, multi-model embedding, data lifecycle |
| Phase 4 | Week 7–8 | Retrieval Pipeline — Hybrid search, RRF fusion, Reranker, LLM generation, degradation |
| Phase 5 | Week 9–10 | Integration & Polish — No-Code UI, sharing, admin dashboard, e2e testing |

## Tài liệu gốc tham chiếu

- `00-project-brief-v2.md` — Section 9 (Phân chia Phases)
- `architecture.md` — Section 14 (Implementation Roadmap)

## Trạng thái

| Tài liệu | Trạng thái |
|-----------|------------|
| Phase Planning Chi tiết | [x] Hoàn thành (`01_phase_planning.md`) |
| Sprint Backlog | [x] Hoàn thành (`02_sprint_backlog.md`) |
| POC Plan | [x] Hoàn thành (`03_poc_plan.md`) |
| Risk Register | [x] Hoàn thành (`04_risk_register.md`) |
| Release Plan | [x] Hoàn thành (`05_release_plan.md`) |
