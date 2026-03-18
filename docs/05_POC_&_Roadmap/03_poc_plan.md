# POC Plan — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

---

## Tổng quan

POC (Proof of Concept) được thực hiện cho các component có **rủi ro kỹ thuật cao** — những module mà kết quả không chắc chắn và cần validation trước khi đầu tư effort triển khai production. Mỗi POC có mục tiêu rõ ràng, bộ dữ liệu test, tiêu chí thành công, và kế hoạch hành động dựa trên kết quả.

### Danh sách POC

| # | POC | Phase | Sprint | Thời lượng | Mức rủi ro |
|---|-----|-------|--------|------------|------------|
| POC-1 | Content Segmentation | Phase 2 | Sprint 3 (Week 3) | 3 ngày | Cao |
| POC-2 | Hybrid Search + RRF Fusion | Phase 4 | Sprint 7 (Week 7) | 3 ngày | Cao |
| POC-3 | Multi-Model Embedding | Phase 3 | Sprint 5 (Week 5) | 2 ngày | Trung bình |
| POC-4 | Graceful Degradation | Phase 4 | Sprint 8 (Week 8) | 1 ngày | Trung bình |

### Nguyên tắc thực hiện POC

1. **Scope nhỏ, kết luận rõ**: Mỗi POC tập trung vào 1 câu hỏi kỹ thuật cụ thể
2. **Dữ liệu test đại diện**: Sử dụng dữ liệu phản ánh thực tế production
3. **Tiêu chí định lượng**: Kết quả POC phải đo lường được, không chỉ "cảm giác tốt"
4. **Kế hoạch B**: Mỗi POC có fallback plan nếu kết quả không đạt
5. **Tài liệu hóa**: Kết quả POC được ghi chép đầy đủ để phục vụ quyết định

---

## POC-1: Content Segmentation

### Thông tin cơ bản

| Hạng mục | Chi tiết |
|----------|----------|
| **Mục tiêu** | Xác nhận rule-based Content Segmenter có thể phát hiện đúng loại nội dung (TEXT, TABLE, CODE, IMAGE_TEXT) trong mixed documents với accuracy > 90% |
| **Phase** | Phase 2 — Ingestion Pipeline |
| **Sprint** | Sprint 3 (Week 3) |
| **Thời lượng** | 3 ngày |
| **Owner** | Backend team |
| **Blocker cho** | Chunker strategy selection, Multi-model embedding routing |

### Bối cảnh & Động lực

Content Segmenter là module nằm giữa Parser và Chunker trong pipeline:

```
Document → Parser → [Content Segmenter] → Chunker → Embedder → Indexer
```

Module này quyết định:
- Loại chunking strategy được áp dụng cho mỗi segment
- Embedding model nào được sử dụng cho mỗi segment
- Cách boundary giữa các loại content được xử lý

Nếu Segmenter không chính xác → chunks sai strategy → embedding không phù hợp → retrieval quality giảm.

### Câu hỏi cần trả lời

1. Rule-based detection có đủ chính xác cho các loại content phổ biến không?
2. Edge cases nào rule-based không xử lý được (cần ML-enhanced)?
3. Boundary handling (overlap context) có bảo toàn ngữ cảnh không?
4. Latency của segmentation step có chấp nhận được không?

### Dữ liệu test

| Loại | Số lượng | Đặc điểm |
|------|----------|----------|
| PDF thuần text | 10 files | Nhiều paragraphs, headings, sub-sections |
| PDF có tables | 10 files | Bảng HTML-style và bảng visual (lines/borders) |
| PDF có code blocks | 5 files | Inline code + code blocks |
| PDF mixed (text + table + code) | 15 files | Document kỹ thuật thực tế, pha trộn nhiều content type |
| Word documents | 5 files | Text + tables + embedded images |
| Excel spreadsheets | 5 files | Pure structured data |

**Tổng: 50+ documents** — tất cả được **manually labeled** bởi team trước khi chạy POC.

### Phương pháp thực hiện

