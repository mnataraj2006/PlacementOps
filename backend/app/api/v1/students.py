"""Student management, search, filter, statistics, and CSV import endpoints."""

from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.security import UserRole, require_roles
from app.db.session import get_db
from app.schemas.student import (
    CSVImportResponse,
    StudentListResponse,
    StudentOut,
    StudentStatsResponse,
)
from app.services.student_service import StudentService

router = APIRouter(prefix="/students", tags=["students"])


@router.get("", response_model=StudentListResponse)
def list_students(
    search: str | None = Query(default=None, description="Search by name, reg no, or email"),
    department: str | None = Query(default=None, description="Filter by department (CSE, IT, ECE, EEE, MECH, CIVIL)"),
    graduation_year: int | None = Query(default=None, ge=2020, le=2035),
    min_cgpa: Decimal | None = Query(default=None, ge=Decimal("0.00"), le=Decimal("10.00")),
    max_backlogs: int | None = Query(default=None, ge=0, le=50),
    placement_status: str | None = Query(default=None, description="Filter by unplaced, placed, or opted_out"),
    skill: str | None = Query(default=None, description="Filter by skill name"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.COORDINATOR, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> StudentListResponse:
    """List, search, and filter student records."""
    service = StudentService(db)
    items, total = service.list_students(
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
    return StudentListResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/stats", response_model=StudentStatsResponse)
def get_student_statistics(
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.COORDINATOR, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> StudentStatsResponse:
    """Return aggregated student statistics across departments and batches."""
    return StudentService(db).get_statistics()


@router.get("/{student_id}", response_model=StudentOut)
def get_student_detail(
    student_id: int,
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.COORDINATOR, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> StudentOut:
    """Retrieve full details for a single student by ID."""
    student = StudentService(db).get_student(student_id)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student {student_id} not found.",
        )
    return student


@router.post("/import-csv", response_model=CSVImportResponse)
async def import_students_csv(
    file: UploadFile = File(...),
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER)),
    db: Session = Depends(get_db),
) -> CSVImportResponse:
    """Validate and upsert student records from an uploaded CSV file."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are accepted.",
        )

    raw_bytes = await file.read()
    try:
        csv_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded.",
        ) from exc

    service = StudentService(db)
    try:
        return service.import_from_csv(csv_text)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
