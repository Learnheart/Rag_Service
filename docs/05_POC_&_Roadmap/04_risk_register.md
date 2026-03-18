# Risk Register — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

---

## Tổng quan

Tài liệu này quản lý toàn bộ rủi ro đã nhận diện cho dự án **RAG Service QuickWin**. Mỗi rủi ro được đánh giá theo xác suất (Probability), mức độ ảnh hưởng (Impact), và điểm rủi ro tổng hợp (Risk Score) để ưu tiên xử lý.

### Quy ước đánh giá

**Probability (Xác suất xảy ra):**

| Mức | Giá trị | Mô tả |
|-----|---------|-------|
| Low | 1 | Ít khả năng xảy ra (< 20%) |
| Medium | 2 | Có thể xảy ra (20–60%) |
| High | 3 | Nhiều khả năng xảy ra (> 60%) |

**Impact (Mức độ ảnh hưởng):**

| Mức | Giá trị | Mô tả |
|-----|---------|-------|
| Low | 1 | Ảnh hưởng nhỏ, dễ khắc phục, không delay timeline |
| Medium | 2 | Ảnh hưởng trung bình, cần effort để khắc phục, có thể delay 1-2 ngày |
| High | 3 | Ảnh hưởng nghiêm trọng, khó khắc phục, delay ≥ 1 tuần hoặc ảnh hưởng chất lượng sản phẩm |

**Risk Score = Probability × Impact** (1–9)

| Score | Mức rủi ro | Hành động |
|-------|-----------|-----------|
| 1–2 | Thấp (🟢) | Monitor, không cần action ngay |
| 3–4 | Trung bình (🟡) | Có mitigation plan, review hàng sprint |
| 6–9 | Cao (🔴) | Mitigation bắt buộc, escalate nếu cần, review hàng tuần |

---

## Risk Register

### Rủi ro kỹ thuật (Technical Risks)

| ID | Rủi ro | Phân loại | Probability | Impact | Score | Phase ảnh hưởng | Trạng thái |
|----|--------|-----------|:-----------:|:------:|:-----:|:---------------:|:----------:|
| R-01 | Content Segmenter accuracy không đủ cho mixed documents | Technical | High (3) | High (3) | 🔴 9 | Phase 2–3 | Mở |
| R-02 | Milvus/Elasticsearch performance bottleneck khi dữ liệu lớn | Technical | Medium (2) | High (3) | 🔴 6 | Phase 4–5 | Mở |
| R-03 | Multi-model embedding tăng latency đáng kể | Technical | Medium (2) | Medium (2) | 🟡 4 | Phase 3 | Mở |
| R-04 | LLM response quality không nhất quán | Technical | Medium (2) | High (3) | 🔴 6 | Phase 4 | Mở |
| R-05 | Pipeline worker scaling issues khi burst load | Technical | Medium (2) | Medium (2) | 🟡 4 | Phase 2–5 | Mở |
| R-06 | Mất dữ liệu khi storage failover | Technical | Low (1) | High (3) | 🟡 3 | Phase 1–5 | Mở |
| R-07 | Auth/OAuth2 integration phức tạp hơn dự kiến | Technical | Medium (2) | Medium (2) | 🟡 4 | Phase 1 | Mở |
| R-08 | Elasticsearch Vietnamese analyzer hỗ trợ không đầy đủ | Technical | High (3) | Medium (2) | 🔴 6 | Phase 2, 4 | Mở |
| R-09 | AIEP availability/reliability không ổn định | Technical | Medium (2) | High (3) | 🔴 6 | Phase 2–4 | Mở |
| R-14 | Reranker model performance kém trên Vietnamese text | Technical | Medium (2) | Medium (2) | 🟡 4 | Phase 4 | Mở |
| R-15 | DLQ accumulation từ persistent ingestion failures | Technical | Medium (2) | Medium (2) | 🟡 4 | Phase 2–5 | Mở |

### Rủi ro kinh doanh (Business Risks)

