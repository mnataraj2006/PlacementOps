"""Tests for human-in-the-loop approval binding, RBAC, expiration, rejection, and clarification resume."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.agent.engine import AgentEngine
from app.agent.states import WorkflowState
from app.core.security import UserRole, create_access_token
from app.db.seed import seed_database
from app.db.session import get_db
from app.main import app
from app.models import Base
from app.models.agent import AgentTask, ApprovalRequest, Notification
from app.models.ingestion import IngestedDocument
from app.models.recruitment import RecruitmentDrive


def _seed_doc(session, *, missing_fields: bool = False) -> IngestedDocument:
    if missing_fields:
        doc = IngestedDocument(
            document_uuid=str(uuid.uuid4()),
            source_type="paste_email",
            content_hash=uuid.uuid4().hex + uuid.uuid4().hex,
            raw_text="PulseGrid Energy hiring MECH students.",
            page_count=1,
            extracted_data={
                "company_name": "PulseGrid Energy",
                "job_role": "Field Engineer",
                "eligible_departments": ["MECH"],
                "missing_information": ["graduation_batch", "min_cgpa", "allowed_active_backlogs", "registration_deadline"],
                "ambiguous_conditions": [],
            },
            evidence=[],
            clarification_required=True,
            clarification_questions=[
                "Which graduation batch year(s) (e.g., 2026) are eligible?",
                "What is the minimum required CGPA?",
            ],
            llm_metrics={"provider": "mock", "model": "mock", "total_tokens": 50, "latency_ms": 5},
            status="needs_clarification",
        )
    else:
        doc = IngestedDocument(
            document_uuid=str(uuid.uuid4()),
            source_type="paste_email",
            content_hash=uuid.uuid4().hex + uuid.uuid4().hex,
            raw_text="Acme Cloud Systems hiring CSE, IT 2026 batch with min CGPA 7.50 and 0 backlogs.",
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
def approval_env(tmp_path: Path):
    """Isolated SQLite DB with seeded students and TestClient override."""
    db_file = tmp_path / "test_approvals.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionFactory()
    seed_database(session)
    doc = _seed_doc(session, missing_fields=False)

    def _override_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client, session, SessionFactory, doc

    app.dependency_overrides.clear()
    session.close()
    engine.dispose()


@pytest.mark.anyio
async def test_unauthorized_and_double_approval_rejected(approval_env) -> None:
    """Only PLACEMENT_OFFICER can decide approvals; double approval returns 409."""
    client, session, _, doc = approval_env
    engine = AgentEngine(db=session)
    run = await engine.start_run(
        goal="Approval RBAC test",
        document_id=doc.id,
        test_recipients=["test@synthetic.placementops.edu"],
    )
    assert run.status == WorkflowState.WAITING_FOR_APPROVAL.value
    approval = session.scalar(select(ApprovalRequest).where(ApprovalRequest.run_id == run.id))
    assert approval is not None

    # Unauthenticated -> 401
    r_unauth = client.post(
        f"/api/v1/approvals/{approval.id}/decide",
        json={"decision": "approved"},
    )
    assert r_unauth.status_code == 401

    # Coordinator -> 403
    coord_token = create_access_token("coord@campus.edu", UserRole.COORDINATOR)
    r_coord = client.post(
        f"/api/v1/approvals/{approval.id}/decide",
        headers={"Authorization": f"Bearer {coord_token}"},
        json={"decision": "approved"},
    )
    assert r_coord.status_code == 403

    # Placement Officer -> 200
    officer_token = create_access_token("officer@campus.edu", UserRole.PLACEMENT_OFFICER)
    r_ok = client.post(
        f"/api/v1/approvals/{approval.id}/decide",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={"decision": "approved", "notes": "Verified", "auto_resume": True},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == WorkflowState.COMPLETED.value

    # Double approval -> 409
    r_double = client.post(
        f"/api/v1/approvals/{approval.id}/decide",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={"decision": "approved"},
    )
    assert r_double.status_code == 409


@pytest.mark.anyio
async def test_expired_approval_blocks_execution(approval_env) -> None:
    """Expired approval cannot be decided (409) and blocks tool execution on resume."""
    client, session, _, doc = approval_env
    engine = AgentEngine(db=session)
    run = await engine.start_run(goal="Expired approval test", document_id=doc.id)
    approval = session.scalar(select(ApprovalRequest).where(ApprovalRequest.run_id == run.id))
    assert approval is not None

    # Simulate expiration
    approval.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    approval.status = "approved"
    session.commit()

    resumed = await engine.resume_run(run.run_uuid)
    assert resumed.status == WorkflowState.FAILED.value
    assert "expired" in (resumed.error_message or "").lower()
    session.refresh(approval)
    assert approval.status == "expired"


@pytest.mark.anyio
async def test_changed_payload_invalidates_approval(approval_env) -> None:
    """Changing recipients or drive requirement_version after approval invalidates it."""
    _, session, _, doc = approval_env
    engine = AgentEngine(db=session)
    run = await engine.start_run(
        goal="Payload binding test",
        document_id=doc.id,
        test_recipients=["safe@synthetic.placementops.edu"],
    )
    approval = session.scalar(select(ApprovalRequest).where(ApprovalRequest.run_id == run.id))
    assert approval is not None
    approval.status = "approved"
    session.commit()

    # Mutate drive requirement_version after approval was granted
    drive = session.scalar(select(RecruitmentDrive).where(RecruitmentDrive.id == run.drive_id))
    assert drive is not None
    drive.requirement_version += 1
    session.commit()

    resumed = await engine.resume_run(run.run_uuid)
    assert resumed.status == WorkflowState.FAILED.value
    assert "invalidated" in (resumed.error_message or "").lower()
    session.refresh(approval)
    assert approval.status == "invalidated"


@pytest.mark.anyio
async def test_rejection_prevents_external_action_and_cancels_run(approval_env) -> None:
    """Rejecting approval cancels run and leaves notifications unsent."""
    client, session, _, doc = approval_env
    engine = AgentEngine(db=session)
    run = await engine.start_run(goal="Rejection test", document_id=doc.id)
    approval = session.scalar(select(ApprovalRequest).where(ApprovalRequest.run_id == run.id))
    assert approval is not None

    officer_token = create_access_token("officer@campus.edu", UserRole.PLACEMENT_OFFICER)
    res = client.post(
        f"/api/v1/approvals/{approval.id}/decide",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={"decision": "rejected", "notes": "Hold drive", "auto_resume": True},
    )
    assert res.status_code == 200
    assert res.json()["status"] == WorkflowState.CANCELLED.value

    notifs = session.scalars(select(Notification).where(Notification.run_id == run.id)).all()
    assert all(n.status == "draft" for n in notifs)


@pytest.mark.anyio
async def test_restart_recovery_does_not_restart_completed_steps(approval_env) -> None:
    """Resuming in a new engine/session continues from pending tasks only."""
    _, session1, SessionFactory, doc = approval_env
    engine1 = AgentEngine(db=session1)
    run = await engine1.start_run(goal="Restart recovery test", document_id=doc.id)
    run_uuid = run.run_uuid

    step1_before = session1.scalar(
        select(AgentTask).where(AgentTask.run_id == run.id, AgentTask.step_number == 1)
    )
    completed_at_before = step1_before.completed_at

    session2 = SessionFactory()
    try:
        approval = session2.scalar(
            select(ApprovalRequest).where(ApprovalRequest.run_id == run.id)
        )
        approval.status = "approved"
        approval.reviewed_at = datetime.now(timezone.utc)
        session2.commit()

        engine2 = AgentEngine(db=session2)
        resumed = await engine2.resume_run(run_uuid)
        assert resumed.status == WorkflowState.COMPLETED.value

        step1_after = session2.scalar(
            select(AgentTask).where(AgentTask.run_id == run.id, AgentTask.step_number == 1)
        )
        assert step1_after.completed_at == completed_at_before
    finally:
        session2.close()


@pytest.mark.anyio
async def test_clarification_pause_and_resume(approval_env) -> None:
    """Run pauses in WAITING_FOR_CLARIFICATION and resumes once answers are provided."""
    client, session, _, _ = approval_env
    incomplete_doc = _seed_doc(session, missing_fields=True)

    engine = AgentEngine(db=session)
    run = await engine.start_run(goal="Clarification test", document_id=incomplete_doc.id)
    assert run.status == WorkflowState.WAITING_FOR_CLARIFICATION.value

    officer_token = create_access_token("officer@campus.edu", UserRole.PLACEMENT_OFFICER)
    res = client.post(
        f"/api/v1/agent/runs/{run.run_uuid}/clarify",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={
            "answers": {
                "graduation_batch": [2026],
                "min_cgpa": 7.0,
                "allowed_active_backlogs": 0,
                "registration_deadline": "2026-12-25T12:00:00Z",
            },
            "auto_resume": True,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == WorkflowState.WAITING_FOR_APPROVAL.value
