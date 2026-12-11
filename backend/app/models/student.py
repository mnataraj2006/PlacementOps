"""Student and StudentSkill ORM models."""

from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Student(TimestampMixin, Base):
    """Synthetic student profile for campus recruitment eligibility."""

    __tablename__ = "students"
    __table_args__ = (
        Index("ix_students_dept_grad_cgpa", "department", "graduation_year", "cgpa"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    registration_number: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    full_name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    department: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    graduation_year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    cgpa: Mapped[Decimal] = mapped_column(Numeric(4, 2), index=True, nullable=False)
    class_10_percentage: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    class_12_percentage: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    active_backlogs: Mapped[int] = mapped_column(
        Integer, default=0, index=True, nullable=False
    )
    placement_status: Mapped[str] = mapped_column(
        String(32), default="unplaced", index=True, nullable=False
    )
    notification_preferences: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )

    skills: Mapped[list["StudentSkill"]] = relationship(
        "StudentSkill",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class StudentSkill(TimestampMixin, Base):
    """Normalized skill tags associated with a student."""

    __tablename__ = "student_skills"
    __table_args__ = (
        UniqueConstraint("student_id", "skill_name", name="uq_student_skill"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_name: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    proficiency_level: Mapped[str | None] = mapped_column(String(32), nullable=True)

    student: Mapped[Student] = relationship("Student", back_populates="skills")
