# PRD — RAG Service QuickWin

[CẬP NHẬT: 10/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.1, ngày 03/03/2025)

---

## 1. Tổng quan sản phẩm

### 1.1 Tên dự án

RAG Service QuickWin

### 1.2 Tầm nhìn sản phẩm

No-Code RAG Platform cho phép knowledge workers tự xây dựng và vận hành hệ thống RAG hoàn chỉnh chỉ thông qua giao diện cấu hình trực quan — từ upload tài liệu, cấu hình pipeline xử lý, đến truy vấn hỏi đáp — mà không cần viết bất kỳ dòng code nào. Hệ thống cung cấp smart defaults để bắt đầu nhanh, đồng thời expose đầy đủ config nâng cao cho power users.

### 1.3 Loại dự án

AI Product + LLM App

### 1.4 Nguyên tắc thiết kế

| Nguyên tắc | Mô tả |
|------------|-------|
| **No-Code First** | Người dùng có thể tự build pipeline hoàn toàn qua UI, không cần viết code |
| **Simplicity** | Config tối thiểu, auto-detect khi có thể, smart defaults cho mọi lựa chọn |
| **Multi Data Types** | Pipeline động, tự động adapt với nhiều loại dữ liệu đầu vào |

---

## 2. Vấn đề cần giải quyết

### 2.1 Mô tả vấn đề

Người dùng doanh nghiệp có hiểu biết cơ bản về RAG concepts (chunking, embedding, search) muốn tự xây dựng và vận hành hệ thống tìm kiếm — hỏi đáp dựa trên tài liệu nội bộ, nhưng bị chặn bởi rào cản triển khai: cần viết code, dựng infrastructure, config vector database, build pipeline xử lý dữ liệu phức tạp. Kết quả là phải phụ thuộc hoàn toàn vào team kỹ thuật, thời gian triển khai kéo dài, và không thể tự điều chỉnh khi cần.

### 2.2 Đối tượng gặp vấn đề

Knowledge workers có kiến thức về xây dựng Knowledge Base và hiểu concept RAG nhưng không muốn hoặc không cần viết code để triển khai — bao gồm data analysts, technical PMs, AI-savvy business users đã được training. Đồng thời, team kỹ thuật bị quá tải khi phải build và maintain từng RAG pipeline riêng cho mỗi phòng ban / use case.

### 2.3 Hậu quả nếu không giải quyết

- Thời gian triển khai RAG pipeline cho mỗi use case mất hàng tuần đến hàng tháng.
- Team kỹ thuật trở thành bottleneck, không scale được.
- Tri thức nội bộ bị phân tán, nhân viên mất thời gian tìm kiếm thủ công.
- Không tận dụng được AI/LLM cho nghiệp vụ dù đã có dữ liệu sẵn.

---

## 3. Yêu cầu tính năng

### 3.1 Tính năng chính (In-scope)

#### F1 — No-Code Pipeline Builder

Xây dựng RAG pipeline (ingestion + retrieval) hoàn toàn bằng UI config. Hỗ trợ tùy chỉnh chunking strategy, embedding model, search mode, reranker, LLM. Cung cấp smart defaults cho mỗi loại document để user mới có thể bắt đầu nhanh.

**Chi tiết Ingestion Pipeline (6 bước):**

| Bước | Tên | Mô tả |
|------|-----|-------|
| 1 | Upload Documents & Permissions | Drag & drop files, auto-detect file type, chọn document permission (public/private/custom) |
| 2 | Chunking Strategy | Chọn strategy (recursive semantic, row group, AST semantic, adaptive), config chunk size & overlap |
| 3 | Embedding Model | Chọn model — tự động theo content type hoặc manual override |
| 4 | Indexing Method | Chọn index type (Auto/HNSW/IVF Flat/Flat), metric type COSINE |
| 5 | Target Database | Chọn Milvus, Elasticsearch, hoặc Both (recommended) |
| 6 | KB Permissions | Chọn visibility cho Knowledge Base (public/private/custom) |

**Chi tiết Retrieval Pipeline (6 bước):**

