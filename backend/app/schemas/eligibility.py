"""Pydantic schemas for deterministic eligibility evaluation, versioning, and reporting."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class RuleOutcome(BaseModel):
    """Single deterministic rule evaluation result for a student."""

    rule_name: str
    status: Literal["PASS", "FAIL", "NEEDS_REVIEW", "SKIPPED"]
    expected: str
    actual: str
    reason: str


class StudentEligibilityOut(BaseModel):
    """Eligibility evaluation result for one student on a drive."""

    student_id: int
    registration_number: str
    full_name: str
    department: str
    graduation_year: int
    cgpa: Decimal
    active_backlogs: int
    placement_status: str
    decision: Literal["ELIGIBLE", "NOT_ELIGIBLE", "NEEDS_REVIEW"]
    is_eligible: bool
    requirement_version: int
    reasons: list[str]
    rule_outcomes: list[RuleOutcome]
    evaluated_at: datetime


class DriveSummaryOut(BaseModel):
    """Summary metadata for a recruitment drive."""

    id: int
    drive_code: str
    title: str
    job_role: str
    min_cgpa: Decimal
    min_class_10_percentage: Decimal | None = None
    min_class_12_percentage: Decimal | None = None
    max_backlogs: int
    allow_already_placed: bool
    allowed_departments: list[str] = Field(default_factory=list)
    eligible_graduation_years: list[int] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    requirement_version: int
    status: str


class EligibilityEvaluationSummary(BaseModel):
    """Aggregated eligibility counts, exclusion reasons, and student-level results."""

    drive: DriveSummaryOut
    requirement_version: int
    total_evaluated: int
    eligible_count: int
    not_eligible_count: int
    needs_review_count: int
    exclusion_reasons_breakdown: dict[str, int]
    items: list[StudentEligibilityOut]


class DriveRequirementsUpdate(BaseModel):
    """Authorized update payload for recruitment drive eligibility criteria."""

    min_cgpa: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("10.00"))
    min_class_10_percentage: Decimal | None = Field(
        default=None, ge=Decimal("0.00"), le=Decimal("100.00")
    )
    min_class_12_percentage: Decimal | None = Field(
        default=None, ge=Decimal("0.00"), le=Decimal("100.00")
    )
    max_backlogs: int | None = Field(default=None, ge=0, le=50)
    allow_already_placed: bool | None = None
    allowed_departments: list[str] | None = None
    eligible_graduation_years: list[int] | None = None
    required_skills: list[str] | None = None
    auto_reevaluate: bool = True