#### Bước 1: Chuẩn bị dữ liệu (0.5 ngày)

1. Thu thập 50+ documents đa dạng (từ dữ liệu thực hoặc synthetic)
2. Parse documents qua Parser service
3. Manually label từng content block trong mỗi document:
   - Đánh dấu boundaries: bắt đầu/kết thúc TEXT, TABLE, CODE, IMAGE_TEXT
   - Ghi chú edge cases (table bằng spaces, inline code, mixed blocks)
4. Tạo ground truth dataset dạng JSON:

```json
{
  "document_id": "doc_001",
  "file_type": "pdf",
  "segments": [
    {
      "start_position": 0,
      "end_position": 1500,
      "content_type": "TEXT",
      "notes": "Introduction paragraphs"
    },
    {
      "start_position": 1501,
      "end_position": 2200,
      "content_type": "TABLE",
      "notes": "Financial data table with headers"
    }
  ]
}
```

#### Bước 2: Implement Content Segmenter v1 (1 ngày)

1. Implement rule-based detection logic:
   - HTML tags detection (`<table>`, `<code>`, `<pre>`, `<img>`)
   - PDF layout analysis (bounding boxes, font size/style patterns)
   - Whitespace pattern analysis (fixed-width columns → TABLE, indented blocks → CODE)
   - Keyword-based heuristics (ví dụ: `def `, `function `, `class ` → CODE)
2. Implement boundary handling (overlap context 1-2 câu)
3. Implement output format: `content`, `content_type`, `source_location`, `context_before`, `context_after`

#### Bước 3: Chạy đánh giá (1 ngày)

1. Chạy Content Segmenter trên toàn bộ 50+ documents
2. So sánh kết quả auto-detection với ground truth labels
3. Tính metrics:

| Metric | Công thức | Mục tiêu |
|--------|-----------|----------|
| Accuracy | Segments đúng / Tổng segments | > 90% |
| Precision per type | True Positive / (TP + FP) per content type | > 85% |
| Recall per type | True Positive / (TP + FN) per content type | > 85% |
| Boundary accuracy | Boundaries đúng ± 50 chars / Tổng boundaries | > 80% |
| Latency (P95) | Thời gian segmentation per document | < 2s |

4. Phân tích confusion matrix: loại nào bị nhầm với loại nào nhiều nhất
5. Liệt kê edge cases thất bại

#### Bước 4: Kết luận (0.5 ngày)

1. Tổng hợp kết quả vào báo cáo POC
2. Quyết định go/no-go dựa trên tiêu chí

### Tiêu chí thành công

| Tiêu chí | Threshold | Kết quả |
|----------|-----------|---------|
| Overall accuracy | ≥ 90% | ⬜ Đang chờ |
| TEXT detection precision | ≥ 85% | ⬜ Đang chờ |
| TABLE detection precision | ≥ 85% | ⬜ Đang chờ |
| CODE detection precision | ≥ 85% | ⬜ Đang chờ |
| P95 latency per document | < 2s | ⬜ Đang chờ |

### Kế hoạch hành động theo kết quả

| Kết quả | Hành động |
|---------|-----------|
| **Pass** (≥ 90% accuracy) | Tiến hành triển khai production. Ghi chú edge cases để cải thiện trong Phase 3 |
| **Partial** (75–89% accuracy) | Phân tích edge cases thất bại. Thêm rules cho patterns cụ thể. Retry POC. Nếu vẫn không đạt → cân nhắc ML-enhanced sớm hơn |
| **Fail** (< 75% accuracy) | Đánh giá lại approach. Options: (1) Đầu tư ML classifier sớm hơn kế hoạch, (2) Simplify: chỉ phân biệt TEXT vs NON-TEXT, (3) Cho phép user manual tag content types |

### Rủi ro POC

