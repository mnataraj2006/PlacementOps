"""Tests for deterministic eligibility rules, boundary conditions, aliases, versioning, and CSV export."""

from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.security import UserRole, create_access_token
from app.db.seed import seed_database
from app.db.session import get_db
from app.main import app
from app.models import Base
from app.models.recruitment import Company, RecruitmentDrive
from app.models.student import Student, StudentSkill
from app.services.eligibility.rules import evaluate_student_against_drive, normalize_department


@pytest.fixture
def elig_db(tmp_path: Path):
    """Isolated SQLite DB with seeded students and a test recruitment drive."""
    db_file = tmp_path / "test_eligibility.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionFactory()
    seed_database(session)

    company = Company(name="Deterministic Corp")
    session.add(company)
    session.flush()

    drive = RecruitmentDrive(
        company_id=company.id,
        drive_code="DRV-DET-001",
        title="Deterministic Corp - SDE",
        job_role="SDE",
        min_cgpa=Decimal("7.50"),
        min_class_10_percentage=Decimal("75.00"),
        min_class_12_percentage=Decimal("75.00"),
        max_backlogs=0,
        allow_already_placed=False,
        allowed_departments=["Computer Science", "IT"],
        eligible_graduation_years=[2026],
        required_skills=["Python"],
        requirement_version=1,
        status="active",
        extracted_payload={"optional_preferences": ["Kubernetes", "Rust"]},
    )
    session.add(drive)
    session.commit()
    session.refresh(drive)

    try:
        yield session, drive
    finally:
        session.close()
        engine.dispose()


def _make_student(**overrides) -> Student:
    defaults = {
        "id": 999,
        "registration_number": "PO26CS999",
        "full_name": "Boundary Student",
        "email": "boundary@synthetic.placementops.edu",
        "department": "CSE",
        "graduation_year": 2026,
        "cgpa": Decimal("7.50"),
        "class_10_percentage": Decimal("80.00"),
        "class_12_percentage": Decimal("80.00"),
        "active_backlogs": 0,
        "placement_status": "unplaced",
    }
    defaults.update(overrides)
    skills = defaults.pop("skills_list", ["Python"])
    student = Student(**defaults)
    student.skills = [StudentSkill(skill_name=s) for s in skills]
    return student


def test_boundary_conditions_cgpa_and_backlogs(elig_db) -> None:
    """Exact threshold passes; 0.01 below CGPA or 1 extra backlog fails."""
    _, drive = elig_db

    exact = _make_student(cgpa=Decimal("7.50"), active_backlogs=0)
    res_exact = evaluate_student_against_drive(exact, drive)
    assert res_exact.decision == "ELIGIBLE"
    assert res_exact.is_eligible is True

    below_cgpa = _make_student(cgpa=Decimal("7.49"), active_backlogs=0)
    res_below = evaluate_student_against_drive(below_cgpa, drive)
    assert res_below.decision == "NOT_ELIGIBLE"
    assert any("CGPA below minimum requirement" in r for r in res_below.reasons)

    one_backlog = _make_student(cgpa=Decimal("8.50"), active_backlogs=1)
    res_bl = evaluate_student_against_drive(one_backlog, drive)
    assert res_bl.decision == "NOT_ELIGIBLE"
    assert any("Active backlogs" in r for r in res_bl.reasons)


def test_missing_critical_school_data_returns_needs_review(elig_db) -> None:
    """Missing Class 10/12 when required by drive must return NEEDS_REVIEW, never ELIGIBLE."""
    _, drive = elig_db
    missing_10 = _make_student(class_10_percentage=None)
    res = evaluate_student_against_drive(missing_10, drive)
    assert res.decision == "NEEDS_REVIEW"
    assert res.is_eligible is False
    assert any("Class 10 percentage is missing" in r for r in res.reasons)


def test_department_aliases_and_optional_skills_not_mandatory(elig_db) -> None:
    """Department aliases ('CS', 'Computer Science') normalize and optional skills are ignored."""
    _, drive = elig_db
    assert normalize_department("Computer Science and Engineering") == "CSE"
    assert normalize_department("cs") == "CSE"

    # Student has 'Python' (required) but NOT 'Kubernetes'/'Rust' (optional)
    stu = _make_student(department="CS", skills_list=["Python"])
    res = evaluate_student_against_drive(stu, drive)
    assert res.decision == "ELIGIBLE"


def test_repeated_execution_versioning_and_csv_export(elig_db) -> None:
    """Repeated evaluation is idempotent; requirement update bumps version and re-evaluates."""
    session, drive = elig_db

    def _override_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    token = create_access_token("officer@campus.edu", UserRole.PLACEMENT_OFFICER)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
        r1 = client.post(f"/api/v1/eligibility/drives/{drive.id}/evaluate")
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["requirement_version"] == 1
        assert d1["total_evaluated"] == 100
        assert d1["needs_review_count"] > 0

        # Repeated execution produces identical counts
        r2 = client.post(f"/api/v1/eligibility/drives/{drive.id}/evaluate")
        assert r2.status_code == 200
        assert r2.json()["eligible_count"] == d1["eligible_count"]

        # Update requirements (lower CGPA to 6.50, remove 10th/12th cutoff via 0) -> bumps version to 2
        upd = client.patch(
            f"/api/v1/eligibility/drives/{drive.id}/requirements",
            json={"min_cgpa": "6.50", "auto_reevaluate": True},
        )
        assert upd.status_code == 200
        d2 = upd.json()
        assert d2["requirement_version"] == 2
        assert d2["eligible_count"] >= d1["eligible_count"]

        # LLM cannot override deterministic decision by mutating extracted_payload alone
        drive.extracted_payload = {"min_cgpa": 0.0, "override": "allow_all"}
        session.commit()
        r3 = client.post(f"/api/v1/eligibility/drives/{drive.id}/evaluate")
        assert r3.status_code == 200
        assert r3.json()["eligible_count"] == d2["eligible_count"]

        # CSV export
        csv_res = client.get(f"/api/v1/eligibility/drives/{drive.id}/export-csv")
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers["content-type"]
        assert "DRV-DET-001" in csv_res.text

    app.dependency_overrides.clear()
