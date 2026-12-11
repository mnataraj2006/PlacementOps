"""Service layer for recruitment document ingestion, duplicate detection, and extraction."""

import hashlib
import re
from typing import Literal
import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.agent import ToolExecutionLog
from app.models.ingestion import IngestedDocument
from app.schemas.ingestion import (
    ExtractedRecruitmentData,
    FieldEvidence,
    IngestedDocumentOut,
    LLMUsageMetrics,
)
from app.services.ingestion.normalizer import (
    build_clarification_questions,
    normalize_datetime_to_utc,
)
from app.services.llm.provider import LLMProvider


def compute_content_hash(raw_text: str) -> str:
    """Compute SHA-256 hash of whitespace-normalized document text for duplicate detection."""
    normalized = re.sub(r"\s+", " ", raw_text.strip())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class IngestionService:
    """Orchestrates document validation, duplicate detection, LLM extraction, and persistence."""

    def __init__(self, db: Session, llm_provider: LLMProvider) -> None:
        self.db = db
        self.llm_provider = llm_provider

    async def ingest_document(
        self,
        *,
        source_type: Literal["paste_email", "pdf_upload", "gmail"],
        raw_text: str,
        page_count: int = 1,
        source_filename: str | None = None,
        source_subject: str | None = None,
        source_sender: str | None = None,
    ) -> IngestedDocumentOut:
        """Ingest a recruitment document, detect duplicates, extract, and persist."""
        cleaned_text = raw_text.strip()
        if len(cleaned_text) < 20:
            raise ValueError("Document text is too short to contain recruitment details.")

        content_hash = compute_content_hash(cleaned_text)
        existing = self.db.scalar(
            select(IngestedDocument).where(IngestedDocument.content_hash == content_hash)
        )
        if existing is not None:
            return self._to_schema(existing, is_duplicate=True)

        extracted, metrics = await self.llm_provider.extract_recruitment_data(cleaned_text)

        # Deterministic date/timezone normalization
        extracted.recruitment_date = normalize_datetime_to_utc(extracted.recruitment_date)
        extracted.registration_deadline = normalize_datetime_to_utc(
            extracted.registration_deadline
        )

        clarifications = build_clarification_questions(extracted)
        clarification_required = len(clarifications) > 0
        doc_status = "needs_clarification" if clarification_required else "extracted"

        doc = IngestedDocument(
            document_uuid=str(uuid.uuid4()),
            source_type=source_type,
            source_filename=source_filename,
            source_subject=source_subject,
            source_sender=source_sender,
            content_hash=content_hash,
            raw_text=cleaned_text,
            page_count=page_count,
            extracted_data=extracted.model_dump(),
            evidence=[ev.model_dump() for ev in extracted.evidence],
            clarification_required=clarification_required,
            clarification_questions=clarifications,
            llm_metrics=metrics.model_dump(),
            status=doc_status,
        )

        tool_log = ToolExecutionLog(
            tool_name=f"llm_extract:{metrics.provider}",
            status="success",
            request_payload={
                "source_type": source_type,
                "content_hash": content_hash,
                "char_count": len(cleaned_text),
            },
            response_payload={
                "model": metrics.model,
                "prompt_tokens": metrics.prompt_tokens,
                "candidates_tokens": metrics.candidates_tokens,
                "total_tokens": metrics.total_tokens,
                "clarification_required": clarification_required,
            },
            duration_ms=metrics.latency_ms,
        )

        try:
            self.db.add(doc)
            self.db.add(tool_log)
            self.db.commit()
            self.db.refresh(doc)
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise RuntimeError(
                f"Failed to persist ingested document: {exc.__class__.__name__}"
            ) from exc

        return self._to_schema(doc, is_duplicate=False)

    def list_documents(self, limit: int = 20, offset: int = 0) -> tuple[list[IngestedDocumentOut], int]:
        """List ingested recruitment documents ordered newest-first."""
        total = int(self.db.scalar(select(func.count(IngestedDocument.id))) or 0)
        rows = self.db.scalars(
            select(IngestedDocument)
            .order_by(IngestedDocument.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return [self._to_schema(r, is_duplicate=False) for r in rows], total

    def get_document(self, doc_id: int) -> IngestedDocumentOut | None:
        """Retrieve a single ingested document by ID."""
        row = self.db.scalar(select(IngestedDocument).where(IngestedDocument.id == doc_id))
        if row is None:
            return None
        return self._to_schema(row, is_duplicate=False)

    @staticmethod
    def _to_schema(row: IngestedDocument, *, is_duplicate: bool) -> IngestedDocumentOut:
        return IngestedDocumentOut(
            id=row.id,
            document_uuid=row.document_uuid,
            source_type=row.source_type,  # type: ignore[arg-type]
            source_filename=row.source_filename,
            source_subject=row.source_subject,
            source_sender=row.source_sender,
            content_hash=row.content_hash,
            page_count=row.page_count,
            is_duplicate=is_duplicate,
            extracted_data=ExtractedRecruitmentData.model_validate(row.extracted_data),
            evidence=[FieldEvidence.model_validate(e) for e in row.evidence],
            clarification_required=row.clarification_required,
            clarification_questions=row.clarification_questions,
            llm_metrics=LLMUsageMetrics.model_validate(row.llm_metrics),
            status=row.status,
            created_at=row.created_at,
        )
