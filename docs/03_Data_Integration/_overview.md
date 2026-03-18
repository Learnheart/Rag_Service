# 03 — Data Integration

[CẬP NHẬT: 15/03/2026]

---

## Mục đích

Thư mục này chứa toàn bộ tài liệu về tích hợp dữ liệu và pipeline xử lý của dự án **RAG Service QuickWin**, bao gồm:

- **Data Models:** Schema PostgreSQL, Milvus collections, Elasticsearch indices — mô tả chi tiết cấu trúc dữ liệu.
- **Ingestion Pipeline:** Luồng xử lý dữ liệu đầu vào: Document → Parser → Content Segmenter → Chunker → Embedder → Indexer.
- **Retrieval Pipeline:** Luồng truy vấn: Query → Embedding → Hybrid Search → RRF Fusion → Reranker → LLM Generation.
- **Content Segmentation:** Module nhận diện và tách mixed content (TEXT, TABLE, CODE, IMAGE_TEXT, MIXED).
- **Storage Architecture:** MinIO (file gốc), PostgreSQL (metadata), Milvus (vectors), Elasticsearch (fulltext index).
- **Multi-Model Embedding:** Chiến lược sử dụng model embedding khác nhau theo content type.

## Pipeline Flow

```
[Ingestion]
Document → Parser → Content Segmenter → Chunker → Embedder → Indexer
                          ↓
                   Detect: TEXT | TABLE | CODE | IMAGE_TEXT | MIXED

[Retrieval]
Query → Embed → Vector Search (Milvus) ──┐
              → Fulltext Search (ES) ─────┤→ RRF Fusion → Reranker → LLM → Answer
```

## Tài liệu gốc tham chiếu

- `architecture.md` — Section 3 (Core Components), Section 6 (Storage), Section 7 (Data Models), Section 8-9 (Pipeline Flow)
- `00-project-brief-v2.md` — Section 7 (Content Segmentation), Section 10 (AI/ML)

## Trạng thái

| Tài liệu | Trạng thái |
|-----------|------------|
| Data Models & Schema | [x] Hoàn thành (`01_data_models.md`) |
| Ingestion Pipeline Design | [x] Hoàn thành (`02_ingestion_pipeline.md`) |
| Retrieval Pipeline Design | [x] Hoàn thành (`03_retrieval_pipeline.md`) |
| Content Segmentation Spec | [x] Hoàn thành (`04_content_segmentation.md`) |
| Storage Architecture | [x] Hoàn thành (`05_storage_architecture.md`) |
| Embedding Strategy | [x] Hoàn thành (`06_embedding_strategy.md`) |
