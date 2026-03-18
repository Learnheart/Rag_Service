"""Pydantic schemas cho Pipeline Configuration APIs."""

from pydantic import BaseModel


# --- Ingestion Config ---

class ChunkingConfig(BaseModel):
    strategy: str = "recursive_semantic"  # recursive_semantic / row_group / ast_semantic / adaptive
    chunk_size: int = 512
    overlap: int = 50
    table_rows_per_chunk: int = 20
    table_overlap_rows: int = 2


class EmbeddingConfig(BaseModel):
    text_model: str = "jinaai-v3"
    table_model: str = "embed-multilingual-v3.0"
    code_model: str = "voyage_code"
    batch_size: int = 32


class IngestionConfigUpdate(BaseModel):
    chunking: ChunkingConfig | None = None
    embedding: EmbeddingConfig | None = None


class IngestionConfigResponse(BaseModel):
    kb_id: str
    pipeline_id: str | None = None
    chunking: ChunkingConfig
    embedding: EmbeddingConfig
    updated_at: str | None = None


# --- Retrieval Config ---

class SearchConfig(BaseModel):
    vector_weight: float = 0.6
    text_weight: float = 0.4
    top_k: int = 20
    rrf_k: int = 60
    score_threshold: float = 0.0


class RerankConfig(BaseModel):
    enabled: bool = True
    model: str = "bge-reranker-v2-m3"
    top_k: int = 10
    score_threshold: float = 0.3


class LLMConfig(BaseModel):
    model: str = "gpt-4"
    temperature: float = 0.7
    max_tokens: int = 2000


class RetrievalConfigUpdate(BaseModel):
    search: SearchConfig | None = None
    reranking: RerankConfig | None = None
    llm: LLMConfig | None = None


class RetrievalConfigResponse(BaseModel):
    kb_id: str
    pipeline_id: str | None = None
    search: SearchConfig
    reranking: RerankConfig
    llm: LLMConfig
    updated_at: str | None = None