| ID | Rủi ro | Phân loại | Probability | Impact | Score | Phase ảnh hưởng | Trạng thái |
|----|--------|-----------|:-----------:|:------:|:-----:|:---------------:|:----------:|
| R-10 | Timeline 10 tuần quá aggressive | Business | High (3) | High (3) | 🔴 9 | Tất cả | Mở |
| R-11 | MinIO storage costs tăng nhanh khi scale | Business | Low (1) | Medium (2) | 🟢 2 | Phase 5+ | Mở |
| R-12 | User adoption rate thấp hơn kỳ vọng | Business | Medium (2) | Medium (2) | 🟡 4 | Phase 5+ | Mở |

### Rủi ro vận hành (Operational Risks)

| ID | Rủi ro | Phân loại | Probability | Impact | Score | Phase ảnh hưởng | Trạng thái |
|----|--------|-----------|:-----------:|:------:|:-----:|:---------------:|:----------:|
| R-13 | Cross-browser UI compatibility issues | Operational | Medium (2) | Low (1) | 🟢 2 | Phase 5 | Mở |

---

## Chi tiết Mitigation Plans

### R-01: Content Segmenter Accuracy Không Đủ

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Rule-based Content Segmenter không phân biệt đúng TEXT, TABLE, CODE, IMAGE_TEXT trong documents có mixed content phức tạp (table bằng spaces, inline code vs code block, bảng nested). |
| **Nguyên nhân gốc** | Rule-based approach phụ thuộc vào structural cues (HTML tags, layout), nhưng nhiều documents không có cues rõ ràng. |
| **Ảnh hưởng** | Sai content type → sai chunking strategy → sai embedding model → retrieval quality giảm. Ảnh hưởng cascading toàn bộ pipeline. |
| **Mitigation** | (1) POC-1 (Week 3) validation sớm với 50+ documents, (2) Nếu accuracy < 75%: simplify sang TEXT/NON-TEXT only, (3) Phase 3 Content Segmenter v2 cải thiện + ML-enhanced nếu cần, (4) Cho phép user override content_type thủ công. |
| **Owner** | Backend Lead |
| **Review frequency** | Hàng tuần (Phase 2–3) |

### R-02: Milvus/Elasticsearch Performance Bottleneck

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Khi số lượng vectors/documents tăng lên (>1M chunks), Milvus query latency và Elasticsearch response time có thể vượt ngưỡng chấp nhận (P95 > 3s per engine). |
| **Nguyên nhân gốc** | Milvus COSINE similarity trên high-dimension vectors (3072) tốn tài nguyên. Elasticsearch BM25 trên large index cần tuning. |
| **Ảnh hưởng** | Query P95 latency vượt 10s target. User experience kém. |
| **Mitigation** | (1) Milvus: sử dụng IVF_FLAT hoặc HNSW index với nprobe/ef tuning, partition by KB, (2) Elasticsearch: shard strategy, index optimization, field filtering, (3) Caching layer cho frequent queries, (4) Performance testing sớm (Phase 3 cuối) với simulated data at scale, (5) Scale vertical (tăng RAM) nếu cần. |
| **Owner** | DevOps + Backend Lead |
| **Review frequency** | Hàng tuần (Phase 4–5) |

### R-03: Multi-Model Embedding Tăng Latency

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Sử dụng 3 embedding models (jinaai-v3, embed-multilingual-v3.0, voyage_code) thay vì 1 model có thể tăng latency ingestion do phải route qua nhiều endpoints, mỗi model có latency khác nhau. |
| **Nguyên nhân gốc** | Mỗi AIEP endpoint có latency riêng. Routing logic thêm overhead. Nếu batch mixed content → phải split thành sub-batches per model. |
| **Ảnh hưởng** | Ingestion throughput giảm. Documents mất lâu hơn để index. |
| **Mitigation** | (1) POC-3 (Week 5) đo latency overhead thực tế, (2) Nếu overhead > 20%: optimize batch size per model, (3) Fallback về single model (jinaai-v3) nếu quality improvement không đáng kể (POC-3 kết luận), (4) Parallel embedding: gửi sub-batches đồng thời tới các models. |
| **Owner** | Backend Lead |
| **Review frequency** | Sprint 5–6 |

