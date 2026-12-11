"""Database, seed idempotency, and student API tests."""

from decimal import Decimal
import io
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import UserRole, create_access_token
from app.db.session import get_db
from app.db.seed import seed_database
from app.main import app
from app.models import Base

EXPECTED_TABLES = {
    "users",
    "students",
    "student_skills",
    "companies",
    "recruitment_drives",
    "eligibility_results",
    "agent_runs",
    "agent_tasks",
    "approval_requests",
    "notifications",
    "registrations",
    "scheduled_jobs",
    "tool_execution_logs",
    "audit_logs",
    "agent_memory",
}


@pytest.fixture
def db_session(tmp_path: Path):
    """Create an isolated SQLite database with all 15 tables for each test."""
    db_file = tmp_path / "test_placementops.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session, engine
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def seeded_client(db_session):
    """Return a TestClient wired to a seeded isolated database."""
    session, _ = db_session
    seed_database(session)

    def _override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    token = create_access_token("officer@campus.edu", UserRole.PLACEMENT_OFFICER)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as test_client:
        yield test_client, session
    app.dependency_overrides.clear()


def test_all_15_tables_created(db_session) -> None:
    """Verify all 15 required tables exist in the database schema."""
    _, engine = db_session
    inspector = inspect(engine)
    created_tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(created_tables)


def test_seed_is_idempotent_and_includes_edge_cases(db_session) -> None:
    """Seeding 100 synthetic students twice must not create duplicates."""
    session, _ = db_session

    first_run = seed_database(session)
    assert first_run["created_students"] == 100
    assert first_run["updated_students"] == 0

    second_run = seed_database(session)
    assert second_run["created_students"] == 0
    assert second_run["updated_students"] == 100

    # Verify edge cases via SQLAlchemy queries
    from app.models.student import Student

    students = session.query(Student).all()
    assert len(students) == 100
    assert {s.department for s in students} == {"CSE", "IT", "ECE", "EEE", "MECH", "CIVIL"}
    assert {s.graduation_year for s in students} == {2025, 2026, 2027}
    assert any(s.active_backlogs > 0 for s in students)
    assert any(s.cgpa < Decimal("6.50") for s in students)
    assert any(s.cgpa in {Decimal("6.50"), Decimal("7.00"), Decimal("7.50"), Decimal("8.00")} for s in students)
    assert any(s.placement_status == "placed" for s in students)
    assert any(s.class_10_percentage is None or s.class_12_percentage is None for s in students)


def test_student_list_search_filter_detail_and_stats(seeded_client) -> None:
    """Verify student list, search, filters, stats, and detail APIs."""
    client, _ = seeded_client

    # List
    res = client.get("/api/v1/students?limit=20&offset=0")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 100
    assert len(data["items"]) == 20

    # Filter by department, min_cgpa, max_backlogs, placement_status
    filtered = client.get(
        "/api/v1/students?department=CSE&min_cgpa=7.0&max_backlogs=0&placement_status=unplaced"
    )
    assert filtered.status_code == 200
    for item in filtered.json()["items"]:
        assert item["department"] == "CSE"
        assert Decimal(item["cgpa"]) >= Decimal("7.0")
        assert item["active_backlogs"] == 0
        assert item["placement_status"] == "unplaced"

    # Search
    first_reg = data["items"][0]["registration_number"]
    searched = client.get(f"/api/v1/students?search={first_reg}")
    assert searched.status_code == 200
    assert searched.json()["total"] == 1

    # Detail & 404
    first_id = data["items"][0]["id"]
    detail = client.get(f"/api/v1/students/{first_id}")
    assert detail.status_code == 200
    assert detail.json()["registration_number"] == first_reg

    missing = client.get("/api/v1/students/999999")
    assert missing.status_code == 404

    # Stats
    stats = client.get("/api/v1/students/stats")
    assert stats.status_code == 200
    stats_data = stats.json()
    assert stats_data["total_students"] == 100
    assert len(stats_data["by_department"]) == 6


def test_student_csv_import_validation(seeded_client) -> None:
    """Verify CSV import validates rows, skips invalid ones, and upserts valid ones."""
    client, _ = seeded_client

    csv_content = (
        "registration_number,full_name,email,department,graduation_year,cgpa,active_backlogs,placement_status,skills\n"
        "PO26CS901,Test Synthetic One,po26cs901@synthetic.placementops.edu,CSE,2026,8.45,0,unplaced,\"Python,FastAPI\"\n"
        "PO26BAD02,Invalid Dept Student,bad@synthetic.placementops.edu,BIO,2026,8.00,0,unplaced,Python\n"
    )
    files = {"file": ("students.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post("/api/v1/students/import-csv", files=files)
    assert res.status_code == 200
    payload = res.json()
    assert payload["total_rows"] == 2
    assert payload["created_count"] == 1
    assert payload["skipped_count"] == 1
    assert len(payload["errors"]) == 1
    assert payload["errors"][0]["row_number"] == 3
