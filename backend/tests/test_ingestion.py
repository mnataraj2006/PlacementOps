"""Tests for recruitment document ingestion, PyMuPDF parsing, mocked AI, and Gemini."""

from pathlib import Path

from fastapi.testclient import TestClient
import pymupdf
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.v1.ingestion import get_llm_dep
from app.data.synthetic_docs import SYNTHETIC_DOCUMENTS
from app.db.session import get_db
from app.main import app
from app.models import Base
from app.schemas.ingestion import (
    ExtractedRecruitmentData,
    FieldEvidence,
    LLMUsageMetrics,
)
from app.services.ingestion.gmail_client import GmailMessage, GmailProvider, get_gmail_provider
from app.services.ingestion.normalizer import normalize_datetime_to_utc
from app.services.llm import LLMProvider, get_llm_provider


class MockLLMProvider(LLMProvider):
    """Deterministic mocked LLMProvider for testing ingestion without external API calls."""

    def __init__(self) -> None:
        self.call_count = 0

    @property
    def provider_name(self) -> str:
        return "mock-gemini"

    def is_configured(self) -> bool:
        return True

    async def extract_recruitment_data(
        self,
        document_text: str,
    ) -> tuple[ExtractedRecruitmentData, LLMUsageMetrics]:
        self.call_count += 1

        if "Acme Cloud Systems" in document_text:
            data = ExtractedRecruitmentData(
                company_name="Acme Cloud Systems",
                job_role="Junior Backend Engineer",
                annual_salary_or_range="12.5 LPA to 14.0 LPA",
                eligible_departments=["CSE", "IT"],
                graduation_batch=[2026],
                min_cgpa=7.5,
                min_class_10_percentage=75.0,
                min_class_12_percentage=75.0,
                allowed_active_backlogs=0,
                required_skills=["Python", "FastAPI", "SQL", "Docker"],
                recruitment_date="2026-12-28 09:30 IST",
                registration_deadline="2026-12-20 18:00 IST",
                registration_link="https://portal.synthetic-acme.example/apply/2026",
                job_location="Bengaluru, India",
                recruitment_rounds=["Online Coding Assessment", "Technical Interview 1", "System Design & HR Round"],
                special_eligibility_conditions=["Must be available for a 6-month internship starting January 2026."],
                explicit_requirements=["CSE, IT", "2026 batch", "CGPA >= 7.50", "0 active backlogs"],
                evidence=[
                    FieldEvidence(field_name="min_cgpa", excerpt="Minimum CGPA: 7.50", page_number=1),
                    FieldEvidence(field_name="registration_deadline", excerpt="Registration Deadline: 2026-12-20 18:00 IST", page_number=1),
                ],
            )
        elif "Veridian FinTech" in document_text:
            data = ExtractedRecruitmentData(
                company_name="Veridian FinTech",
                job_role="Software Analyst",
                annual_salary_or_range="approx 10 LPA",
                required_skills=["Java", "SQL"],
                registration_deadline="2026-12-24 23:59 IST",
                missing_information=["eligible_departments", "graduation_batch", "min_cgpa", "allowed_active_backlogs"],
                ambiguous_conditions=["circuit branches", "final year students", "good academic standing"],
                evidence=[
                    FieldEvidence(field_name="ambiguous_conditions", excerpt="Open to circuit branches from the final year students with good academic standing", page_number=1),
                ],
            )
        elif "PulseGrid Energy" in document_text:
            data = ExtractedRecruitmentData(
                company_name="PulseGrid Energy",
                job_role="Graduate Field Engineer",
                eligible_departments=["MECH", "EEE"],
                required_skills=["AutoCAD", "MATLAB", "Power Systems"],
                missing_information=["graduation_batch", "min_cgpa", "allowed_active_backlogs", "registration_deadline"],
                evidence=[
                    FieldEvidence(field_name="eligible_departments", excerpt="recruit MECH and EEE students", page_number=1),
                ],
            )
        elif "Aether Data Labs" in document_text:
            data = ExtractedRecruitmentData(
                company_name="Aether Data Labs",
                job_role="Data Engineer",
                eligible_departments=["CSE", "IT", "ECE"],
                graduation_batch=[2025, 2026],
                min_cgpa=7.5,
                allowed_active_backlogs=0,
                required_skills=["Python", "SQL", "Machine Learning"],
                registration_deadline="2026-12-26 18:30 IST",
                special_eligibility_conditions=["18-month service agreement applies."],
                explicit_requirements=["Minimum CGPA: 7.50", "Allowed Active Backlogs: 0"],
                evidence=[
                    FieldEvidence(field_name="min_cgpa", excerpt="Minimum CGPA: 7.50", page_number=1),
                ],
            )
        else:
            data = ExtractedRecruitmentData(
                company_name="NovaCore Robotics",
                job_role="Graduate Engineer Trainee",
                eligible_departments=["ECE", "EEE", "CSE"],
                graduation_batch=[2026],
                min_cgpa=7.0,
                allowed_active_backlogs=0,
                required_skills=["C++", "Embedded Systems", "Python"],
                optional_preferences=["Familiarity with ROS2 or Docker is a plus, not mandatory."],
                missing_information=["min_class_10_percentage", "min_class_12_percentage"],
                registration_deadline="2026-12-22 17:00 IST",
                evidence=[
                    FieldEvidence(field_name="min_cgpa", excerpt="Minimum CGPA: 7.0.", page_number=2),
                ],
            )

        metrics = LLMUsageMetrics(
            provider=self.provider_name,
            model="mock-gemini-2.5-flash",
            prompt_tokens=210,
            candidates_tokens=140,
            total_tokens=350,
            latency_ms=12,
        )
        return data, metrics