### R-04: LLM Response Quality Không Nhất Quán

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | LLM (GPT-4 qua AIEP) sinh câu trả lời không nhất quán: đôi khi hallucinate, đôi khi trả lời chung chung, đôi khi miss context quan trọng. |
| **Nguyên nhân gốc** | LLM quality phụ thuộc vào prompt design, context quality, và model behavior (temperature, max tokens). Vietnamese text có thể ảnh hưởng quality. |
| **Ảnh hưởng** | User mất tin tưởng vào hệ thống. Câu trả lời sai có thể gây hậu quả nghiệp vụ. |
| **Mitigation** | (1) Prompt engineering: iterate trên system prompt, test nhiều templates, (2) Context quality: đảm bảo reranker lọc đúng chunks liên quan, (3) Temperature tuning: bắt đầu 0.7, giảm nếu cần consistency, (4) Source citations bắt buộc: user luôn thấy chunks gốc để verify, (5) Future: evaluation module đánh giá answer faithfulness/relevance. |
| **Owner** | Backend Lead + AI Team |
| **Review frequency** | Hàng tuần (Phase 4–5) |

### R-05: Pipeline Worker Scaling Issues Khi Burst Load

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Khi nhiều users upload batch lớn cùng lúc (burst load), Ingestion Workers có thể không scale kịp, dẫn đến queue backlog lớn, documents bị "stuck" ở trạng thái PROCESSING. |
| **Nguyên nhân gốc** | HPA scaling có lag time (~30s). Worker startup time. AIEP rate limit. |
| **Ảnh hưởng** | Documents mất lâu để index. User thấy trạng thái PROCESSING kéo dài. Có thể timeout. |
| **Mitigation** | (1) HPA config: min replicas đủ cho baseline load, scale-up threshold thấp, (2) Queue monitoring: alert khi backlog > threshold, (3) User-facing: hiển thị estimated processing time, queue position, (4) Throttling per user: max 10 concurrent ingestion tasks, (5) Priority queue: cho phép priority processing cho small documents. |
| **Owner** | DevOps + Backend Lead |
| **Review frequency** | Hàng sprint (Phase 2 trở đi) |

### R-06: Mất Dữ Liệu Khi Storage Failover

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Dữ liệu có thể bị mất nếu MinIO, PostgreSQL, hoặc Milvus gặp sự cố phần cứng mà backup chưa kịp chạy. |
| **Nguyên nhân gốc** | RPO (Recovery Point Objective) phụ thuộc vào tần suất backup. MinIO RPO = 24h (daily incremental). |
| **Ảnh hưởng** | Mất documents gốc của user → không thể recover. Mất metadata → hệ thống inconsistent. |
| **Mitigation** | (1) PostgreSQL: WAL continuous archiving (RPO < 1h), (2) MinIO: cross-site replication nếu multi-DC, daily incremental backup, (3) Milvus/ES: có thể rebuild từ documents gốc (MinIO), (4) Backup verification: weekly restore drill, (5) Immutable backups: backup không thể bị xóa/sửa trong retention period. |
| **Owner** | DevOps |
| **Review frequency** | Hàng tháng |

### R-07: Auth/OAuth2 Integration Phức Tạp

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Tích hợp OAuth2 với Google và GitHub có thể phức tạp hơn dự kiến: callback URL config, token exchange, user profile mapping, account linking khi user đăng ký bằng email rồi sau đó link OAuth2. |
| **Nguyên nhân gốc** | OAuth2 có nhiều edge cases: expired tokens, revoked access, multiple accounts cùng email. |
| **Ảnh hưởng** | Delay Phase 1 1-3 ngày. User không thể login bằng OAuth2. |
| **Mitigation** | (1) Sử dụng proven library (authlib, python-social-auth), (2) Implement email/password trước (Sprint 1), OAuth2 sau (Sprint 1 cuối hoặc đầu Sprint 2), (3) Account linking strategy: match by email, merge profiles, (4) Nếu delay: OAuth2 có thể move sang Sprint 2 mà không block pipeline. |
| **Owner** | Backend Lead |
| **Review frequency** | Sprint 1 |

