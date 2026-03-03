# Future Updates — RAG Service QuickWin

> Tài liệu này liệt kê các tính năng và cải tiến được lên kế hoạch cho các phiên bản sau v1.0. Các item được phân loại theo priority và estimated effort.

**Ngày tạo:** 2025-03-03
**Cập nhật lần cuối:** 2025-03-03
**Liên quan:** [project_brief_v2.md](project_brief_v2.md)

---

## Quy ước Priority

| Priority | Ý nghĩa |
|---|---|
| 🔴 P0 | Cần làm ngay sau v1.0 — ảnh hưởng trực tiếp đến adoption và production readiness |
| 🟡 P1 | Nên làm trong 1-2 quarter tiếp theo — nâng cao trải nghiệm và mở rộng use case |
| 🟢 P2 | Nice-to-have — mở rộng platform về lâu dài |

---

## 1. RAG Evaluation Module 🔴 P0

> Hiện tại core service đã log đầy đủ query metadata (retrieved chunks, scores, latency). Module này consume logs đó để đánh giá chất lượng RAG pipeline.

**Mô tả:**
Hệ thống tách riêng cho phép user đánh giá chất lượng RAG pipeline một cách có hệ thống, thay vì chỉ dựa vào cảm nhận chủ quan.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Ground Truth Upload | User upload test dataset: question + expected answer + relevant document IDs |
| Auto Evaluation | Chạy test dataset qua pipeline, so sánh kết quả với ground truth |
| Retrieval Metrics | Recall@K, Precision@K, MRR (Mean Reciprocal Rank), NDCG |
| Generation Metrics | Answer faithfulness (có hallucinate không), answer relevance, answer completeness |
| A/B Testing | So sánh 2 pipeline configs trên cùng test dataset (ví dụ: so sánh chunking strategy A vs B) |
| Evaluation Report | Dashboard trực quan: score per metric, breakdown per question, failure analysis |
| Regression Detection | So sánh kết quả evaluation giữa các lần chạy, alert khi quality drop |

**Dependencies từ core service:**
- Query log API (đã designed for extensibility trong v1.0)
- Pipeline config export (để biết config nào đang được evaluate)

**Estimated effort:** 4-6 tuần

---

## 2. Real-time Streaming Response 🔴 P0

> v1.0 chỉ hỗ trợ sync và async query. Streaming response là yêu cầu phổ biến nhất từ end-user perspective.

**Mô tả:**
Hỗ trợ Server-Sent Events (SSE) hoặc WebSocket để stream LLM response token-by-token về client, giảm perceived latency đáng kể.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| SSE Streaming | Stream LLM generation response qua Server-Sent Events |
| Progressive Retrieval | Hiển thị retrieved documents trước khi LLM bắt đầu generate |
| Streaming + Citations | Inline citations được gắn vào response ngay khi stream (không phải chờ hết) |
| Fallback | Tự động fallback sang sync mode nếu streaming connection bị drop |
| Client SDK | Cung cấp JavaScript/Python SDK hỗ trợ streaming consumption |

**Thay đổi kiến trúc:**
- API Gateway cần hỗ trợ long-lived connections (SSE/WebSocket)
- LLM service gọi AIEP với streaming mode
- Retrieval Queue cần hỗ trợ partial response pattern

**Estimated effort:** 2-3 tuần

---

## 3. Conversation Memory & Multi-turn Chat 🟡 P1

> v1.0 mỗi query là độc lập. Multi-turn cho phép user hỏi follow-up dựa trên context trước đó.

**Mô tả:**
Hỗ trợ conversation context để user có thể hỏi follow-up mà không cần lặp lại context. Mỗi conversation session lưu trữ lịch sử trao đổi.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Conversation Session | Tạo và quản lý conversation sessions, mỗi session có unique ID |
| Context Window Management | Tự động quản lý context window: sliding window hoặc summarization khi history quá dài |
| Coreference Resolution | LLM tự động resolve "nó", "cái đó", "ở trên" dựa vào conversation history |
| Conversation History | Lưu trữ và hiển thị full conversation history per session |
| Session Sharing | Share conversation session cho user khác (read-only) |
| Export | Export conversation dưới dạng Markdown/PDF |

