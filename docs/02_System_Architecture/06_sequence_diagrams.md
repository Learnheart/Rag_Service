# Sequence Diagrams — RAG Service QuickWin

[CẬP NHẬT: 17/03/2026]

> Tài liệu mô tả chi tiết luồng tương tác giữa các thành phần hệ thống thông qua sequence diagrams (Mermaid). Đi từ tổng thể đến chi tiết từng module.

---

## Mục lục

1. [Tổng quan luồng hệ thống](#1-tổng-quan-luồng-hệ-thống)
2. [Luồng Upload Document](#2-luồng-upload-document)
3. [Luồng Ingestion Pipeline](#3-luồng-ingestion-pipeline)
4. [Luồng Query đồng bộ (Sync)](#4-luồng-query-đồng-bộ-sync)
5. [Luồng Query bất đồng bộ (Async)](#5-luồng-query-bất-đồng-bộ-async)
6. [Luồng Hybrid Search chi tiết](#6-luồng-hybrid-search-chi-tiết)
7. [Luồng Error Handling & Retry (Ingestion)](#7-luồng-error-handling--retry-ingestion)
8. [Luồng Graceful Degradation (Retrieval)](#8-luồng-graceful-degradation-retrieval)
9. [Luồng Soft Delete & Restore](#9-luồng-soft-delete--restore)
10. [Luồng Permission Check (2-Layer)](#10-luồng-permission-check-2-layer)

---

## 1. Tổng quan luồng hệ thống

Diagram tổng thể thể hiện 2 luồng chính: **Ingestion** (upload → xử lý → index) và **Retrieval** (query → search → trả lời).

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as User Interface
    participant GW as API Gateway
    participant IQ as Ingestion Queue<br/>(Redis)
    participant RQ as Retrieval Queue<br/>(Redis)
    participant IW as Ingestion Worker<br/>(Celery)
    participant RW as Retrieval Worker<br/>(Celery)
    participant PG as PostgreSQL
    participant MinIO as MinIO
    participant MV as Milvus
    participant ES as Elasticsearch
    participant AIEP as AIEP<br/>(AI Endpoint Platform)

    Note over User, AIEP: ═══ LUỒNG INGESTION ═══

    User ->> UI: Upload document(s)
    UI ->> GW: POST /knowledge-bases/{kb_id}/documents/upload
    GW ->> PG: Validate KB, check conflict
    GW ->> MinIO: Store file gốc
    GW ->> PG: Save document metadata (status=PENDING)
    GW ->> IQ: Push ingestion message
    GW -->> UI: 202 Accepted (request_id)
    UI -->> User: Hiển thị trạng thái PROCESSING

    IQ ->> IW: Consume message
    IW ->> MinIO: Đọc file gốc
    IW ->> IW: Parser → Segmenter → Chunker
    IW ->> AIEP: Embedding (multi-model)
    AIEP -->> IW: Vectors (3072 dim)
    IW ->> MV: Index vectors (dual-write)
    IW ->> ES: Index fulltext (dual-write)
    IW ->> PG: Update status=COMPLETED

    Note over User, AIEP: ═══ LUỒNG RETRIEVAL ═══

    User ->> UI: Gửi câu hỏi
    UI ->> GW: POST /knowledge-bases/{kb_id}/query
    GW ->> PG: Check KB permission
    GW ->> RQ: Push retrieval message
    RQ ->> RW: Consume message

    RW ->> AIEP: Query embedding (3 models song song)
    AIEP -->> RW: Query vectors

    par Tìm kiếm song song
        RW ->> MV: Vector search (3 collections)
    and
        RW ->> ES: Fulltext search (3 indices)
    end
    MV -->> RW: Vector results
    ES -->> RW: Fulltext results

    RW ->> RW: RRF Fusion + Merge + Dedup
    RW ->> AIEP: Reranking (BGE Reranker v2 M3)
    AIEP -->> RW: Reranked results
    RW ->> AIEP: LLM Generation (GPT-4)
    AIEP -->> RW: Generated answer

    RW ->> PG: Log query metadata
    RW -->> GW: Response (answer + sources)
    GW -->> UI: JSON response
    UI -->> User: Hiển thị câu trả lời + nguồn tham chiếu
```

---

## 2. Luồng Upload Document

Chi tiết luồng upload file bao gồm xử lý conflict (SKIP / RENAME / REPLACE).

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant GW as Upload Middleware
    participant PG as PostgreSQL
    participant MinIO as MinIO
    participant IQ as Ingestion Queue

    User ->> GW: POST /documents/upload<br/>(multipart/form-data)

    Note over GW: Bước 1: Validation
    GW ->> GW: Validate file type, size ≤ 200MB

    alt Validation thất bại
        GW -->> User: 400 Bad Request<br/>(error_code, suggestion)
    end

    Note over GW: Bước 2: Generate ID
    GW ->> GW: doc_id = hash(kb_id + ":" + filename)

    Note over GW: Bước 3: Check conflict
    GW ->> PG: SELECT * FROM uploaded_documents<br/>WHERE id = doc_id

    alt Document KHÔNG tồn tại → CREATE
        GW ->> MinIO: PUT object<br/>rag-storage/{kb_id}/documents/{doc_id}.{ext}
        GW ->> PG: INSERT uploaded_documents<br/>(status=PENDING)
        GW ->> IQ: Push message {request_id, document_ids, kb_id, pipeline_config}
        GW -->> User: 202 Accepted<br/>{uploaded: [{id, filename, status: "PROCESSING"}]}

    else Document tồn tại + is_active = TRUE → CONFLICT
        GW -->> User: 409 Conflict<br/>{conflicts: [{id, filename, options: [SKIP, RENAME, REPLACE]}]}

        alt User chọn SKIP
            User ->> GW: POST /documents/upload/resolve<br/>{action: "skip", doc_id}
            GW -->> User: 200 OK (giữ nguyên file cũ)

        else User chọn RENAME
            User ->> GW: POST /documents/upload/resolve<br/>{action: "rename", new_filename}
            GW ->> GW: new_doc_id = hash(kb_id + ":" + new_filename)
            GW ->> MinIO: PUT object (new path)
            GW ->> PG: INSERT uploaded_documents (new_doc_id)
            GW ->> IQ: Push message
            GW -->> User: 202 Accepted

        else User chọn REPLACE
            User ->> GW: POST /documents/upload/resolve<br/>{action: "replace", doc_id}
            GW ->> PG: Đánh dấu chunks cũ is_active=FALSE
            GW ->> MinIO: Overwrite file
            GW ->> PG: UPDATE uploaded_documents<br/>(reset status=PENDING)
            GW ->> IQ: Push message (re-process)
            GW -->> User: 202 Accepted
        end

    else Document tồn tại + is_active = FALSE → REACTIVATE
        GW ->> MinIO: Overwrite file với content mới
        GW ->> PG: UPDATE is_active=TRUE,<br/>status=PENDING, clear deleted_at
        GW ->> IQ: Push message
        GW -->> User: 202 Accepted
    end
```

---

## 3. Luồng Ingestion Pipeline

Chi tiết xử lý tuần tự 5 bước trong Ingestion Worker: Parser → Content Segmenter → Chunker → Embedder → Indexer.

```mermaid
sequenceDiagram
    autonumber
    participant IQ as Ingestion Queue
    participant IW as Ingestion Worker
    participant PG as PostgreSQL
    participant MinIO as MinIO
    participant Parser as Parser Service
    participant Seg as Content Segmenter
    participant Chunk as Chunker Service
    participant Embed as Embedder Service
    participant Index as Indexer Service
    participant AIEP as AIEP
    participant MV as Milvus
    participant ES as Elasticsearch

    IQ ->> IW: Consume message<br/>{request_id, document_ids, kb_id, pipeline_config}

    loop Cho mỗi document_id trong request
        IW ->> PG: UPDATE status=PROCESSING

        Note over IW, Parser: ══ Bước 1: Parser ══
        IW ->> MinIO: GET object<br/>rag-storage/{kb_id}/documents/{doc_id}.{ext}
        MinIO -->> IW: File content (binary)
        IW ->> Parser: Parse file theo loại<br/>(PDF→pypdf, DOCX→unstructured,<br/>XLSX→pandas, IMG→VLM, ...)
        Parser -->> IW: Extracted text/content

        Note over IW, Seg: ══ Bước 2: Content Segmenter ══
        IW ->> Seg: Phân tích content
        Note over Seg: Phase 1: Rule-based detection<br/>(HTML tags, PDF layout, font patterns)
        opt Nếu ambiguous
            Note over Seg: Phase 2: ML classifier
        end
        Seg -->> IW: Segments[]<br/>({content, content_type, source_location,<br/>context_before, context_after})

        Note over IW, Chunk: ══ Bước 3: Chunker ══
        IW ->> Chunk: Chunk theo content_type

        Note over Chunk: TEXT → recursive_semantic<br/>(512 tokens, overlap 50)<br/>TABLE → row_group<br/>(20 rows/chunk, overlap 2)<br/>CODE → ast_semantic<br/>(function-level, max 1000 tokens)<br/>MIXED → adaptive

        Chunk -->> IW: Chunks[]

        Note over IW, Embed: ══ Bước 4: Embedder ══
        IW ->> Embed: Embedding request (chunks, pipeline_config)

        par Embedding theo content_type
            Embed ->> AIEP: TEXT chunks → jinaai-v3
        and
            Embed ->> AIEP: TABLE chunks → embed-multilingual-v3.0<br/>(prefix: "Represent this table...")
        and
            Embed ->> AIEP: CODE chunks → voyage_code
        end

        AIEP -->> Embed: Vectors (3072 dim, batch 100)
        Embed -->> IW: Embedded chunks[]

        Note over IW, Index: ══ Bước 5: Indexer (Dual-Write) ══
        IW ->> Index: Index request (chunks + vectors)

        par Dual-write
            Index ->> MV: Upsert vectors<br/>kb_text / kb_table / kb_code
        and
            Index ->> ES: Index documents<br/>kb_text_keyword / kb_table_keyword / kb_code_keyword
        end

        MV -->> Index: ACK
        ES -->> Index: ACK
        Index -->> IW: Indexing complete

        IW ->> PG: INSERT chunks metadata
        IW ->> PG: UPDATE document status=COMPLETED
    end
```

---

## 4. Luồng Query đồng bộ (Sync)

Chi tiết luồng xử lý query từ user gửi đến khi nhận câu trả lời (đồng bộ — API chờ kết quả rồi trả về).

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant GW as API Gateway
    participant PG as PostgreSQL
    participant RQ as Retrieval Queue
    participant RW as Retrieval Worker
    participant QP as Query Processor
    participant Embed as Embedder Service
    participant Search as Searcher Service
    participant Rerank as Reranker Service
    participant LLM as LLM Service
    participant AIEP as AIEP
    participant MV as Milvus
    participant ES as Elasticsearch

    User ->> GW: POST /knowledge-bases/{kb_id}/query<br/>{query, pipeline_config}

    Note over GW: Auth + Rate limit check
    GW ->> PG: Check KB permission<br/>(visibility: public/private/custom)

    alt Không có quyền
        GW -->> User: 403 Forbidden
    end

    GW ->> PG: Create pipeline_run (status=PENDING)
    GW ->> RQ: Push retrieval message<br/>{job_id, query, kb_id, pipeline_config, user_context}

    RQ ->> RW: Consume message

    Note over RW, QP: ══ Bước 1: Query Processing (optional) ══
    opt query_expansion hoặc query_rewrite enabled
        RW ->> QP: Process query
        QP ->> AIEP: LLM call (GPT-4o-mini)<br/>expansion/rewrite
        AIEP -->> QP: Processed query
        QP -->> RW: Enhanced query
    end

    Note over RW, Embed: ══ Bước 2: Query Embedding ══
    RW ->> Embed: Embed query (parallel 3 models)
    par 3 models song song
        Embed ->> AIEP: jinaai-v3 → text_vector
    and
        Embed ->> AIEP: embed-multilingual-v3.0 → table_vector<br/>(prefix: "Represent this query for table retrieval: ")
    and
        Embed ->> AIEP: voyage_code → code_vector
    end
    AIEP -->> Embed: 3 query vectors
    Embed -->> RW: {text_vector, table_vector, code_vector}

    Note over RW, Search: ══ Bước 3: Hybrid Search ══
    RW ->> Search: Search request

    par Vector Search + Fulltext Search song song
        Note over Search, MV: Vector Search (Milvus)
        par 3 collections song song
            Search ->> MV: Search kb_text (text_vector, top_k=20)
        and
            Search ->> MV: Search kb_table (table_vector, top_k=20)
        and
            Search ->> MV: Search kb_code (code_vector, top_k=20)
        end
    and
        Note over Search, ES: Fulltext Search (Elasticsearch)
        par 3 indices song song
            Search ->> ES: Search kb_text_keyword (top_k=20)
        and
            Search ->> ES: Search kb_table_keyword (top_k=20)
        and
            Search ->> ES: Search kb_code_keyword (top_k=20)
        end
    end

    MV -->> Search: Vector results (≤60 chunks)
    ES -->> Search: Fulltext results (≤60 chunks)

    Note over Search: RRF Fusion: score(d) = Σ(1/(k+rank_i))*weight_i<br/>k=60, vector_weight=0.6, text_weight=0.4
    Note over Search: Merge (interleave) + Min-Max normalize<br/>+ Dedup (content_hash, threshold 0.95)<br/>→ max 100 results

    Search -->> RW: Merged results

    Note over RW, Rerank: ══ Bước 4: Reranking (optional) ══
    opt reranking.enabled = true
        RW ->> Rerank: Rerank request
        Rerank ->> AIEP: BGE Reranker v2 M3<br/>(batch_size=32)
        AIEP -->> Rerank: Reranked scores
        Note over Rerank: Filter: score ≥ 0.3<br/>Return top_k = 10
        Rerank -->> RW: Top 10 reranked chunks
    end

    Note over RW, LLM: ══ Bước 5: LLM Generation ══
    RW ->> LLM: Generate answer<br/>(context chunks + query)
    LLM ->> AIEP: GPT-4 (temp=0.7, timeout=30s)
    AIEP -->> LLM: Generated answer
    LLM -->> RW: Answer + source citations

    RW ->> PG: Log query metadata<br/>(latency, scores, correlation_id)
    RW ->> PG: Update pipeline_run (status=COMPLETED)

    RW -->> GW: Response
    GW -->> User: 200 OK<br/>{answer, sources[], metadata{latency_ms}}
```

---

## 5. Luồng Query bất đồng bộ (Async)

Luồng async: API trả về `job_id` ngay lập tức, user poll kết quả sau.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant GW as API Gateway
    participant PG as PostgreSQL
    participant RQ as Retrieval Queue
    participant RW as Retrieval Worker
    participant AIEP as AIEP
    participant MV as Milvus
    participant ES as Elasticsearch

    User ->> GW: POST /knowledge-bases/{kb_id}/query/async<br/>{query, pipeline_config}

    GW ->> PG: Check KB permission
    GW ->> PG: Create pipeline_run<br/>(job_id, status=PENDING)
    GW ->> RQ: Push retrieval message
    GW -->> User: 202 Accepted<br/>{job_id: "job_001", status: "PENDING"}

    Note over User: User poll kết quả

    loop Poll cho đến khi hoàn tất
        User ->> GW: GET /jobs/{job_id}
        GW ->> PG: SELECT status, result FROM pipeline_runs

        alt status = PENDING hoặc PROCESSING
            GW -->> User: 200 OK<br/>{job_id, status: "PROCESSING", result: null}
        else status = COMPLETED
            GW -->> User: 200 OK<br/>{job_id, status: "COMPLETED", result: {answer, sources, metadata}}
        else status = FAILED
            GW -->> User: 200 OK<br/>{job_id, status: "FAILED", error: {error_code, message}}
        end
    end

    Note over RQ, AIEP: (Xử lý ngầm — giống luồng Sync)

    RQ ->> RW: Consume message
    RW ->> PG: UPDATE status=PROCESSING

    RW ->> AIEP: Query Processor → Embedder
    par Hybrid Search
        RW ->> MV: Vector search
    and
        RW ->> ES: Fulltext search
    end
    RW ->> RW: RRF Fusion + Merge
    RW ->> AIEP: Reranker + LLM Generation

    RW ->> PG: UPDATE status=COMPLETED,<br/>result={answer, sources, metadata}
```

---

## 6. Luồng Hybrid Search chi tiết

Chi tiết bên trong Searcher Service: tìm kiếm song song trên Milvus + Elasticsearch, RRF Fusion, merge và dedup.

```mermaid
sequenceDiagram
    autonumber
    participant RW as Retrieval Worker
    participant Search as Searcher Service
    participant MV as Milvus
    participant ES as Elasticsearch

    RW ->> Search: search(query_vectors, config, user_context)

    Note over Search: ═══ PHASE 1: PARALLEL SEARCH ═══

    par Vector Search — Milvus (3 collections)
        Search ->> MV: search(kb_text,<br/>text_vector, top_k=20,<br/>filter: is_active=TRUE<br/>AND kb_id={kb_id})
    and
        Search ->> MV: search(kb_table,<br/>table_vector, top_k=20,<br/>filter: is_active=TRUE<br/>AND kb_id={kb_id})
    and
        Search ->> MV: search(kb_code,<br/>code_vector, top_k=20,<br/>filter: is_active=TRUE<br/>AND kb_id={kb_id})
    and Fulltext Search — Elasticsearch (3 indices)
        Search ->> ES: search(kb_text_keyword,<br/>query_text, top_k=20,<br/>analyzer: vietnamese,<br/>boost title: 1.5x)
    and
        Search ->> ES: search(kb_table_keyword,<br/>query_text, top_k=20,<br/>analyzer: standard)
    and
        Search ->> ES: search(kb_code_keyword,<br/>query_text, top_k=20,<br/>analyzer: standard)
    end

    MV -->> Search: vector_results (≤60 chunks)
    ES -->> Search: text_results (≤60 chunks)

    Note over Search: ═══ PHASE 2: RRF FUSION ═══

    Note over Search: Cho mỗi chunk d xuất hiện trong bất kỳ result set nào:<br/><br/>score(d) = Σ (1 / (k + rank_i)) × weight_i<br/><br/>Trong đó:<br/>• k = 60 (hằng số RRF)<br/>• rank_i = vị trí trong result set i<br/>• weight_vector = 0.6<br/>• weight_text = 0.4

    Note over Search: ═══ PHASE 3: MERGE & DEDUP ═══

    Note over Search: 1. Interleave: xen kẽ kết quả từ các collection<br/>(text → table → code → text → ...)<br/><br/>2. Score normalization: min-max normalize<br/>score_norm = (score - min) / (max - min)<br/><br/>3. Deduplication: content_hash similarity<br/>threshold = 0.95 → loại chunk trùng lặp<br/><br/>4. Cắt tại max_results = 100

    Search -->> RW: merged_results[]<br/>(chunk_id, content, score,<br/>document_id, source_type)
```

---

## 7. Luồng Error Handling & Retry (Ingestion)

Chi tiết xử lý lỗi trong Ingestion Pipeline: retry với exponential backoff, partial failure, DLQ.

```mermaid
sequenceDiagram
    autonumber
    participant IW as Ingestion Worker
    participant Step as Processing Step<br/>(Parser/Segmenter/<br/>Chunker/Embedder/Indexer)
    participant CB as Circuit Breaker
    participant PG as PostgreSQL
    participant DLQ as Dead Letter Queue

    IW ->> Step: Gọi processing step

    alt Thành công
        Step -->> IW: Result OK
        IW ->> PG: Tiếp tục step tiếp theo

    else Thất bại (lần 1)
        Step -->> IW: Error
        Note over IW: Retry lần 1<br/>Backoff: 2 giây
        IW ->> IW: wait(2s)
        IW ->> Step: Retry

        alt Vẫn thất bại (lần 2)
            Step -->> IW: Error
            Note over IW: Retry lần 2<br/>Backoff: 4 giây
            IW ->> IW: wait(4s)
            IW ->> Step: Retry

            alt Vẫn thất bại (lần 3)
                Step -->> IW: Error
                Note over IW: Retry lần 3 (cuối cùng)<br/>Backoff: 8 giây
                IW ->> IW: wait(8s)
                IW ->> Step: Retry

                alt Thất bại hoàn toàn
                    Step -->> IW: Error

                    Note over IW: Kiểm tra Circuit Breaker
                    IW ->> CB: Report failure
                    CB ->> CB: failures++ (5 failures/30s → OPEN)

                    alt Circuit Breaker OPEN
                        Note over CB: Chặn request 60 giây<br/>→ HALF-OPEN → test 1 request<br/>→ OK thì CLOSE / fail thì OPEN lại
                    end

                    IW ->> PG: UPDATE document<br/>status=FAILED,<br/>error={step, error_type, timestamp}

                    Note over IW: Check retry count tổng
                    alt Retry tổng > 3 lần (bao gồm manual retry)
                        IW ->> DLQ: Push document vào DLQ
                        IW ->> PG: UPDATE status=DLQ_ITEM
                        Note over DLQ: Admin review trên Dashboard<br/>→ Retry hoặc Dismiss
                    else
                        Note over IW: Chờ User manual retry<br/>POST /documents/{doc_id}/retry<br/>{from_step: "embed"}
                    end
                end
            end
        end
    end

    Note over IW, PG: ═══ PARTIAL FAILURE ═══

    rect rgb(255, 250, 230)
        Note over IW: Ví dụ: 100 chunks, 95 thành công, 5 thất bại
        IW ->> PG: UPDATE document<br/>status=PARTIAL_FAILED,<br/>failed_chunks=[chunk_96..chunk_100]
        Note over IW: User có thể retry chỉ 5 chunks lỗi<br/>POST /documents/{doc_id}/retry<br/>→ Worker chỉ xử lý lại chunks bị lỗi<br/>→ Không cần chạy lại toàn bộ document
    end
```

---

## 8. Luồng Graceful Degradation (Retrieval)

Chi tiết xử lý fallback khi các dependency bị lỗi trong Retrieval Pipeline.

```mermaid
sequenceDiagram
    autonumber
    participant RW as Retrieval Worker
    participant Search as Searcher Service
    participant MV as Milvus
    participant ES as Elasticsearch
    participant Rerank as Reranker
    participant LLM as LLM Service
    participant AIEP as AIEP

    RW ->> Search: Hybrid search request

    Note over Search, ES: ═══ SCENARIO 1: Elasticsearch down ═══

    par
        Search ->> MV: Vector search (3 collections)
    and
        Search -x ES: Fulltext search → TIMEOUT/ERROR
    end

    MV -->> Search: Vector results
    Note over Search: Fallback: Vector-only mode<br/>Bỏ qua fulltext, không RRF fusion<br/>Dùng vector scores trực tiếp
    Search -->> RW: Results (vector-only)

    Note over Search, MV: ═══ SCENARIO 2: Milvus down ═══

    par
        Search -x MV: Vector search → TIMEOUT/ERROR
    and
        Search ->> ES: Fulltext search (3 indices)
    end

    ES -->> Search: Fulltext results
    Note over Search: Fallback: Fulltext-only mode<br/>Bỏ qua vector search<br/>Dùng BM25 scores trực tiếp
    Search -->> RW: Results (fulltext-only)

    Note over Search, ES: ═══ SCENARIO 3: Cả Milvus + ES down ═══

    par
        Search -x MV: Vector search → ERROR
    and
        Search -x ES: Fulltext search → ERROR
    end

    Search -->> RW: Error 503<br/>{error_code: "SEARCH_UNAVAILABLE"}
    RW -->> RW: Return structured error

    Note over RW, AIEP: ═══ SCENARIO 4: Reranker down ═══

    RW ->> Search: Search (thành công)
    Search -->> RW: Search results
    RW -x Rerank: Rerank request → ERROR
    Note over RW: Fallback: Skip reranking<br/>Dùng search results trực tiếp<br/>(đã có RRF fusion scores)
    RW ->> LLM: Generate answer (dùng search results)
    LLM ->> AIEP: GPT-4
    AIEP -->> LLM: Answer
    LLM -->> RW: Response (không có reranker_score)

    Note over RW, AIEP: ═══ SCENARIO 5: LLM down ═══

    RW ->> Search: Search (thành công)
    Search -->> RW: Search results
    RW ->> Rerank: Rerank (thành công)
    Rerank -->> RW: Reranked results
    RW -x LLM: Generate answer → TIMEOUT (30s)
    Note over RW: Fallback: Trả search results<br/>không có generated answer<br/>User vẫn thấy relevant chunks
    RW -->> RW: Response {answer: null,<br/>sources: [...reranked chunks],<br/>metadata: {llm_status: "unavailable"}}

    Note over RW, AIEP: ═══ SCENARIO 6: Query Processor error ═══

    RW -x RW: Query expansion/rewrite → ERROR
    Note over RW: Fallback: Dùng query gốc<br/>Bỏ qua expansion/rewrite
    RW ->> RW: Tiếp tục pipeline với original query
```

---

## 9. Luồng Soft Delete & Restore

Chi tiết luồng xóa mềm document, restore từ Trash, và auto-purge sau retention period.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant GW as API Gateway
    participant PG as PostgreSQL
    participant MV as Milvus
    participant ES as Elasticsearch
    participant MinIO as MinIO

    Note over User, MinIO: ═══ SOFT DELETE ═══

    User ->> GW: DELETE /documents/{doc_id}
    GW ->> PG: UPDATE uploaded_documents<br/>SET is_active=FALSE, deleted_at=NOW()
    GW ->> PG: UPDATE chunks<br/>SET is_active=FALSE<br/>WHERE document_id={doc_id}

    Note over GW: KHÔNG xóa khỏi Milvus/ES/MinIO<br/>Chunks bị loại khỏi search results<br/>nhờ filter is_active=TRUE

    GW -->> User: 200 OK

    Note over User, MinIO: ═══ RESTORE TỪ TRASH ═══

    User ->> GW: GET /knowledge-bases/{kb_id}/trash
    GW ->> PG: SELECT * FROM uploaded_documents<br/>WHERE kb_id={kb_id} AND is_active=FALSE
    GW -->> User: Danh sách documents trong Trash

    User ->> GW: POST /knowledge-bases/{kb_id}/trash/restore<br/>{document_ids: ["doc_001", "doc_002"]}

    loop Cho mỗi document
        GW ->> PG: UPDATE uploaded_documents<br/>SET is_active=TRUE, deleted_at=NULL
        GW ->> PG: UPDATE chunks<br/>SET is_active=TRUE<br/>WHERE document_id={doc_id}
    end

    Note over GW: Không cần upload lại file (vẫn còn trên MinIO)<br/>Không cần re-index (vectors/fulltext vẫn còn)<br/>Chunks tham gia search results trở lại

    GW -->> User: 200 OK<br/>{restored: ["doc_001", "doc_002"]}

    Note over User, MinIO: ═══ AUTO PURGE (Background Job) ═══

    Note over PG: Scheduled job chạy định kỳ<br/>Tìm documents có deleted_at < NOW() - 30 ngày

    PG ->> PG: SELECT * FROM uploaded_documents<br/>WHERE is_active=FALSE<br/>AND deleted_at < NOW() - INTERVAL '30 days'

    loop Cho mỗi expired document
        PG ->> MV: DELETE vectors<br/>WHERE document_id={doc_id}
        PG ->> ES: DELETE documents<br/>WHERE document_id={doc_id}
        PG ->> MinIO: DELETE object<br/>rag-storage/{kb_id}/documents/{doc_id}.{ext}
        PG ->> PG: DELETE FROM chunks<br/>WHERE document_id={doc_id}
        PG ->> PG: DELETE FROM uploaded_documents<br/>WHERE id={doc_id}
    end

    Note over PG: Xóa vĩnh viễn — không thể phục hồi<br/>Retention period: 30 ngày (Admin configurable)
```

---

## 10. Luồng Permission Check (2-Layer)

Chi tiết kiểm tra quyền truy cập 2 lớp: KB-level (API) và Document-level (Search).

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant GW as API Gateway
    participant PG as PostgreSQL
    participant Search as Searcher Service
    participant MV as Milvus
    participant ES as Elasticsearch

    User ->> GW: POST /knowledge-bases/{kb_id}/query<br/>{query: "..."}

    Note over GW, PG: ═══ LAYER 1: KB Permission Check (API Level) ═══

    GW ->> PG: SELECT visibility, owner_id<br/>FROM knowledge_bases WHERE id={kb_id}

    alt visibility = "public"
        Note over GW: Mọi user authenticated → OK
        GW ->> GW: ✓ Pass

    else visibility = "private"
        GW ->> PG: Check owner_id = current_user?
        alt Đúng owner
            GW ->> GW: ✓ Pass
        else Không phải owner
            GW -->> User: 403 Forbidden<br/>{error_code: "KB_ACCESS_DENIED"}
        end

    else visibility = "custom"
        GW ->> PG: SELECT * FROM kb_access<br/>WHERE kb_id={kb_id}<br/>AND (target_id=user_id<br/>OR target_id IN user_groups)
        alt Có record trong kb_access
            GW ->> GW: ✓ Pass
        else Không có quyền
            GW -->> User: 403 Forbidden<br/>{error_code: "KB_ACCESS_DENIED"}
        end
    end

    Note over GW: Layer 1 passed → tiếp tục pipeline

    GW ->> Search: Forward query đến Retrieval Pipeline
    Note over Search: ... (embedding, search processing) ...

    Note over Search, ES: ═══ LAYER 2: Document Permission Filter (Search Level) ═══

    par Vector Search + Fulltext Search
        Search ->> MV: search(collection,<br/>filter: is_active=TRUE<br/>AND kb_id={kb_id})
    and
        Search ->> ES: search(index,<br/>filter: is_active=TRUE<br/>AND kb_id={kb_id})
    end

    MV -->> Search: Raw results
    ES -->> Search: Raw results

    Note over Search: Post-filter mỗi document:<br/><br/>MUST: is_active = TRUE<br/><br/>AND (at least one):<br/>• permission_type = "public" → OK<br/>• permission_type = "private"<br/>  AND owner_id = current_user → OK<br/>• permission_type = "custom"<br/>  AND user ∈ allowed_users/groups → OK

    Note over Search: Loại bỏ documents user không có quyền<br/>trước khi merge & rank

    Search -->> GW: Filtered results<br/>(chỉ chứa documents user được phép xem)
    GW -->> User: Response (answer + authorized sources only)
```

---

## Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_high_level_architecture.md](01_high_level_architecture.md) | Kiến trúc tổng quan |
| [02_component_design.md](02_component_design.md) | Thiết kế thành phần chi tiết |
| [03_api_design.md](03_api_design.md) | Đặc tả API endpoints |
| [04_pipeline_design.md](04_pipeline_design.md) | Thiết kế pipeline Ingestion + Retrieval |
| [05_deployment_architecture.md](05_deployment_architecture.md) | Kiến trúc triển khai |