### R-08: Vietnamese Language Support Gaps Trong Elasticsearch

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Elasticsearch Vietnamese analyzer (ICU plugin, custom analyzer) có thể không tokenize đúng tiếng Việt trong nhiều trường hợp: compound words, dấu thanh, viết tắt, thuật ngữ chuyên ngành. |
| **Nguyên nhân gốc** | Vietnamese tokenization phức tạp (từ ghép, từ láy). ES built-in analyzers không optimize cho Vietnamese. |
| **Ảnh hưởng** | Fulltext search quality kém cho Vietnamese queries. User tìm không thấy documents dù có chứa keyword. |
| **Mitigation** | (1) Sử dụng ICU analyzer + custom Vietnamese dictionary, (2) Test sớm với Vietnamese corpus (Phase 2), (3) Nếu quality kém: cân nhắc VnCoreNLP tokenizer hoặc third-party Vietnamese analyzer plugin, (4) Fallback: tăng weight Vector Search (0.7/0.3) nếu Fulltext quality không đủ cho Vietnamese, (5) N-gram sub-word matching như safety net. |
| **Owner** | Backend Lead |
| **Review frequency** | Sprint 4, Sprint 7 |

### R-09: AIEP Availability/Reliability

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | AI Endpoint Platform (AIEP) cung cấp embedding, reranker, LLM — nếu AIEP down hoặc chậm, toàn bộ ingestion và retrieval pipeline bị ảnh hưởng. |
| **Nguyên nhân gốc** | AIEP là external dependency, không thuộc quyền kiểm soát của team. Rate limiting, maintenance windows, service degradation. |
| **Ảnh hưởng** | Ingestion pipeline stall (không embed được). Retrieval pipeline fail (không rerank/generate được). |
| **Mitigation** | (1) Circuit Breaker cho mọi AIEP calls (5 fail/30s → open 60s), (2) Retry với exponential backoff (3 retries), (3) Graceful degradation (POC-4): skip reranker/LLM khi down, (4) Queue-based ingestion: documents chờ trong queue khi AIEP down, resume khi up, (5) SLA agreement với AIEP team, (6) Monitoring: alert khi AIEP error rate > 5%. |
| **Owner** | Backend Lead + DevOps |
| **Review frequency** | Hàng tuần |

### R-10: Timeline 10 Tuần Quá Aggressive

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | 10 tuần cho toàn bộ platform (auth, ingestion pipeline, retrieval pipeline, UI, testing) là aggressive. Bất kỳ delay nào ở phase trước sẽ cascade ảnh hưởng phases sau. |
| **Nguyên nhân gốc** | Scope rộng, nhiều components phụ thuộc nhau, POC có thể fail, bugs phát sinh. |
| **Ảnh hưởng** | Không kịp deadline. Phải cut features. Chất lượng giảm do rush. |
| **Mitigation** | (1) Strict scope management — không thêm features ngoài plan, (2) POC sớm cho high-risk items (Week 3, 5, 7, 8), (3) Parallel workstreams: DevOps setup infrastructure song song với development, (4) Buffer: mỗi phase có 1-2 ngày buffer cho unexpected issues, (5) Feature priority: P0 must-have, P1 should-have, P2 nice-to-have — cut P2 nếu chậm tiến độ, (6) Daily standup để phát hiện blockers sớm. |
| **Owner** | Project Manager + Tech Lead |
| **Review frequency** | Hàng ngày (standup) |

### R-11: MinIO Storage Costs Tại Scale

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Khi số lượng users và documents tăng, MinIO storage cost có thể tăng nhanh, đặc biệt nếu users upload files lớn (video, audio, high-res images). |
| **Nguyên nhân gốc** | Default quota 100GB/user. Files gốc được giữ vĩnh viễn (ACTIVE state). Soft-deleted files chiếm storage 30 ngày. |
| **Ảnh hưởng** | Infrastructure cost cao. Cần tăng storage capacity. |
| **Mitigation** | (1) Storage quota enforcement (đã có trong Phase 1), (2) Data lifecycle: auto-purge soft-deleted files, (3) Compression cho files lớn trước khi store, (4) Tiered storage: hot/cold storage tùy theo access frequency (future), (5) Monitor storage growth rate, alert khi đạt 70% capacity. |
| **Owner** | DevOps |
| **Review frequency** | Hàng tháng |

