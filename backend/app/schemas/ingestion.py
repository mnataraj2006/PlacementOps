"""Pydantic schemas for recruitment document ingestion, extraction, evidence, and clarifications."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class FieldEvidence(BaseModel):
    """Source text evidence supporting an extracted field."""

    field_name: str
    excerpt: str
    page_number: int | None = None


class ExtractedRecruitmentData(BaseModel):
    """Structured recruitment requirements extracted without inventing absent facts."""

    company_name: str | None = None
    job_role: str | None = None
    job_description: str | None = None
    annual_salary_or_range: str | None = None
    eligible_departments: list[str] = Field(default_factory=list)
    graduation_batch: list[int] = Field(default_factory=list)
    min_cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    min_class_10_percentage: float | None = Field(default=None, ge=0.0, le=100.0)
    min_class_12_percentage: float | None = Field(default=None, ge=0.0, le=100.0)
    allowed_active_backlogs: int | None = Field(default=None, ge=0, le=50)
    required_skills: list[str] = Field(default_factory=list)
    recruitment_date: str | None = None
    registration_deadline: str | None = None
    registration_link: str | None = None
    job_location: str | None = None
    recruitment_rounds: list[str] = Field(default_factory=list)
    special_eligibility_conditions: list[str] = Field(default_factory=list)

    # Epistemic distinction
    explicit_requirements: list[str] = Field(default_factory=list)
    optional_preferences: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    ambiguous_conditions: list[str] = Field(default_factory=list)

    # Field-level provenance
    evidence: list[FieldEvidence] = Field(default_factory=list)


class LLMUsageMetrics(BaseModel):
    """Token and latency telemetry for an LLM extraction call."""

    provider: str
    model: str
    prompt_tokens: int = 0
    candidates_tokens: int = 0
    total_tokens: int = 0
    latency_ms: int = 0


class PasteEmailRequest(BaseModel):
    """Request payload for pasting a recruitment email."""

    subject: str | None = Field(default=None, max_length=255)
    sender: str | None = Field(default=None, max_length=255)
    body: str = Field(min_length=20, max_length=100_000)


class GmailIngestRequest(BaseModel):
    """Request payload for fetching a recruitment email via Gmail integration."""

    message_id: str | None = Field(default=None, max_length=128)
    query: str | None = Field(default=None, max_length=255)


class IngestedDocumentOut(BaseModel):
    """Response payload for an ingested and extracted recruitment document."""

    id: int
    document_uuid: str
    source_type: Literal["paste_email", "pdf_upload", "gmail"]
    source_filename: str | None = None
    source_subject: str | None = None
    source_sender: str | None = None
    content_hash: str
    page_count: int
    is_duplicate: bool = False
    extracted_data: ExtractedRecruitmentData
    evidence: list[FieldEvidence]
    clarification_required: bool
    clarification_questions: list[str]
    llm_metrics: LLMUsageMetrics
    status: str
    created_at: datetime


class IngestedDocumentListResponse(BaseModel):
    """List of recently ingested recruitment documents."""

    total: int
    items: list[IngestedDocumentOut]
