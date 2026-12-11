"""Pydantic schemas and validation rules for student records and CSV imports."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

ALLOWED_DEPARTMENTS = {"CSE", "IT", "ECE", "EEE", "MECH", "CIVIL"}
ALLOWED_PLACEMENT_STATUSES = {"unplaced", "placed", "opted_out"}


class StudentSkillOut(BaseModel):
    """Serialized student skill tag."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    skill_name: str
    proficiency_level: str | None = None


class StudentCreate(BaseModel):
    """Validated input schema for creating or importing a student record."""

    registration_number: str = Field(min_length=3, max_length=32)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    department: str = Field(min_length=2, max_length=16)
    graduation_year: int = Field(ge=2020, le=2035)
    cgpa: Decimal = Field(ge=Decimal("0.00"), le=Decimal("10.00"))
    class_10_percentage: Decimal | None = Field(
        default=None, ge=Decimal("0.00"), le=Decimal("100.00")
    )
    class_12_percentage: Decimal | None = Field(
        default=None, ge=Decimal("0.00"), le=Decimal("100.00")
    )
    active_backlogs: int = Field(default=0, ge=0, le=50)
    placement_status: Literal["unplaced", "placed", "opted_out"] = "unplaced"
    skills: list[str] = Field(default_factory=list)
    notification_preferences: dict[str, Any] | None = None

    @field_validator("department")
    @classmethod
    def validate_department(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in ALLOWED_DEPARTMENTS:
            raise ValueError(
                f"Unsupported department '{value}'. Must be one of {sorted(ALLOWED_DEPARTMENTS)}."
            )
        return normalized

    @field_validator("registration_number", "full_name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("skills")
    @classmethod
    def normalize_skills(cls, values: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for item in values:
            cleaned = item.strip()
            key = cleaned.lower()
            if cleaned and key not in seen:
                seen.add(key)
                result.append(cleaned)
        return result


class StudentOut(BaseModel):
    """Serialized student record returned by APIs."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    registration_number: str
    full_name: str
    email: str
    department: str
    graduation_year: int
    cgpa: Decimal
    class_10_percentage: Decimal | None = None
    class_12_percentage: Decimal | None = None
    active_backlogs: int
    placement_status: str
    notification_preferences: dict[str, Any] | None = None
    skills: list[StudentSkillOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class StudentListResponse(BaseModel):
    """Paginated student listing response."""

    total: int
    limit: int
    offset: int
    items: list[StudentOut]


class DepartmentStat(BaseModel):
    """Aggregated student metrics per department."""

    department: str
    count: int
    avg_cgpa: float
    placed_count: int


class StudentStatsResponse(BaseModel):
    """Summary statistics across all students in the database."""

    total_students: int
    placed_students: int
    unplaced_students: int
    opted_out_students: int
    students_with_backlogs: int
    average_cgpa: float
    by_department: list[DepartmentStat]
    by_graduation_year: dict[int, int]


class CSVImportError(BaseModel):
    """Row-level validation error from CSV import."""

    row_number: int
    registration_number: str | None = None
    error: str


class CSVImportResponse(BaseModel):
    """Summary of a validated CSV student import operation."""

    total_rows: int
    created_count: int
    updated_count: int
    skipped_count: int
    errors: list[CSVImportError] = Field(default_factory=list)
