import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class KnowledgeBase(TimestampMixin, Base):
    __tablename__ = "knowledge_bases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    visibility: Mapped[str] = mapped_column(String(20), nullable=False, default="private")
    classification_level: Mapped[str] = mapped_column(String(20), nullable=False, default="INTERNAL")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    owner: Mapped["User"] = relationship(back_populates="knowledge_bases", lazy="noload")
    documents: Mapped[list["UploadedDocument"]] = relationship(back_populates="knowledge_base", lazy="noload")
    permissions: Mapped[list["KBPermission"]] = relationship(back_populates="knowledge_base", lazy="noload")

    __table_args__ = (
        Index("idx_kb_user_id", "user_id"),
        Index("idx_kb_visibility", "visibility"),
        Index("idx_kb_classification", "classification_level"),
        Index("idx_kb_is_active", "is_active"),
    )


class KBPermission(TimestampMixin, Base):
    __tablename__ = "kb_permissions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kb_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("knowledge_bases.id"), nullable=False)
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)  # "user" or "group"
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    permission_level: Mapped[str] = mapped_column(String(20), nullable=False, default="query")  # query/write/manage
    granted_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    # Relationships
    knowledge_base: Mapped["KnowledgeBase"] = relationship(back_populates="permissions", lazy="noload")

    __table_args__ = (
        Index("idx_kbp_kb_id", "kb_id"),
        Index("idx_kbp_target", "target_type", "target_id"),
    )


# Avoid circular imports
from app.models.user import User  # noqa: E402, F811
from app.models.document import UploadedDocument  # noqa: E402
