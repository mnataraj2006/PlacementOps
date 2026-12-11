"""Company, RecruitmentDrive, EligibilityResult, and Registration ORM models."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Company(TimestampMixin, Base):
    """Recruiting company metadata."""

    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    industry: Mapped[str | None] = mapped_column(String(100), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    hr_contact_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    hr_contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    drives: Mapped[list["RecruitmentDrive"]] = relationship(
        "RecruitmentDrive", back_populates="company", cascade="all, delete-orphan"
    )


class RecruitmentDrive(TimestampMixin, Base):
    """Structured campus recruitment drive extracted and managed by the agent."""

    __tablename__ = "recruitment_drives"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    drive_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    job_role: Mapped[str] = mapped_column(String(150), nullable=False)
    package_lpa: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    min_cgpa: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=Decimal("0.00"), nullable=False)
    min_class_10_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    min_class_12_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    max_backlogs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    allow_already_placed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requirement_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    allowed_departments: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    eligible_graduation_years: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)
    required_skills: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    registration_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    drive_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="draft", index=True, nullable=False)
    source_document_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    google_sheet_row_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    calendar_event_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    company: Mapped[Company] = relationship("Company", back_populates="drives")


class EligibilityResult(TimestampMixin, Base):
    """Deterministic eligibility evaluation outcome per student and drive."""

    __tablename__ = "eligibility_results"
    __table_args__ = (
        UniqueConstraint("drive_id", "student_id", name="uq_eligibility_drive_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drive_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("recruitment_drives.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    run_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("agent_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    is_eligible: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False)
    decision: Mapped[str] = mapped_column(String(32), default="NOT_ELIGIBLE", index=True, nullable=False)
    requirement_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    reasons: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    rule_outcomes: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Registration(TimestampMixin, Base):
    """Student registration record for a recruitment drive."""

    __tablename__ = "registrations"
    __table_args__ = (
        UniqueConstraint("drive_id", "student_id", name="uq_registration_drive_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drive_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("recruitment_drives.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default="registered", index=True, nullable=False
    )
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
