"""Deterministic student eligibility evaluation, versioning, and CSV export endpoints."""

import io

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.security import UserRole, require_roles
from app.db.session import get_db
from app.schemas.eligibility import (
    DriveRequirementsUpdate,
    DriveSummaryOut,
    EligibilityEvaluationSummary,
)
from app.services.eligibility.service import EligibilityService

router = APIRouter(prefix="/eligibility", tags=["eligibility"])


@router.get("/drives", response_model=list[DriveSummaryOut])
def list_recruitment_drives(
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.COORDINATOR, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> list[DriveSummaryOut]:
    """List recruitment drives available for eligibility evaluation."""
    return EligibilityService(db).list_drives()


@router.post("/drives/{drive_id}/evaluate", response_model=EligibilityEvaluationSummary)
def evaluate_drive_eligibility(
    drive_id: int,
    preview_only: bool = Query(default=False, description="When true, evaluates without persisting"),
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER)),
    db: Session = Depends(get_db),
) -> EligibilityEvaluationSummary:
    """Evaluate all students deterministically for a recruitment drive."""
    try:
        return EligibilityService(db).evaluate_drive(drive_id, persist=not preview_only)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/drives/{drive_id}/results", response_model=EligibilityEvaluationSummary)
def get_drive_eligibility_results(
    drive_id: int,
    decision: str | None = Query(default=None, description="Filter by ELIGIBLE, NOT_ELIGIBLE, or NEEDS_REVIEW"),
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.COORDINATOR, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> EligibilityEvaluationSummary:
    """Retrieve persisted eligibility results and exclusion breakdowns for a drive."""
    try:
        return EligibilityService(db).get_drive_results(drive_id, decision_filter=decision)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch("/drives/{drive_id}/requirements", response_model=EligibilityEvaluationSummary)
def update_drive_requirements(
    drive_id: int,
    payload: DriveRequirementsUpdate,
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER)),
    db: Session = Depends(get_db),
) -> EligibilityEvaluationSummary:
    """Update drive eligibility requirements, bump version, and re-evaluate."""
    try:
        return EligibilityService(db).update_requirements(drive_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/drives/{drive_id}/export-csv")
def export_eligibility_csv(
    drive_id: int,
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER)),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Download eligibility results for a drive as a CSV file."""
    try:
        csv_text, filename = EligibilityService(db).export_results_csv(drive_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return StreamingResponse(
        io.StringIO(csv_text),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
