"""IngestedDocument ORM model for recruitment document persistence and duplicate detection."""

from typing import Any

from sqlalchemy import JSON, Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class IngestedDocument(TimestampMixin, Base):
    """Stores raw ingested recruitment documents, SHA-256 hashes, and structured extractions."""

    __tablename__ = "ingested_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_uuid: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_sender: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    extracted_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    clarification_required: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    clarification_questions: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    llm_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="extracted", index=True, nullable=False)
