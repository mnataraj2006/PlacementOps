"""Security event dashboard and tamper-evident audit chain verification endpoints."""

import json
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import UserRole, require_roles
from app.db.session import get_db
from app.models.agent import ToolExecutionLog
from app.models.user import AuditLog
from app.services.audit_service import verify_audit_chain

router = APIRouter(prefix="/security", tags=["security"])


@router.get("/events")
def list_security_events(
    limit: int = Query(default=50, ge=1, le=200),
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> dict:
    """Return blocked requests, rejected tool calls, and policy violations."""
    rejected_tools = db.scalars(
        select(ToolExecutionLog)
        .where(ToolExecutionLog.status == "rejected")
        .order_by(ToolExecutionLog.id.desc())
        .limit(limit)
    ).all()

    security_audits = db.scalars(
        select(AuditLog)
        .where(AuditLog.entity_type.in_(["security_policy", "approval_request"]))
        .order_by(AuditLog.id.desc())
        .limit(limit)
    ).all()

    return {
        "blocked_tool_calls": [
            {
                "id": t.id,
                "run_id": t.run_id,
                "tool_name": t.tool_name,
                "error_message": t.error_message,
                "created_at": t.created_at,
            }
            for t in rejected_tools
        ],
        "audit_events": [
            {
                "id": a.id,
                "action": a.action,
                "actor_type": a.actor_type,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "details": a.details,
                "record_hash": a.record_hash,
                "created_at": a.created_at,
            }
            for a in security_audits
        ],
    }


@router.get("/audit-verify")
def verify_audit_integrity(
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> dict:
    """Verify the tamper-evident SHA-256 hash chain across audit_logs."""
    return verify_audit_chain(db)


@router.get("/benchmark")
def get_benchmark_results(
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.AUDITOR)),
) -> dict:
    """Return actual measured benchmark results exported by scripts/run_benchmark.py."""
    report_path = Path(__file__).resolve().parents[3] / "reports" / "benchmark_results.json"
    if not report_path.exists():
        return {"available": False, "message": "Run backend/scripts/run_benchmark.py to generate."}
    data = json.loads(report_path.read_text(encoding="utf-8"))
    return {"available": True, **data}