| Rủi ro | Xác suất | Mitigation |
|--------|----------|------------|
| Dữ liệu test không đại diện | Trung bình | Thu thập từ nhiều nguồn thực tế, bao gồm cả edge cases |
| Manual labeling không nhất quán | Thấp | 2 người label độc lập, resolve disagreements |
| Rule-based không scale cho nhiều format | Cao | Kế hoạch Phase 3 đã bao gồm ML-enhanced improvement |

---

## POC-2: Hybrid Search + RRF Fusion

### Thông tin cơ bản

| Hạng mục | Chi tiết |
|----------|----------|
| **Mục tiêu** | Xác nhận kết hợp Vector Search (Milvus) + Fulltext Search (Elasticsearch) qua RRF Fusion cho kết quả tốt hơn so với chỉ dùng một engine |
| **Phase** | Phase 4 — Retrieval Pipeline |
| **Sprint** | Sprint 7 (Week 7) |
| **Thời lượng** | 3 ngày |
| **Owner** | Backend team |
| **Blocker cho** | Retrieval pipeline design, weight configuration |

### Bối cảnh & Động lực

Hybrid search là core value proposition của retrieval pipeline:

```
Query → Embedding → ┌─ Milvus (Vector Search) ─────┐
                     │                               ├──→ RRF Fusion → Reranker → LLM
                     └─ Elasticsearch (Fulltext) ────┘
```

Lý thuyết: Vector search tốt cho semantic similarity, Fulltext search tốt cho exact match / keyword. Kết hợp cả hai qua RRF nên cho kết quả tốt hơn. POC cần **chứng minh bằng số liệu** trên dữ liệu thực tế.

### Câu hỏi cần trả lời

1. Hybrid search có thực sự tốt hơn single-mode trên dữ liệu của chúng ta?
2. RRF weights tối ưu là bao nhiêu? (default 0.6/0.4 có phải tối ưu?)
3. Top-K nào cho mỗi engine trước fusion là phù hợp?
4. Latency overhead của hybrid vs single-mode có chấp nhận được không?

### Dữ liệu test

| Hạng mục | Chi tiết |
|----------|----------|
| Corpus | 100+ documents đa dạng (PDF, Word, Excel, HTML) đã indexed |
| Query set | 50+ queries, chia thành 3 nhóm: (1) Semantic queries — tìm nghĩa tương tự, (2) Keyword queries — tìm exact terms, (3) Mixed queries — kết hợp cả hai |
| Ground truth | Mỗi query có list documents/chunks liên quan, labeled bởi domain expert |

### Phương pháp thực hiện

#### Bước 1: Chuẩn bị corpus & queries (1 ngày)

1. Index 100+ documents vào cả Milvus và Elasticsearch
2. Tạo 50+ queries đại diện, phân loại:
   - **Semantic (20 queries)**: "Làm thế nào để xử lý lỗi khi upload file?" — cần hiểu nghĩa
   - **Keyword (15 queries)**: "exponential backoff retry policy" — cần exact match
   - **Mixed (15 queries)**: "Cấu hình RBAC cho knowledge base" — cần cả hai
3. Label ground truth: với mỗi query, liệt kê top 5-10 chunks liên quan (manual review)

#### Bước 2: Chạy thử nghiệm (1 ngày)

Chạy mỗi query qua 4 configurations:

| Config | Mô tả |
|--------|-------|
| **A — Vector Only** | Chỉ Milvus, COSINE similarity, top-20 |
| **B — Fulltext Only** | Chỉ Elasticsearch, BM25, top-20 |
| **C — Hybrid (0.6/0.4)** | Milvus + ES, RRF fusion, vector weight 0.6, text weight 0.4 |
| **D — Hybrid (0.5/0.5)** | Milvus + ES, RRF fusion, equal weights |
| **E — Hybrid (0.4/0.6)** | Milvus + ES, RRF fusion, text weight cao hơn |

Ghi lại kết quả:
- Top-10 results per query per config
- Relevance scores
- Latency per query per config

#### Bước 3: Đánh giá (1 ngày)

Tính metrics cho mỗi configuration:

