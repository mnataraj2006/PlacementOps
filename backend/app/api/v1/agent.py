"""Autonomous agent run execution, inspection, approval, and resume endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.engine import AgentEngine
from app.agent.schemas import (
    AgentRunCreate,
    AgentRunDetailOut,
    AgentRunSummaryOut,
    AgentTaskOut,
    ApprovalActionRequest,
    ApprovalRequestOut,
    ToolExecutionLogOut,
)
from app.agent.states import WorkflowState
from app.db.session import get_db
from app.models.agent import AgentRun, AgentTask, ApprovalRequest, ToolExecutionLog

router = APIRouter(prefix="/agent", tags=["agent"])


def _build_run_detail(db: Session, run: AgentRun) -> AgentRunDetailOut:
    tasks = db.scalars(
        select(AgentTask)
        .where(AgentTask.run_id == run.id)
        .order_by(AgentTask.step_number.asc())
    ).all()
    logs = db.scalars(
        select(ToolExecutionLog)
        .where(ToolExecutionLog.run_id == run.id)
        .order_by(ToolExecutionLog.id.asc())
    ).all()
    approvals = db.scalars(
        select(ApprovalRequest)
        .where(ApprovalRequest.run_id == run.id)
        .order_by(ApprovalRequest.id.asc())
    ).all()

    return AgentRunDetailOut(
        id=run.id,
        run_uuid=run.run_uuid,
        drive_id=run.drive_id,
        status=run.status,
        current_step=run.current_step,
        total_steps=run.total_steps,
        error_message=run.error_message,
        started_at=run.started_at,
        completed_at=run.completed_at,
        created_at=run.created_at,
        input_payload=run.input_payload,
        output_summary=run.output_summary,
        tasks=[
            AgentTaskOut(
                id=t.id,
                step_number=t.step_number,
                task_name=t.task_name,
                status=t.status,
                attempt_count=t.attempt_count,
                max_attempts=t.max_attempts,
                input_data=t.input_data,
                output_data=t.output_data,
                error_message=t.error_message,
                started_at=t.started_at,
                completed_at=t.completed_at,
            )
            for t in tasks
        ],
        tool_logs=[
            ToolExecutionLogOut(
                id=l.id,
                run_id=l.run_id,
                task_id=l.task_id,
                tool_name=l.tool_name,
                status=l.status,
                request_payload=l.request_payload,
                response_payload=l.response_payload,
                duration_ms=l.duration_ms,
                justification=l.justification,
                retry_count=l.retry_count,
                error_message=l.error_message,
                created_at=l.created_at,
            )
            for l in logs
        ],
        approvals=[
            ApprovalRequestOut(
                id=a.id,
                action_type=a.action_type,
                status=a.status,
                payload_preview=a.payload_preview,
                reviewer_notes=a.reviewer_notes,
                reviewed_at=a.reviewed_at,
                created_at=a.created_at,
            )
            for a in approvals
        ],
    )


@router.post("/runs", response_model=AgentRunDetailOut)
async def start_agent_run(
    payload: AgentRunCreate,
    db: Session = Depends(get_db),
) -> AgentRunDetailOut:
    """Start an autonomous recruitment workflow run."""
    engine = AgentEngine(db=db)
    run = await engine.start_run(
        goal=payload.goal,
        document_id=payload.document_id,
        max_steps=payload.max_steps,
        test_recipients=payload.test_recipients,
    )
    return _build_run_detail(db, run)


@router.get("/runs", response_model=list[AgentRunSummaryOut])
def list_agent_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[AgentRunSummaryOut]:
    """List autonomous agent runs newest-first."""
    runs = db.scalars(
        select(AgentRun).order_by(AgentRun.id.desc()).limit(limit).offset(offset)
    ).all()
    return [
        AgentRunSummaryOut(
            id=r.id,
            run_uuid=r.run_uuid,
            drive_id=r.drive_id,
            status=r.status,
            current_step=r.current_step,
            total_steps=r.total_steps,
            error_message=r.error_message,
            started_at=r.started_at,
            completed_at=r.completed_at,
            created_at=r.created_at,
        )
        for r in runs
    ]


@router.get("/runs/{run_uuid}", response_model=AgentRunDetailOut)
def get_agent_run_detail(
    run_uuid: str,
    db: Session = Depends(get_db),
) -> AgentRunDetailOut:
    """Inspect a run's state, tasks, approval requests, and tool execution traces."""
    run = db.scalar(select(AgentRun).where(AgentRun.run_uuid == run_uuid))
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"AgentRun '{run_uuid}' not found.",
        )
    return _build_run_detail(db, run)


@router.post("/runs/{run_uuid}/approve", response_model=AgentRunDetailOut)
async def approve_or_reject_run(
    run_uuid: str,
    payload: ApprovalActionRequest,
    db: Session = Depends(get_db),
) -> AgentRunDetailOut:
    """Record placement officer approval/rejection and optionally resume the workflow."""
    run = db.scalar(select(AgentRun).where(AgentRun.run_uuid == run_uuid))
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"AgentRun '{run_uuid}' not found.",
        )

    pending = db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.run_id == run.id,
            ApprovalRequest.status == "pending",
        )
    )
    if pending is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No pending approval request found for this run.",
        )

    pending.status = payload.decision
    pending.reviewer_notes = payload.notes
    pending.reviewed_at = datetime.now(timezone.utc)
    db.commit()

    if payload.auto_resume:
        engine = AgentEngine(db=db)
        run = await engine.resume_run(run_uuid)

    return _build_run_detail(db, run)


@router.post("/runs/{run_uuid}/resume", response_model=AgentRunDetailOut)
async def resume_agent_run(
    run_uuid: str,
    db: Session = Depends(get_db),
) -> AgentRunDetailOut:
    """Resume a paused or interrupted workflow run from persisted state."""
    engine = AgentEngine(db=db)
    try:
        run = await engine.resume_run(run_uuid)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return _build_run_detail(db, run)


@router.post("/runs/{run_uuid}/cancel", response_model=AgentRunDetailOut)
def cancel_agent_run(
    run_uuid: str,
    db: Session = Depends(get_db),
) -> AgentRunDetailOut:
    """Cancel an active or paused workflow run."""
    run = db.scalar(select(AgentRun).where(AgentRun.run_uuid == run_uuid))
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"AgentRun '{run_uuid}' not found.",
        )
    run.status = WorkflowState.CANCELLED.value
    run.completed_at = datetime.now(timezone.utc)
    db.commit()
    return _build_run_detail(db, run)
