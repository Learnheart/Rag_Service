# Pipeline Xử lý Dữ liệu Đầu vào (Ingestion Pipeline)

[CẬP NHẬT: 15/03/2026]

---

## Mục lục

- [1. Tổng quan](#1-tổng-quan)
- [2. Kiến trúc Worker](#2-kiến-trúc-worker)
- [3. Luồng xử lý tổng thể](#3-luồng-xử-lý-tổng-thể)
- [4. Chi tiết từng bước xử lý](#4-chi-tiết-từng-bước-xử-lý)
  - [4.1 Parser Service](#41-parser-service)
  - [4.2 Content Segmenter](#42-content-segmenter)
  - [4.3 Chunker Service](#43-chunker-service)
  - [4.4 Embedder Service](#44-embedder-service)
  - [4.5 Indexer Service](#45-indexer-service)
- [5. Định dạng message trong Queue](#5-định-dạng-message-trong-queue)
- [6. Quản lý trạng thái Document](#6-quản-lý-trạng-thái-document)
- [7. Xử lý lỗi & Retry](#7-xử-lý-lỗi--retry)
- [8. Cấu hình Pipeline](#8-cấu-hình-pipeline)
- [9. Giám sát & Logging](#9-giám-sát--logging)

---

## 1. Tổng quan

Ingestion Pipeline là quy trình chuyển đổi tài liệu thô do người dùng tải lên thành dữ liệu có thể tìm kiếm được (searchable data). Pipeline xử lý tuần tự qua 5 bước:

```
Document → Parser → Content Segmenter → Chunker → Embedder → Indexer
```

**Nguyên tắc thiết kế:**

| Nguyên tắc | Mô tả |
|---|---|
| **Sequential trong Worker** | Không có queue giữa các bước — mỗi worker xử lý tuần tự từ đầu đến cuối |
| **Config đi kèm Request** | Cấu hình pipeline được gắn vào mỗi request, cho phép mỗi KB dùng config khác nhau |
| **Stateless Services** | Mỗi processing service không giữ state — dễ scale độc lập |
| **Idempotent** | Retry an toàn — có thể chạy lại mà không tạo dữ liệu trùng lặp |

---

## 2. Kiến trúc Worker

### Queue Architecture

Hệ thống chỉ sử dụng **2 queue duy nhất** trên Redis:

| Queue | Mục đích | Worker |
|---|---|---|
| **Ingestion Queue** | Xử lý tài liệu đầu vào | Ingestion Worker |
| **Retrieval Queue** | Xử lý truy vấn tìm kiếm | Retrieval Worker |

### Auto-scaling

Ingestion Workers được auto-scale thông qua Kubernetes HPA (Horizontal Pod Autoscaler):

| Tham số | Giá trị |
|---|---|
| Min replicas | 2 |
| Max replicas | 20 |
| Scale metric | Queue backlog size + CPU utilization |
| Scale up threshold | Queue backlog > 10 hoặc CPU > 70% |
| Scale down threshold | Queue backlog = 0 và CPU < 30% trong 5 phút |
| Cooldown period | Scale up: 30s, Scale down: 300s |

### Luồng hoạt động của Worker

```
┌─────────────────────────────────────────────────────────────────┐
│                    INGESTION WORKER                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1. Nhận request_id từ Ingestion Queue                          │
│  2. Truy vấn PostgreSQL lấy request details + pipeline_config   │
│  3. Kiểm tra status:                                            │
│     - "cancelled" → skip, ack message                           │
│     - "pending" → tiếp tục xử lý                               │
│  4. Cập nhật status → "processing"                              │
│  5. Với mỗi document_id trong request:                          │
│     a. Gọi Parser Service → extracted content                   │
│     b. Gọi Content Segmenter → segments với content_type label  │
│     c. Gọi Chunker Service → chunks (theo strategy phù hợp)    │
│     d. Gọi Embedder Service → vectors (theo model phù hợp)     │
│     e. Gọi Indexer Service → ghi vào Milvus + Elasticsearch    │
│     f. Cập nhật document status trong PostgreSQL                │
│  6. Cập nhật overall request status → "completed" / "failed"   │
│  7. Ack message từ queue                                        │
│                                                                  │
│  ⚠️ KHÔNG có queue giữa các bước — gọi tuần tự trong worker   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Luồng xử lý tổng thể

```
┌──────────┐    ┌──────────────┐    ┌──────────────────┐    ┌─────────────┐
│  Upload  │───▶│   Upload     │───▶│  Ingestion Queue │───▶│  Ingestion  │
│  Request │    │  Middleware   │    │     (Redis)      │    │   Worker    │
└──────────┘    └──────────────┘    └──────────────────┘    └──────┬──────┘
                     │                                             │
                     ▼                                             │
                ┌──────────┐                                       │
                │  MinIO   │◀──────── Đọc file gốc ───────────────┤
                │  (Store) │                                       │
                └──────────┘                                       │
                                                                   ▼
                                              ┌────────────────────────────────┐
                                              │     SEQUENTIAL PROCESSING      │
                                              │                                │
                                              │  ┌──────────────────────────┐  │
                                              │  │  1. Parser Service       │  │
                                              │  │     Trích xuất nội dung  │  │
                                              │  └────────────┬─────────────┘  │
                                              │               ▼                │
                                              │  ┌──────────────────────────┐  │
                                              │  │  2. Content Segmenter   │  │
                                              │  │     Phân loại nội dung  │  │
                                              │  └────────────┬─────────────┘  │
                                              │               ▼                │
                                              │  ┌──────────────────────────┐  │
                                              │  │  3. Chunker Service      │  │
                                              │  │     Chia nhỏ nội dung   │  │
                                              │  └────────────┬─────────────┘  │
                                              │               ▼                │
                                              │  ┌──────────────────────────┐  │
                                              │  │  4. Embedder Service     │  │
                                              │  │     Tạo vector embedding │  │
                                              │  └────────────┬─────────────┘  │
                                              │               ▼                │
                                              │  ┌──────────────────────────┐  │
                                              │  │  5. Indexer Service      │  │
                                              │  │     Lưu vào Milvus + ES │  │
                                              │  └──────────────────────────┘  │
                                              └────────────────────────────────┘
```

---

## 4. Chi tiết từng bước xử lý

### 4.1 Parser Service

**Mục đích:** Đọc file gốc từ MinIO và trích xuất nội dung dạng text/structured data.

**Đầu vào:** Đường dẫn file trên MinIO + parser config

**Đầu ra:** Nội dung đã trích xuất (text hoặc structured data)

#### Bảng phương thức Parser theo loại file

| Loại file | Định dạng hỗ trợ | Phương thức | Thư viện/Model | Đầu ra |
|---|---|---|---|---|
| PDF | `.pdf` | `pypdf` | pypdf | Text thuần |
| Word/DOCX | `.docx`, `.doc` | `unstructured` | unstructured | Text thuần |
| Excel/Spreadsheet | `.xlsx`, `.xls`, `.csv` | `pandas` | pandas | JSON (structured) |
| Image | `.png`, `.jpg`, `.jpeg`, `.tiff` | `vlm` | gpt-4-vision (qua AIEP) | Text (mô tả/OCR) |
| Audio | `.mp3`, `.wav`, `.m4a`, `.flac` | `whisper` | whisper-large-v3 (qua AIEP) | Text (phiên âm) |
| HTML | `.html`, `.htm` | `unstructured` | unstructured | Text thuần |
| Code | `.py`, `.js`, `.java`, `.go`, v.v. | `treesitter` | tree-sitter | AST (Abstract Syntax Tree) |

#### Cấu hình Parser

```json
{
  "parser": {
    "pdf": {
      "method": "pypdf",
      "lang": "Vietnamese",
      "output_format": "text"
    },
    "image": {
      "method": "vlm",
      "llm_id": "gpt-4-vision",
      "output_format": "text"
    },
    "audio": {
      "method": "whisper",
      "llm_id": "whisper-large-v3",
      "output_format": "text"
    },
    "document": {
      "method": "unstructured",
      "output_format": "text"
    },
    "spreadsheet": {
      "method": "pandas",
      "output_format": "json"
    },
    "code": {
      "method": "treesitter",
      "output_format": "ast"
    }
  }
}
```

#### Cách phân nhóm file type

| Nhóm | File types | Parser method |
|---|---|---|
| `pdf` | `.pdf` | `pypdf` |
| `document` | `.docx`, `.doc` | `unstructured` |
| `spreadsheet` | `.xlsx`, `.xls`, `.csv` | `pandas` |
| `image` | `.png`, `.jpg`, `.jpeg`, `.tiff` | `vlm` |
| `audio` | `.mp3`, `.wav`, `.m4a`, `.flac` | `whisper` |
| `html` | `.html`, `.htm` | `unstructured` |
| `code` | `.py`, `.js`, `.java`, `.go`, `.ts`, `.cpp`, `.c`, `.rb`, `.rs` | `treesitter` |

---

### 4.2 Content Segmenter

**Mục đích:** Nhận diện và phân loại các đoạn nội dung trong tài liệu theo loại (text, table, code, image caption, mixed). Đây là module nằm giữa Parser và Chunker, đảm bảo mỗi segment được xử lý bằng strategy phù hợp.

**Đầu vào:** Nội dung đã trích xuất từ Parser

**Đầu ra:** Danh sách segments, mỗi segment gồm nội dung + nhãn `content_type`

Chi tiết đầy đủ về Content Segmenter được mô tả tại [04_content_segmentation.md](./04_content_segmentation.md).

#### Bảng loại nội dung hỗ trợ

| Content Type | Label | Mô tả |
|---|---|---|
| Văn bản thuần | `TEXT` | Đoạn văn, tiêu đề, danh sách |
| Bảng biểu | `TABLE` | Dữ liệu có cấu trúc dạng bảng |
| Mã nguồn | `CODE` | Đoạn code, script |
| Chú thích ảnh / OCR | `IMAGE_TEXT` | Văn bản trích xuất từ ảnh |
| Hỗn hợp | `MIXED` | Tài liệu chứa nhiều loại nội dung xen kẽ |

#### Đầu ra của Content Segmenter

Mỗi segment có cấu trúc:

```json
{
  "content": "Nội dung đoạn text hoặc bảng...",
  "content_type": "TEXT",
  "source_location": {
    "page": 5,
    "position": { "start": 1200, "end": 1850 }
  },
  "context_before": "1-2 câu trước segment (overlap context)",
  "context_after": "1-2 câu sau segment (overlap context)"
}
```

---

### 4.3 Chunker Service

**Mục đích:** Chia nhỏ mỗi segment thành các chunk có kích thước phù hợp cho embedding. Strategy chunking khác nhau cho mỗi loại nội dung.

**Đầu vào:** Danh sách segments + chunking config

**Đầu ra:** Danh sách chunks + metadata

#### Bảng chiến lược Chunking theo Content Type

| Content Type | Method | Tham số chính | Mô tả |
|---|---|---|---|
| `TEXT` | `recursive_semantic` | chunk_size: 512 tokens, overlap: 50 tokens | Tách đệ quy theo ngữ nghĩa, ưu tiên giữ nguyên câu/đoạn |
| `TABLE` | `row_group` | rows_per_chunk: 20, overlap_rows: 2 | Nhóm hàng với header, giữ nguyên cấu trúc bảng |
| `CODE` | `ast_semantic` | granularity: function, max_size: 1000 tokens | Tách theo cấu trúc AST (function/class level) |
| `IMAGE_TEXT` | `recursive_semantic` | chunk_size: 512 tokens, overlap: 50 tokens | Xử lý giống TEXT |
| `MIXED` | `adaptive` | detect_boundaries: true, fallback: text | Tự động phát hiện ranh giới và áp dụng strategy phù hợp |

#### Cấu hình chi tiết Chunking

```json
{
  "chunking": {
    "text": {
      "method": "recursive_semantic",
      "chunk_size": 512,
      "chunk_overlap": 50,
      "separators": ["\n\n", "\n", ". ", " "],
      "length_function": "token_count",
      "preserve_metadata": true
    },
    "table": {
      "method": "row_group",
      "rows_per_chunk": 20,
      "include_header": true,
      "overlap_rows": 2,
      "preserve_structure": true,
      "output_format": "markdown_table"
    },
    "code": {
      "method": "ast_semantic",
      "granularity": "function",
      "max_chunk_size": 1000,
      "include_context": true,
      "preserve_imports": true
    },
    "mixed": {
      "method": "adaptive",
      "detect_boundaries": true,
      "fallback": "text"
    }
  }
}
```

#### Chi tiết từng strategy

**Recursive Semantic (cho TEXT, IMAGE_TEXT):**

1. Thử tách theo `"\n\n"` (paragraph boundary) trước
2. Nếu chunk vẫn quá lớn, tách theo `"\n"` (line boundary)
3. Nếu vẫn quá lớn, tách theo `". "` (sentence boundary)
4. Cuối cùng, tách theo `" "` (word boundary)
5. Mỗi chunk chồng lấn (overlap) 50 tokens với chunk liền kề để giữ ngữ cảnh

**Row Group (cho TABLE):**

1. Giữ nguyên header row cho mỗi chunk
2. Nhóm 20 hàng dữ liệu thành 1 chunk
3. 2 hàng cuối của chunk trước được lặp lại ở đầu chunk sau (overlap)
4. Đầu ra định dạng Markdown table để embedding model hiểu cấu trúc

**AST Semantic (cho CODE):**

1. Parse code thành AST bằng tree-sitter
2. Tách theo function/class boundary
3. Mỗi chunk bao gồm: imports cần thiết + docstring + function body
4. Chunk tối đa 1.000 tokens
5. Nếu function quá dài, tách tiếp theo block-level

**Adaptive (cho MIXED):**

1. Phát hiện ranh giới giữa các loại nội dung
2. Áp dụng strategy tương ứng cho từng đoạn
3. Nếu không thể phát hiện loại, fallback về strategy `text`

---

### 4.4 Embedder Service

**Mục đích:** Chuyển đổi mỗi chunk thành vector embedding sử dụng model phù hợp với loại nội dung.

**Đầu vào:** Danh sách chunks + embedding config

**Đầu ra:** Danh sách vectors (3072 chiều)

#### Bảng Embedding Model theo Content Type

| Content Type | Model | Dimension | Batch Size | Max Tokens |
|---|---|---|---|---|
| `TEXT`, `IMAGE_TEXT` | jinaai-v3 | 3072 | 100 | 8.191 |
| `TABLE` | embed-multilingual-v3.0 | 3072 | 100 | 8.191 |
| `CODE` | voyage_code | 3072 | 100 | 8.191 |

**Tất cả model được gọi qua AI Endpoint Platform (AIEP)** — không gọi trực tiếp external API.

#### Cấu hình Embedding

```json
{
  "embedding": {
    "text": {
      "model": "jinaai-v3",
      "normalize": true,
      "base_url": "aiep_path",
      "dimension": 3072,
      "batch_size": 100,
      "max_tokens": 8191
    },
    "table": {
      "model": "embed-multilingual-v3.0",
      "normalize": true,
      "base_url": "aiep_path",
      "dimension": 3072,
      "batch_size": 100,
      "max_tokens": 8191,
      "prefix": "Represent this table for retrieval: "
    },
    "code": {
      "model": "voyage_code",
      "normalize": true,
      "base_url": "aiep_path",
      "dimension": 3072,
      "batch_size": 100,
      "max_tokens": 8191
    }
  }
}
```

**Lưu ý quan trọng:**

- Embedding cho `TABLE` sử dụng prefix `"Represent this table for retrieval: "` để hướng dẫn model hiểu ngữ cảnh bảng biểu.
- Normalize = true cho tất cả model để đảm bảo COSINE similarity hoạt động chính xác.
- Xử lý batch: gom nhóm 100 chunk/batch để tối ưu throughput.

Chi tiết đầy đủ về chiến lược embedding tại [06_embedding_strategy.md](./06_embedding_strategy.md).

---

### 4.5 Indexer Service

**Mục đích:** Ghi đồng thời (dual-write) dữ liệu chunk + vector vào Milvus và Elasticsearch.

**Đầu vào:** Chunks + Vectors + indexing config

**Đầu ra:** Xác nhận đã index thành công

#### Chiến lược Multi-Collection

Indexer Service ghi dữ liệu vào collection/index tương ứng dựa trên `content_type` của chunk:

| Content Type | Milvus Collection | Elasticsearch Index |
|---|---|---|
| `TEXT`, `IMAGE_TEXT` | `kb_text` | `kb_text_keyword` |
| `TABLE` | `kb_table` | `kb_table_keyword` |
| `CODE` | `kb_code` | `kb_code_keyword` |

#### Cấu hình Indexing

```json
{
  "indexing": {
    "strategy": "multi_collection",
    "vector_db": {
      "type": "milvus",
      "collections": {
        "text": {
          "name": "kb_text",
          "index_type": "AUTOINDEX",
          "metric_type": "COSINE",
          "partition_key": "source_id"
        },
        "table": {
          "name": "kb_table",
          "index_type": "AUTOINDEX",
          "metric_type": "COSINE",
          "partition_key": "source_id"
        },
        "code": {
          "name": "kb_code",
          "index_type": "AUTOINDEX",
          "metric_type": "COSINE",
          "partition_key": "language"
        }
      }
    },
    "text_db": {
      "type": "elasticsearch",
      "indices": {
        "text": {
          "name": "kb_text_keyword",
          "analyzer": "vietnamese"
        },
        "table": {
          "name": "kb_table_keyword",
          "analyzer": "standard"
        },
        "code": {
          "name": "kb_code_keyword",
          "analyzer": "standard"
        }
      }
    }
  }
}
```

#### Quy trình Dual-Write

```
Chunk (content + vector + metadata)
         │
         ├──▶ Milvus: INSERT chunk_id, embedding, document_id, kb_id, user_id, is_active
         │
         └──▶ Elasticsearch: INDEX chunk_id, content, document_id, kb_id, user_id, is_active
```

**Xử lý lỗi dual-write:**

1. Ghi Milvus trước, sau đó ghi Elasticsearch
2. Nếu Elasticsearch ghi thất bại sau khi Milvus đã thành công → đánh dấu chunk cần retry (chỉ bước ES)
3. Nếu Milvus ghi thất bại → không ghi ES, đánh dấu chunk cần retry toàn bộ
4. Worker kiểm tra và retry chunk lỗi theo cơ chế exponential backoff

---

## 5. Định dạng message trong Queue

### Ingestion Request Message

Khi người dùng upload tài liệu, Upload Middleware tạo request và đẩy vào Ingestion Queue:

```json
{
  "request_id": "request_001",
  "document_ids": ["doc_hash_1", "doc_hash_2"],
  "kb_id": "kb_001",
  "pipeline_config": "pipeline_001",
  "user_context": {
    "user_id": "user_001"
  }
}
```

| Trường | Kiểu | Mô tả |
|---|---|---|
| `request_id` | `string` | ID duy nhất của request, dùng để tracking trạng thái |
| `document_ids` | `string[]` | Danh sách ID tài liệu cần xử lý (hash deterministic) |
| `kb_id` | `string` | Knowledge Base chứa tài liệu |
| `pipeline_config` | `string` | ID của ingestion pipeline config (lấy chi tiết từ DB) |
| `user_context.user_id` | `string` | Người dùng thực hiện upload |

### Luồng xử lý Request

| Bước | Thành phần | Hành động |
|---|---|---|
| 1 | API | Tạo record trong DB với `status = "pending"` |
| 2 | API | Đẩy `request_id` vào Ingestion Queue |
| 3 | API | Trả về thông báo request đã được tạo thành công |
| 4 | Worker | Nhận `request_id` từ queue |
| 5 | Worker | Truy vấn DB lấy request details + pipeline config |
| 6 | Worker | Kiểm tra status: nếu `"cancelled"` → skip, ack message |
| 7 | Worker | Nếu `"pending"` → cập nhật `"processing"` → xử lý tuần tự → cập nhật `"completed"` |

### Hủy Request

Người dùng có thể hủy request trước khi worker bắt đầu xử lý:

1. API cập nhật DB: `status = "cancelled"`
2. Không cần xóa message trong queue
3. Worker nhận message → kiểm tra status = "cancelled" → skip, ack

---

## 6. Quản lý trạng thái Document

### Sơ đồ chuyển trạng thái

```
                    Upload
                      │
                      ▼
              ┌───────────────┐
              │    PENDING    │
              └───────┬───────┘
                      │ Worker pick up
                      ▼
              ┌───────────────┐
              │  PROCESSING   │
              └───┬───────┬───┘
                  │       │
         Success  │       │  Failure (after 3 retries)
                  ▼       ▼
          ┌──────────┐  ┌──────────────┐
          │COMPLETED │  │   FAILED     │
          └──────────┘  └──────┬───────┘
                               │ Manual retry
                               ▼
                       ┌───────────────┐
                       │    PENDING    │ (retry từ step bị lỗi)
                       └───────────────┘

  Nhánh Partial Failure:
              ┌───────────────┐
              │  PROCESSING   │
              └───────┬───────┘
                      │ 95/100 chunks OK, 5 fail
                      ▼
          ┌────────────────────┐
          │  PARTIAL_FAILED    │
          └────────┬───────────┘
                   │ Retry chỉ 5 chunks lỗi
                   ▼
           ┌───────────────┐
           │    PENDING    │
           └───────────────┘
```

### Cập nhật trạng thái trong Worker

| Thời điểm | Hành động |
|---|---|
| Bắt đầu xử lý document | `status = PROCESSING`, ghi `started_at` |
| Hoàn thành mọi bước | `status = COMPLETED`, ghi `chunk_count`, `completed_at` |
| Một bước thất bại (lần đầu) | Retry ngay, `retry_count += 1` |
| Thất bại sau 3 lần retry | `status = FAILED`, ghi `error_message`, `error_step` |
| Một phần chunk thất bại | `status = PARTIAL_FAILED`, ghi danh sách chunk lỗi |
| Người dùng manual retry | Reset `status = PENDING`, chỉ retry từ `error_step` |

---

## 7. Xử lý lỗi & Retry

### Chính sách Retry

| Tham số | Giá trị |
|---|---|
| Số lần retry tối đa | 3 lần / step |
| Backoff strategy | Exponential: 2s → 4s → 8s |
| Retry scope | Mỗi step (parse, segment, chunk, embed, index) |
| Retry từ step bị lỗi | Có — không cần chạy lại từ đầu |

### Partial Failure

Khi tài liệu có nhiều chunk và một phần thất bại:

- **Ví dụ:** Tài liệu có 100 chunks, 95 embed thành công, 5 thất bại
- **Hành vi:** Đánh dấu `status = PARTIAL_FAILED`
- **Retry:** Chỉ retry 5 chunks lỗi, không ảnh hưởng 95 chunks đã thành công
- 95 chunks đã thành công vẫn **tham gia tìm kiếm** bình thường

### Dead Letter Queue (DLQ)

- Document thất bại liên tục (> 3 retries ở bất kỳ step nào) được đẩy vào DLQ
- Admin review DLQ từ monitoring dashboard
- Admin có thể: retry thủ công, bỏ qua, hoặc escalate

### Circuit Breaker

Áp dụng cho mọi external dependency (AIEP cho embedding, Milvus, Elasticsearch):

| Tham số | Giá trị |
|---|---|
| Failure threshold | 5 lỗi trong 30 giây |
| Open state duration | 60 giây |
| Half-open | Thử 1 request test |
| Recovery | Nếu test thành công → close circuit |

---

## 8. Cấu hình Pipeline

### Cấu hình mặc định (Smart Defaults)

Hệ thống cung cấp cấu hình mặc định hợp lý cho người dùng mới:

| Bước | Giá trị mặc định |
|---|---|
| Parser | Tự động detect theo file type |
| Content Segmenter | Rule-based (Phase 1) |
| Chunking | `recursive_semantic`, 512 tokens, overlap 50 |
| Embedding | Tự động chọn model theo content_type |
| Indexing | Multi-collection, AUTOINDEX |

### Tùy chỉnh nâng cao (Advanced Config)

Power users có thể tùy chỉnh qua UI:

- Thay đổi chunk size và overlap
- Chọn embedding model cụ thể
- Bật/tắt Content Segmenter
- Cấu hình parser cho từng loại file
- Thay đổi table chunking (số hàng/chunk)

---

## 9. Giám sát & Logging

### Structured Logging

Mọi log trong pipeline tuân theo format JSON chuẩn:

```json
{
  "timestamp": "2026-03-15T10:30:00Z",
  "level": "INFO",
  "correlation_id": "corr_abc123",
  "step": "embedder",
  "document_id": "doc_hash_1",
  "kb_id": "kb_001",
  "status": "success",
  "duration_ms": 1250,
  "details": {
    "model": "jinaai-v3",
    "chunks_processed": 45,
    "batch_count": 1
  }
}
```

### Metrics theo dõi

| Metric | Mô tả |
|---|---|
| `ingestion_documents_total` | Tổng số tài liệu đã xử lý (counter, labels: status) |
| `ingestion_step_duration_ms` | Thời gian xử lý mỗi step (histogram, labels: step) |
| `ingestion_queue_backlog` | Số message đang chờ trong queue (gauge) |
| `ingestion_worker_utilization` | Tỷ lệ sử dụng worker (gauge) |
| `ingestion_error_rate` | Tỷ lệ lỗi (gauge, labels: step, error_type) |
| `ingestion_dlq_size` | Số document trong Dead Letter Queue (gauge) |
| `ingestion_chunks_created` | Tổng số chunk đã tạo (counter) |

### Alerting

| Điều kiện | Mức độ | Hành động |
|---|---|---|
| Error rate > 5% trong 5 phút | Critical | Thông báo team kỹ thuật |
| DLQ size > 10 | Warning | Thông báo Admin review |
| Queue backlog > 100 trong 10 phút | Warning | Xem xét scale up workers |
| Circuit breaker open | Critical | Kiểm tra dependency health |
| Worker CPU > 90% liên tục 5 phút | Warning | Trigger HPA scale up |

### Chính sách retention cho log

| Loại log | Thời gian lưu trữ |
|---|---|
| Ingestion pipeline logs | 30 ngày, auto rotate |
| Error logs | 90 ngày |
| Audit logs | 365 ngày (immutable) |
