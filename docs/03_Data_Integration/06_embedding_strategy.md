# Chiến lược Embedding Đa mô hình (Multi-Model Embedding Strategy)

[CẬP NHẬT: 15/03/2026]

---

## Mục lục

- [1. Tổng quan](#1-tổng-quan)
- [2. Bảng Model Embedding](#2-bảng-model-embedding)
- [3. Chi tiết từng Model](#3-chi-tiết-từng-model)
  - [3.1 jinaai-v3 — Văn bản](#31-jinaai-v3--văn-bản)
  - [3.2 embed-multilingual-v3.0 — Bảng biểu](#32-embed-multilingual-v30--bảng-biểu)
  - [3.3 voyage_code — Mã nguồn](#33-voyage_code--mã-nguồn)
- [4. Chiến lược Embedding khi Ingestion](#4-chiến-lược-embedding-khi-ingestion)
- [5. Chiến lược Embedding khi Retrieval](#5-chiến-lược-embedding-khi-retrieval)
- [6. Kỹ thuật Prefix cho Embedding](#6-kỹ-thuật-prefix-cho-embedding)
- [7. Chiến lược Indexing đa Collection](#7-chiến-lược-indexing-đa-collection)
- [8. Tham số kỹ thuật & Tối ưu hiệu năng](#8-tham-số-kỹ-thuật--tối-ưu-hiệu-năng)
- [9. Tích hợp với AIEP](#9-tích-hợp-với-aiep)
- [10. Xử lý lỗi & Fallback](#10-xử-lý-lỗi--fallback)
- [11. Đánh giá & So sánh chất lượng](#11-đánh-giá--so-sánh-chất-lượng)

---

## 1. Tổng quan

RAG Service QuickWin sử dụng chiến lược **multi-model embedding** — mỗi loại nội dung (content type) được embedding bằng một model chuyên biệt. Chiến lược này tối ưu chất lượng vector representation cho từng loại dữ liệu, thay vì sử dụng một model chung cho tất cả.

**Tại sao cần multi-model?**

| Lý do | Giải thích |
|---|---|
| **Chuyên biệt hóa** | Mỗi model được huấn luyện tối ưu cho một loại dữ liệu cụ thể |
| **Chất lượng search cao hơn** | Vector representation chính xác hơn → semantic search chính xác hơn |
| **Xử lý đa ngôn ngữ** | Model cho bảng biểu hỗ trợ đa ngôn ngữ tốt hơn |
| **Code understanding** | Model cho code hiểu cấu trúc và ngữ nghĩa mã nguồn |

**Nguyên tắc thiết kế:**

- Tất cả model đều output vector **3072 chiều** → thống nhất dimension across collections
- Tất cả model gọi qua **AIEP** (AI Endpoint Platform) — không gọi trực tiếp external API
- **Normalize = true** cho mọi model → đảm bảo COSINE similarity hoạt động chính xác
- Mỗi model ánh xạ 1-1 với một Milvus collection và một Elasticsearch index

---

## 2. Bảng Model Embedding

### Ánh xạ Content Type → Model → Storage

| Content Type | Embedding Model | Dimension | Milvus Collection | ES Index | Ghi chú |
|---|---|---|---|---|---|
| `TEXT` | jinaai-v3 | 3072 | `kb_text` | `kb_text_keyword` | Đoạn văn, tiêu đề, danh sách |
| `IMAGE_TEXT` | jinaai-v3 | 3072 | `kb_text` | `kb_text_keyword` | Văn bản OCR/VLM từ ảnh — xử lý giống TEXT |
| `TABLE` | embed-multilingual-v3.0 | 3072 | `kb_table` | `kb_table_keyword` | Dữ liệu bảng, dữ liệu có cấu trúc |
| `CODE` | voyage_code | 3072 | `kb_code` | `kb_code_keyword` | Mã nguồn, scripts |

### Tham số chung

| Tham số | Giá trị | Áp dụng |
|---|---|---|
| Dimension | 3072 | Tất cả model |
| Normalize | `true` | Tất cả model |
| Batch size | 100 | Tất cả model |
| Max tokens | 8.191 | Tất cả model |
| API endpoint | AIEP | Tất cả model |

---

## 3. Chi tiết từng Model

### 3.1 jinaai-v3 — Văn bản

**Mục đích:** Embedding cho nội dung văn bản thuần (paragraphs, headings, lists) và văn bản trích xuất từ ảnh (OCR/VLM output).

| Tham số | Giá trị |
|---|---|
| Model ID | `jinaai-v3` |
| Provider | Jina AI (qua AIEP) |
| Dimension | 3072 |
| Max tokens | 8.191 |
| Normalize | `true` |
| Batch size | 100 |
| Ngôn ngữ hỗ trợ | Đa ngôn ngữ (bao gồm tiếng Việt) |
| Content types | `TEXT`, `IMAGE_TEXT` |

**Đặc điểm:**

- Hiệu suất tốt với văn bản tường thuật, hướng dẫn, mô tả
- Hỗ trợ tiếng Việt tốt nhờ training data đa ngôn ngữ
- Phù hợp cho passage retrieval và semantic search
- Xử lý được cả văn bản dài (lên đến 8.191 tokens/chunk)

**Cấu hình:**

```json
{
  "model": "jinaai-v3",
  "normalize": true,
  "base_url": "aiep_path",
  "dimension": 3072,
  "batch_size": 100,
  "max_tokens": 8191
}
```

---

### 3.2 embed-multilingual-v3.0 — Bảng biểu

**Mục đích:** Embedding cho dữ liệu có cấu trúc dạng bảng (tables, spreadsheets, structured data).

| Tham số | Giá trị |
|---|---|
| Model ID | `embed-multilingual-v3.0` |
| Provider | Cohere (qua AIEP) |
| Dimension | 3072 |
| Max tokens | 8.191 |
| Normalize | `true` |
| Batch size | 100 |
| Ngôn ngữ hỗ trợ | 100+ ngôn ngữ |
| Content types | `TABLE` |
| Prefix (ingestion) | `"Represent this table for retrieval: "` |
| Prefix (retrieval) | `"Represent this query for table retrieval: "` |

**Đặc điểm:**

- Tối ưu cho dữ liệu có cấu trúc (hàng, cột, header)
- Hỗ trợ đa ngôn ngữ xuất sắc — phù hợp với bảng biểu chứa cả tiếng Việt và tiếng Anh
- Sử dụng **instruction prefix** để hướng dẫn model hiểu ngữ cảnh bảng biểu
- Hiệu quả với dữ liệu tài chính, báo cáo, danh sách

**Cấu hình:**

```json
{
  "model": "embed-multilingual-v3.0",
  "normalize": true,
  "base_url": "aiep_path",
  "dimension": 3072,
  "batch_size": 100,
  "max_tokens": 8191,
  "prefix": "Represent this table for retrieval: "
}
```

---

### 3.3 voyage_code — Mã nguồn

**Mục đích:** Embedding cho mã nguồn (source code, scripts, configuration files).

| Tham số | Giá trị |
|---|---|
| Model ID | `voyage_code` |
| Provider | Voyage AI (qua AIEP) |
| Dimension | 3072 |
| Max tokens | 8.191 |
| Normalize | `true` |
| Batch size | 100 |
| Ngôn ngữ lập trình | Python, JavaScript, Java, Go, TypeScript, C/C++, Rust, Ruby, v.v. |
| Content types | `CODE` |

**Đặc điểm:**

- Được huấn luyện đặc biệt trên code corpus → hiểu syntax và semantics
- Phân biệt được cấu trúc code: function, class, variable, import
- Hiểu được docstrings, comments, và ý nghĩa logic
- Hỗ trợ nhiều ngôn ngữ lập trình phổ biến

**Cấu hình:**

```json
{
  "model": "voyage_code",
  "normalize": true,
  "base_url": "aiep_path",
  "dimension": 3072,
  "batch_size": 100,
  "max_tokens": 8191
}
```

---

## 4. Chiến lược Embedding khi Ingestion

Trong quá trình ingestion (xử lý tài liệu đầu vào), mỗi chunk được embedding bằng model tương ứng với `content_type` của nó.

### Luồng xử lý

```
Chunks từ Chunker Service
         │
         ├── content_type = TEXT hoặc IMAGE_TEXT
         │   └── Gọi jinaai-v3 → Vector 3072d → Lưu vào kb_text
         │
         ├── content_type = TABLE
         │   └── Thêm prefix: "Represent this table for retrieval: "
         │       → Gọi embed-multilingual-v3.0 → Vector 3072d → Lưu vào kb_table
         │
         └── content_type = CODE
             └── Gọi voyage_code → Vector 3072d → Lưu vào kb_code
```

### Batch Processing

Để tối ưu throughput, chunks được nhóm theo `content_type` và gửi theo batch:

```
Tất cả chunks trong document
         │
         ├── Nhóm 1: TEXT chunks → batch 100 → jinaai-v3
         ├── Nhóm 2: TABLE chunks → batch 100 → embed-multilingual-v3.0
         └── Nhóm 3: CODE chunks → batch 100 → voyage_code
```

**Quy trình batch:**

1. Nhóm chunks theo `content_type`
2. Chia mỗi nhóm thành batch 100 chunk
3. Gọi model tương ứng cho mỗi batch
4. Thu thập vectors kết quả
5. Chuyển sang Indexer Service

---

## 5. Chiến lược Embedding khi Retrieval

Khi người dùng gửi truy vấn (query), truy vấn cần được embedding bằng **tất cả 3 model song song** để tìm kiếm trên mọi collection.

### Luồng xử lý

```
Query: "Hàm xử lý upload file trong bảng cấu hình pipeline"
         │
         │ (song song — parallel_embedding: true)
         │
         ├── jinaai-v3                    → text_vector (3072d)  → Search kb_text
         │
         ├── embed-multilingual-v3.0      → table_vector (3072d) → Search kb_table
         │   (prefix: "Represent this
         │    query for table retrieval: ")
         │
         └── voyage_code                  → code_vector (3072d)  → Search kb_code
```

### Tại sao embedding song song?

| Lý do | Giải thích |
|---|---|
| **Giảm latency** | 3 model chạy đồng thời → tổng thời gian ≈ thời gian model chậm nhất (thay vì tổng 3 model) |
| **Tìm kiếm toàn diện** | Truy vấn có thể liên quan đến text, table, hoặc code → cần search tất cả |
| **Không cần đoán content type** | Không cần biết trước query thuộc loại nào — tìm trên tất cả |

### Cấu hình Retrieval Embedding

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

---

## 6. Kỹ thuật Prefix cho Embedding

### Tại sao cần Prefix?

Một số embedding model (đặc biệt embed-multilingual-v3.0) sử dụng **instruction prefix** để hướng dẫn model tạo ra vector representation phù hợp với mục đích sử dụng. Prefix khác nhau cho ingestion và retrieval giúp model phân biệt giữa "đây là nội dung cần lưu" và "đây là câu hỏi cần tìm".

### Bảng Prefix

| Model | Ngữ cảnh | Prefix | Mục đích |
|---|---|---|---|
| embed-multilingual-v3.0 | **Ingestion** (lưu chunk vào index) | `"Represent this table for retrieval: "` | Hướng dẫn model tạo vector cho bảng biểu — tối ưu để được tìm thấy |
| embed-multilingual-v3.0 | **Retrieval** (tìm kiếm) | `"Represent this query for table retrieval: "` | Hướng dẫn model tạo vector cho câu hỏi — tối ưu để tìm bảng biểu liên quan |
| jinaai-v3 | Cả hai | Không có prefix | Model tự hiểu ngữ cảnh |
| voyage_code | Cả hai | Không có prefix | Model tự hiểu ngữ cảnh code |

### Ví dụ sử dụng Prefix

**Khi Ingestion (lưu bảng vào index):**

```
Input gốc: "| Quý | Doanh thu | Tăng trưởng |\n| Q1 | 100 tỷ | 10% |"

Input sau khi thêm prefix:
"Represent this table for retrieval: | Quý | Doanh thu | Tăng trưởng |\n| Q1 | 100 tỷ | 10% |"

→ Gọi embed-multilingual-v3.0 → Vector 3072d
```

**Khi Retrieval (tìm kiếm bảng):**

```
Query gốc: "Doanh thu quý 1 là bao nhiêu?"

Query sau khi thêm prefix:
"Represent this query for table retrieval: Doanh thu quý 1 là bao nhiêu?"

→ Gọi embed-multilingual-v3.0 → Vector 3072d → Search kb_table
```

---

## 7. Chiến lược Indexing đa Collection

### Tại sao Multi-Collection?

| Lý do | Giải thích |
|---|---|
| **Tách biệt embedding model** | Mỗi collection chứa vectors từ 1 model duy nhất → đảm bảo COSINE similarity có ý nghĩa |
| **Tối ưu search** | Có thể tuỳ chỉnh search params riêng cho mỗi collection |
| **Partition strategy riêng** | TEXT/TABLE dùng `source_id`, CODE dùng `language` |
| **Scale độc lập** | Collection lớn (TEXT thường nhiều nhất) có thể scale riêng |

### Ánh xạ chi tiết

```
┌────────────────────────────────────────────────────────────────────┐
│                    MULTI-COLLECTION INDEXING                       │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  Content Type: TEXT, IMAGE_TEXT                                    │
│  ├── Embedding: jinaai-v3 → Vector 3072d                         │
│  ├── Milvus: kb_text (partition_key: source_id)                   │
│  └── Elasticsearch: kb_text_keyword (analyzer: vietnamese)        │
│                                                                    │
│  Content Type: TABLE                                              │
│  ├── Embedding: embed-multilingual-v3.0 → Vector 3072d           │
│  ├── Milvus: kb_table (partition_key: source_id)                  │
│  └── Elasticsearch: kb_table_keyword (analyzer: standard)         │
│                                                                    │
│  Content Type: CODE                                               │
│  ├── Embedding: voyage_code → Vector 3072d                       │
│  ├── Milvus: kb_code (partition_key: language)                    │
│  └── Elasticsearch: kb_code_keyword (analyzer: standard)          │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

### Milvus Collection Configuration

```json
{
  "collections": {
    "kb_text": {
      "index_type": "AUTOINDEX",
      "metric_type": "COSINE",
      "partition_key": "source_id",
      "fields": ["chunk_id", "embedding", "document_id", "kb_id", "user_id", "is_active"]
    },
    "kb_table": {
      "index_type": "AUTOINDEX",
      "metric_type": "COSINE",
      "partition_key": "source_id",
      "fields": ["chunk_id", "embedding", "document_id", "kb_id", "user_id", "is_active"]
    },
    "kb_code": {
      "index_type": "AUTOINDEX",
      "metric_type": "COSINE",
      "partition_key": "language",
      "fields": ["chunk_id", "embedding", "document_id", "kb_id", "user_id", "is_active"]
    }
  }
}
```

### Elasticsearch Index Configuration

```json
{
  "indices": {
    "kb_text_keyword": {
      "analyzer": "vietnamese",
      "fields": ["chunk_id", "content", "document_id", "kb_id", "user_id", "is_active", "metadata"]
    },
    "kb_table_keyword": {
      "analyzer": "standard",
      "fields": ["chunk_id", "content", "document_id", "kb_id", "user_id", "is_active"]
    },
    "kb_code_keyword": {
      "analyzer": "standard",
      "fields": ["chunk_id", "content", "document_id", "kb_id", "user_id", "is_active"]
    }
  }
}
```

---

## 8. Tham số kỹ thuật & Tối ưu hiệu năng

### Tham số Embedding chung

| Tham số | Giá trị | Ý nghĩa |
|---|---|---|
| `dimension` | 3072 | Số chiều vector — thống nhất cho mọi model |
| `normalize` | `true` | Chuẩn hóa vector về unit length → COSINE similarity chính xác |
| `batch_size` | 100 | Số chunk gửi trong 1 request → tối ưu throughput |
| `max_tokens` | 8.191 | Giới hạn token đầu vào — chunk vượt quá sẽ bị cắt |

### Tại sao Normalize = true?

```
Không normalize:
  COSINE(a, b) = (a · b) / (||a|| * ||b||)
  → Cần tính norm mỗi lần → chậm hơn

Có normalize (||a|| = ||b|| = 1):
  COSINE(a, b) = a · b
  → Dot product = COSINE similarity → nhanh hơn
  → Milvus COSINE metric tối ưu khi vectors đã normalize
```

### Tối ưu Batch Processing

#### Ingestion

```
┌────────────────────────────────────────────────────────┐
│              BATCH EMBEDDING — INGESTION               │
├────────────────────────────────────────────────────────┤
│                                                        │
│  Input: 250 chunks (180 TEXT, 50 TABLE, 20 CODE)      │
│                                                        │
│  Step 1: Nhóm theo content_type                       │
│  ├── TEXT group:  180 chunks                          │
│  ├── TABLE group: 50 chunks                           │
│  └── CODE group:  20 chunks                           │
│                                                        │
│  Step 2: Chia batch (batch_size = 100)                │
│  ├── TEXT: batch 1 (100) + batch 2 (80)              │
│  ├── TABLE: batch 1 (50)                              │
│  └── CODE: batch 1 (20)                               │
│                                                        │
│  Step 3: Gọi model (mỗi nhóm tuần tự, batch song song)│
│  ├── jinaai-v3: 2 batches                             │
│  ├── embed-multilingual-v3.0: 1 batch                 │
│  └── voyage_code: 1 batch                             │
│                                                        │
│  Total API calls: 4                                    │
│  Thay vì: 250 calls (nếu không batch)                 │
│                                                        │
└────────────────────────────────────────────────────────┘
```

#### Retrieval

```
┌────────────────────────────────────────────────────────┐
│              PARALLEL EMBEDDING — RETRIEVAL             │
├────────────────────────────────────────────────────────┤
│                                                        │
│  Input: 1 query text                                  │
│                                                        │
│  Gọi song song (parallel_embedding: true):            │
│  ├── Thread 1: jinaai-v3(query) → text_vector         │
│  ├── Thread 2: embed-multilingual-v3.0(query) → table_vector │
│  └── Thread 3: voyage_code(query) → code_vector       │
│                                                        │
│  Total time: max(t1, t2, t3) ≈ ~200ms                │
│  Thay vì: t1 + t2 + t3 ≈ ~600ms (nếu tuần tự)       │
│                                                        │
│  3 vectors → search song song trên 3 Milvus collections│
│                                                        │
└────────────────────────────────────────────────────────┘
```

### Ước tính hiệu năng

| Thao tác | Latency ước tính | Ghi chú |
|---|---|---|
| Embedding 1 chunk | ~20ms | Tùy model và kích thước chunk |
| Embedding 1 batch (100 chunks) | ~500ms | Batch processing |
| Embedding 1 query (3 models song song) | ~200ms | Parallel embedding |
| Total ingestion embedding (250 chunks) | ~2s | 4 API calls |

---

## 9. Tích hợp với AIEP

### AI Endpoint Platform (AIEP)

Tất cả model AI (embedding, LLM, reranker) đều được gọi qua **AIEP** — nền tảng quản lý endpoint AI nội bộ.

```
┌──────────────────────────────────────────────────────────┐
│                 AIEP INTEGRATION                         │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  RAG Service                                            │
│       │                                                  │
│       ├── Embedding Request ──▶ AIEP ──▶ jinaai-v3      │
│       ├── Embedding Request ──▶ AIEP ──▶ embed-multi    │
│       ├── Embedding Request ──▶ AIEP ──▶ voyage_code    │
│       ├── Reranker Request  ──▶ AIEP ──▶ BGE Reranker   │
│       └── LLM Request       ──▶ AIEP ──▶ GPT-4          │
│                                                          │
│  AIEP handles:                                          │
│  ├── Model routing                                      │
│  ├── Rate limiting                                      │
│  ├── API key management                                 │
│  ├── Load balancing                                     │
│  └── Failover                                           │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

### Cấu hình AIEP Connection

```json
{
  "aiep": {
    "base_url": "https://aiep.internal/v1",
    "timeout_ms": 5000,
    "retry_count": 2,
    "retry_delay_ms": 1000,
    "circuit_breaker": {
      "failure_threshold": 5,
      "reset_timeout_ms": 60000
    }
  }
}
```

### API Request Format (ví dụ)

```json
{
  "model": "jinaai-v3",
  "input": [
    "Chunk text 1...",
    "Chunk text 2...",
    "...up to 100 items"
  ],
  "encoding_format": "float",
  "dimensions": 3072,
  "normalize": true
}
```

### API Response Format

```json
{
  "data": [
    { "index": 0, "embedding": [0.023, -0.015, ...3072 floats] },
    { "index": 1, "embedding": [0.018, -0.022, ...3072 floats] }
  ],
  "usage": {
    "total_tokens": 1250,
    "prompt_tokens": 1250
  }
}
```

---

## 10. Xử lý lỗi & Fallback

### Retry Strategy

| Tham số | Giá trị (Ingestion) | Giá trị (Retrieval) |
|---|---|---|
| Max retries | 3 | 2 |
| Backoff | Exponential: 2s → 4s → 8s | Fixed: 1s |
| Timeout per request | 30s | 5s |

### Circuit Breaker cho AIEP

| Tham số | Giá trị |
|---|---|
| Failure threshold | 5 lỗi trong 30 giây |
| Open state | 60 giây (không gửi request) |
| Half-open | Thử 1 request test |
| Recovery | Test thành công → close circuit |

### Fallback khi Model không khả dụng

| Tình huống | Xử lý |
|---|---|
| **jinaai-v3 down** (Ingestion) | Retry 3 lần → nếu vẫn fail → document status = FAILED, retry sau |
| **jinaai-v3 down** (Retrieval) | Retry 2 lần → nếu vẫn fail → skip vector search trên kb_text, chỉ dùng ES fulltext |
| **embed-multilingual-v3.0 down** | Tương tự — skip collection kb_table |
| **voyage_code down** | Tương tự — skip collection kb_code |
| **Tất cả model down** (Ingestion) | Document status = FAILED, đẩy vào DLQ |
| **Tất cả model down** (Retrieval) | Chỉ dùng Elasticsearch fulltext search (không cần embedding) |

### Error Logging

```json
{
  "timestamp": "2026-03-15T10:30:00Z",
  "level": "ERROR",
  "component": "embedder_service",
  "model": "jinaai-v3",
  "error_type": "TIMEOUT",
  "error_message": "AIEP request timeout after 5000ms",
  "batch_size": 100,
  "retry_count": 2,
  "correlation_id": "corr_abc123",
  "document_id": "doc_hash_1"
}
```

---

## 11. Đánh giá & So sánh chất lượng

### Tiêu chí lựa chọn Model

| Tiêu chí | jinaai-v3 | embed-multilingual-v3.0 | voyage_code |
|---|---|---|---|
| **Dimension** | 3072 | 3072 | 3072 |
| **Multilingual** | Tốt | Xuất sắc (100+ ngôn ngữ) | Hạn chế (tập trung code) |
| **Tiếng Việt** | Tốt | Tốt | Không áp dụng |
| **Structured data** | Trung bình | Tốt | Không áp dụng |
| **Code understanding** | Kém | Kém | Xuất sắc |
| **Passage retrieval** | Xuất sắc | Tốt | Không áp dụng |
| **Max tokens** | 8.191 | 8.191 | 8.191 |
| **Latency** | Thấp | Thấp | Thấp |

### Lộ trình nâng cấp Model

Hệ thống được thiết kế để dễ dàng thay thế model embedding:

1. **Thay đổi cấu hình** trong pipeline config (model name, base_url)
2. **Re-embed** toàn bộ chunks trong collection bị ảnh hưởng
3. **Rebuild** Milvus collection với vectors mới
4. **Lưu ý:** Nếu dimension thay đổi, cần tạo collection mới

**Quy trình upgrade model:**

```
1. Triển khai model mới trên AIEP
2. Tạo collection mới trên Milvus (nếu dimension khác)
3. Chạy re-embedding job (background, không ảnh hưởng service)
4. Kiểm tra chất lượng search với evaluation dataset
5. Switch traffic sang collection mới
6. Xóa collection cũ sau khi xác nhận ổn định
```

### Monitoring chất lượng Embedding

| Metric | Mô tả | Nguồn |
|---|---|---|
| Embedding latency per model | Thời gian tạo vector | AIEP logs |
| Token usage per model | Số token sử dụng | AIEP response |
| Search relevance score distribution | Phân bố điểm similarity | Milvus search results |
| Hit rate per collection | Tỷ lệ collection trả về kết quả hữu ích | Query logs |
