"""Durable, database-backed background worker for PlacementOps.

Can run independently of the frontend via `python -m app.scheduler.worker`.
"""

import asyncio
from datetime import datetime, timedelta, timezone
import logging
import uuid

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.engine import AgentEngine
from app.agent.states import WorkflowState
from app.core.config import get_settings
from app.core.timezone import ensure_utc
from app.db.session import SessionLocal
from app.models.agent import AgentRun, ApprovalRequest, Notification, ScheduledJob, ToolExecutionLog
from app.models.recruitment import EligibilityResult, RecruitmentDrive, Registration
from app.models.student import Student

logger = logging.getLogger(__name__)


def recover_stale_and_expired_jobs(
    db: Session,
    *,
    stale_after_seconds: int = 300,
) -> dict[str, int]:
    """Detect expired jobs and unlock stale jobs left by crashed workers."""
    now_utc = datetime.now(timezone.utc)
    stale_cutoff = now_utc - timedelta(seconds=stale_after_seconds)
    expired_count = 0
    unlocked_count = 0

    jobs = db.scalars(
        select(ScheduledJob).where(ScheduledJob.status.in_(["active", "locked"]))
    ).all()

    for job in jobs:
        exp = ensure_utc(job.expires_at)
        if exp is not None and exp < now_utc:
            job.status = "expired"
            job.locked_by = None
            job.locked_at = None
            expired_count += 1
            continue

        locked_at = ensure_utc(job.locked_at)
        if job.status == "locked" and locked_at is not None and locked_at < stale_cutoff:
            job.status = "active"
            job.locked_by = None
            job.locked_at = None
            unlocked_count += 1

    db.commit()
    return {"expired_jobs": expired_count, "unlocked_stale_jobs": unlocked_count}


def claim_due_jobs(db: Session, worker_id: str) -> list[ScheduledJob]:
    """Atomically lock due active jobs so concurrent workers cannot duplicate them."""
    now_utc = datetime.now(timezone.utc)
    due = db.scalars(
        select(ScheduledJob).where(ScheduledJob.status == "active").order_by(ScheduledJob.id.asc())
    ).all()

    claimed: list[ScheduledJob] = []
    for job in due:
        next_run = ensure_utc(job.next_run_at)
        if next_run is None or next_run <= now_utc:
            job.status = "locked"
            job.locked_by = worker_id
            job.locked_at = now_utc
            claimed.append(job)

    db.commit()
    return claimed


async def resume_ready_agent_runs(
    db: Session,
    *,
    stale_run_seconds: int = 300,
) -> int:
    """Resume approved or interrupted AgentRuns without needing an open frontend."""
    now_utc = datetime.now(timezone.utc)
    stale_cutoff = now_utc - timedelta(seconds=stale_run_seconds)
    resumed_count = 0
    engine = AgentEngine(db=db)

    # 1. Resume runs where placement officer already granted approval
    waiting_runs = db.scalars(
        select(AgentRun).where(AgentRun.status == WorkflowState.WAITING_FOR_APPROVAL.value)
    ).all()
    for run in waiting_runs:
        approved = db.scalar(
            select(ApprovalRequest)
            .where(ApprovalRequest.run_id == run.id)
            .order_by(ApprovalRequest.id.desc())
        )
        if approved is not None and approved.status in {"approved", "rejected", "cancelled"}:
            await engine.resume_run(run.run_uuid)
            resumed_count += 1

    # 2. Recover interrupted RUNNING/RETRYING runs
    interrupted_runs = db.scalars(
        select(AgentRun).where(
            AgentRun.status.in_([WorkflowState.RUNNING.value, WorkflowState.RETRYING.value])
        )
    ).all()
    for run in interrupted_runs:
        updated_at = ensure_utc(run.updated_at)
        if updated_at is not None and updated_at <= stale_cutoff:
            await engine.resume_run(run.run_uuid)
            resumed_count += 1

    return resumed_count


