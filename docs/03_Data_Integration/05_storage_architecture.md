# Kiến trúc Lưu trữ Dữ liệu (Storage Architecture)

[CẬP NHẬT: 15/03/2026]

---

## Mục lục

- [1. Tổng quan](#1-tổng-quan)
- [2. MinIO — Lưu trữ File gốc](#2-minio--lưu-trữ-file-gốc)
- [3. PostgreSQL — Cơ sở dữ liệu Metadata](#3-postgresql--cơ-sở-dữ-liệu-metadata)
- [4. Milvus — Cơ sở dữ liệu Vector](#4-milvus--cơ-sở-dữ-liệu-vector)
- [5. Elasticsearch — Tìm kiếm Fulltext](#5-elasticsearch--tìm-kiếm-fulltext)
- [6. Redis — Hàng đợi & Cache](#6-redis--hàng-đợi--cache)
- [7. Mối quan hệ giữa các hệ thống](#7-mối-quan-hệ-giữa-các-hệ-thống)
- [8. Chiến lược Sao lưu & Phục hồi](#8-chiến-lược-sao-lưu--phục-hồi)
- [9. Vòng đời Dữ liệu](#9-vòng-đời-dữ-liệu)
- [10. Giám sát & Cảnh báo](#10-giám-sát--cảnh-báo)

---

## 1. Tổng quan

Hệ thống RAG Service QuickWin sử dụng **5 hệ thống lưu trữ** phối hợp với nhau, mỗi hệ thống đảm nhiệm một vai trò chuyên biệt:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     STORAGE ARCHITECTURE                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │    MinIO      │  │  PostgreSQL  │  │    Redis     │              │
│  │  File Storage │  │   Metadata   │  │ Queue/Cache  │              │
│  │              │  │   & Config   │  │  (Ephemeral) │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐                                 │
│  │   Milvus     │  │Elasticsearch │                                 │
│  │ Vector Search│  │Fulltext Search│                                │
│  └──────────────┘  └──────────────┘                                 │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Bảng tổng hợp hệ thống lưu trữ

| Hệ thống | Phiên bản | Vai trò | Loại dữ liệu | Tính chất |
|---|---|---|---|---|
| **MinIO** | — | Lưu trữ file gốc | File tài liệu do user upload | Persistent, có thể rebuild pipeline từ đây |
| **PostgreSQL** | 15+ | Metadata, config, audit | Users, KB, documents, chunks, pipelines, audit logs | Persistent, Source of Truth |
| **Milvus** | 2.3+ | Tìm kiếm vector | Embedding vectors của chunks | Có thể rebuild từ source |
| **Elasticsearch** | 8.x | Tìm kiếm fulltext | Nội dung text của chunks | Có thể rebuild từ source |
| **Redis** | 7+ | Hàng đợi & cache | Ingestion Queue, Retrieval Queue | Ephemeral, không cần backup |

---

## 2. MinIO — Lưu trữ File gốc

### Vai trò

MinIO lưu trữ tất cả file gốc do người dùng tải lên. Đây là **nguồn dữ liệu gốc** — từ đây có thể tái tạo toàn bộ vector index và fulltext index nếu cần.

### Cấu trúc đường dẫn (Path Convention)

```
rag-storage/
└── {kb_id}/
    └── documents/
        ├── {doc_id_hash_1}.pdf
        ├── {doc_id_hash_2}.docx
        ├── {doc_id_hash_3}.xlsx
        └── ...
```

**Quy tắc:**

| Thành phần | Mô tả | Ví dụ |
|---|---|---|
| Bucket | `rag-storage` | Bucket duy nhất cho toàn bộ hệ thống |
| KB folder | `{kb_id}/` | UUID của Knowledge Base |
| Documents folder | `documents/` | Thư mục chứa file tài liệu |
| File name | `{doc_id_hash}.{ext}` | Hash deterministic + extension gốc |

**Ví dụ đường dẫn đầy đủ:**

```
rag-storage/550e8400-e29b-41d4-a716-446655440000/documents/a1b2c3d4e5f6.pdf
```

### Quy tắc lưu trữ

| Quy tắc | Chi tiết |
|---|---|
| **Không xóa file khi soft delete** | Khi document bị soft delete (`is_active = FALSE`), file vẫn giữ trong MinIO — cho phép restore |
| **Xóa file khi purge** | Chỉ xóa file khỏi MinIO khi document bị purge vĩnh viễn (sau retention period) |
| **Cross-KB upload** | Cùng một file có thể tồn tại ở nhiều KB — mỗi KB giữ physical copy riêng |
| **File size limit** | Tối đa 200 MB / file |
| **Tổng storage / user** | Tối đa 100 GB (configurable bởi Admin) |

### Cấu hình MinIO

| Tham số | Giá trị |
|---|---|
| Bucket name | `rag-storage` |
| Versioning | Tắt (hệ thống không hỗ trợ document versioning) |
| Encryption | Server-side encryption (SSE-S3) |
| Access policy | Private — chỉ API service có quyền truy cập |
| Multipart upload | Bật cho file > 10 MB |

### Sao lưu & Phục hồi

| Tham số | Giá trị |
|---|---|
| Phương pháp backup | Daily incremental backup + cross-site replication (nếu multi-DC) |
| RPO (Recovery Point Objective) | < 24 giờ |
| RTO (Recovery Time Objective) | < 4 giờ |
| Backup storage | Hệ thống backup riêng biệt (off-site nếu có) |

---

## 3. PostgreSQL — Cơ sở dữ liệu Metadata

### Vai trò

PostgreSQL là **Source of Truth (nguồn chân lý)** của toàn bộ hệ thống, lưu trữ:

- Quản lý người dùng và phân quyền
- Metadata Knowledge Base và tài liệu
- Nội dung chunk
- Cấu hình pipeline
- Lịch sử chạy pipeline
- Nhật ký kiểm toán (audit logs)

### Nhóm bảng

| Nhóm | Bảng | Mô tả |
|---|---|---|
| **User Management** | `users`, `roles`, `user_roles`, `groups`, `user_groups` | Quản lý người dùng, vai trò, nhóm |
| **RAG Data** | `knowledge_bases`, `uploaded_documents`, `chunks` | Quản lý KB, tài liệu, chunk |
| **Pipeline** | `ingestion_pipelines`, `retrieval_pipelines`, `pipeline_runs` | Cấu hình và lịch sử pipeline |
| **Audit** | `audit_logs` | Nhật ký kiểm toán bất biến |

Chi tiết schema tại [01_data_models.md](./01_data_models.md).

### Cấu hình PostgreSQL

| Tham số | Giá trị |
|---|---|
| Phiên bản | PostgreSQL 15+ |
| Encoding | UTF-8 |
| Timezone | UTC |
| Connection pooling | PgBouncer (pool_mode: transaction) |
| Max connections | 200 |
| Shared buffers | 25% RAM |
| WAL level | `replica` (cho continuous archiving) |

### Sao lưu & Phục hồi

| Tham số | Giá trị |
|---|---|
| Phương pháp backup | Daily full backup + WAL continuous archiving |
| RPO | < 1 giờ (nhờ WAL archiving liên tục) |
| RTO | < 2 giờ |
| Point-in-time recovery | Có — khôi phục đến bất kỳ thời điểm nào trong 7 ngày gần nhất |
| Backup tool | pg_basebackup + WAL archiving |
| Backup storage | Separate storage system |

### Chính sách dữ liệu

| Loại dữ liệu | Retention | Ghi chú |
|---|---|---|
| Active documents | Không giới hạn | Lưu trữ cho đến khi user xóa hoặc archive |
| Soft-deleted documents (Trash) | 30 ngày (configurable) | Auto purge sau retention period |
| Query logs & metadata | 90 ngày (configurable) | Auto rotate |
| Ingestion pipeline logs | 30 ngày | Auto rotate |
| Audit logs | 365 ngày (configurable) | Immutable — không cho phép xóa hay sửa |

---

## 4. Milvus — Cơ sở dữ liệu Vector

### Vai trò

Milvus lưu trữ embedding vectors của các chunk, phục vụ **vector similarity search** (tìm kiếm theo ngữ nghĩa).

### Collections

Hệ thống sử dụng chiến lược **multi-collection** — mỗi loại nội dung một collection riêng:

| Collection | Nội dung | Embedding Model | Partition Key |
|---|---|---|---|
| `kb_text` | Chunk TEXT và IMAGE_TEXT | jinaai-v3 | `source_id` |
| `kb_table` | Chunk TABLE | embed-multilingual-v3.0 | `source_id` |
| `kb_code` | Chunk CODE | voyage_code | `language` |

### Schema chung cho mỗi Collection

| Trường | Kiểu | Mô tả |
|---|---|---|
| `chunk_id` | `VARCHAR(36)` | Primary Key — liên kết với PostgreSQL và Elasticsearch |
| `embedding` | `FLOAT_VECTOR(3072)` | Vector embedding 3072 chiều |
| `document_id` | `VARCHAR(64)` | Tham chiếu tài liệu nguồn |
| `kb_id` | `VARCHAR(36)` | Tham chiếu Knowledge Base |
| `user_id` | `VARCHAR(36)` | Owner KB — phục vụ permission filter |
| `is_active` | `BOOL` | Trạng thái hoạt động — filter khi search |

### Cấu hình Milvus

| Tham số | Giá trị |
|---|---|
| Phiên bản | Milvus 2.3+ |
| Index type | `AUTOINDEX` (Milvus tự chọn index tối ưu) |
| Metric type | `COSINE` |
| Consistency level | `Bounded Staleness` |
| Replication factor | 2 |
| Segment size | 512 MB |

### Sao lưu & Phục hồi

| Tham số | Giá trị |
|---|---|
| Phương pháp backup | Daily snapshot |
| Khả năng rebuild | **Có** — có thể rebuild hoàn toàn từ chunks trong PostgreSQL + file gốc trong MinIO |
| RPO | Rebuild from source (không cần backup chính xác) |
| RTO | < 8 giờ (rebuild toàn bộ) |
| Khi nào rebuild | Khi snapshot bị hỏng hoặc upgrade Milvus version |

### Quy trình Rebuild Milvus

```
1. Truy vấn PostgreSQL → lấy tất cả chunks có is_active = TRUE
2. Nhóm chunks theo content_type
3. Gọi Embedder Service tạo lại vectors
4. Insert vào Milvus collections tương ứng
5. Xác minh dữ liệu (count check, sample search test)
```

---

## 5. Elasticsearch — Tìm kiếm Fulltext

### Vai trò

Elasticsearch lưu trữ nội dung text của các chunk, phục vụ **fulltext keyword search** (tìm kiếm theo từ khóa).

### Indices

Mỗi loại nội dung có một index riêng:

| Index | Nội dung | Analyzer | Ghi chú |
|---|---|---|---|
| `kb_text_keyword` | Chunk TEXT, IMAGE_TEXT | `vietnamese` (ICU tokenizer) | Hỗ trợ tìm kiếm tiếng Việt có dấu |
| `kb_table_keyword` | Chunk TABLE | `standard` | Standard tokenizer cho dữ liệu bảng |
| `kb_code_keyword` | Chunk CODE | `standard` | Standard tokenizer cho code |

### Schema chung cho mỗi Index

| Trường | ES Type | Mô tả |
|---|---|---|
| `chunk_id` | `keyword` | Khóa chính — liên kết với PostgreSQL và Milvus |
| `content` | `text` | Nội dung chunk — trường chính cho fulltext search |
| `document_id` | `keyword` | Tham chiếu tài liệu nguồn |
| `kb_id` | `keyword` | Tham chiếu Knowledge Base |
| `user_id` | `keyword` | Owner KB |
| `is_active` | `boolean` | Trạng thái hoạt động |
| `metadata` | `object` | Metadata bổ sung (title, page, v.v.) |

### Cấu hình Elasticsearch

| Tham số | Giá trị |
|---|---|
| Phiên bản | Elasticsearch 8.x |
| Number of shards | 3 (per index) |
| Number of replicas | 1 |
| Refresh interval | 1 giây (mặc định) |
| Vietnamese analyzer | Custom: ICU tokenizer + ICU folding + lowercase filter |
| Heap size | 50% RAM (tối đa 32 GB) |

### Cấu hình Vietnamese Analyzer

```json
{
  "settings": {
    "analysis": {
      "analyzer": {
        "vietnamese": {
          "type": "custom",
          "tokenizer": "icu_tokenizer",
          "filter": ["icu_folding", "lowercase"]
        }
      }
    }
  }
}
```

### Sao lưu & Phục hồi

| Tham số | Giá trị |
|---|---|
| Phương pháp backup | Daily snapshot (Elasticsearch snapshot API) |
| Khả năng rebuild | **Có** — có thể rebuild từ chunks trong PostgreSQL |
| RPO | Rebuild from source |
| RTO | < 4 giờ (rebuild) |

### Quy trình Rebuild Elasticsearch

```
1. Tạo lại index mappings (settings + analyzer)
2. Truy vấn PostgreSQL → lấy tất cả chunks có is_active = TRUE
3. Bulk index chunks vào ES indices tương ứng (theo content_type)
4. Xác minh dữ liệu (count check, sample search test)
```

---

## 6. Redis — Hàng đợi & Cache

### Vai trò

Redis đóng vai trò là **message broker** cho Celery workers, quản lý 2 hàng đợi chính. Dữ liệu trên Redis là **ephemeral** (tạm thời) — không cần backup.

### Các Queue

| Queue | Mục đích | Consumer |
|---|---|---|
| **Ingestion Queue** | Chứa request xử lý tài liệu | Ingestion Workers (min 2, max 20) |
| **Retrieval Queue** | Chứa request truy vấn tìm kiếm | Retrieval Workers (min 2, max 10) |

### Cấu hình Redis

| Tham số | Giá trị |
|---|---|
| Phiên bản | Redis 7+ |
| Persistence | RDB snapshot (optional — chỉ để recover queue state nhanh hơn) |
| Max memory | 4 GB (configurable) |
| Eviction policy | `noeviction` (không tự xóa data, trả lỗi khi đầy) |
| Key expiration | Tasks tự hết hạn sau khi complete/fail |

### Tại sao không cần Backup

- Queue chỉ chứa `request_id` — dữ liệu thực nằm trong PostgreSQL
- Nếu Redis restart, worker sẽ retry tasks từ trạng thái persistent trong PostgreSQL
- Các request đang `PENDING` hoặc `PROCESSING` trong DB sẽ được retry tự động

### An toàn dữ liệu khi Redis restart

```
Redis restart
     │
     ├── Queue mất message?
     │   └── Không sao — PostgreSQL vẫn giữ request với status = PENDING/PROCESSING
     │
     ├── Cơ chế recovery:
     │   1. Worker startup → quét PostgreSQL tìm requests bị stuck
     │   2. Requests có status = PROCESSING quá lâu → re-queue
     │   3. Requests có status = PENDING → đẩy lại vào queue
     │
     └── Kết quả: Không mất dữ liệu, chỉ tạm delay
```

---

## 7. Mối quan hệ giữa các hệ thống

### Sơ đồ luồng dữ liệu

```
┌──────────────────────────────────────────────────────────────────────────┐
│                    DATA FLOW ACROSS STORAGE SYSTEMS                      │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Upload Flow:                                                           │
│  ┌────────┐    ┌──────────┐    ┌────────────┐                           │
│  │  User  │───▶│  MinIO   │───▶│ PostgreSQL │                           │
│  │ Upload │    │ (file)   │    │ (metadata) │                           │
│  └────────┘    └──────────┘    └─────┬──────┘                           │
│                                       │                                  │
│  Ingestion Flow:                      ▼                                  │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────────┐      │
│  │  MinIO   │───▶│  Worker  │───▶│  Milvus  │    │Elasticsearch │      │
│  │ (read)   │    │(process) │    │ (vector) │    │  (fulltext)  │      │
│  └──────────┘    └──────────┘    └──────────┘    └──────────────┘      │
│                       │                                                  │
│                       ▼                                                  │
│                  ┌────────────┐                                          │
│                  │ PostgreSQL │ (chunks metadata)                        │
│                  └────────────┘                                          │
│                                                                          │
│  Retrieval Flow:                                                        │
│  ┌────────┐    ┌──────────┐    ┌──────────────┐                        │
│  │  User  │───▶│  Milvus  │───▶│              │                        │
│  │ Query  │    │ (vector) │    │   Worker     │───▶ LLM ───▶ Response  │
│  │        │───▶│  ES      │───▶│  (merge +    │                        │
│  │        │    │(fulltext)│    │   rerank)    │                        │
│  └────────┘    └──────────┘    └──────────────┘                        │
│                                                                          │
│  Delete Flow:                                                           │
│  ┌────────┐    ┌────────────┐    ┌──────────┐    ┌──────────────┐      │
│  │  User  │───▶│ PostgreSQL │    │  Milvus  │    │Elasticsearch │      │
│  │ Delete │    │is_active=F │    │filter out │    │ filter out   │      │
│  └────────┘    └────────────┘    └──────────┘    └──────────────┘      │
│                                                                          │
│  Purge Flow (sau retention period):                                     │
│  ┌──────────────┐    ┌──────────┐    ┌──────────┐    ┌──────────────┐  │
│  │  PostgreSQL  │    │  MinIO   │    │  Milvus  │    │Elasticsearch │  │
│  │ DELETE record│    │DELETE file│    │DELETE vec│    │DELETE doc    │  │
│  └──────────────┘    └──────────┘    └──────────┘    └──────────────┘  │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

### Quy tắc nhất quán giữa các hệ thống

| Quy tắc | Mô tả |
|---|---|
| **PostgreSQL là Source of Truth** | Mọi quyết định dựa trên trạng thái trong PostgreSQL |
| **`chunk_id` là khóa liên kết** | Giá trị `chunk_id` giống nhau trên PostgreSQL, Milvus, và Elasticsearch |
| **Soft delete đồng bộ** | Khi `is_active = FALSE` trong PostgreSQL → Milvus và ES filter ra khi search |
| **Milvus/ES có thể rebuild** | Từ dữ liệu trong PostgreSQL + file gốc trong MinIO |
| **MinIO không bao giờ mất** | File gốc là tài sản quan trọng nhất — backup ưu tiên cao |

### Thứ tự ưu tiên Backup

| Ưu tiên | Hệ thống | Lý do |
|---|---|---|
| 1 (cao nhất) | PostgreSQL | Source of Truth — metadata không thể rebuild |
| 2 | MinIO | File gốc — nguồn dữ liệu đầu vào duy nhất |
| 3 | Milvus | Có thể rebuild nhưng tốn thời gian |
| 4 | Elasticsearch | Có thể rebuild nhưng tốn thời gian |
| 5 (thấp nhất) | Redis | Ephemeral — không cần backup |

---

## 8. Chiến lược Sao lưu & Phục hồi

### Bảng tổng hợp Backup & Recovery

| Hệ thống | Phương pháp Backup | RPO | RTO | Rebuild từ source |
|---|---|---|---|---|
| **PostgreSQL** | Daily full + WAL continuous archiving | < 1 giờ | < 2 giờ | Không (source of truth) |
| **MinIO** | Daily incremental + cross-site replication | < 24 giờ | < 4 giờ | Không (file gốc duy nhất) |
| **Milvus** | Daily snapshot | Rebuild from source | < 8 giờ (rebuild) | Có — từ chunks + embedding |
| **Elasticsearch** | Daily snapshot | Rebuild from source | < 4 giờ (rebuild) | Có — từ chunks |
| **Redis** | Không backup | N/A | N/A | Retry từ PostgreSQL state |

### Kịch bản phục hồi thảm họa (Disaster Recovery)

#### Kịch bản 1: Mất Milvus

| Bước | Hành động |
|---|---|
| 1 | Khôi phục từ snapshot gần nhất (nếu có) |
| 2 | Hoặc rebuild: truy vấn tất cả chunks từ PostgreSQL |
| 3 | Nhóm chunks theo content_type |
| 4 | Gọi Embedder Service tạo lại vectors |
| 5 | Insert vào Milvus collections |
| 6 | Xác minh bằng sample search |
| **Thời gian:** | < 8 giờ |
| **Ảnh hưởng:** | Vector search tạm thời không khả dụng → fallback sang Elasticsearch |

#### Kịch bản 2: Mất Elasticsearch

| Bước | Hành động |
|---|---|
| 1 | Khôi phục từ snapshot gần nhất (nếu có) |
| 2 | Hoặc rebuild: tạo lại index mappings |
| 3 | Bulk index tất cả chunks từ PostgreSQL |
| 4 | Xác minh bằng sample search |
| **Thời gian:** | < 4 giờ |
| **Ảnh hưởng:** | Fulltext search tạm thời không khả dụng → fallback sang Milvus |

#### Kịch bản 3: Mất PostgreSQL

| Bước | Hành động |
|---|---|
| 1 | Khôi phục từ backup gần nhất (full backup) |
| 2 | Áp dụng WAL logs để point-in-time recovery |
| 3 | Xác minh tính toàn vẹn dữ liệu |
| 4 | Khởi động lại các service |
| **Thời gian:** | < 2 giờ |
| **Ảnh hưởng:** | **Toàn bộ hệ thống tạm dừng** — PostgreSQL là dependency của mọi service |

#### Kịch bản 4: Mất MinIO

| Bước | Hành động |
|---|---|
| 1 | Khôi phục từ backup incremental |
| 2 | Hoặc khôi phục từ cross-site replication |
| 3 | Xác minh file integrity |
| **Thời gian:** | < 4 giờ |
| **Ảnh hưởng:** | Không thể upload file mới hoặc retry document lỗi. Search vẫn hoạt động bình thường (dữ liệu đã index) |

#### Kịch bản 5: Mất Redis

| Bước | Hành động |
|---|---|
| 1 | Khởi động lại Redis instance |
| 2 | Workers tự động quét PostgreSQL tìm requests bị stuck |
| 3 | Re-queue các requests cần xử lý |
| **Thời gian:** | < 10 phút |
| **Ảnh hưởng:** | Tạm dừng ingestion/retrieval, tự phục hồi nhanh |

---

## 9. Vòng đời Dữ liệu

### Trạng thái Document trong hệ thống lưu trữ

```
┌─────────────────────────────────────────────────────────────────────┐
│                   DOCUMENT LIFECYCLE ACROSS STORAGE                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ACTIVE                                                             │
│  ├── PostgreSQL: is_active = TRUE, status = COMPLETED               │
│  ├── MinIO: File tồn tại                                           │
│  ├── Milvus: Chunks có is_active = TRUE → tham gia search          │
│  └── Elasticsearch: Chunks có is_active = TRUE → tham gia search   │
│                                                                      │
│  ARCHIVED                                                           │
│  ├── PostgreSQL: status = ARCHIVED                                  │
│  ├── MinIO: File vẫn tồn tại                                       │
│  ├── Milvus: Chunks có is_active = FALSE → không tham gia search   │
│  └── Elasticsearch: Chunks có is_active = FALSE                     │
│                                                                      │
│  SOFT_DELETED (trong Trash)                                         │
│  ├── PostgreSQL: is_active = FALSE, deleted_at = timestamp          │
│  ├── MinIO: File vẫn tồn tại (cho phép restore)                    │
│  ├── Milvus: Chunks có is_active = FALSE                            │
│  └── Elasticsearch: Chunks có is_active = FALSE                     │
│                                                                      │
│  PURGED (sau retention period — 30 ngày)                            │
│  ├── PostgreSQL: Record bị XÓA vĩnh viễn                           │
│  ├── MinIO: File bị XÓA vĩnh viễn                                  │
│  ├── Milvus: Vectors bị XÓA vĩnh viễn                              │
│  └── Elasticsearch: Documents bị XÓA vĩnh viễn                     │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Chính sách Retention

| Loại dữ liệu | Retention | Chính sách |
|---|---|---|
| Active documents | Không giới hạn | Lưu trữ cho đến khi user xóa hoặc archive |
| Soft-deleted documents (Trash) | 30 ngày (configurable) | Auto purge sau retention period. Admin có thể force purge sớm hơn |
| Query logs & metadata | 90 ngày (configurable) | Phục vụ audit trail và future evaluation module. Auto rotate |
| Ingestion pipeline logs | 30 ngày | Structured logs phục vụ debugging. Auto rotate |
| User activity audit logs | 365 ngày (configurable) | Compliance requirement. Immutable — không cho phép xóa hay sửa |

### Quy trình Auto Purge

```
Cron job chạy hàng ngày (00:00 UTC)
     │
     ▼
Truy vấn: SELECT * FROM uploaded_documents
          WHERE status = 'SOFT_DELETED'
          AND deleted_at < NOW() - INTERVAL '30 days'
     │
     ▼
Với mỗi document cần purge:
     │
     ├── 1. Xóa vectors từ Milvus (theo document_id)
     ├── 2. Xóa documents từ Elasticsearch (theo document_id)
     ├── 3. Xóa file từ MinIO (theo minio_path)
     ├── 4. Xóa chunks từ PostgreSQL (theo document_id)
     ├── 5. Xóa document record từ PostgreSQL
     └── 6. Ghi audit log: action = PURGE
```

---

## 10. Giám sát & Cảnh báo

### Metrics theo hệ thống

#### MinIO

| Metric | Mô tả | Cảnh báo |
|---|---|---|
| `minio_storage_used_bytes` | Dung lượng đã sử dụng | Warning ở 80% quota |
| `minio_upload_latency_ms` | Thời gian upload | Alert nếu P95 > 5s |
| `minio_health_status` | Trạng thái health | Alert nếu unhealthy |

#### PostgreSQL

| Metric | Mô tả | Cảnh báo |
|---|---|---|
| `pg_connections_active` | Số connection đang hoạt động | Alert nếu > 180/200 |
| `pg_replication_lag_bytes` | Độ trễ replication | Alert nếu > 100 MB |
| `pg_database_size_bytes` | Kích thước database | Warning ở 80% disk |
| `pg_deadlocks_total` | Số deadlock | Alert nếu > 0 |

#### Milvus

| Metric | Mô tả | Cảnh báo |
|---|---|---|
| `milvus_collection_row_count` | Số vector trong collection | Thông tin |
| `milvus_search_latency_ms` | Thời gian tìm kiếm | Alert nếu P95 > 3s |
| `milvus_index_build_time_ms` | Thời gian build index | Thông tin |
| `milvus_health_status` | Trạng thái health | Alert nếu unhealthy |

#### Elasticsearch

| Metric | Mô tả | Cảnh báo |
|---|---|---|
| `es_cluster_health` | Trạng thái cluster | Alert nếu red |
| `es_search_latency_ms` | Thời gian tìm kiếm | Alert nếu P95 > 3s |
| `es_index_doc_count` | Số document trong index | Thông tin |
| `es_disk_usage_percent` | Sử dụng disk | Warning ở 80% |

#### Redis

| Metric | Mô tả | Cảnh báo |
|---|---|---|
| `redis_memory_used_bytes` | Bộ nhớ đã dùng | Alert nếu > 3.5 GB / 4 GB |
| `redis_queue_length` | Số message trong queue | Alert nếu > 100 |
| `redis_connected_clients` | Số client kết nối | Thông tin |
| `redis_health_status` | Trạng thái health | Alert nếu unhealthy |

### Health Check Endpoints

Mỗi hệ thống lưu trữ được kiểm tra sức khỏe thông qua API service:

```
GET /health/storage

Response:
{
  "minio": { "status": "healthy", "latency_ms": 12 },
  "postgresql": { "status": "healthy", "latency_ms": 3 },
  "milvus": { "status": "healthy", "latency_ms": 8 },
  "elasticsearch": { "status": "healthy", "latency_ms": 5 },
  "redis": { "status": "healthy", "latency_ms": 1 }
}
```

Kubernetes liveness/readiness probes sử dụng endpoint này để xác định trạng thái service.