| Metric | Công thức | Mô tả |
|--------|-----------|-------|
| Precision@K (K=5, 10) | Relevant ∩ Retrieved / K | Tỷ lệ kết quả liên quan trong top K |
| Recall@K (K=5, 10) | Relevant ∩ Retrieved / Total Relevant | Tỷ lệ tìm được documents liên quan |
| MRR | 1 / Rank of first relevant result | Mean Reciprocal Rank |
| NDCG@10 | Normalized Discounted Cumulative Gain | Chất lượng xếp hạng tổng thể |
| P95 Latency | 95th percentile query time | Hiệu năng |

So sánh performance theo nhóm query:

```
           | Semantic | Keyword | Mixed | Overall
-----------|----------|---------|-------|--------
Vector Only|          |         |       |
Fulltext   |          |         |       |
Hybrid 0.6 |          |         |       |
Hybrid 0.5 |          |         |       |
Hybrid 0.4 |          |         |       |
```

### Tiêu chí thành công

| Tiêu chí | Threshold |
|----------|-----------|
| Hybrid NDCG@10 > Vector Only NDCG@10 | Tăng ≥ 5% |
| Hybrid NDCG@10 > Fulltext Only NDCG@10 | Tăng ≥ 5% |
| Hybrid Recall@10 > single-mode Recall@10 | Tăng ≥ 10% |
| Hybrid P95 Latency | < 5s (chưa tính reranker + LLM) |
| Tìm được optimal weight configuration | Có sự khác biệt rõ giữa các weight configs |

### Kế hoạch hành động theo kết quả

| Kết quả | Hành động |
|---------|-----------|
| **Pass** — Hybrid rõ ràng tốt hơn | Dùng Hybrid làm default, tìm optimal weights từ kết quả POC |
| **Mixed** — Hybrid tốt hơn cho một số queries nhưng không phải tất cả | Hybrid làm default, cho phép user chọn mode (Vector Only / Fulltext Only / Hybrid) trong pipeline config |
| **Fail** — Hybrid không tốt hơn đáng kể | Đơn giản hóa: dùng Vector Search làm default, Fulltext Search làm fallback. Giảm scope Phase 4 |

---

## POC-3: Multi-Model Embedding

### Thông tin cơ bản

| Hạng mục | Chi tiết |
|----------|----------|
| **Mục tiêu** | Xác nhận việc sử dụng embedding model chuyên biệt cho mỗi content type (text, table, code) cải thiện retrieval quality so với single model |
| **Phase** | Phase 3 — Extended Ingestion |
| **Sprint** | Sprint 5 (Week 5) |
| **Thời lượng** | 2 ngày |
| **Owner** | Backend team |
| **Blocker cho** | Multi-model embedding production deployment |

### Bối cảnh & Động lực

Dự án sử dụng 3 embedding models:

| Content Type | Model | Lý do |
|-------------|-------|-------|
| TEXT | jinaai-v3 | General-purpose text embedding |
| TABLE | embed-multilingual-v3.0 | Tốt cho structured/multilingual data |
| CODE | voyage_code | Chuyên biệt cho source code |

Câu hỏi: Chi phí duy trì 3 models (complexity, latency, cost) có xứng đáng với quality improvement?

### Dữ liệu test

| Corpus | Số lượng | Đặc điểm |
|--------|----------|----------|
| Text documents | 30 chunks | Paragraphs, articles, manuals |
| Table data | 20 chunks | Spreadsheets, HTML tables, structured records |
| Code snippets | 20 chunks | Python, JavaScript, Java functions/classes |

Queries per type:
- 10 text-focused queries
- 10 table-focused queries (ví dụ: "revenue Q3 2025", "employee count by department")
- 10 code-focused queries (ví dụ: "function to validate email", "error handling pattern")

### Phương pháp thực hiện

#### A/B Test Setup

| Config | Mô tả |
|--------|-------|
| **A — Single Model** | Dùng jinaai-v3 cho tất cả content types |
| **B — Multi-Model** | jinaai-v3 (TEXT), embed-multilingual-v3.0 (TABLE), voyage_code (CODE) |

