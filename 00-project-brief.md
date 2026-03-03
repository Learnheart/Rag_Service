# Project Brief

> File này là đầu vào DUY NHẤT mà con người cần viết. Mọi agent trong pipeline sẽ dựa trên file này để tạo tài liệu.

---

## Thông tin cơ bản

| Field | Value |
|---|---|
| Tên dự án | RAG Service QuickWin |
| Ngày tạo | 2025-01-27 |
| Người tạo | Solution Architect Team |
| Loại dự án | [ ] Web App/SaaS · [ ] Mobile App · [x] AI Product · [x] LLM App · [ ] Data Platform · [ ] Khác |
| Preset sử dụng | AI Product + LLM App |

---

## 1. Vấn đề cần giải quyết

> Mô tả vấn đề bạn đang cố giải quyết. Viết từ góc nhìn người dùng.

**Vấn đề:**
Người dùng doanh nghiệp (không có background kỹ thuật) muốn xây dựng hệ thống tìm kiếm và hỏi đáp dựa trên tài liệu nội bộ (RAG - Retrieval-Augmented Generation) nhưng bị chặn bởi rào cản kỹ thuật: cần viết code, hiểu embedding, config vector database, dựng pipeline xử lý dữ liệu phức tạp. Kết quả là phải phụ thuộc hoàn toàn vào team kỹ thuật, thời gian triển khai kéo dài, và không thể tự điều chỉnh khi cần.

**Ai gặp vấn đề này?**
Người dùng doanh nghiệp thuộc nhiều phòng ban (CSKH, HR, Legal, Finance...) cần khai thác knowledge base nội bộ nhưng không có khả năng lập trình. Đồng thời, team kỹ thuật bị quá tải khi phải build và maintain từng RAG pipeline riêng cho mỗi phòng ban.

**Hậu quả nếu không giải quyết:**
- Thời gian triển khai RAG pipeline cho mỗi use case mất hàng tuần đến hàng tháng
- Team kỹ thuật trở thành bottleneck, không scale được
- Tri thức nội bộ bị phân tán, nhân viên mất thời gian tìm kiếm thủ công
- Không tận dụng được AI/LLM cho nghiệp vụ dù đã có dữ liệu sẵn

---

## 2. Giải pháp mong muốn

> Mô tả ở mức high-level — bạn muốn sản phẩm làm gì, KHÔNG cần nói HOW.

**Tầm nhìn sản phẩm (1-2 câu):**
No-Code RAG Platform cho phép người dùng doanh nghiệp tự xây dựng và vận hành hệ thống RAG hoàn chỉnh chỉ thông qua giao diện cấu hình trực quan — từ upload tài liệu, cấu hình pipeline xử lý, đến truy vấn hỏi đáp — mà không cần viết bất kỳ dòng code nào.

**Các tính năng chính mong muốn:**
1. **No-Code Pipeline Builder** — Xây dựng RAG pipeline (ingestion + retrieval) hoàn toàn bằng UI config, hỗ trợ tùy chỉnh chunking strategy, embedding model, search mode, reranker, LLM
2. **Multi-Type Document Processing** — Hỗ trợ upload và tự động xử lý nhiều loại dữ liệu: PDF, Excel, Word, Image (OCR/VLM), Audio (Whisper), HTML, Code — với parser và chunking strategy phù hợp cho từng loại
3. **Hybrid Search + Reranking** — Tìm kiếm kết hợp Vector Search (Milvus) + Fulltext Search (Elasticsearch) với RRF fusion, reranking bằng cross-encoder, và sinh câu trả lời bằng LLM
4. **Document Management** — Upload với conflict handling (skip/rename/replace), soft delete & restore từ Trash, quản lý trạng thái document xuyên suốt pipeline
5. **Simplified RBAC + KB-level Permissions** — Chỉ 2 role: Admin (quản trị hệ thống) và User (mọi thao tác còn lại). Mọi user đều có thể tự tạo KB, upload tài liệu, cấu hình pipeline. Phân quyền truy cập dựa trên KB-level sharing: KB owner share KB cho user/group khác, ai có permission thì truy cập được. Document permission kế thừa từ KB (public/private/custom)
6. **Self-service Knowledge Base** — Mọi user tự tạo và quản lý KB của riêng mình, share KB cho user/group khác bằng cách cấp permission. Mỗi KB có pipeline config riêng, hỗ trợ multi-tenant

**Điều gì KHÔNG nằm trong scope:**
1. Không hỗ trợ document versioning (user tự quản lý version, dùng replace khi cần cập nhật)
2. Không có real-time streaming response ở phiên bản đầu (hỗ trợ sync và async query)
3. Không tích hợp trực tiếp với external tools/CRM/ticketing systems
4. Không có conversation memory / multi-turn chat (mỗi query là độc lập)

---

## 3. Người dùng mục tiêu

> Liệt kê các nhóm người dùng chính.

**Nhóm người dùng 1:**
- Tên: Admin (System Administrator)
- Mô tả: Quản trị viên hệ thống, quản lý tenant, user, cấu hình hệ thống tổng thể
- Nhu cầu chính: Quản lý tenant & user, phân quyền role, giám sát system-wide