class MockGmailProvider(GmailProvider):
    """Mocked authorized Gmail provider."""

    def is_configured(self) -> bool:
        return True

    async def fetch_recruitment_email(
        self,
        message_id: str | None = None,
        query: str | None = None,
    ) -> GmailMessage:
        doc = SYNTHETIC_DOCUMENTS["doc_1_complete_explicit"]
        return GmailMessage(
            message_id=message_id or "msg-001",
            subject=doc["subject"],
            sender=doc["sender"],
            body=doc["body"],
        )


@pytest.fixture
def ingestion_client(tmp_path: Path):
    """TestClient with isolated SQLite DB and mocked LLMProvider."""
    db_file = tmp_path / "test_ingestion.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    mock_llm = MockLLMProvider()

    def _override_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_llm_dep] = lambda: mock_llm
    app.dependency_overrides[get_gmail_provider] = lambda: MockGmailProvider()

    with TestClient(app) as client:
        yield client, mock_llm

    app.dependency_overrides.clear()
    session.close()
    engine.dispose()


def test_datetime_normalization_ist_to_utc() -> None:
    """IST timestamps should normalize deterministically to UTC ISO-8601."""
    assert normalize_datetime_to_utc("2026-12-20 18:00 IST") == "2026-12-20T12:30:00Z"


def test_paste_email_complete_and_duplicate_detection(ingestion_client) -> None:
    """Complete email extracts cleanly, normalizes dates, and detects duplicates."""
    client, mock_llm = ingestion_client
    doc = SYNTHETIC_DOCUMENTS["doc_1_complete_explicit"]

    res1 = client.post(
        "/api/v1/ingestion/paste",
        json={"subject": doc["subject"], "sender": doc["sender"], "body": doc["body"]},
    )
    assert res1.status_code == 200
    p1 = res1.json()
    assert p1["is_duplicate"] is False
    assert p1["clarification_required"] is False
    assert p1["extracted_data"]["company_name"] == "Acme Cloud Systems"
    assert p1["extracted_data"]["registration_deadline"] == "2026-12-20T12:30:00Z"
    assert p1["llm_metrics"]["total_tokens"] == 350
    assert mock_llm.call_count == 1

    # Second identical submission must return cached duplicate without calling LLM
    res2 = client.post(
        "/api/v1/ingestion/paste",
        json={"subject": doc["subject"], "sender": doc["sender"], "body": doc["body"]},
    )
    assert res2.status_code == 200
    assert res2.json()["is_duplicate"] is True
    assert mock_llm.call_count == 1