**Thay đổi kiến trúc:**
- Thêm `conversations` table trong PostgreSQL (session_id, kb_id, user_id, messages[], created_at)
- Retrieval pipeline nhận thêm conversation history để LLM có context
- Query rewrite step cần bắt buộc (không còn optional) để resolve coreference

**Estimated effort:** 3-4 tuần

---

## 4. Advanced RBAC & Permission Model 🔴 P0

> v1.0 chỉ có 2 role đơn giản (Admin/User) với KB-level sharing. Production enterprise cần granular hơn.

**Mô tả:**
Mở rộng permission model để hỗ trợ enterprise-grade access control.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Permission Matrix | Định nghĩa chi tiết: role × resource × action (xem bảng bên dưới) |
| Group Management | Admin hoặc User tạo groups, add/remove members. Group có thể nested (group chứa group) |
| KB Permission Levels | 3 levels per KB: `VIEWER` (chỉ query), `EDITOR` (upload/manage docs), `MANAGER` (share KB, thay đổi config) |
| Document-level Override | Override permission ở document level cho trường hợp đặc biệt (ví dụ: 1 doc CONFIDENTIAL trong KB INTERNAL) |
| Permission Inheritance | Document kế thừa permission từ KB mặc định. Override chỉ áp dụng khi explicit set. |
| API-level Authorization | Mỗi API endpoint map rõ ràng với permission required |
| Permission Audit | Log mọi thay đổi permission, hỗ trợ "who has access to what" report |

**Permission Matrix (dự kiến):**

| Action | Admin | KB Manager | KB Editor | KB Viewer |
|---|---|---|---|---|
| Tạo/xóa tenant | ✅ | ❌ | ❌ | ❌ |
| Quản lý user/role | ✅ | ❌ | ❌ | ❌ |
| Tạo KB | ✅ | ✅ | ❌ | ❌ |
| Xóa KB | ✅ | ✅ (own) | ❌ | ❌ |
| Thay đổi KB config / pipeline | ✅ | ✅ | ❌ | ❌ |
| Share KB / thay đổi permissions | ✅ | ✅ | ❌ | ❌ |
| Upload / xóa documents | ✅ | ✅ | ✅ | ❌ |
| Retry failed documents | ✅ | ✅ | ✅ | ❌ |
| Query KB | ✅ | ✅ | ✅ | ✅ |
| View documents | ✅ | ✅ | ✅ | ✅ |
| Export KB | ✅ | ✅ | ❌ | ❌ |
| View audit logs | ✅ | ✅ (own KB) | ❌ | ❌ |

**Estimated effort:** 3-4 tuần

---

## 5. Document Versioning 🟡 P1

> v1.0 không hỗ trợ versioning — user dùng replace khi cần cập nhật. Versioning giúp track thay đổi và rollback.

**Mô tả:**
Quản lý multiple versions của cùng một document, cho phép so sánh và rollback.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Auto Versioning | Mỗi lần upload replace tạo version mới (v1, v2, v3...), giữ lại bản cũ |
| Version History | Xem danh sách versions, metadata (upload time, uploader, file size, change summary) |
| Version Comparison | So sánh nội dung giữa 2 versions (diff view) |
| Rollback | Rollback về version cũ — re-process qua ingestion pipeline |
| Active Version | Chỉ 1 version active tại mỗi thời điểm (tham gia search). Các version cũ chỉ lưu trữ |
| Retention per Version | Policy: giữ tối đa N versions gần nhất, auto-purge versions cũ hơn |

**Thay đổi kiến trúc:**
- Thêm `document_versions` table (document_id, version_number, file_path, status, created_by, created_at)
- MinIO lưu file theo path: `/{tenant_id}/{kb_id}/{doc_id}/v{version}/original_file`
- Ingestion pipeline cần handle: khi upload version mới → process version mới → swap active version → cleanup old embeddings/index

**Estimated effort:** 3-4 tuần

---

## 6. External Tool Integrations 🟡 P1

> v1.0 là standalone. Enterprise cần tích hợp với hệ sinh thái hiện có.

**Mô tả:**
Connector framework cho phép RAG service kết nối với các hệ thống bên ngoài — cả inbound (data sources) lẫn outbound (consume answers).

**Tính năng chi tiết:**