#### Quy trình

1. **Ngày 1**: Index toàn bộ corpus 2 lần — Config A và Config B (2 Milvus collections riêng biệt)
2. **Ngày 2**: Chạy 30 queries trên cả 2 configs, tính metrics, so sánh

#### Metrics đánh giá

| Metric | Mô tả |
|--------|-------|
| Recall@5 per content type | Tỷ lệ tìm đúng chunks liên quan trong top 5, theo content type |
| Precision@5 per content type | Tỷ lệ kết quả liên quan trong top 5, theo content type |
| Cross-type contamination | Khi query về code → có trả về text chunks không liên quan không? |
| Embedding latency per model | Thời gian embed per batch |
| Total index time | Thời gian index toàn bộ corpus |

### Tiêu chí thành công

| Tiêu chí | Threshold |
|----------|-----------|
| Multi-model Recall@5 cho TABLE queries > Single-model | Tăng ≥ 10% |
| Multi-model Recall@5 cho CODE queries > Single-model | Tăng ≥ 10% |
| Multi-model latency overhead | ≤ 20% chậm hơn single-model |
| Cross-type contamination giảm | ≤ 5% irrelevant cross-type results |

### Kế hoạch hành động theo kết quả

| Kết quả | Hành động |
|---------|-----------|
| **Pass** — Multi-model rõ ràng tốt hơn | Triển khai multi-model routing theo content_type. Dùng làm default |
| **Partial** — Chỉ một số content types cải thiện | Dùng multi-model cho types có improvement, fallback về jinaai-v3 cho types không cải thiện |
| **Fail** — Không có cải thiện đáng kể | Giữ single model (jinaai-v3) cho tất cả. Giảm complexity + cost. Re-evaluate khi có model mới |

---

## POC-4: Graceful Degradation

### Thông tin cơ bản

| Hạng mục | Chi tiết |
|----------|----------|
| **Mục tiêu** | Xác nhận hệ thống vẫn trả về kết quả hữu ích khi một hoặc nhiều search engines / AI services bị down |
| **Phase** | Phase 4 — Retrieval Pipeline |
| **Sprint** | Sprint 8 (Week 8) |
| **Thời lượng** | 1 ngày |
| **Owner** | Backend team |
| **Blocker cho** | Production deployment, SLA commitment |

### Bối cảnh & Động lực

Production environment sẽ có các tình huống service bị down (maintenance, overload, network issues). Hệ thống cần đảm bảo:
1. Không fail hoàn toàn khi 1 component down
2. Vẫn trả kết quả (dù chất lượng giảm) cho user
3. User được thông báo rõ ràng về degradation mode

### Scenarios test

| # | Scenario | Service Down | Expected Behavior |
|---|----------|-------------|-------------------|
| D1 | Milvus down | Vector Search | Fallback sang Fulltext only (Elasticsearch), response có `degradation_info` |
| D2 | Elasticsearch down | Fulltext Search | Fallback sang Vector Search only (Milvus), response có `degradation_info` |
| D3 | Reranker down | BGE Reranker (AIEP) | Skip reranking, trả kết quả search trực tiếp (RRF fusion output) |
| D4 | LLM down | GPT-4 (AIEP) | Trả top chunks kèm text snippets, không sinh answer, thông báo user |
| D5 | Milvus + ES down | Cả 2 search engines | Trả error message rõ ràng: "Search services unavailable, please try again later" |
| D6 | AIEP down hoàn toàn | Embedding + Reranker + LLM | Nếu query đã cached → trả cached result. Nếu không → error message |

### Phương pháp thực hiện

#### Bước 1: Setup test environment (2 giờ)

1. Deploy retrieval pipeline đầy đủ (Milvus, ES, Reranker, LLM)
2. Index test corpus (sử dụng corpus từ POC-2)
3. Chuẩn bị 10 queries baseline (chạy khi tất cả services UP → ghi lại kết quả)

