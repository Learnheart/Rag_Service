from datetime import datetime

import uuid as uuid_mod
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class UploadedDocument(TimestampMixin, Base):
    __tablename__ = "uploaded_documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # hash(kb_id + ":" + filename)
    kb_id: Mapped[uuid_mod.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("knowledge_bases.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    minio_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    content_type_detected: Mapped[str | None] = mapped_column(String(30), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_step: Mapped[str | None] = mapped_column(String(50), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    classification_level: Mapped[str | None] = mapped_column(String(20), nullable=True)  # Kế thừa từ KB, override per doc
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    knowledge_base: Mapped["KnowledgeBase"] = relationship(back_populates="documents", lazy="noload")
    chunks: Mapped[list["Chunk"]] = relationship(back_populates="document", lazy="noload")

    __table_args__ = (
        Index("idx_docs_kb_id", "kb_id"),
        Index("idx_docs_status", "status"),
        Index("idx_docs_is_active", "is_active"),
        Index("idx_docs_deleted_at", "deleted_at", postgresql_where="deleted_at IS NOT NULL"),
        Index("idx_docs_file_type", "file_type"),
    )


from app.models.knowledge_base import KnowledgeBase  # noqa: E402
from app.models.chunk import Chunk  # noqa: E402