| Direction | Integration | Mô tả |
|---|---|---|
| Inbound | Confluence / SharePoint | Auto-sync documents từ wiki/document management systems vào KB |
| Inbound | Google Drive / OneDrive | Watch folder, auto-import documents mới/thay đổi |
| Inbound | Database Connector | Import data từ SQL/NoSQL databases, auto-refresh theo schedule |
| Inbound | Web Crawler | Crawl website/intranet pages, convert to documents |
| Outbound | Slack / Teams Bot | Query KB trực tiếp từ chat platform |
| Outbound | API Webhook | Push notifications khi document processed, query completed |
| Outbound | CRM / Ticketing | Embed RAG answers vào Salesforce, Jira, Zendesk workflows |

**Architecture approach:**
- Connector framework dạng plugin — mỗi connector là một module độc lập
- Standardized interface: `ConnectorBase` → `fetch()`, `transform()`, `sync()`
- Sync modes: one-time import, scheduled sync (cron), real-time watch (webhook)
- Credential management: encrypted storage cho API keys/tokens per connector

**Estimated effort:** 2-3 tuần per connector, 2 tuần cho framework

---

## 7. ML-enhanced Content Segmentation 🟡 P1

> v1.0 dùng rule-based detection. ML-enhanced xử lý tốt hơn các edge cases.

**Mô tả:**
Bổ sung lightweight ML classifier để nhận diện content type chính xác hơn, đặc biệt cho các trường hợp rule-based không handle tốt.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Layout Analysis Model | Dùng document layout analysis model (ví dụ: LayoutLM, DiT) để detect vùng text/table/figure/code |
| Table Detection | Phát hiện table được format bằng spaces/tabs hoặc markdown-style (không có HTML tags) |
| Code Detection | Phân biệt inline code snippets vs prose text trong mixed documents |
| Figure/Chart Recognition | Nhận diện charts/figures trong PDF, extract caption, link với surrounding text |
| Confidence Score | Mỗi detection kèm confidence score, fallback sang rule-based nếu confidence thấp |
| Custom Training | Cho phép user train custom classifier trên document set của họ (fine-tune) |

**Estimated effort:** 4-6 tuần

---

## 8. Analytics & Insights Dashboard 🟡 P1

> Mở rộng từ Admin Monitoring Dashboard (v1.0) sang user-facing analytics.

**Mô tả:**
Dashboard cho KB owners và users biết KB của mình đang được sử dụng như thế nào, câu hỏi phổ biến là gì, và chất lượng answers ra sao.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Query Analytics | Top queries, query frequency, queries without good answers (low confidence) |
| Document Analytics | Most cited documents, documents never retrieved, stale documents |
| User Analytics | Active users per KB, usage patterns, peak hours |
| Answer Quality Signals | User feedback (thumbs up/down), answer confidence distribution |
| Knowledge Gap Detection | Tự động phát hiện câu hỏi mà KB chưa cover được → suggest documents cần thêm |
| Export Reports | Export analytics dưới dạng PDF/CSV theo time range |

**Estimated effort:** 3-4 tuần

---

## 9. Multi-language & Cross-lingual Search 🟢 P2

> v1.0 hỗ trợ tiếng Việt. Mở rộng sang multi-language cho enterprise quốc tế.

**Mô tả:**
Hỗ trợ query bằng ngôn ngữ khác với ngôn ngữ document — ví dụ hỏi bằng tiếng Việt, tìm được document tiếng Anh.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Language Detection | Auto-detect ngôn ngữ document khi upload, ngôn ngữ query khi search |
| Cross-lingual Embedding | Sử dụng multilingual embedding model để bridge giữa các ngôn ngữ |
| Language-specific Analyzer | Elasticsearch analyzer phù hợp cho từng ngôn ngữ (Vietnamese, English, Japanese, Chinese...) |
| Translation Layer | Optional: translate query sang ngôn ngữ document trước khi search (hybrid approach) |
| Per-KB Language Config | Mỗi KB có thể set primary language + supported languages |

**Estimated effort:** 3-4 tuần

---

## 10. Agentic RAG 🟢 P2

> Nâng cấp từ single-query RAG sang agentic workflow — LLM tự quyết định cần tìm thêm gì.