| Bước | Tên | Mô tả |
|------|-----|-------|
| 1 | Retrieval Strategy | Chọn Semantic / Text / Hybrid (recommended), config vector weight |
| 2 | Prompt Processing | Optional: query expansion, query rewrite, language detection |
| 3 | Embedding Model | Auto-synced từ ingestion pipeline — không thể thay đổi |
| 4 | Top K Results | Chọn số chunks trả về (1–50, default 10) |
| 5 | Reranking | Optional: BGE Reranker v2 M3, score threshold 0.3 |
| 6 | LLM Model | Chọn LLM để sinh câu trả lời (GPT-4 default, qua AIEP) |

#### F2 — Multi-Type Document Processing

Hỗ trợ upload và tự động xử lý nhiều loại dữ liệu với parser và chunking strategy phù hợp cho từng loại.

| Loại dữ liệu | Định dạng | Parser | Chunking |
|---------------|-----------|--------|----------|
| PDF | `.pdf` | pypdf (lang: Vietnamese) | Recursive semantic |
| Word | `.docx`, `.doc` | unstructured | Recursive semantic |
| Excel/CSV | `.xlsx`, `.xls`, `.csv` | pandas → JSON | Row group |
| Image | `.png`, `.jpg`, `.jpeg`, `.webp` | VLM (gpt-4-vision) / OCR | Recursive semantic |
| Audio | `.mp3`, `.wav`, `.m4a` | Whisper (whisper-large-v3) | Recursive semantic |
| HTML | `.html`, `.htm` | unstructured | Recursive semantic |
| Code | source files | treesitter → AST | AST semantic |

#### F3 — Content Type Detection & Segmentation

Module nằm giữa Parser và Chunker trong Ingestion Pipeline. Tự động nhận diện và tách mixed content trong document.

**Pipeline flow:**
```
Document → Parser → Content Segmenter → Chunker → Embedder → Indexer
```

**Content types được hỗ trợ:**

| Content Type | Label | Chunking Strategy | Embedding Model |
|-------------|-------|-------------------|-----------------|
| Pure Text | `TEXT` | Recursive semantic | jinaai-v3 |
| Table / Structured Data | `TABLE` | Row group | embed-multilingual-v3.0 |
| Code | `CODE` | AST semantic | voyage_code |
| Mixed (text + table) | `MIXED` | Adaptive | Theo segment sau khi tách |
| Image Caption / OCR Text | `IMAGE_TEXT` | Recursive semantic | jinaai-v3 |

**Phương pháp detection:**

- **Phase 1 (Rule-based):** Dựa vào structural cues từ parser output — HTML tags (`<table>`, `<code>`), PDF layout analysis, file metadata. Ưu tiên vì cost thấp, latency thấp, deterministic.
- **Phase 2 (ML-enhanced, optional):** Lightweight classifier cho edge cases (ví dụ: table bằng spaces/tabs).

**Xử lý ranh giới (Boundary handling):**

- Khi segment nằm ở ranh giới giữa 2 loại content → giữ overlap context: text segment bao gồm 1–2 câu cuối trước bảng, table segment bao gồm caption/header phía trên.
- Mỗi segment output: `content`, `content_type` label, `source_location` (page, position), `context_before`, `context_after`.

#### F4 — Hybrid Search + Reranking

Tìm kiếm kết hợp Vector Search (Milvus) + Fulltext Search (Elasticsearch) với RRF fusion, reranking bằng cross-encoder, và sinh câu trả lời bằng LLM.

| Thành phần | Chi tiết |
|-----------|---------|
| Vector Search | Milvus, COSINE metric, top_k = 20 per collection, score threshold 0.5 |
| Fulltext Search | Elasticsearch 8.x, Vietnamese analyzer, boost title 1.5x |
| Fusion | RRF (Reciprocal Rank Fusion), k=60, vector weight 0.6, text weight 0.4 |
| Reranker | BGE Reranker v2 M3 (cross-encoder), top_k=10, batch=32, threshold 0.3 |
| LLM Generation | GPT-4 (hoặc tương đương qua AIEP), temperature 0.7 |
| Graceful Degradation | ES down → vector only; Milvus down → fulltext only; Reranker down → skip reranking |

#### F5 — Document Management

| Tính năng | Mô tả |
|-----------|-------|
| Upload | Validate file type & size, auto-detect type, conflict handling |
| Uniqueness | `hash(kb_id + ":" + filename)` — 1 file chỉ tồn tại 1 lần trong 1 KB |
| Conflict Resolution | SKIP (giữ nguyên) / RENAME (đổi tên → tạo mới) / REPLACE (ghi đè + re-process) |
| Soft Delete | Set `is_active = FALSE`, `deleted_at = NOW()`, không xóa file khỏi MinIO |
| Restore | Từ Trash UI, set `is_active = TRUE`, không cần upload lại |
| Cross-KB | Cùng file có thể tồn tại ở nhiều KB (physical copy) |

