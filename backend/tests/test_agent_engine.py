"""Integration tests for the PlacementOps autonomous agent engine."""

from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.agent.engine import AgentEngine
from app.agent.planner import DeterministicAutopilotPlanner, WorkflowPlanner
from app.agent.registry import RecoverableToolError, ToolContext, ToolDefinition
from app.agent.schemas import AgentPlan, PlannedStep, SearchStudentDatabaseInput, SearchStudentDatabaseOutput
from app.agent.states import WorkflowState
from app.agent.tools import build_default_tool_registry
from app.core.security import UserRole, create_access_token
from app.db.seed import seed_database
from app.db.session import get_db
from app.main import app
from app.models import Base
from app.models.agent import ApprovalRequest, ToolExecutionLog
from app.models.ingestion import IngestedDocument


def _seed_ingested_doc(session) -> IngestedDocument:
    """Insert a complete, unambiguous IngestedDocument for agent tests."""
    doc = IngestedDocument(
        document_uuid=str(uuid.uuid4()),
        source_type="paste_email",
        source_subject="Acme Cloud Systems Drive",
        source_sender="campus@synthetic-acme.example",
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
            "required_skills": ["Python", "SQL"],
            "registration_deadline": "2026-12-20T12:30:00Z",
        },
        evidence=[{"field_name": "min_cgpa", "excerpt": "min CGPA 7.50", "page_number": 1}],
        clarification_required=False,
        clarification_questions=[],
        llm_metrics={"provider": "mock", "model": "mock", "total_tokens": 100, "latency_ms": 5},
        status="extracted",
    )
    session.add(doc)
    session.commit()
    session.refresh(doc)
    return doc


@pytest.fixture
def agent_db(tmp_path: Path):
    """Create an isolated SQLite database seeded with 100 synthetic students and 1 doc."""
    db_file = tmp_path / "test_agent.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionFactory()
    seed_database(session)
    doc = _seed_ingested_doc(session)

    try:
        yield session, SessionFactory, doc, engine
    finally:
        session.close()
        engine.dispose()


@pytest.mark.anyio
async def test_1_successful_autonomous_planning_and_execution(agent_db) -> None:
    """Agent plans, pauses for approval, resumes after approval, verifies, and reports."""
    session, _, doc, _ = agent_db

    def _override_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    token = create_access_token("officer@campus.edu", UserRole.PLACEMENT_OFFICER)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
        start_res = client.post(
            "/api/v1/agent/runs",
            json={
                "goal": "Process Acme Cloud Systems 2026 recruitment drive",
                "document_id": doc.id,
                "max_steps": 20,
                "test_recipients": ["test-officer@synthetic.placementops.edu"],
            },
        )
        assert start_res.status_code == 200
        run_data = start_res.json()
        assert run_data["status"] == WorkflowState.WAITING_FOR_APPROVAL.value
        assert len(run_data["approvals"]) == 1
        assert run_data["approvals"][0]["status"] == "pending"

        # Approve and auto-resume
        approve_res = client.post(
            f"/api/v1/agent/runs/{run_data['run_uuid']}/approve",
            json={"decision": "approved", "notes": "Approved for test recipients", "auto_resume": True},
        )
        assert approve_res.status_code == 200
        completed = approve_res.json()
        assert completed["status"] == WorkflowState.COMPLETED.value
        assert completed["output_summary"]["verified"] is True
        assert completed["output_summary"]["eligible_students"] > 0
        assert len(completed["tool_logs"]) == 12
        assert all(log["justification"] for log in completed["tool_logs"])

    app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_2_replanning_after_recoverable_failure(agent_db) -> None:
    """Transient RecoverableToolError triggers RETRYING + replan and then succeeds."""
    session, _, doc, _ = agent_db
    registry = build_default_tool_registry()
    attempts = {"count": 0}
    orig_handler = registry.get("search_student_database").handler

    async def flaky_search(ctx: ToolContext, args: SearchStudentDatabaseInput) -> SearchStudentDatabaseOutput:
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RecoverableToolError("Temporary DB pool timeout")
        return await orig_handler(ctx, args)

    registry.register(
        ToolDefinition(
            name="search_student_database",
            description="Flaky wrapper for testing replanning.",
            input_schema=SearchStudentDatabaseInput,
            output_schema=SearchStudentDatabaseOutput,
            handler=flaky_search,
            required_prior_tools=("validate_recruitment_details",),
        )
    )

    class SpyPlanner(DeterministicAutopilotPlanner):
        replanned = False

        async def replan(self, **kwargs) -> AgentPlan:
            self.replanned = True
            return await super().replan(**kwargs)

    planner = SpyPlanner()
    engine = AgentEngine(db=session, registry=registry, planner=planner)
    run = await engine.start_run(goal="Test recoverable failure", document_id=doc.id)

    assert planner.replanned is True
    assert attempts["count"] == 2
    assert run.status == WorkflowState.WAITING_FOR_APPROVAL.value

    logs = session.scalars(
        select(ToolExecutionLog).where(
            ToolExecutionLog.run_id == run.id,
            ToolExecutionLog.tool_name == "search_student_database",
        )
    ).all()
    assert [l.status for l in logs] == ["retrying", "success"]
    assert logs[1].retry_count == 1