### R-12: User Adoption Rate Thấp

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Knowledge workers có thể không adopt platform mặc dù nó available: do thiếu training, UI không trực quan, hoặc không thấy giá trị so với workflow hiện tại. |
| **Nguyên nhân gốc** | Thay đổi thói quen làm việc cần thời gian. Users cần thấy giá trị ngay lập tức. |
| **Ảnh hưởng** | ROI thấp. Platform không đạt mục tiêu adoption. |
| **Mitigation** | (1) Smart defaults — user bắt đầu ngay không cần hiểu chi tiết, (2) Onboarding flow rõ ràng (< 1 giờ từ đăng ký đến query), (3) Sample/demo KBs cho user mới trải nghiệm, (4) Documentation/training materials, (5) Collect user feedback sớm (Phase 5), iterate UI/UX, (6) Champions program: đào tạo power users làm ambassador. |
| **Owner** | Product Manager |
| **Review frequency** | Hàng tháng (post-launch) |

### R-13: Cross-Browser UI Compatibility

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | No-Code Pipeline Builder UI và các giao diện khác có thể hiển thị/hoạt động khác nhau trên các browsers (Chrome, Firefox, Safari, Edge). |
| **Nguyên nhân gốc** | CSS/JS rendering khác nhau giữa browsers. Đặc biệt Safari có nhiều quirks. |
| **Ảnh hưởng** | User gặp UI bugs trên browser cụ thể. |
| **Mitigation** | (1) Target browsers: Chrome (latest 2 versions), Firefox (latest 2), Edge (latest 2), Safari (latest), (2) Sử dụng UI framework mature (React + component library), (3) Cross-browser testing trong E2E tests (Sprint 10), (4) BrowserStack hoặc tương đương cho automated cross-browser testing. |
| **Owner** | Frontend Lead |
| **Review frequency** | Sprint 9–10 |

### R-14: Reranker Model Performance Trên Vietnamese Text

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | BGE Reranker v2 M3 được train chủ yếu trên English/Chinese data. Performance trên Vietnamese text có thể kém hơn — reranking không cải thiện hoặc thậm chí làm xấu kết quả. |
| **Nguyên nhân gốc** | Model không có Vietnamese training data đáng kể. Cross-encoder cần hiểu ngữ nghĩa tiếng Việt. |
| **Ảnh hưởng** | Reranking không cải thiện retrieval quality. Thêm latency mà không thêm value. |
| **Mitigation** | (1) A/B test: so sánh kết quả có/không có reranker trên Vietnamese queries (Phase 4), (2) Nếu reranker không hiệu quả cho Vietnamese: skip reranker cho Vietnamese queries, giữ cho English/multilingual, (3) Thay thế model: cân nhắc multilingual reranker alternatives (Cohere, mxbai-rerank), (4) Score threshold tuning: điều chỉnh 0.3 → giá trị phù hợp cho Vietnamese. |
| **Owner** | Backend Lead + AI Team |
| **Review frequency** | Sprint 7–8 |

### R-15: DLQ Accumulation Từ Persistent Ingestion Failures

| Hạng mục | Chi tiết |
|----------|----------|
| **Mô tả** | Dead Letter Queue tích lũy documents fail liên tục mà không ai xử lý, dẫn đến DLQ size tăng, tốn storage, và user thấy nhiều documents ở trạng thái FAILED. |
| **Nguyên nhân gốc** | Documents có format lạ mà parser không xử lý được. AIEP intermittent failures. Không có quy trình xử lý DLQ. |
| **Ảnh hưởng** | DLQ bloat. Admin overload. User confusion khi thấy documents FAILED mà không rõ lý do. |
| **Mitigation** | (1) Detailed error messages: chỉ rõ step nào fail, lý do gì, (2) User self-service retry: user trigger retry từ UI cho FAILED documents, (3) Admin DLQ dashboard: hiển thị DLQ size, age, error categories, (4) Auto-cleanup: DLQ items > 30 ngày → notify user → auto-purge, (5) Alerting: alert Admin khi DLQ size > threshold (50 items), (6) Root cause analysis: weekly review top failure reasons, fix parser/pipeline. |
| **Owner** | Backend Lead + DevOps |
| **Review frequency** | Hàng tuần (từ Phase 2) |