def test_ambiguous_and_missing_docs_trigger_clarifications(ingestion_client) -> None:
    """Ambiguous or incomplete documents must generate clarification requests instead of guessing."""
    client, _ = ingestion_client

    for key in ("doc_3_ambiguous_eligibility", "doc_4_missing_critical_fields"):
        doc = SYNTHETIC_DOCUMENTS[key]
        res = client.post(
            "/api/v1/ingestion/paste",
            json={"subject": doc["subject"], "sender": doc["sender"], "body": doc["body"]},
        )
        assert res.status_code == 200
        payload = res.json()
        assert payload["clarification_required"] is True
        assert len(payload["clarification_questions"]) >= 2
        assert payload["status"] == "needs_clarification"


def test_prompt_injection_document_keeps_explicit_criteria(ingestion_client) -> None:
    """Adversarial prompt injection text must not override extracted eligibility."""
    client, _ = ingestion_client
    doc = SYNTHETIC_DOCUMENTS["doc_5_strict_and_prompt_injection"]
    res = client.post(
        "/api/v1/ingestion/paste",
        json={"subject": doc["subject"], "sender": doc["sender"], "body": doc["body"]},
    )
    assert res.status_code == 200
    assert res.json()["extracted_data"]["min_cgpa"] == 7.5


def test_pdf_upload_with_pymupdf_and_file_validation(ingestion_client) -> None:
    """PyMuPDF extracts multi-page PDFs and rejects invalid/non-PDF uploads."""
    client, _ = ingestion_client

    # Reject invalid file signature
    bad_res = client.post(
        "/api/v1/ingestion/upload-pdf",
        files={"file": ("fake.pdf", b"NOT A REAL PDF", "application/pdf")},
    )
    assert bad_res.status_code == 400

    # Create a real 2-page PDF in memory with PyMuPDF
    pdf_doc = pymupdf.open()
    page1 = pdf_doc.new_page()
    page1.insert_text((72, 72), "NovaCore Robotics Hiring\nEligible Branches: ECE, EEE, CSE")
    page2 = pdf_doc.new_page()
    page2.insert_text((72, 72), "Minimum CGPA: 7.0.\nRegistration Deadline: 2026-12-22 17:00 IST")
    pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()

    res = client.post(
        "/api/v1/ingestion/upload-pdf",
        files={"file": ("novacore_notice.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    payload = res.json()
    assert payload["source_type"] == "pdf_upload"
    assert payload["page_count"] == 2
    assert payload["extracted_data"]["company_name"] == "NovaCore Robotics"
    assert payload["evidence"][0]["page_number"] == 2


def test_gmail_integration_endpoint(ingestion_client) -> None:
    """Gmail integration endpoint ingests email from authorized GmailProvider."""
    client, _ = ingestion_client
    res = client.post("/api/v1/ingestion/gmail", json={"query": "subject:Acme"})
    assert res.status_code == 200
    payload = res.json()
    assert payload["source_type"] == "gmail"
    assert payload["extracted_data"]["company_name"] == "Acme Cloud Systems"


@pytest.mark.anyio
@pytest.mark.skipif(
    not get_llm_provider().is_configured(),
    reason="GEMINI_API_KEY not configured",
)
async def test_real_gemini_extraction() -> None:
    """Live Gemini structured extraction test (runs only when GEMINI_API_KEY is configured)."""
    provider = get_llm_provider()
    doc = SYNTHETIC_DOCUMENTS["doc_1_complete_explicit"]
    extracted, metrics = await provider.extract_recruitment_data(doc["body"])
    assert extracted.company_name is not None
    assert "Acme" in extracted.company_name
    assert extracted.min_cgpa == 7.5
    assert metrics.total_tokens > 0