#### Bước 2: Simulate failures (4 giờ)

Cho mỗi scenario D1–D6:
1. Simulate service down (stop container / block network / mock AIEP error)
2. Chạy 10 queries giống nhau
3. Ghi lại:
   - Response status (success/partial/error)
   - Response content (kết quả hoặc error message)
   - `degradation_info` field
   - Latency
   - Circuit breaker behavior (open/close/half-open)

#### Bước 3: Đánh giá (2 giờ)

| Kiểm tra | Mô tả |
|----------|-------|
| Response hữu ích | Degraded response vẫn chứa thông tin liên quan? |
| Thông báo rõ ràng | User biết đang ở degradation mode? |
| Latency chấp nhận được | Latency không tăng quá 2x so với normal mode? |
| Circuit Breaker | Tự động open khi service down, half-open kiểm tra, close khi service lên? |
| Recovery | Khi service lên lại, hệ thống tự recover về normal mode? |

### Tiêu chí thành công

| Tiêu chí | Threshold |
|----------|-----------|
| D1 (Milvus down): trả kết quả fulltext | 100% queries trả kết quả |
| D2 (ES down): trả kết quả vector | 100% queries trả kết quả |
| D3 (Reranker down): trả kết quả không rerank | 100% queries trả kết quả |
| D4 (LLM down): trả chunks kèm snippets | 100% queries trả kết quả (không có answer) |
| D5 (cả 2 engine down): error message rõ ràng | 100% queries trả structured error |
| Tất cả degraded responses có `degradation_info` | 100% |
| Circuit Breaker hoạt động đúng | Open < 5s sau khi detect failure |
| Auto-recovery khi service lên | < 120s (1 circuit breaker cycle) |

### Kế hoạch hành động theo kết quả

| Kết quả | Hành động |
|---------|-----------|
| **Pass** — Tất cả scenarios hoạt động đúng | Deploy production, document degradation behavior trong user guide |
| **Partial** — Một số scenarios không handle đúng | Fix specific scenarios, re-test. Nếu minor → fix post-release |
| **Fail** — Hệ thống crash hoặc không recover | Rework degradation logic, tăng thời gian Phase 4, delay release |

---

## Lịch trình POC tổng hợp

```
Week 3: ████ POC-1: Content Segmentation (3 ngày)
Week 5: ███  POC-3: Multi-Model Embedding (2 ngày)
Week 7: ████ POC-2: Hybrid Search + RRF (3 ngày)
Week 8: ██   POC-4: Graceful Degradation (1 ngày)
```

## Ma trận phụ thuộc POC

| POC | Phụ thuộc vào | Ảnh hưởng đến |
|-----|--------------|---------------|
| POC-1 | Parser service (Sprint 3) | Chunker strategy selection, Multi-model routing (POC-3) |
| POC-2 | Milvus + ES indexed (Sprint 4) | Retrieval pipeline design, weight defaults |
| POC-3 | Embedder service (Sprint 4), POC-1 | Multi-model production deployment |
| POC-4 | Retrieval pipeline (Sprint 7–8) | Production deployment, SLA |

## Template báo cáo POC

Mỗi POC hoàn thành sẽ tạo báo cáo theo template sau:

```markdown
# Báo cáo POC: [Tên POC]

## Kết quả tổng hợp
- **Trạng thái**: Pass / Partial / Fail
- **Ngày thực hiện**: DD/MM/YYYY
- **Người thực hiện**: [Tên]

## Dữ liệu test
- Số documents/queries: X
- Đặc điểm dữ liệu: ...

## Metrics đạt được
| Metric | Mục tiêu | Kết quả thực tế | Pass/Fail |
|--------|----------|-----------------|-----------|

## Edge cases phát hiện
1. ...
2. ...

## Quyết định
- [ ] Tiến hành triển khai production
- [ ] Cần điều chỉnh trước khi triển khai (mô tả)
- [ ] Thay đổi approach (mô tả alternative)

## Ghi chú cho production
- ...
```