#### F6 — Simplified RBAC + KB-level Permissions

Chỉ 2 system role, phân quyền truy cập dựa trên KB-level sharing.

| Role | Quyền |
|------|-------|
| **Admin** | Quản trị hệ thống: user, cấu hình hệ thống, giám sát governance, review DLQ, quản lý quota, audit logs |
| **User** | Tự tạo KB, upload tài liệu, cấu hình pipeline, share KB, truy vấn KB được share, retry document lỗi |

**Permission model:**

| Cấp | Loại | Mô tả |
|-----|------|-------|
| KB Level | public | Tất cả users trong hệ thống truy cập được |
| KB Level | private | Chỉ KB owner |
| KB Level | custom | Users/groups được chỉ định |
| Document Level | inherit (default) | Kế thừa từ KB permission |
| Document Level | override | Public / Private / Custom — ghi đè KB permission |

#### F7 — Self-service Knowledge Base

- Mọi user tự tạo và quản lý KB của riêng mình.
- Share KB cho user/group khác bằng cách cấp permission.
- Mỗi KB có pipeline config riêng.
- Data isolation per user — mỗi user chỉ thấy KB của mình và KB được share.

### 3.2 Ngoài phạm vi (Out-of-scope)

| # | Tính năng | Lý do |
|---|-----------|-------|
| 1 | Document versioning | Đơn giản hóa — user tự quản lý version, dùng REPLACE khi cần cập nhật |
| 2 | Real-time streaming response | Phiên bản đầu chỉ hỗ trợ sync và async query |
| 3 | Tích hợp external tools/CRM/ticketing | Không nằm trong scope sản phẩm |
| 4 | Conversation memory / multi-turn chat | Mỗi query là độc lập |

### 3.3 Designed for Extensibility (Ngoài scope nhưng thiết kế sẵn)

**RAG Evaluation Module:**

- Core service log đầy đủ metadata cho mỗi query: retrieved chunks, relevance scores, reranker scores, final answer, latency.
- Evaluation module tương lai (hệ thống tách riêng) sẽ consume logs này mà không cần modify core.
- Cho phép upload ground truth dataset, chạy metrics (retrieval recall/precision, answer faithfulness/relevance), trả về report.

---

## 4. Ràng buộc

### 4.1 Ràng buộc kỹ thuật

| Ràng buộc | Chi tiết |
|-----------|---------|
| Deployment | Kubernetes (on-premise hoặc cloud) |
| Kiến trúc | Microservices — mỗi processing service stateless, scale độc lập |
| Queue | Chỉ 2 queue (Ingestion + Retrieval), config đi kèm request, sequential trong worker |
| Auto-scale | HPA: Ingestion Workers (min 2, max 20), Retrieval Workers (min 2, max 10) |
| Data Isolation | Data isolation giữa các user |
| AI Models | Gọi qua AI Endpoint Platform (AIEP) — không gọi trực tiếp external API |
| Embedding dimension | 3072 cho tất cả models |

### 4.2 Ràng buộc business

| Ràng buộc | Chi tiết |
|-----------|---------|
| Timeline | 10 tuần (5 phases) |
| Ưu tiên | No-Code First, smart defaults, auto-detect |

### 4.3 Tích hợp hệ thống hiện có

| Hệ thống | Vai trò |
|-----------|---------|
| AI Endpoint Platform (AIEP) | Cung cấp LLM, embedding model, reranker model |
| Auth nội bộ (Email/Password + OAuth2) | Xác thực người dùng — đăng ký tự do (B2C), hỗ trợ Google, GitHub |

---

## 5. Tech Stack

| Component | Technology |
|-----------|------------|
| API Framework | FastAPI (Python) |
| Database | PostgreSQL 15+ |
| Vector DB | Milvus 2.3+ |
| Fulltext Search | Elasticsearch 8.x |
| File Storage | MinIO |
| Message Queue | Redis 7+ |
| Task Workers | Celery |
| Container Orchestration | Kubernetes |
| Ingress | NGINX |

---

## 6. AI/ML Specifications

### 6.1 Bài toán

