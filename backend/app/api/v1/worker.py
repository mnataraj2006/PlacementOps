"""Durable background worker inspection and manual tick endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import UserRole, require_roles
from app.core.timezone import ensure_utc, format_ist
from app.db.session import get_db
from app.models.agent import ScheduledJob
from app.scheduler.worker import run_worker_tick

router = APIRouter(prefix="/worker", tags=["worker"])


@router.get("/jobs")
def list_scheduled_jobs(
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List persistent background jobs with UTC and Asia/Kolkata timestamps."""
    jobs = db.scalars(select(ScheduledJob).order_by(ScheduledJob.id.desc())).all()
    return [
        {
            "id": j.id,
            "job_key": j.job_key,
            "job_type": j.job_type,
            "drive_id": j.drive_id,
            "status": j.status,
            "retry_count": j.retry_count,
            "locked_by": j.locked_by,
            "next_run_at_utc": ensure_utc(j.next_run_at).isoformat() if j.next_run_at else None,
            "next_run_at_ist": format_ist(j.next_run_at),
            "last_run_at_ist": format_ist(j.last_run_at),
            "expires_at_ist": format_ist(j.expires_at),
            "last_error": j.last_error,
        }
        for j in jobs
    ]


@router.post("/tick")
async def trigger_worker_tick(
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER)),
    db: Session = Depends(get_db),
) -> dict:
    """Execute one durable background worker cycle on demand."""
    return await run_worker_tick(db)