**Mô tả:**
LLM agent có khả năng tự phân tích câu hỏi phức tạp, chia thành sub-queries, tìm kiếm nhiều lần, tổng hợp kết quả, và tự đánh giá answer quality trước khi trả về.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Query Decomposition | LLM tự chia câu hỏi phức tạp thành sub-queries đơn giản hơn |
| Iterative Retrieval | Agent tự quyết định cần search thêm nếu kết quả chưa đủ |
| Multi-KB Search | Tìm kiếm across nhiều KBs trong cùng 1 query (với permission check) |
| Self-Evaluation | Agent tự đánh giá answer confidence, nếu thấp → retry với strategy khác |
| Tool Use | Agent có thể gọi external tools (calculator, code interpreter, web search) khi cần |
| Reasoning Trace | Hiển thị reasoning chain cho user (tại sao agent tìm kiếm cách này, dựa trên evidence nào) |

**Estimated effort:** 6-8 tuần

---

## 11. Knowledge Graph Integration 🟢 P2

> Bổ sung structured knowledge layer cùng với unstructured document search.

**Mô tả:**
Xây dựng knowledge graph từ documents, cho phép truy vấn quan hệ giữa entities, kết hợp với vector search để tăng retrieval quality.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Entity Extraction | Auto-extract entities (people, organizations, products, concepts) từ documents |
| Relation Mapping | Xác định quan hệ giữa entities (reports to, part of, related to...) |
| Graph Storage | Lưu trữ trong graph database (Neo4j hoặc tương đương) |
| Graph-augmented Retrieval | Kết hợp graph traversal + vector search: tìm document liên quan qua quan hệ entity, không chỉ semantic similarity |
| Graph Visualization | UI hiển thị knowledge graph, navigate giữa entities và documents |
| Incremental Update | Graph tự động update khi document mới được ingest |

**Estimated effort:** 8-10 tuần

---

## 12. White-label & Embeddable Widget 🟢 P2

> Cho phép embed RAG search vào website/app khác.

**Mô tả:**
Cung cấp embeddable widget (chat widget hoặc search bar) để doanh nghiệp nhúng trực tiếp vào website, helpdesk, hoặc internal tools.

**Tính năng chi tiết:**

| Feature | Mô tả |
|---|---|
| Embeddable Chat Widget | JavaScript snippet, nhúng vào bất kỳ website nào |
| Customizable UI | Tùy chỉnh colors, logo, welcome message, placeholder text |
| Domain Restriction | Widget chỉ hoạt động trên whitelisted domains |
| API Key Auth | Widget authenticate qua API key (không cần user login) |
| Rate Limiting | Configurable rate limit per widget instance |
| Analytics | Track widget usage: queries, click-through, user satisfaction |

**Estimated effort:** 3-4 tuần

---

## Roadmap tổng quan

```
v1.0 (Week 1-10)     Core RAG Platform
  │
  ├── v1.1 (Q+1)     🔴 Streaming Response + Advanced RBAC
  │
  ├── v1.2 (Q+1)     🔴 RAG Evaluation Module
  │
  ├── v2.0 (Q+2)     🟡 Multi-turn Chat + Document Versioning
  │                   🟡 External Integrations (Phase 1: Confluence, Slack)
  │                   🟡 ML-enhanced Segmentation
  │                   🟡 Analytics Dashboard
  │
  └── v3.0 (Q+3-4)   🟢 Agentic RAG
                      🟢 Knowledge Graph
                      🟢 Cross-lingual Search
                      🟢 White-label Widget
```

---

## Nguyên tắc ưu tiên

1. **User adoption trước, advanced features sau** — Streaming và RBAC ảnh hưởng trực tiếp đến việc enterprise có adopt hay không.
2. **Core quality trước, breadth sau** — Evaluation module giúp đảm bảo chất lượng trước khi mở rộng tính năng.
3. **Backward compatible** — Mọi feature mới phải backward compatible với v1.0 data và config. Không breaking changes.
4. **Modular architecture** — Mỗi feature mới là một module tách biệt, có thể enable/disable per tenant.
5. **Designed for extensibility trong v1.0** — Nhiều future features đã được chuẩn bị sẵn hooks trong v1.0 (query logging, connector interface, permission framework).

---

*Tài liệu này được review và cập nhật mỗi quarter dựa trên user feedback và business priorities.*