RAG / QA — Retrieval-Augmented Generation: tìm kiếm tài liệu liên quan và sinh câu trả lời dựa trên context.

### 6.2 Multi-model Embedding

| Content Type | Model | Dimension | Ghi chú |
|-------------|-------|-----------|---------|
| Text | jinaai-v3 | 3072 | Normalize, batch 100, max tokens 8191 |
| Table | embed-multilingual-v3.0 | 3072 | Prefix: "Represent this table for retrieval: " |
| Code | voyage_code | 3072 | Normalize, batch 100, max tokens 8191 |

Model được chọn tự động dựa trên `content_type` label từ Content Segmenter.

### 6.3 Chunking Strategies

| Strategy | Áp dụng cho | Chi tiết |
|----------|------------|---------|
| Recursive semantic | Text, Image Text | chunk_size=512, overlap=50, separators: `\n\n`, `\n`, `. `, ` ` |
| Row group | Table | rows_per_chunk=20, include_header=true, overlap_rows=2, output markdown_table |
| AST semantic | Code | granularity=function, max_chunk_size=1000, include context & imports |
| Adaptive | Mixed content | Auto-detect boundaries, fallback to text |

### 6.4 Indexing Strategy

| Thành phần | Chi tiết |
|-----------|---------|
| Strategy | multi_collection |
| Vector DB | Milvus — collections: kb_text, kb_table, kb_code (AUTOINDEX, COSINE) |
| Text DB | Elasticsearch — indices: kb_text_keyword (Vietnamese analyzer), kb_table_keyword, kb_code_keyword |

### 6.5 Query Logging (cho future evaluation)

Mỗi query log đầy đủ metadata:
- Retrieved chunks (IDs + scores)
- Reranker scores
- Final answer
- Total latency
- Per-step latency

### 6.6 Dữ liệu đầu vào

- Đa dạng loại: PDF, Excel/CSV, Word/DOCX, Image, Audio, HTML, Code.
- Do user tự upload vào Knowledge Base qua UI.
- Hỗ trợ tiếng Việt (Vietnamese analyzer cho ES, parser lang = Vietnamese).

---

## 7. Stakeholders & Quyết định

| Người / Team | Vai trò | Quyền quyết định |
|-------------|---------|------------------|
| Solution Architect Team | Thiết kế kiến trúc & solution | Approve Architecture |
| Product Owner | Chủ sản phẩm | Approve PRD / Release |
| Tech Lead | Trưởng nhóm kỹ thuật | Approve Implementation / Code Review |

---

## 8. Tài liệu liên quan

| Tài liệu | Vị trí | Mô tả |
|-----------|--------|-------|
| Project Brief v2.1 | `00-project-brief-v2.md` | Nguồn chính thức — đầu vào duy nhất |
| Solution Architecture v4.1.0 | `architecture.md` | Kiến trúc chi tiết (lưu ý: một số phần đã outdated so với v2 brief) |
| User Workflow v1.0.0 | `user_workflow.md` | Luồng người dùng (lưu ý: RBAC 5 role đã thay đổi thành 2 role trong v2 brief) |

### Lưu ý về tính nhất quán

Khi có xung đột giữa các tài liệu, **`00-project-brief-v2.md` luôn là nguồn chính thức**. Các điểm khác biệt chính:

| Chủ đề | v2 Brief (chính thức) | Tài liệu cũ |
|--------|----------------------|-------------|
| RBAC | 2 role: Admin, User | 5 role: Admin, System Admin, KB Manager, Contributor, Viewer |
| Document versioning | Không hỗ trợ (out-of-scope) | Có hỗ trợ versioning |
| Content Segmenter | Module mới giữa Parser và Chunker | Không có (chỉ có Content Router) |
| Embedding models | jinaai-v3, embed-multilingual-v3.0, voyage_code | openai-large, cohere, bge-large |
| Reranker | BGE Reranker v2 M3, threshold 0.3 | Nhiều lựa chọn (bge-v2, bge-large, cohere) |

---

## Changelog

| Version | Ngày | Thay đổi |
|---------|------|----------|
| 1.0 | 09/03/2026 | Tạo PRD từ project brief v2.1, architecture.md, user_workflow.md |
| 1.1 | 10/03/2026 | Cập nhật B2C: đổi SSO doanh nghiệp → Auth nội bộ (Email/Password + OAuth2), cập nhật F7 self-service KB |
