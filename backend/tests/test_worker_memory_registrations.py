"""Tests for durable background worker, scoped long-term memory, and signed registrations."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.agent.engine import AgentEngine
from app.agent.states import WorkflowState
from app.core.security import UserRole, create_access_token
from app.core.timezone import format_ist
from app.db.seed import seed_database
from app.db.session import get_db
from app.main import app
from app.models import Base
from app.models.agent import AgentRun, ApprovalRequest, Notification, ScheduledJob
from app.models.ingestion import IngestedDocument
from app.scheduler.worker import run_worker_tick
from app.services.memory_service import MemoryService
from app.services.registration_service import RegistrationService, create_registration_token


def _seed_doc(session) -> IngestedDocument:
    doc = IngestedDocument(
        document_uuid=str(uuid.uuid4()),
        source_type="paste_email",
        content_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        raw_text="Acme Cloud Systems hiring CSE, IT 2026 batch min CGPA 7.50.",
        page_count=1,
        extracted_data={
            "company_name": "Acme Cloud Systems",
            "job_role": "Backend Engineer",
            "eligible_departments": ["CSE", "IT"],
            "graduation_batch": [2026],
            "min_cgpa": 7.5,
            "allowed_active_backlogs": 0,
            "required_skills": ["Python"],
            "registration_deadline": "2026-12-20T12:30:00Z",
        },
        evidence=[],
        clarification_required=False,
        clarification_questions=[],
        llm_metrics={"provider": "mock", "model": "mock", "total_tokens": 50, "latency_ms": 5},
        status="extracted",
    )
    session.add(doc)
    session.commit()
    session.refresh(doc)
    return doc


@pytest.fixture
def worker_db(tmp_path: Path):
    """Isolated SQLite DB seeded with 100 synthetic students and 1 doc."""
    db_file = tmp_path / "test_worker.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionFactory()
    seed_database(session)
    doc = _seed_doc(session)

    try:
        yield session, SessionFactory, doc
    finally:
        session.close()
        engine.dispose()


@pytest.mark.anyio
async def test_1_workflow_continues_without_open_frontend(worker_db) -> None:
    """Independent worker tick resumes an approved workflow to COMPLETED without frontend."""
    session, _, doc = worker_db
    engine = AgentEngine(db=session)
    run = await engine.start_run(goal="Background continuation test", document_id=doc.id)
    assert run.status == WorkflowState.WAITING_FOR_APPROVAL.value

    approval = session.scalar(select(ApprovalRequest).where(ApprovalRequest.run_id == run.id))
    approval.status = "approved"
    approval.reviewed_at = datetime.now(timezone.utc)
    session.commit()

    summary = await run_worker_tick(session, worker_id="bg-worker-1")
    assert summary["resumed_runs"] >= 1
    session.refresh(run)
    assert run.status == WorkflowState.COMPLETED.value


@pytest.mark.anyio
async def test_2_interrupted_run_recovers_after_restart(worker_db) -> None:
    """Stale RUNNING run is detected and resumed by a new worker cycle."""
    session1, SessionFactory, doc = worker_db
    engine1 = AgentEngine(db=session1)
    run = await engine1.start_run(goal="Stale run recovery", document_id=doc.id)
    run.status = WorkflowState.RUNNING.value
    run.updated_at = datetime.now(timezone.utc) - timedelta(minutes=15)
    session1.commit()

    session2 = SessionFactory()
    try:
        summary = await run_worker_tick(session2, worker_id="bg-worker-2", stale_after_seconds=60)
        assert summary["resumed_runs"] >= 1
        recovered = session2.scalar(select(AgentRun).where(AgentRun.run_uuid == run.run_uuid))
        assert recovered.status == WorkflowState.WAITING_FOR_APPROVAL.value
    finally:
        session2.close()


@pytest.mark.anyio
async def test_3_duplicate_reminders_prevented_by_idempotency(worker_db) -> None:
    """Running the same deadline reminder job twice creates reminders only once."""
    session, _, doc = worker_db
    engine = AgentEngine(db=session)
    run = await engine.start_run(goal="Reminder idempotency", document_id=doc.id)

    job = ScheduledJob(
        job_key="reminder-job-test",
        job_type="deadline_reminder",
        drive_id=run.drive_id,
        run_id=run.id,
        cron_or_interval="interval:15m",
        next_run_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        idempotency_key="idem-window-1",
        status="active",
    )
    session.add(job)
    session.commit()

    s1 = await run_worker_tick(session, worker_id="w1")
    assert s1["reminders_created"] > 0
    first_count = s1["reminders_created"]

    # Force job due again with same idempotency_key
    job.next_run_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    session.commit()

    s2 = await run_worker_tick(session, worker_id="w2")
    assert s2["reminders_created"] == 0
    total_reminders = len(
        session.scalars(
            select(Notification).where(
                Notification.drive_id == run.drive_id,
                Notification.status == "reminder_draft",
            )
        ).all()
    )
    assert total_reminders == first_count


@pytest.mark.anyio
async def test_4_expired_jobs_are_marked_expired_and_skipped(worker_db) -> None:
    """Jobs past expires_at transition to 'expired' and do not execute."""
    session, _, _ = worker_db
    expired_job = ScheduledJob(
        job_key="expired-email-check",
        job_type="email_check",
        cron_or_interval="interval:15m",
        next_run_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        status="active",
    )
    session.add(expired_job)
    session.commit()

    summary = await run_worker_tick(session, worker_id="w-exp")
    assert summary["expired_jobs"] == 1
    assert summary["jobs_processed"] == 0
    session.refresh(expired_job)
    assert expired_job.status == "expired"


@pytest.mark.anyio
async def test_5_saved_preferences_applied_in_subsequent_run(worker_db) -> None:
    """User-scoped notification_template saved in AgentMemory shapes subsequent runs."""
    session, _, doc = worker_db
    mem_svc = MemoryService(session)

    # Rejects secrets
    with pytest.raises(ValueError):
        mem_svc.upsert_memory(
            user_sub="officer@campus.edu",
            memory_key="api_key_store",
            memory_type="workflow_settings",
            content={"secret": "123"},
        )

    mem_svc.upsert_memory(
        user_sub="officer@campus.edu",
        memory_key="preferred_email_template",
        memory_type="notification_template",
        content={
            "subject_prefix": "[URGENT CAMPUS DRIVE]",
            "footer": "Regards, PlacementOps Autonomous Cell",
        },
    )

    engine = AgentEngine(db=session)
    run = await engine.start_run(goal="Template preference test", document_id=doc.id)
    notifs = session.scalars(select(Notification).where(Notification.run_id == run.id)).all()
    assert len(notifs) > 0
    assert notifs[0].subject.startswith("[URGENT CAMPUS DRIVE]")
    assert "Regards, PlacementOps Autonomous Cell" in notifs[0].body


@pytest.mark.anyio
async def test_6_signed_registration_links_and_ist_formatting(worker_db) -> None:
    """Signed expiring links invite/confirm students and track invited/registered/pending."""
    session, _, doc = worker_db
    engine = AgentEngine(db=session)
    run = await engine.start_run(goal="Registration tracking", document_id=doc.id)

    def _override_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    token = create_access_token("officer@campus.edu", UserRole.PLACEMENT_OFFICER)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
        inv_res = client.post(f"/api/v1/registrations/drives/{run.drive_id}/invite")
        assert inv_res.status_code == 200
        invites = inv_res.json()["invites"]
        assert len(invites) > 0

        # Confirm first student using signed URL token
        token = invites[0]["registration_url"].split("token=")[1]
        conf_res = client.post(f"/api/v1/registrations/confirm?token={token}")
        assert conf_res.status_code == 200
        assert conf_res.json()["status"] == "registered"

        # Expired token is rejected
        expired_tok = create_registration_token(
            drive_id=run.drive_id,
            student_id=invites[0]["student_id"],
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        exp_res = client.post(f"/api/v1/registrations/confirm?token={expired_tok}")
        assert exp_res.status_code == 400

        # Summary tracks invited, registered, pending, and IST deadline
        sum_res = client.get(f"/api/v1/registrations/drives/{run.drive_id}/summary")
        assert sum_res.status_code == 200
        s = sum_res.json()
        assert s["registered_count"] == 1
        assert s["pending_count"] == s["invited_count"] - 1
        assert "IST" in (s["registration_deadline_ist"] or "")
        assert format_ist(datetime(2026, 12, 20, 12, 30, tzinfo=timezone.utc)) == "2026-12-20 18:00:00 IST"

    app.dependency_overrides.clear()
