"""Service layer for deterministic drive eligibility evaluation, versioning, and CSV export."""

from collections import Counter
import csv
from datetime import datetime, timezone
import io

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.recruitment import EligibilityResult, RecruitmentDrive
from app.models.student import Student
from app.schemas.eligibility import (
    DriveRequirementsUpdate,
    DriveSummaryOut,
    EligibilityEvaluationSummary,
    RuleOutcome,
    StudentEligibilityOut,
)
from app.services.eligibility.rules import evaluate_student_against_drive


class EligibilityService:
    """Coordinates deterministic eligibility evaluation, requirement versioning, and exports."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_drives(self) -> list[DriveSummaryOut]:
        """List all recruitment drives newest-first."""
        drives = self.db.scalars(
            select(RecruitmentDrive).order_by(RecruitmentDrive.id.desc())
        ).all()
        return [self._drive_to_schema(d) for d in drives]

    def evaluate_drive(
        self,
        drive_id: int,
        *,
        run_id: int | None = None,
        persist: bool = True,
    ) -> EligibilityEvaluationSummary:
        """Evaluate all students deterministically for a drive and optionally persist."""
        drive = self.db.scalar(
            select(RecruitmentDrive).where(RecruitmentDrive.id == drive_id)
        )
        if drive is None:
            raise ValueError(f"RecruitmentDrive {drive_id} not found.")

        students = list(
            self.db.scalars(
                select(Student).options(selectinload(Student.skills)).order_by(Student.id.asc())
            ).all()
        )
        now_utc = datetime.now(timezone.utc)
        items: list[StudentEligibilityOut] = []
        reason_counter: Counter[str] = Counter()

        for student in students:
            result = evaluate_student_against_drive(student, drive)
            if result.decision == "NOT_ELIGIBLE":
                for r in result.reasons:
                    reason_counter[r] += 1

            rule_dicts = [o.model_dump() for o in result.rule_outcomes]

            if persist:
                existing = self.db.scalar(
                    select(EligibilityResult).where(
                        EligibilityResult.drive_id == drive.id,
                        EligibilityResult.student_id == student.id,
                    )
                )
                if existing is None:
                    self.db.add(
                        EligibilityResult(
                            drive_id=drive.id,
                            student_id=student.id,
                            run_id=run_id,
                            is_eligible=result.is_eligible,
                            decision=result.decision,
                            requirement_version=drive.requirement_version,
                            reasons=result.reasons,
                            rule_outcomes=rule_dicts,
                            evaluated_at=now_utc,
                        )
                    )
                else:
                    existing.run_id = run_id
                    existing.is_eligible = result.is_eligible
                    existing.decision = result.decision
                    existing.requirement_version = drive.requirement_version
                    existing.reasons = result.reasons
                    existing.rule_outcomes = rule_dicts
                    existing.evaluated_at = now_utc

            items.append(
                StudentEligibilityOut(
                    student_id=student.id,
                    registration_number=student.registration_number,
                    full_name=student.full_name,
                    department=student.department,
                    graduation_year=student.graduation_year,
                    cgpa=student.cgpa,
                    active_backlogs=student.active_backlogs,
                    placement_status=student.placement_status,
                    decision=result.decision,  # type: ignore[arg-type]
                    is_eligible=result.is_eligible,
                    requirement_version=drive.requirement_version,
                    reasons=result.reasons,
                    rule_outcomes=result.rule_outcomes,
                    evaluated_at=now_utc,
                )
            )

        if persist:
            self.db.commit()

        return self._build_summary(drive, items, dict(reason_counter))

    def get_drive_results(
        self,
        drive_id: int,
        *,
        decision_filter: str | None = None,
    ) -> EligibilityEvaluationSummary:
        """Load persisted eligibility results for a drive."""
        drive = self.db.scalar(
            select(RecruitmentDrive).where(RecruitmentDrive.id == drive_id)
        )
        if drive is None:
            raise ValueError(f"RecruitmentDrive {drive_id} not found.")

        rows = self.db.execute(
            select(EligibilityResult, Student)
            .join(Student, EligibilityResult.student_id == Student.id)
            .where(EligibilityResult.drive_id == drive.id)
            .order_by(Student.id.asc())
        ).all()

        reason_counter: Counter[str] = Counter()
        all_items: list[StudentEligibilityOut] = []

        for elig, student in rows:
            if elig.decision == "NOT_ELIGIBLE":
                for r in elig.reasons or []:
                    reason_counter[r] += 1

            all_items.append(
                StudentEligibilityOut(
                    student_id=student.id,
                    registration_number=student.registration_number,
                    full_name=student.full_name,
                    department=student.department,
                    graduation_year=student.graduation_year,
                    cgpa=student.cgpa,
                    active_backlogs=student.active_backlogs,
                    placement_status=student.placement_status,
                    decision=elig.decision,  # type: ignore[arg-type]
                    is_eligible=elig.is_eligible,
                    requirement_version=elig.requirement_version,
                    reasons=elig.reasons or [],
                    rule_outcomes=[RuleOutcome.model_validate(o) for o in (elig.rule_outcomes or [])],
                    evaluated_at=elig.evaluated_at,
                )
            )

        summary = self._build_summary(drive, all_items, dict(reason_counter))
        if decision_filter:
            normalized = decision_filter.strip().upper()
            summary.items = [i for i in summary.items if i.decision == normalized]
        return summary

    def update_requirements(
        self,
        drive_id: int,
        payload: DriveRequirementsUpdate,
    ) -> EligibilityEvaluationSummary:
        """Update authorized drive requirements, increment version, and re-evaluate."""
        drive = self.db.scalar(
            select(RecruitmentDrive).where(RecruitmentDrive.id == drive_id)
        )
        if drive is None:
            raise ValueError(f"RecruitmentDrive {drive_id} not found.")

        if payload.min_cgpa is not None:
            drive.min_cgpa = payload.min_cgpa
        if payload.min_class_10_percentage is not None:
            drive.min_class_10_percentage = payload.min_class_10_percentage
        if payload.min_class_12_percentage is not None:
            drive.min_class_12_percentage = payload.min_class_12_percentage
        if payload.max_backlogs is not None:
            drive.max_backlogs = payload.max_backlogs
        if payload.allow_already_placed is not None:
            drive.allow_already_placed = payload.allow_already_placed
        if payload.allowed_departments is not None:
            drive.allowed_departments = payload.allowed_departments
        if payload.eligible_graduation_years is not None:
            drive.eligible_graduation_years = payload.eligible_graduation_years
        if payload.required_skills is not None:
            drive.required_skills = payload.required_skills

        drive.requirement_version += 1
        self.db.commit()

        if payload.auto_reevaluate:
            return self.evaluate_drive(drive.id, persist=True)
        return self.get_drive_results(drive.id)

    def export_results_csv(self, drive_id: int) -> tuple[str, str]:
        """Export persisted eligibility results for a drive as CSV text."""
        summary = self.get_drive_results(drive_id)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "drive_code",
            "requirement_version",
            "student_id",
            "registration_number",
            "full_name",
            "department",
            "graduation_year",
            "cgpa",
            "active_backlogs",
            "placement_status",
            "decision",
            "reasons",
        ])
        for item in summary.items:
            writer.writerow([
                summary.drive.drive_code,
                item.requirement_version,
                item.student_id,
                item.registration_number,
                item.full_name,
                item.department,
                item.graduation_year,
                f"{item.cgpa:.2f}",
                item.active_backlogs,
                item.placement_status,
                item.decision,
                " | ".join(item.reasons),
            ])
        filename = f"eligibility_{summary.drive.drive_code}_v{summary.requirement_version}.csv"
        return buf.getvalue(), filename

    @staticmethod
    def _drive_to_schema(drive: RecruitmentDrive) -> DriveSummaryOut:
        return DriveSummaryOut(
            id=drive.id,
            drive_code=drive.drive_code,
            title=drive.title,
            job_role=drive.job_role,
            min_cgpa=drive.min_cgpa,
            min_class_10_percentage=drive.min_class_10_percentage,
            min_class_12_percentage=drive.min_class_12_percentage,
            max_backlogs=drive.max_backlogs,
            allow_already_placed=drive.allow_already_placed,
            allowed_departments=drive.allowed_departments or [],
            eligible_graduation_years=drive.eligible_graduation_years or [],
            required_skills=drive.required_skills or [],
            requirement_version=drive.requirement_version,
            status=drive.status,
        )

    def _build_summary(
        self,
        drive: RecruitmentDrive,
        items: list[StudentEligibilityOut],
        exclusion_reasons: dict[str, int],
    ) -> EligibilityEvaluationSummary:
        eligible_count = sum(1 for i in items if i.decision == "ELIGIBLE")
        not_eligible_count = sum(1 for i in items if i.decision == "NOT_ELIGIBLE")
        needs_review_count = sum(1 for i in items if i.decision == "NEEDS_REVIEW")
        return EligibilityEvaluationSummary(
            drive=self._drive_to_schema(drive),
            requirement_version=drive.requirement_version,
            total_evaluated=len(items),
            eligible_count=eligible_count,
            not_eligible_count=not_eligible_count,
            needs_review_count=needs_review_count,
            exclusion_reasons_breakdown=exclusion_reasons,
            items=items,
        )
