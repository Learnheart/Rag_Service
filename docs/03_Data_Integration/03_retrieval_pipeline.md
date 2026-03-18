# Pipeline Truy vấn & Tìm kiếm (Retrieval Pipeline)

[CẬP NHẬT: 15/03/2026]

---

## Mục lục

- [1. Tổng quan](#1-tổng-quan)
- [2. Kiến trúc Worker](#2-kiến-trúc-worker)
- [3. Luồng xử lý tổng thể](#3-luồng-xử-lý-tổng-thể)
- [4. Chi tiết từng bước xử lý](#4-chi-tiết-từng-bước-xử-lý)
  - [4.1 Query Processor](#41-query-processor)
  - [4.2 Embedder Service](#42-embedder-service)
  - [4.3 Searcher Service](#43-searcher-service)
  - [4.4 Merge & Deduplication](#44-merge--deduplication)
  - [4.5 Reranker Service](#45-reranker-service)
  - [4.6 LLM Generation](#46-llm-generation)
- [5. Permission Filter](#5-permission-filter)
- [6. Graceful Degradation](#6-graceful-degradation)
- [7. Timeout & Performance](#7-timeout--performance)
- [8. Cấu hình Retrieval Pipeline](#8-cấu-hình-retrieval-pipeline)
- [9. Xử lý lỗi & Retry](#9-xử-lý-lỗi--retry)
- [10. Query Logging & Observability](#10-query-logging--observability)

---

## 1. Tổng quan

Retrieval Pipeline là quy trình tiếp nhận truy vấn (query) của người dùng, tìm kiếm tài liệu liên quan trong Knowledge Base, và sinh câu trả lời bằng LLM. Pipeline xử lý tuần tự qua 6 bước:

```
Query → Query Processor → Embedder → Searcher → Reranker → LLM
```

**Nguyên tắc thiết kế:**

| Nguyên tắc | Mô tả |
|---|---|
| **Hybrid Search** | Kết hợp Vector Search (Milvus) và Fulltext Search (Elasticsearch) để tối ưu chất lượng tìm kiếm |
| **Graceful Degradation** | Hệ thống tiếp tục hoạt động khi một thành phần bị lỗi, tự động chuyển sang chế độ fallback |
| **Permission-aware** | Mọi kết quả tìm kiếm đều được lọc theo quyền truy cập của người dùng |
| **Optional Steps** | Query Processor và Reranker có thể bật/tắt tùy theo nhu cầu |
| **Multi-collection Search** | Tìm kiếm đồng thời trên cả 3 collection (text, table, code) |

---

## 2. Kiến trúc Worker

### Retrieval Workers

Retrieval Workers được auto-scale thông qua Kubernetes HPA:

| Tham số | Giá trị |
|---|---|
| Min replicas | 2 |
| Max replicas | 10 |
| Scale metric | Queue backlog size + CPU utilization |
| Concurrency | Mỗi worker xử lý 1 query tại một thời điểm |

### Retrieval Queue Message

```json
{
  "job_id": "query_001",
  "kb_id": "kb_001",
  "query": "Doanh thu quý 3 năm 2025 là bao nhiêu?",
  "pipeline_config": {
    "search": { "type": "hybrid", "vector_weight": 0.6 },
    "prompt_processing": { "methods": ["query_expansion"] },
    "retrieval": { "top_k": 10 },
    "reranking": { "enabled": true, "model": "bge-reranker-v2" },
    "llm": { "model": "gpt-4", "temperature": 0.7 }
  },
  "user_context": {
    "user_id": "user_001",
    "groups": ["finance"]
  }
}
```

---

## 3. Luồng xử lý tổng thể

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                        RETRIEVAL PIPELINE FLOW                               │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  User Query                                                                 │
│       │                                                                      │
│       ▼                                                                      │
│  ┌─────────────────────┐                                                    │
│  │  1. Query Processor │  (Tùy chọn)                                       │
│  │  • Phát hiện ngôn ngữ                                                   │
│  │  • Mở rộng truy vấn                                                     │
│  │  • Viết lại truy vấn                                                    │
│  └──────────┬──────────┘                                                    │
│             ▼                                                                │
│  ┌─────────────────────┐                                                    │
│  │  2. Embedder        │                                                    │
│  │  • Embedding song song qua 3 model                                      │
│  │  • text → jinaai-v3                                                     │
│  │  • table → embed-multilingual-v3.0                                      │
│  │  • code → voyage_code                                                   │
│  └──────────┬──────────┘                                                    │
│             ▼                                                                │
│  ┌─────────────────────┐                                                    │
│  │  3. Searcher        │                                                    │
│  │  ┌───────┐ ┌──────┐                                                     │
│  │  │Milvus │ │  ES  │  → Song song, mỗi engine top_k=20                  │
│  │  └───┬───┘ └──┬───┘                                                     │
│  │      └────┬───┘                                                          │
│  │           ▼                                                              │
│  │      RRF Fusion (k=60, vector 0.6, text 0.4)                            │
│  │      + Permission Filter                                                │
│  └──────────┬──────────┘                                                    │
│             ▼                                                                │
│  ┌─────────────────────┐                                                    │
│  │  4. Merge & Dedup   │                                                    │
│  │  • Interleave results                                                   │
│  │  • Min-max normalize                                                    │
│  │  • Content hash dedup (threshold 0.95)                                  │
│  │  • Max 100 kết quả                                                      │
│  └──────────┬──────────┘                                                    │
│             ▼                                                                │
│  ┌─────────────────────┐                                                    │
│  │  5. Reranker        │  (Tùy chọn)                                       │
│  │  • BGE Reranker v2 M3                                                   │
│  │  • top_k = 10                                                           │
│  │  • Score threshold 0.3                                                  │
│  └──────────┬──────────┘                                                    │
│             ▼                                                                │
│  ┌─────────────────────┐                                                    │
│  │  6. LLM Generation  │                                                    │
│  │  • GPT-4 via AIEP                                                       │
│  │  • Temperature 0.7                                                      │
│  │  • Context = top chunks                                                 │
│  └──────────┬──────────┘                                                    │
│             ▼                                                                │
│         Response                                                             │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Chi tiết từng bước xử lý

### 4.1 Query Processor

**Trạng thái:** Tùy chọn (optional) — có thể bật/tắt qua config

**Mục đích:** Tiền xử lý truy vấn để cải thiện chất lượng tìm kiếm.

#### Các tính năng

| Tính năng | Mô tả | Mặc định |
|---|---|---|
| **Language Detection** | Phát hiện ngôn ngữ truy vấn (mặc định: `vi` — tiếng Việt) | Bật |
| **Query Expansion** | Mở rộng truy vấn bằng LLM, tối đa 3 biến thể | Tắt |
| **Query Rewrite** | Viết lại truy vấn để rõ ràng hơn, phù hợp hơn với tìm kiếm | Tắt |

#### Cấu hình Query Processor

```json
{
  "query_processing": {
    "enabled": true,
    "language_detection": {
      "enabled": true,
      "default_language": "vi"
    },
    "query_expansion": {
      "enabled": false,
      "method": "llm",
      "llm_config": {
        "model": "gpt-4o-mini",
        "base_url": "aiep_path",
        "max_expansions": 3
      }
    },
    "query_rewrite": {
      "enabled": false,
      "method": "llm"
    }
  }
}
```

#### Ví dụ Query Expansion

| Truy vấn gốc | Truy vấn mở rộng |
|---|---|
| "Doanh thu Q3" | "Doanh thu quý 3", "Revenue Q3 2025", "Báo cáo tài chính quý 3" |

---

### 4.2 Embedder Service

**Mục đích:** Chuyển đổi truy vấn thành các vector embedding để tìm kiếm trên Milvus.

**Điểm quan trọng:** Khi retrieval, truy vấn được embedding **song song** qua cả 3 model để tìm kiếm trên tất cả các collection (text, table, code) đồng thời.

#### Bảng Model Embedding cho Retrieval

| Collection đích | Model | Dimension | Prefix (nếu có) |
|---|---|---|---|
| `kb_text` | jinaai-v3 | 3072 | — |
| `kb_table` | embed-multilingual-v3.0 | 3072 | `"Represent this query for table retrieval: "` |
| `kb_code` | voyage_code | 3072 | — |

#### Cấu hình Embedding cho Retrieval

```json
{
  "embedding": {
    "strategy": "multi_model",
    "models": {
      "text": {
        "model": "jinaai-v3",
        "base_url": "aiep_path",
        "dimension": 3072,
        "normalize": true,
        "max_tokens": 8191
      },
      "table": {
        "model": "embed-multilingual-v3.0",
        "base_url": "aiep_path",
        "dimension": 3072,
        "normalize": true,
        "max_tokens": 8191,
        "prefix": "Represent this query for table retrieval: "
      },
      "code": {
        "model": "voyage_code",
        "base_url": "aiep_path",
        "dimension": 3072,
        "normalize": true,
        "max_tokens": 8191
      }
    },
    "parallel_embedding": true
  }
}
```

**Lưu ý:**

- `parallel_embedding: true` — gọi cả 3 model đồng thời để giảm latency
- Embedding cho table retrieval dùng prefix khác với ingestion: `"Represent this query for table retrieval: "` (thay vì `"Represent this table for retrieval: "`)
- Tất cả model gọi qua AIEP

---

### 4.3 Searcher Service

**Mục đích:** Tìm kiếm kết hợp (hybrid search) trên Milvus và Elasticsearch, áp dụng RRF fusion để hợp nhất kết quả.

#### Hybrid Search Architecture

```
Query Vectors ──────────────────────────────────────────────┐
  │                                                          │
  ├── text_vector ──▶ Milvus kb_text (top_k=20) ──┐         │
  ├── table_vector ─▶ Milvus kb_table (top_k=20) ─┤         │
  └── code_vector ──▶ Milvus kb_code (top_k=20) ──┤         │
                                                    │         │
Query Text ─────────────────────────────────────────┤         │
  │                                                  │         │
  ├──▶ ES kb_text_keyword (top_k=20) ──────────────┤         │
  ├──▶ ES kb_table_keyword (top_k=20) ─────────────┤         │
  └──▶ ES kb_code_keyword (top_k=20) ──────────────┤         │
                                                    │         │
                                                    ▼         │
                                              RRF Fusion      │
                                              (k=60)          │
                                                    │         │
                                                    ▼         │
                                            Merged Results    │
```

#### Vector Search (Milvus)

| Tham số | Giá trị |
|---|---|
| `top_k` per collection | 20 |
| `metric_type` | COSINE |
| `score_threshold` | 0.5 (loại bỏ kết quả có similarity < 0.5) |
| Collections | `kb_text`, `kb_table`, `kb_code` (tìm kiếm tất cả) |
| Filters | `is_active = TRUE` + permission filter |

#### Fulltext Search (Elasticsearch)

| Tham số | Giá trị |
|---|---|
| `top_k` per index | 20 |
| Search fields | `content`, `metadata.title` |
| Boost | `content`: 1.0, `metadata.title`: 1.5 |
| Analyzer | Auto (dùng analyzer phù hợp với mỗi index) |
| Indices | `kb_text_keyword`, `kb_table_keyword`, `kb_code_keyword` |
| Filters | `is_active = TRUE` + permission filter |

#### RRF Fusion (Reciprocal Rank Fusion)

Thuật toán hợp nhất kết quả từ nhiều nguồn tìm kiếm:

**Công thức:**

```
RRF_score(d) = Σ (1 / (k + rank_i(d))) * weight_i
```

| Tham số | Giá trị |
|---|---|
| `k` (hằng số RRF) | 60 |
| `weight_vector` | 0.6 |
| `weight_text` | 0.4 |

**Ví dụ tính toán:**

Giả sử document D xuất hiện ở rank 3 trong vector search và rank 5 trong fulltext search:

```
RRF_score(D) = (1/(60+3)) * 0.6 + (1/(60+5)) * 0.4
             = (1/63) * 0.6 + (1/65) * 0.4
             = 0.00952 + 0.00615
             = 0.01567
```

#### Cấu hình Search

```json
{
  "search": {
    "mode": "hybrid",
    "vector_search": {
      "enabled": true,
      "top_k_per_collection": 20,
      "score_threshold": 0.5,
      "metric_type": "COSINE"
    },
    "text_search": {
      "enabled": true,
      "top_k_per_collection": 20,
      "analyzer": "auto",
      "fields": ["content", "metadata.title"],
      "boost": {
        "content": 1.0,
        "metadata.title": 1.5
      }
    },
    "hybrid": {
      "fusion_method": "rrf",
      "rrf_k": 60,
      "weights": {
        "vector": 0.6,
        "text": 0.4
      }
    },
    "collections": {
      "search_all": true,
      "include": ["text", "table", "code"],
      "collection_weights": {
        "text": 1.0,
        "table": 1.0,
        "code": 1.0
      }
    }
  }
}
```

---

### 4.4 Merge & Deduplication

**Mục đích:** Hợp nhất kết quả từ tất cả collection/index, loại bỏ trùng lặp, và chuẩn hóa điểm số.

| Tham số | Giá trị | Mô tả |
|---|---|---|
| Strategy | `interleave` | Xen kẽ kết quả từ các nguồn |
| Score normalization | `min_max` | Chuẩn hóa điểm về khoảng [0, 1] |
| Deduplication method | `content_hash` | So sánh hash nội dung |
| Similarity threshold | 0.95 | Nếu 2 chunk có nội dung giống ≥ 95% → giữ chunk có điểm cao hơn |
| Max results | 100 | Giới hạn tối đa trước khi rerank |

#### Cấu hình Merge

```json
{
  "merge": {
    "strategy": "interleave",
    "score_normalization": "min_max",
    "deduplication": {
      "enabled": true,
      "method": "content_hash",
      "similarity_threshold": 0.95
    },
    "max_results_before_rerank": 100
  }
}
```

#### Quy trình Merge

1. **Thu thập:** Gom kết quả từ tất cả collection (Milvus) và index (Elasticsearch)
2. **RRF Fusion:** Tính điểm RRF cho mỗi chunk dựa trên rank từ nhiều nguồn
3. **Min-max normalization:** Chuẩn hóa điểm số về khoảng [0, 1]
4. **Deduplication:** So sánh `content_hash`, loại bỏ chunk trùng lặp (giữ chunk có điểm cao hơn)
5. **Sắp xếp:** Sắp xếp theo điểm RRF giảm dần
6. **Cắt:** Giữ tối đa 100 kết quả để đưa vào Reranker

---

### 4.5 Reranker Service

**Trạng thái:** Tùy chọn (optional) — có thể bật/tắt qua config

**Mục đích:** Sử dụng cross-encoder để đánh giá lại mức độ liên quan giữa query và mỗi chunk, cải thiện chất lượng kết quả cuối cùng.

| Tham số | Giá trị |
|---|---|
| Model | BGE Reranker v2 M3 |
| Gọi qua | AIEP |
| `top_k` | 10 (chỉ giữ 10 kết quả tốt nhất sau rerank) |
| `batch_size` | 32 |
| `score_threshold` | 0.3 (loại bỏ kết quả có reranker score < 0.3) |

#### Cấu hình Reranker

```json
{
  "reranking": {
    "enabled": true,
    "model": "bge-reranker-v2-m3",
    "base_url": "aiep_path",
    "top_k": 10,
    "batch_size": 32,
    "score_threshold": 0.3
  }
}
```

#### Đầu vào / Đầu ra

- **Đầu vào:** Query text + danh sách chunks (tối đa 100)
- **Đầu ra:** Danh sách chunks đã được sắp xếp lại theo relevance score, chỉ giữ top 10 có score ≥ 0.3

---

### 4.6 LLM Generation

**Mục đích:** Sinh câu trả lời tự nhiên dựa trên context từ các chunk liên quan nhất.

| Tham số | Giá trị |
|---|---|
| Model | GPT-4 |
| Gọi qua | AIEP |
| Temperature | 0.7 |
| Context | Top chunks từ Reranker (hoặc Searcher nếu Reranker tắt) |

#### Đầu vào / Đầu ra

- **Đầu vào:** Query text + danh sách chunks (context) + system prompt
- **Đầu ra:** Câu trả lời tổng hợp + danh sách nguồn tham chiếu

#### Response Format

```json
{
  "answer": "Doanh thu quý 3 năm 2025 đạt 150 tỷ đồng, tăng 15% so với cùng kỳ...",
  "sources": [
    {
      "chunk_id": "chunk_001",
      "document_id": "doc_hash_1",
      "filename": "bao_cao_q3_2025.pdf",
      "page": 5,
      "relevance_score": 0.92,
      "content_snippet": "...doanh thu quý 3 đạt 150 tỷ đồng..."
    }
  ],
  "metadata": {
    "query_id": "query_001",
    "total_chunks_retrieved": 10,
    "model": "gpt-4",
    "latency_ms": {
      "total": 4500,
      "query_processing": 200,
      "embedding": 300,
      "search": 800,
      "reranking": 1200,
      "llm_generation": 2000
    }
  }
}
```

---

## 5. Permission Filter

Permission filter được áp dụng **tại thời điểm tìm kiếm** (search-time) trên cả Milvus và Elasticsearch.

### Luồng kiểm tra quyền

```
┌──────────────────────────────────────────────────────────────────┐
│               PERMISSION FILTERING FLOW                          │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Layer 1: Kiểm tra quyền KB (API Level)                         │
│  ├── visibility = 'public'  → Mọi user OK                      │
│  ├── visibility = 'private' → Chỉ owner OK                     │
│  └── visibility = 'custom'  → Kiểm tra bảng kb_access          │
│       │                                                          │
│       │  ❌ Không có quyền → 403 Forbidden                      │
│       │  ✅ Có quyền → Tiếp tục Layer 2                         │
│       ▼                                                          │
│  Layer 2: Lọc Document (Search Level — Milvus/ES)               │
│  ├── MUST: is_active = TRUE                                     │
│  └── AND: Document permission check                             │
│       ├── permission_type = 'public'  → OK (kế thừa từ KB)     │
│       ├── permission_type = 'private' → owner_id = current_user │
│       └── permission_type = 'custom'  → user trong allowed list │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

### Filter trong Milvus

```python
# Ví dụ filter expression cho Milvus
filter_expr = "is_active == true && kb_id == 'kb_001'"
```

### Filter trong Elasticsearch

```json
{
  "bool": {
    "filter": [
      { "term": { "is_active": true } },
      { "term": { "kb_id": "kb_001" } }
    ]
  }
}
```

---

## 6. Graceful Degradation

Hệ thống được thiết kế để tiếp tục hoạt động khi một thành phần gặp sự cố, tự động chuyển sang chế độ fallback.

### Bảng Fallback

| Tình huống | Hành vi Fallback | Ảnh hưởng |
|---|---|---|
| **Elasticsearch không khả dụng** | Chỉ dùng Vector Search (Milvus) | Mất fulltext matching, vẫn có kết quả semantic |
| **Milvus không khả dụng** | Chỉ dùng Fulltext Search (Elasticsearch) | Mất semantic search, vẫn có keyword matching |
| **Reranker không khả dụng** | Bỏ qua bước reranking, trả kết quả search trực tiếp | Chất lượng ranking giảm nhẹ |
| **Query Processor lỗi** | Dùng query gốc không qua xử lý | Không ảnh hưởng kết quả cơ bản |
| **Cả Milvus và ES không khả dụng** | Trả lỗi cho người dùng | Không thể tìm kiếm |

### Luồng Graceful Degradation

```
Bắt đầu Search
     │
     ├── Kiểm tra Milvus health
     │   ├── ✅ OK → Thực hiện Vector Search
     │   └── ❌ Down → Bỏ qua Vector Search, log warning
     │
     ├── Kiểm tra ES health
     │   ├── ✅ OK → Thực hiện Fulltext Search
     │   └── ❌ Down → Bỏ qua Fulltext Search, log warning
     │
     ├── Nếu cả 2 đều down → Return error 503
     │
     ├── RRF Fusion (nếu cả 2 có kết quả) hoặc dùng kết quả đơn
     │
     ├── Kiểm tra Reranker health
     │   ├── ✅ OK → Thực hiện Reranking
     │   └── ❌ Down → Skip reranking, log warning
     │
     └── LLM Generation
```

### Response khi Degradation

Khi hệ thống hoạt động trong chế độ degraded, response bao gồm thông tin cảnh báo:

```json
{
  "answer": "...",
  "warnings": [
    {
      "type": "SEARCH_DEGRADED",
      "message": "Elasticsearch không khả dụng. Kết quả chỉ dựa trên vector search.",
      "affected_feature": "fulltext_search"
    }
  ]
}
```

---

## 7. Timeout & Performance

### Bảng Timeout theo bước

| Bước | Timeout | Mô tả |
|---|---|---|
| Embedding | 5 giây | Gọi AIEP cho cả 3 model (song song) |
| Vector Search | 3 giây | Tìm kiếm trên Milvus (tất cả collection) |
| Fulltext Search | 3 giây | Tìm kiếm trên Elasticsearch (tất cả index) |
| Reranker | 5 giây | Gọi AIEP cho BGE Reranker |
| LLM Generation | 30 giây | Gọi AIEP cho GPT-4 |
| **Tổng end-to-end** | **< 10 giây** (mục tiêu P95) | Không tính LLM generation |

### Performance Targets

| Metric | Mục tiêu |
|---|---|
| P50 latency (end-to-end) | < 5 giây |
| P95 latency (end-to-end) | < 10 giây |
| Query throughput | 60 queries/phút/user |
| Concurrent queries | Tùy thuộc vào số Retrieval Workers (min 2, max 10) |

---

## 8. Cấu hình Retrieval Pipeline

### Cấu hình đầy đủ

```json
{
  "query_processing": {
    "enabled": true,
    "language_detection": {
      "enabled": true,
      "default_language": "vi"
    },
    "query_expansion": {
      "enabled": false,
      "method": "llm",
      "llm_config": {
        "model": "gpt-4o-mini",
        "base_url": "aiep_path",
        "max_expansions": 3
      }
    },
    "query_rewrite": {
      "enabled": false,
      "method": "llm"
    }
  },

  "embedding": {
    "strategy": "multi_model",
    "models": {
      "text": {
        "model": "jinaai-v3",
        "base_url": "aiep_path",
        "dimension": 3072,
        "normalize": true,
        "max_tokens": 8191
      },
      "table": {
        "model": "embed-multilingual-v3.0",
        "base_url": "aiep_path",
        "dimension": 3072,
        "normalize": true,
        "max_tokens": 8191,
        "prefix": "Represent this query for table retrieval: "
      },
      "code": {
        "model": "voyage_code",
        "base_url": "aiep_path",
        "dimension": 3072,
        "normalize": true,
        "max_tokens": 8191
      }
    },
    "parallel_embedding": true
  },

  "search": {
    "mode": "hybrid",
    "vector_search": {
      "enabled": true,
      "top_k_per_collection": 20,
      "score_threshold": 0.5,
      "metric_type": "COSINE"
    },
    "text_search": {
      "enabled": true,
      "top_k_per_collection": 20,
      "analyzer": "auto",
      "fields": ["content", "metadata.title"],
      "boost": {
        "content": 1.0,
        "metadata.title": 1.5
      }
    },
    "hybrid": {
      "fusion_method": "rrf",
      "rrf_k": 60,
      "weights": {
        "vector": 0.6,
        "text": 0.4
      }
    },
    "collections": {
      "search_all": true,
      "include": ["text", "table", "code"],
      "collection_weights": {
        "text": 1.0,
        "table": 1.0,
        "code": 1.0
      }
    }
  },

  "merge": {
    "strategy": "interleave",
    "score_normalization": "min_max",
    "deduplication": {
      "enabled": true,
      "method": "content_hash",
      "similarity_threshold": 0.95
    },
    "max_results_before_rerank": 100
  },

  "reranking": {
    "enabled": true,
    "model": "bge-reranker-v2-m3",
    "base_url": "aiep_path",
    "top_k": 10,
    "batch_size": 32,
    "score_threshold": 0.3
  },

  "output": {
    "top_k": 10,
    "include_metadata": true,
    "include_scores": true,
    "include_source": true,
    "group_by_document": false
  }
}
```

### Smart Defaults cho người dùng mới

| Tham số | Giá trị mặc định | Ghi chú |
|---|---|---|
| Search mode | `hybrid` | Vector + Fulltext |
| Query expansion | Tắt | Bật khi cần |
| Query rewrite | Tắt | Bật khi cần |
| Reranker | Bật | Nên giữ bật để cải thiện chất lượng |
| LLM model | GPT-4 | Qua AIEP |
| Top K | 10 | Số kết quả cuối cùng |

---

## 9. Xử lý lỗi & Retry

### Chính sách Retry

| Tham số | Giá trị |
|---|---|
| Số lần retry tối đa | 2 lần (cho external calls) |
| Áp dụng cho | Embedding, Reranker, LLM |
| Backoff | Fixed 1 giây giữa các lần retry |

### Error Response Format

Khi có lỗi, hệ thống trả về structured error message:

```json
{
  "error": {
    "code": "SEARCH_TIMEOUT",
    "message": "Tìm kiếm vượt quá thời gian cho phép. Vui lòng thử lại.",
    "suggestion": "Thử rút gọn truy vấn hoặc giảm scope tìm kiếm.",
    "correlation_id": "corr_abc123"
  }
}
```

### Các mã lỗi

| Mã lỗi | HTTP Status | Mô tả |
|---|---|---|
| `SEARCH_TIMEOUT` | 504 | Tìm kiếm vượt quá timeout |
| `SEARCH_UNAVAILABLE` | 503 | Cả Milvus và ES đều không khả dụng |
| `EMBEDDING_FAILED` | 502 | Không thể tạo embedding cho query |
| `LLM_FAILED` | 502 | LLM không trả lời được |
| `PERMISSION_DENIED` | 403 | Không có quyền truy cập KB |
| `KB_NOT_FOUND` | 404 | Knowledge Base không tồn tại |
| `RATE_LIMITED` | 429 | Vượt quá giới hạn query (60/phút/user) |

---

## 10. Query Logging & Observability

### Query Metadata Logging

Mỗi query được ghi log đầy đủ metadata để phục vụ monitoring và future evaluation module:

```json
{
  "query_id": "query_001",
  "timestamp": "2026-03-15T10:30:00Z",
  "user_id": "user_001",
  "kb_id": "kb_001",
  "query_text": "Doanh thu quý 3 năm 2025?",
  "retrieved_chunks": [
    { "chunk_id": "c_001", "vector_score": 0.89, "text_score": 0.75, "rrf_score": 0.92, "reranker_score": 0.88 }
  ],
  "final_answer": "Doanh thu quý 3...",
  "latency": {
    "total_ms": 4500,
    "query_processing_ms": 200,
    "embedding_ms": 300,
    "vector_search_ms": 250,
    "text_search_ms": 180,
    "merge_ms": 50,
    "reranking_ms": 1200,
    "llm_generation_ms": 2000
  },
  "degradation": null,
  "search_mode": "hybrid"
}
```

### Metrics

| Metric | Mô tả |
|---|---|
| `retrieval_queries_total` | Tổng số query (counter, labels: status, kb_id) |
| `retrieval_latency_ms` | Thời gian xử lý (histogram, labels: step) |
| `retrieval_search_mode` | Chế độ tìm kiếm đang dùng (gauge, labels: mode) |
| `retrieval_degradation_events` | Số lần fallback (counter, labels: component) |
| `retrieval_reranker_skip` | Số lần bỏ qua reranker (counter) |

### Chính sách retention cho Query Logs

| Loại | Thời gian lưu | Ghi chú |
|---|---|---|
| Query logs & metadata | 90 ngày | Phục vụ audit trail và future evaluation |
| CONFIDENTIAL KB query logs | 365 ngày | Yêu cầu compliance |