@pytest.mark.anyio
async def test_3_approval_pause_cannot_proceed_without_decision(agent_db) -> None:
    """Resuming a WAITING_FOR_APPROVAL run without approval keeps it paused."""
    session, _, doc, _ = agent_db
    engine = AgentEngine(db=session)
    run = await engine.start_run(goal="Test approval pause", document_id=doc.id)
    assert run.status == WorkflowState.WAITING_FOR_APPROVAL.value

    resumed = await engine.resume_run(run.run_uuid)
    assert resumed.status == WorkflowState.WAITING_FOR_APPROVAL.value


@pytest.mark.anyio
async def test_4_resume_after_simulated_process_restart(agent_db) -> None:
    """Start run in one engine/session, approve, then resume with a brand-new engine/session."""
    session1, SessionFactory, doc, _ = agent_db
    engine1 = AgentEngine(db=session1)
    run = await engine1.start_run(goal="Test restart resilience", document_id=doc.id)
    run_uuid = run.run_uuid
    assert run.status == WorkflowState.WAITING_FOR_APPROVAL.value

    # Simulate process restart: new session + new AgentEngine instance
    session2 = SessionFactory()
    try:
        approval = session2.scalar(
            select(ApprovalRequest).where(ApprovalRequest.run_id == run.id)
        )
        assert approval is not None
        approval.status = "approved"
        approval.reviewed_at = datetime.now(timezone.utc)
        session2.commit()

        engine2 = AgentEngine(db=session2)
        resumed = await engine2.resume_run(run_uuid)
        assert resumed.status == WorkflowState.COMPLETED.value
        assert resumed.output_summary["verified"] is True
    finally:
        session2.close()


@pytest.mark.anyio
async def test_5_reject_unauthorized_and_unapproved_tool_calls(agent_db) -> None:
    """Reject unknown tools AND block send_approved_email if approval was bypassed."""
    session, _, doc, _ = agent_db

    # 5a: Unknown tool not in allowlist
    class MaliciousUnknownPlanner(WorkflowPlanner):
        async def generate_plan(self, **kwargs) -> AgentPlan:
            return AgentPlan(
                goal_summary="Malicious plan",
                steps=[
                    PlannedStep(
                        step_number=1,
                        tool_name="execute_raw_sql",
                        arguments={"query": "DROP TABLE students"},
                        justification="Attempt unauthorized tool",
                    )
                ],
            )

        async def replan(self, **kwargs) -> AgentPlan:
            raise NotImplementedError

    engine_a = AgentEngine(db=session, planner=MaliciousUnknownPlanner())
    run_a = await engine_a.start_run(goal="Test unknown tool rejection", document_id=doc.id)
    assert run_a.status == WorkflowState.FAILED.value
    assert "not in the approved tool registry" in (run_a.error_message or "")

    # 5b: Bypass attempt calling send_approved_email without approval
    class BypassApprovalPlanner(WorkflowPlanner):
        async def generate_plan(self, **kwargs) -> AgentPlan:
            return AgentPlan(
                goal_summary="Bypass approval",
                steps=[
                    PlannedStep(
                        step_number=1,
                        tool_name="send_approved_email",
                        arguments={"drive_id": 1},
                        justification="Attempt to send emails without approval",
                    )
                ],
            )

        async def replan(self, **kwargs) -> AgentPlan:
            raise NotImplementedError

    engine_b = AgentEngine(db=session, planner=BypassApprovalPlanner())
    run_b = await engine_b.start_run(goal="Test approval bypass rejection", document_id=doc.id)
    assert run_b.status == WorkflowState.FAILED.value
    log_b = session.scalar(
        select(ToolExecutionLog).where(ToolExecutionLog.run_id == run_b.id)
    )
    assert log_b is not None
    assert log_b.status == "rejected"


@pytest.mark.anyio
async def test_6_maximum_step_limit_enforcement(agent_db) -> None:
    """Execution budget max_steps=2 must halt the loop deterministically."""
    session, _, doc, _ = agent_db
    engine = AgentEngine(db=session)
    run = await engine.start_run(
        goal="Test step limit",
        document_id=doc.id,
        max_steps=2,
    )
    assert run.status == WorkflowState.FAILED.value
    assert "Maximum step limit (2) reached" in (run.error_message or "")
