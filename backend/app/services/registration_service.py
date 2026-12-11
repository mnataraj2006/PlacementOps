"""Registration tracking service with signed, expiring JWT links for synthetic students."""

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.timezone import ensure_utc, format_ist
from app.models.agent import Notification, ScheduledJob
from app.models.recruitment import EligibilityResult, RecruitmentDrive, Registration
from app.models.student import Student


def create_registration_token(
    *,
    drive_id: int,
    student_id: int,
    expires_at: datetime,
    settings: Settings | None = None,
) -> str:
    """Create a signed, expiring JWT token for a student's drive registration link."""
    cfg = settings or get_settings()
    payload = {
        "purpose": "drive_registration",
        "drive_id": drive_id,
        "student_id": student_id,
        "exp": ensure_utc(expires_at),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, cfg.JWT_SECRET_KEY, algorithm=cfg.JWT_ALGORITHM)


def verify_registration_token(
    token: str,
    settings: Settings | None = None,
) -> tuple[int, int]:
    """Verify a signed registration token and return (drive_id, student_id)."""
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(token, cfg.JWT_SECRET_KEY, algorithms=[cfg.JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise ValueError("Invalid or expired registration link.") from exc

    if payload.get("purpose") != "drive_registration":
        raise ValueError("Invalid registration token purpose.")

    return int(payload["drive_id"]), int(payload["student_id"])


class RegistrationService:
    """Manages invited, registered, and pending students and deadline/reminder tracking."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()

    def invite_eligible_students(
        self,
        drive_id: int,
        *,
        expires_hours: int = 72,
    ) -> list[dict[str, Any]]:
        """Generate signed, expiring registration links and invited records for eligible students."""
        drive = self.db.scalar(
            select(RecruitmentDrive).where(RecruitmentDrive.id == drive_id)
        )
        if drive is None:
            raise ValueError(f"RecruitmentDrive {drive_id} not found.")

        now_utc = datetime.now(timezone.utc)
        expires_at = ensure_utc(drive.registration_deadline) or (
            now_utc + timedelta(hours=expires_hours)
        )
        if expires_at <= now_utc:
            expires_at = now_utc + timedelta(hours=expires_hours)

        eligible_rows = self.db.scalars(
            select(EligibilityResult).where(
                EligibilityResult.drive_id == drive.id,
                EligibilityResult.decision == "ELIGIBLE",
            )
        ).all()

        invites: list[dict[str, Any]] = []
        for elig in eligible_rows:
            reg = self.db.scalar(
                select(Registration).where(
                    Registration.drive_id == drive.id,
                    Registration.student_id == elig.student_id,
                )
            )
            if reg is None:
                reg = Registration(
                    drive_id=drive.id,
                    student_id=elig.student_id,
                    status="invited",
                    registered_at=now_utc,
                )
                self.db.add(reg)

            token = create_registration_token(
                drive_id=drive.id,
                student_id=elig.student_id,
                expires_at=expires_at,
                settings=self.settings,
            )
            invites.append(
                {
                    "student_id": elig.student_id,
                    "registration_url": f"/api/v1/registrations/confirm?token={token}",
                    "expires_at_utc": expires_at.isoformat(),
                    "expires_at_ist": format_ist(expires_at),
                }
            )

        self.db.commit()
        return invites

    def confirm_registration(self, token: str) -> dict[str, Any]:
        """Confirm a student's registration using a signed, expiring token."""
        drive_id, student_id = verify_registration_token(token, settings=self.settings)
        drive = self.db.scalar(
            select(RecruitmentDrive).where(RecruitmentDrive.id == drive_id)
        )
        if drive is None:
            raise ValueError("Recruitment drive not found.")

        student = self.db.scalar(select(Student).where(Student.id == student_id))
        if student is None:
            raise ValueError("Student not found.")

        now_utc = datetime.now(timezone.utc)
        reg = self.db.scalar(
            select(Registration).where(
                Registration.drive_id == drive_id,
                Registration.student_id == student_id,
            )
        )
        if reg is None:
            reg = Registration(
                drive_id=drive_id,
                student_id=student_id,
                status="registered",
                registered_at=now_utc,
            )
            self.db.add(reg)
        else:
            reg.status = "registered"
            reg.registered_at = now_utc

        self.db.commit()
        return {
            "drive_id": drive_id,
            "student_id": student_id,
            "registration_number": student.registration_number,
            "status": "registered",
            "registered_at_utc": now_utc.isoformat(),
            "registered_at_ist": format_ist(now_utc),
        }

    def get_drive_summary(self, drive_id: int) -> dict[str, Any]:
        """Return invited, registered, pending counts, deadline, and reminder status."""
        drive = self.db.scalar(
            select(RecruitmentDrive).where(RecruitmentDrive.id == drive_id)
        )
        if drive is None:
            raise ValueError(f"RecruitmentDrive {drive_id} not found.")

        eligible_ids = {
            e.student_id
            for e in self.db.scalars(
                select(EligibilityResult).where(
                    EligibilityResult.drive_id == drive.id,
                    EligibilityResult.decision == "ELIGIBLE",
                )
            ).all()
        }

        regs = self.db.scalars(
            select(Registration).where(Registration.drive_id == drive.id)
        ).all()
        registered_ids = {r.student_id for r in regs if r.status == "registered"}
        invited_ids = {r.student_id for r in regs} | eligible_ids
        pending_ids = invited_ids - registered_ids

        reminder_notifs = self.db.scalars(
            select(Notification).where(
                Notification.drive_id == drive.id,
                Notification.status == "reminder_draft",
            )
        ).all()
        job = self.db.scalar(
            select(ScheduledJob).where(
                ScheduledJob.drive_id == drive.id,
                ScheduledJob.job_type == "deadline_reminder",
            )
        )

        return {
            "drive_id": drive.id,
            "drive_code": drive.drive_code,
            "title": drive.title,
            "invited_count": len(invited_ids),
            "registered_count": len(registered_ids),
            "pending_count": len(pending_ids),
            "registered_student_ids": sorted(registered_ids),
            "pending_student_ids": sorted(pending_ids),
            "registration_deadline_utc": (
                ensure_utc(drive.registration_deadline).isoformat()
                if drive.registration_deadline
                else None
            ),
            "registration_deadline_ist": format_ist(drive.registration_deadline),
            "reminder_status": {
                "job_status": job.status if job else "not_scheduled",
                "next_run_ist": format_ist(job.next_run_at) if job else None,
                "reminders_prepared": len(reminder_notifs),
            },
        }
