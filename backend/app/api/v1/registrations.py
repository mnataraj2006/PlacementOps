"""Registration tracking endpoints with signed, expiring links."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import UserRole, require_roles
from app.db.session import get_db
from app.services.registration_service import RegistrationService

router = APIRouter(prefix="/registrations", tags=["registrations"])


@router.post("/drives/{drive_id}/invite")
def invite_eligible_students(
    drive_id: int,
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER)),
    db: Session = Depends(get_db),
) -> dict:
    """Generate signed, expiring registration links for eligible students."""
    try:
        invites = RegistrationService(db).invite_eligible_students(drive_id)
        return {"drive_id": drive_id, "invited_count": len(invites), "invites": invites}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/confirm")
@router.get("/confirm")
def confirm_registration(
    token: str = Query(..., description="Signed registration token"),
    db: Session = Depends(get_db),
) -> dict:
    """Confirm student registration via signed, expiring registration link."""
    try:
        return RegistrationService(db).confirm_registration(token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/drives/{drive_id}/summary")
def get_registration_summary(
    drive_id: int,
    _: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.COORDINATOR, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
) -> dict:
    """Return invited, registered, pending counts, deadline (UTC & IST), and reminder status."""
    try:
        return RegistrationService(db).get_drive_summary(drive_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
