"""Approval Center endpoints with RBAC, expiration, double-approval protection, and audit history."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.engine import AgentEngine
from app.agent.schemas import (
    AgentRunDetailOut,
    ApprovalActionRequest,
    ApprovalRequestOut,
)
from app.api.v1.agent import _build_run_detail
from app.core.security import UserRole, require_roles
from app.db.session import get_db
from app.models.agent import AgentRun, ApprovalRequest
from app.models.user import AuditLog
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _approval_to_out(a: ApprovalRequest) -> ApprovalRequestOut:
    return ApprovalRequestOut(
        id=a.id,
        run_id=a.run_id,
        drive_id=a.drive_id,
        action_type=a.action_type,
        status=a.status,
        payload_hash=a.payload_hash,
        requirement_version=a.requirement_version,
        expires_at=a.expires_at,
        payload_preview=a.payload_preview,
        reviewer_notes=a.reviewer_notes,
        reviewed_at=a.reviewed_at,
        created_at=a.created_at,
    )


@router.get("", response_model=list[ApprovalRequestOut])
def list_approvals(
    status_filter: str | None = Query(default=None, description="Filter by status (pending, approved, rejected, etc.)"),
    limit: int = Query(default=50, ge=1, le=200),
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> list[ApprovalRequestOut]:
    """List approval requests newest-first for the Approval Center."""
    stmt = select(ApprovalRequest).order_by(ApprovalRequest.id.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(ApprovalRequest.status == status_filter.strip().lower())
    rows = db.scalars(stmt).all()
    return [_approval_to_out(r) for r in rows]


@router.get("/audit-history", response_model=list[dict])
def get_approval_audit_history(
    limit: int = Query(default=50, ge=1, le=200),
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Return approval-related audit log entries newest-first."""
    logs = db.scalars(
        select(AuditLog)
        .where(AuditLog.entity_type == "approval_request")
        .order_by(AuditLog.id.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": l.id,
            "action": l.action,
            "entity_id": l.entity_id,
            "actor_type": l.actor_type,
            "details": l.details,
            "created_at": l.created_at,
        }
        for l in logs
    ]


@router.post("/{approval_id}/decide", response_model=AgentRunDetailOut)
async def decide_approval(
    approval_id: int,
    payload: ApprovalActionRequest,
    token_payload: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER)),
    db: Session = Depends(get_db),
) -> AgentRunDetailOut:
    """Placement-officer-only endpoint to approve, reject, request modifications, or cancel."""
    approval = db.scalar(
        select(ApprovalRequest).where(ApprovalRequest.id == approval_id)
    )
    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ApprovalRequest {approval_id} not found.",
        )

    if approval.status not in {"pending", "modifications_requested"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"ApprovalRequest {approval_id} is already finalized with status '{approval.status}'.",
        )

    now_utc = datetime.now(timezone.utc)
    if approval.expires_at is not None:
        exp = approval.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now_utc:
            approval.status = "expired"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="ApprovalRequest has expired.",
            )

    approval.status = payload.decision
    approval.reviewer_notes = payload.notes
    approval.reviewed_at = now_utc

    record_audit_event(
        db,
        actor_type=f"user:{token_payload.get('sub', 'officer')}",
        action=f"approval_{payload.decision}",
        entity_type="approval_request",
        entity_id=str(approval.id),
        details={
            "run_id": approval.run_id,
            "drive_id": approval.drive_id,
            "decision": payload.decision,
            "notes": payload.notes,
            "payload_hash": approval.payload_hash,
        },
        commit=True,
    )

    run = db.scalar(select(AgentRun).where(AgentRun.id == approval.run_id))
    if run is None:
        raise HTTPException(status_code=404, detail="Associated AgentRun not found.")

    if payload.auto_resume and payload.decision in {"approved", "rejected", "cancelled"}:
        engine = AgentEngine(db=db)
        run = await engine.resume_run(run.run_uuid)

    return _build_run_detail(db, run)
