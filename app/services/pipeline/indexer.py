"""Indexer Service — dual-write vào Milvus + Elasticsearch.

Ghi vector vào Milvus, fulltext vào Elasticsearch.
"""

import logging
import uuid

from app.config import settings
from app.services.pipeline.models import ChunkData

logger = logging.getLogger(__name__)

# Mapping content_type → collection/index names
_COLLECTION_MAP = {
    "TEXT": ("kb_text", "kb_text_keyword"),
    "TABLE": ("kb_table", "kb_table_keyword"),
    "CODE": ("kb_code", "kb_code_keyword"),
    "IMAGE_TEXT": ("kb_text", "kb_text_keyword"),
    "MIXED": ("kb_text", "kb_text_keyword"),
}


def _get_targets(content_type: str) -> tuple[str, str]:
    return _COLLECTION_MAP.get(content_type, ("kb_text", "kb_text_keyword"))


# === Milvus Client ===

class MilvusIndexer:
    def __init__(self):
        self._connected = False

    def _connect(self):
        if self._connected:
            return
        from pymilvus import connections
        connections.connect(
            alias="default",
            host=settings.MILVUS_HOST,
            port=settings.MILVUS_PORT,
        )
        self._connected = True

    def ensure_collection(self, collection_name: str, dimension: int = 3072):
        """Tạo collection nếu chưa có."""
        from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, utility

        self._connect()
        if utility.has_collection(collection_name):
            return

        fields = [
            FieldSchema(name="chunk_id", dtype=DataType.VARCHAR, max_length=36, is_primary=True),
            FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=dimension),
            FieldSchema(name="document_id", dtype=DataType.VARCHAR, max_length=64),
            FieldSchema(name="kb_id", dtype=DataType.VARCHAR, max_length=36),
            FieldSchema(name="user_id", dtype=DataType.VARCHAR, max_length=36),
            FieldSchema(name="is_active", dtype=DataType.BOOL),
        ]
        schema = CollectionSchema(fields=fields, description=f"RAG chunks: {collection_name}")
        collection = Collection(name=collection_name, schema=schema)

        # Tạo index
        collection.create_index(
            field_name="embedding",
            index_params={"index_type": "AUTOINDEX", "metric_type": "COSINE"},
        )
        collection.load()
        logger.info(f"Created Milvus collection: {collection_name}")

    def insert(
        self,
        collection_name: str,
        chunk_ids: list[str],
        embeddings: list[list[float]],
        document_ids: list[str],
        kb_id: str,
        user_id: str,
    ):
        from pymilvus import Collection

        self._connect()
        self.ensure_collection(collection_name)
        collection = Collection(name=collection_name)

        data = [
            chunk_ids,
            embeddings,
            document_ids,
            [kb_id] * len(chunk_ids),
            [user_id] * len(chunk_ids),
            [True] * len(chunk_ids),
        ]
        collection.insert(data)
        collection.flush()
        logger.info(f"Milvus: inserted {len(chunk_ids)} vectors into {collection_name}")


# === Elasticsearch Client ===

class ESIndexer:
    def __init__(self):
        from elasticsearch import Elasticsearch
        self.client = Elasticsearch(settings.ELASTICSEARCH_URL)

    def ensure_index(self, index_name: str, analyzer: str = "standard"):
        """Tạo index nếu chưa có."""
        if self.client.indices.exists(index=index_name):
            return

        body = {
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 0,
                "analysis": {
                    "analyzer": {
                        "vietnamese": {
                            "type": "custom",
                            "tokenizer": "icu_tokenizer",
                            "filter": ["icu_folding", "lowercase"],
                        }
                    }
                } if analyzer == "vietnamese" else {},
            },
            "mappings": {
                "properties": {
                    "chunk_id": {"type": "keyword"},
                    "content": {"type": "text", "analyzer": analyzer},
                    "document_id": {"type": "keyword"},
                    "kb_id": {"type": "keyword"},
                    "user_id": {"type": "keyword"},
                    "is_active": {"type": "boolean"},
                    "metadata": {"type": "object"},
                }
            },
        }

        try:
            self.client.indices.create(index=index_name, body=body)
            logger.info(f"Created ES index: {index_name}")
        except Exception as e:
            # ICU analyzer có thể chưa cài — fallback standard
            if "icu_tokenizer" in str(e):
                body["settings"]["analysis"] = {}
                body["mappings"]["properties"]["content"]["analyzer"] = "standard"
                self.client.indices.create(index=index_name, body=body)
                logger.warning(f"Created ES index {index_name} with standard analyzer (ICU unavailable)")
            else:
                raise

    def bulk_index(
        self,
        index_name: str,
        chunks: list[ChunkData],
        chunk_ids: list[str],
        document_id: str,
        kb_id: str,
        user_id: str,
    ):
        self.ensure_index(index_name, "vietnamese" if "text" in index_name else "standard")

        actions = []
        for chunk, chunk_id in zip(chunks, chunk_ids):
            actions.append({"index": {"_index": index_name, "_id": chunk_id}})
            actions.append({
                "chunk_id": chunk_id,
                "content": chunk.content,
                "document_id": document_id,
                "kb_id": kb_id,
                "user_id": user_id,
                "is_active": True,
                "metadata": chunk.metadata,
            })

        if actions:
            self.client.bulk(body=actions, refresh="wait_for")
            logger.info(f"ES: indexed {len(chunk_ids)} chunks into {index_name}")


# === Dual-Write Orchestrator ===

async def index_chunks(
    chunks: list[ChunkData],
    vectors: list[list[float]],
    document_id: str,
    kb_id: str,
    user_id: str,
) -> list[str]:
    """Dual-write chunks vào Milvus + Elasticsearch. Trả về danh sách chunk_ids."""
    chunk_ids = [str(uuid.uuid4()) for _ in chunks]

    # Nhóm theo content_type
    groups: dict[str, list[int]] = {}
    for i, chunk in enumerate(chunks):
        ct = chunk.content_type
        groups.setdefault(ct, []).append(i)

    milvus = MilvusIndexer()
    es = ESIndexer()

    for content_type, indices in groups.items():
        milvus_collection, es_index = _get_targets(content_type)
        group_ids = [chunk_ids[i] for i in indices]
        group_vectors = [vectors[i] for i in indices]
        group_chunks = [chunks[i] for i in indices]
        group_doc_ids = [document_id] * len(indices)

        # Milvus first
        try:
            milvus.insert(milvus_collection, group_ids, group_vectors, group_doc_ids, kb_id, user_id)
        except Exception as e:
            logger.error(f"Milvus insert failed for {content_type}: {e}")
            raise

        # Then Elasticsearch
        try:
            es.bulk_index(es_index, group_chunks, group_ids, document_id, kb_id, user_id)
        except Exception as e:
            logger.error(f"ES index failed for {content_type}: {e}")
            raise

    return chunk_ids