**Nhóm người dùng 2:**
- Tên: User (Unified User)
- Mô tả: Mọi người dùng trong hệ thống (gộp KB Builder + General User). Có thể vừa là người tạo KB (owner), vừa là người truy vấn KB của người khác — tùy thuộc vào permission được cấp trên từng KB
- Nhu cầu chính: Tự tạo KB, upload/quản lý tài liệu, cấu hình pipeline qua UI, share KB cho user/group khác. Đồng thời truy vấn các KB mình được share, nhận câu trả lời từ tài liệu, chỉ thấy KB mình có quyền truy cập

---

## 4. Ràng buộc & Bối cảnh

**Tech stack ưu tiên (nếu có):**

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

**Ràng buộc kỹ thuật:**
- Deploy trên Kubernetes (on-premise hoặc cloud)
- Kiến trúc microservices: mỗi processing service (Parser, Chunker, Embedder, Indexer, Searcher, Reranker, LLM) là stateless và scale độc lập
- Queue architecture: chỉ 2 queue (Ingestion Queue + Retrieval Queue), config đi kèm trong request, xử lý sequential trong worker (không có queue giữa các step)
- Auto-scale workers qua HPA: Ingestion Workers (min 2, max 20), Retrieval Workers (min 2, max 10)
- Hỗ trợ multi-tenant với data isolation
- LLM/Embedding gọi qua internal AI Endpoint Platform (AIEP)

**Ràng buộc business:**
- Timeline: 10 tuần (5 phases)
- Ưu tiên simplicity: No-Code First, config tối thiểu, auto-detect khi có thể

**Hệ thống hiện có cần tích hợp:**
- AI Endpoint Platform (AIEP) — cung cấp LLM, embedding model, reranker model
- Hệ thống authentication/SSO hiện có của doanh nghiệp

---

## 5. Đo lường thành công

> Bạn sẽ biết sản phẩm thành công khi nào?

| Metric | Hiện tại (baseline) | Mục tiêu | Thời gian |
|---|---|---|---|
| Thời gian triển khai 1 RAG use case | Hàng tuần (cần dev) | < 1 giờ (self-service qua UI) | Phase 5 (Week 10) |
| Số loại document hỗ trợ | N/A | 6+ loại (PDF, Excel, Word, Image, Audio, HTML, Code) | Phase 2 (Week 4) |
| Search relevancy (retrieval quality) | N/A | Hybrid search + reranking hoạt động ổn định | Phase 4 (Week 8) |
| Non-technical user có thể tự build pipeline | Không thể | 100% qua UI, không cần viết code | Phase 5 (Week 10) |

---

## 6. Thông tin bổ sung cho AI/ML (nếu áp dụng)

> Chỉ điền nếu dự án có yếu tố AI/ML. Bỏ qua nếu là software thuần.

**Bài toán AI:**
RAG / QA — Retrieval-Augmented Generation: tìm kiếm tài liệu liên quan và sinh câu trả lời dựa trên context

**Dữ liệu hiện có:**
- Đa dạng loại: PDF, Excel/CSV, Word/DOCX, Image (PNG/JPG), Audio, HTML, source code
- Dữ liệu do user tự upload vào Knowledge Base qua UI
- Hỗ trợ tiếng Việt (Vietnamese analyzer cho Elasticsearch, parser lang = Vietnamese)

**Yêu cầu đặc biệt về AI:**
- **Multi-model embedding**: sử dụng model khác nhau cho text (jinaai-v3), table (embed-multilingual-v3.0), code (voyage_code) — dimension 3072
- **Hybrid Search**: Vector search (Milvus, COSINE) + Fulltext search (Elasticsearch) kết hợp qua RRF fusion (vector weight 0.6, text weight 0.4)
- **Reranking**: BGE Reranker v2 M3 (cross-encoder) với score threshold 0.3
- **LLM Generation**: Sử dụng GPT-4 (hoặc model tương đương qua AIEP) với temperature 0.7
- **Query processing**: Hỗ trợ query expansion và query rewrite bằng LLM (optional, configurable)
- **Chunking strategies**: Recursive semantic (text), Row group (table), AST semantic (code), Adaptive (mixed content)
- Tất cả model AI được gọi qua AI Endpoint Platform (AIEP) — không gọi trực tiếp external API

---

## 7. Stakeholders & Decision Makers

| Người | Vai trò | Quyền quyết định |
|---|---|---|
| Solution Architect Team | Thiết kế kiến trúc & solution | Approve Architecture |
| [HUMAN_REQUIRED] | Product Owner | Approve PRD / Release |
| [HUMAN_REQUIRED] | Tech Lead | Approve Implementation / Code Review |

---

## 8. Tài liệu tham khảo

> Attach hoặc link tới bất kỳ tài liệu nào giúp agents hiểu context tốt hơn.

- [architecture.md](architecture.md) — Solution Design Document v4.1.0 (chi tiết kiến trúc, pipeline flow, data model, API design, deployment)
- [schema_design.sql](schema_design.sql) — Database schema chi tiết (referenced trong architecture.md)

---

*Sau khi điền xong, file này sẽ được sử dụng làm input cho Agent 01 — Product Strategist.*