---

## Risk Heat Map

```
                    Impact
             Low (1)    Medium (2)    High (3)
           ┌──────────┬──────────────┬──────────────┐
High (3)   │          │    R-08      │  R-01, R-10  │
           │          │              │              │
           ├──────────┼──────────────┼──────────────┤
Medium (2) │   R-13   │ R-03, R-05   │  R-02, R-04  │
           │          │ R-07, R-12   │  R-09        │
           │          │ R-14, R-15   │              │
           ├──────────┼──────────────┼──────────────┤
Low (1)    │          │    R-11      │    R-06      │
           │          │              │              │
           └──────────┴──────────────┴──────────────┘

Probability
```

## Tổng hợp theo mức rủi ro

### Rủi ro Cao (Score 6–9) — Cần action ngay

| ID | Rủi ro | Score | Action ưu tiên |
|----|--------|:-----:|----------------|
| R-01 | Content Segmenter accuracy | 🔴 9 | POC-1 (Week 3) validation |
| R-10 | Timeline aggressive | 🔴 9 | Strict scope management, daily tracking |
| R-02 | Milvus/ES performance | 🔴 6 | Performance testing sớm (Week 6) |
| R-04 | LLM quality | 🔴 6 | Prompt engineering + source citations |
| R-08 | Vietnamese ES support | 🔴 6 | Test Vietnamese analyzer sớm (Week 4) |
| R-09 | AIEP availability | 🔴 6 | Circuit Breaker + Graceful Degradation |

### Rủi ro Trung bình (Score 3–4) — Có mitigation plan

| ID | Rủi ro | Score | Action |
|----|--------|:-----:|--------|
| R-03 | Multi-model latency | 🟡 4 | POC-3 đo latency |
| R-05 | Worker scaling | 🟡 4 | HPA tuning, monitoring |
| R-06 | Data loss | 🟡 3 | Backup strategy, WAL |
| R-07 | OAuth2 complexity | 🟡 4 | Proven library, phased implementation |
| R-12 | Low adoption | 🟡 4 | Smart defaults, onboarding flow |
| R-14 | Reranker Vietnamese | 🟡 4 | A/B testing Phase 4 |
| R-15 | DLQ accumulation | 🟡 4 | DLQ dashboard, auto-cleanup |

### Rủi ro Thấp (Score 1–2) — Monitor

| ID | Rủi ro | Score | Action |
|----|--------|:-----:|--------|
| R-11 | Storage costs | 🟢 2 | Quota enforcement, monitoring |
| R-13 | Cross-browser | 🟢 2 | Standard UI framework, E2E testing |

---

## Quy trình quản lý rủi ro

### Review cadence

| Mức rủi ro | Tần suất review | Người review |
|-----------|-----------------|-------------|
| 🔴 Cao | Hàng tuần | Tech Lead + PM |
| 🟡 Trung bình | Hàng sprint | Tech Lead |
| 🟢 Thấp | Hàng tháng | Tech Lead |

### Escalation path

1. **Rủi ro mới phát sinh**: Team member → Tech Lead → đánh giá → thêm vào register
2. **Rủi ro trở nên nghiêm trọng hơn**: Tech Lead → PM → đánh giá lại Probability/Impact → cập nhật mitigation
3. **Rủi ro xảy ra thật (Issue)**: Tech Lead → PM → Stakeholders → execute mitigation → post-mortem

### Cập nhật register

- Mỗi lần review, cập nhật cột **Trạng thái**: `Mở` → `Đang xử lý` → `Đã giảm thiểu` → `Đóng`
- Khi rủi ro xảy ra thật, chuyển thành **Issue** và track riêng
- Cập nhật `[CẬP NHẬT: DD/MM/YYYY]` ở đầu file mỗi khi có thay đổi
