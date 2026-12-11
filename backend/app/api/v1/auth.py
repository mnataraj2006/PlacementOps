"""JWT authentication endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import (
    UserRole,
    create_access_token,
    require_roles,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    email: str


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate a user and issue a signed JWT with RBAC role."""
    user = db.scalar(select(User).where(User.email == str(payload.email).lower()))
    if user is None or not user.is_active or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(subject=user.email, role=UserRole(user.role))
    return TokenResponse(access_token=token, role=user.role, email=user.email)


@router.get("/me")
def get_current_user_info(
    token_payload: dict = Depends(
        require_roles(
            UserRole.PLACEMENT_OFFICER,
            UserRole.COORDINATOR,
            UserRole.STUDENT,
            UserRole.AUDITOR,
            UserRole.VIEWER,
        )
    ),
) -> dict:
    """Return authenticated user claims."""
    return {"email": token_payload.get("sub"), "role": token_payload.get("role")}
