"""Service layer for student queries, statistics, and validated CSV imports."""

import csv
from decimal import Decimal
import io
import json
from typing import Any

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.student import Student
from app.repositories.student_repository import StudentRepository
from app.schemas.student import (
    CSVImportError,
    CSVImportResponse,
    StudentCreate,
    StudentStatsResponse,
)

REQUIRED_CSV_COLUMNS = {
    "registration_number",
    "full_name",
    "email",
    "department",
    "graduation_year",
    "cgpa",
}


class StudentService:
    """Coordinates student business logic and transaction boundaries."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = StudentRepository(db)

    def get_student(self, student_id: int) -> Student | None:
        """Retrieve a student by ID."""
        return self.repo.get_by_id(student_id)

    def list_students(
        self,
        *,
        search: str | None = None,
        department: str | None = None,
        graduation_year: int | None = None,
        min_cgpa: Decimal | None = None,
        max_backlogs: int | None = None,
        placement_status: str | None = None,
        skill: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Student], int]:
        """List, search, and filter students."""
        return self.repo.list_students(
            search=search,
            department=department,
            graduation_year=graduation_year,
            min_cgpa=min_cgpa,
            max_backlogs=max_backlogs,
            placement_status=placement_status,
            skill=skill,
            limit=limit,
            offset=offset,
        )

    def get_statistics(self) -> StudentStatsResponse:
        """Return aggregated student statistics."""
        stats = self.repo.get_statistics()
        return StudentStatsResponse(**stats)

    def import_from_csv(self, csv_text: str) -> CSVImportResponse:
        """Validate and upsert student records from CSV content inside a transaction."""
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        if not reader.fieldnames:
            raise ValueError("CSV file is empty or missing a header row.")

        normalized_headers = {h.strip() for h in reader.fieldnames if h}
        missing = REQUIRED_CSV_COLUMNS - normalized_headers
        if missing:
            raise ValueError(f"Missing required CSV columns: {sorted(missing)}")

        total_rows = 0
        created_count = 0
        updated_count = 0
        errors: list[CSVImportError] = []

        try:
            for row_idx, raw_row in enumerate(reader, start=2):
                total_rows += 1
                row = {k.strip(): (v.strip() if v is not None else "") for k, v in raw_row.items() if k}
                reg_no = row.get("registration_number") or None

                try:
                    parsed = self._parse_csv_row(row)
                    _, created = self.repo.upsert_student(parsed)
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1
                except (ValidationError, ValueError) as exc:
                    errors.append(
                        CSVImportError(
                            row_number=row_idx,
                            registration_number=reg_no,
                            error=str(exc),
                        )
                    )

            self.db.commit()
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise RuntimeError(f"Database error during CSV import: {exc.__class__.__name__}") from exc

        return CSVImportResponse(
            total_rows=total_rows,
            created_count=created_count,
            updated_count=updated_count,
            skipped_count=len(errors),
            errors=errors,
        )

    def _parse_csv_row(self, row: dict[str, str]) -> StudentCreate:
        """Convert a normalized CSV dictionary into a validated StudentCreate model."""
        skills_raw = row.get("skills", "")
        skills = [s.strip() for s in skills_raw.replace(";", ",").split(",") if s.strip()]

        prefs_raw = row.get("notification_preferences", "")
        prefs: dict[str, Any] | None = None
        if prefs_raw:
            prefs = json.loads(prefs_raw)

        return StudentCreate(
            registration_number=row.get("registration_number", ""),
            full_name=row.get("full_name", ""),
            email=row.get("email", ""),
            department=row.get("department", ""),
            graduation_year=int(row["graduation_year"]),
            cgpa=Decimal(row["cgpa"]),
            class_10_percentage=(
                Decimal(row["class_10_percentage"]) if row.get("class_10_percentage") else None
            ),
            class_12_percentage=(
                Decimal(row["class_12_percentage"]) if row.get("class_12_percentage") else None
            ),
            active_backlogs=int(row["active_backlogs"]) if row.get("active_backlogs") else 0,
            placement_status=row.get("placement_status") or "unplaced",
            skills=skills,
            notification_preferences=prefs,
        )