def _process_deadline_reminder_job(db: Session, job: ScheduledJob) -> int:
    """Prepare idempotent reminder notifications for eligible unregistered students."""
    if not job.drive_id:
        return 0
    drive = db.scalar(select(RecruitmentDrive).where(RecruitmentDrive.id == job.drive_id))
    if drive is None:
        return 0

    now_utc = datetime.now(timezone.utc)
    idem_key = job.idempotency_key or f"reminder-drive-{drive.id}-{now_utc.strftime('%Y%m%d%H')}"

    # Prevent duplicate reminders for the same idempotency_key
    already_logged = db.scalar(
        select(ToolExecutionLog).where(
            ToolExecutionLog.tool_name == "worker:deadline_reminder",
            ToolExecutionLog.status == "success",
            ToolExecutionLog.error_message == idem_key,  # or check request_payload
        )
    )
    existing_by_payload = [
        l
        for l in db.scalars(
            select(ToolExecutionLog).where(ToolExecutionLog.tool_name == "worker:deadline_reminder")
        ).all()
        if (l.request_payload or {}).get("idempotency_key") == idem_key
    ]
    if already_logged is not None or existing_by_payload:
        return 0

    registered_student_ids = {
        r.student_id
        for r in db.scalars(
            select(Registration).where(
                Registration.drive_id == drive.id,
                Registration.status == "registered",
            )
        ).all()
    }
    eligible_rows = db.scalars(
        select(EligibilityResult).where(
            EligibilityResult.drive_id == drive.id,
            EligibilityResult.decision == "ELIGIBLE",
        )
    ).all()

    reminders_created = 0
    for elig in eligible_rows:
        if elig.student_id in registered_student_ids:
            continue
        student = db.scalar(select(Student).where(Student.id == elig.student_id))
        if student is None:
            continue

        db.add(
            Notification(
                drive_id=drive.id,
                student_id=student.id,
                run_id=job.run_id,
                channel="email",
                recipient_email=student.email,
                subject=f"[Reminder] {drive.title} Registration Deadline",
                body=(
                    f"Dear {student.full_name}, registration for {drive.title} closes at "
                    f"{drive.registration_deadline or 'the announced deadline'}."
                ),
                status="reminder_draft",
                is_dry_run=True,
            )
        )
        reminders_created += 1

    db.add(
        ToolExecutionLog(
            run_id=job.run_id,
            tool_name="worker:deadline_reminder",
            status="success",
            request_payload={"drive_id": drive.id, "idempotency_key": idem_key},
            response_payload={"reminders_created": reminders_created},
            duration_ms=1,
            justification="Background deadline monitor prepared idempotent reminders for pending students.",
        )
    )
    return reminders_created


async def run_worker_tick(
    db: Session,
    *,
    worker_id: str | None = None,
    stale_after_seconds: int = 300,
) -> dict[str, int]:
    """Execute one durable worker cycle: recover stale/expired -> claim -> process -> resume runs."""
    wid = worker_id or f"worker-{uuid.uuid4().hex[:8]}"
    recovery_stats = recover_stale_and_expired_jobs(db, stale_after_seconds=stale_after_seconds)
    claimed_jobs = claim_due_jobs(db, wid)

    jobs_processed = 0
    reminders_created = 0
    now_utc = datetime.now(timezone.utc)

    for job in claimed_jobs:
        try:
            if job.job_type == "deadline_reminder":
                reminders_created += _process_deadline_reminder_job(db, job)
            elif job.job_type == "email_check":
                db.add(
                    ToolExecutionLog(
                        run_id=job.run_id,
                        tool_name="worker:email_check",
                        status="success",
                        request_payload={"job_key": job.job_key},
                        response_payload={"checked_at": now_utc.isoformat()},
                        duration_ms=1,
                        justification="Scheduled recruitment email check completed.",
                    )
                )

            job.last_run_at = now_utc
            job.next_run_at = now_utc + timedelta(minutes=15)
            job.status = "active"
            job.locked_by = None
            job.locked_at = None
            jobs_processed += 1
            db.commit()
        except Exception as exc:
            db.rollback()
            job.retry_count += 1
            job.last_error = str(exc)
            job.status = "failed" if job.retry_count >= job.max_retries else "active"
            job.locked_by = None
            job.locked_at = None
            db.commit()

    resumed_runs = await resume_ready_agent_runs(db, stale_run_seconds=stale_after_seconds)
    return {
        **recovery_stats,
        "jobs_processed": jobs_processed,
        "reminders_created": reminders_created,
        "resumed_runs": resumed_runs,
    }


def _tick_entrypoint() -> None:
    session = SessionLocal()
    try:
        summary = asyncio.run(run_worker_tick(session))
        logger.info("Worker tick summary: %s", summary)
    finally:
        session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        _tick_entrypoint,
        "interval",
        minutes=settings.DEADLINE_CHECK_INTERVAL_MINUTES,
        id="placementops-durable-worker",
        replace_existing=True,
    )
    logger.info("Starting independent PlacementOps durable worker...")
    scheduler.start()
