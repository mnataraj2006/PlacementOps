"""User-scoped long-term agent memory CRUD endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import UserRole, require_roles
from app.db.session import get_db
from app.services.memory_service import MemoryItemOut, MemoryService, MemoryUpsertRequest

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("", response_model=list[MemoryItemOut])
def list_user_memories(
    token_payload: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.COORDINATOR)),
    db: Session = Depends(get_db),
) -> list[MemoryItemOut]:
    """List saved preferences and templates scoped to the authenticated user."""
    return MemoryService(db).list_memories(str(token_payload["sub"]))


@router.put("/{memory_key}", response_model=MemoryItemOut)
def upsert_user_memory(
    memory_key: str,
    payload: MemoryUpsertRequest,
    token_payload: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.COORDINATOR)),
    db: Session = Depends(get_db),
) -> MemoryItemOut:
    """Create or update a user-scoped preference in long-term agent memory."""
    try:
        return MemoryService(db).upsert_memory(
            user_sub=str(token_payload["sub"]),
            memory_key=memory_key,
            memory_type=payload.memory_type,
            content=payload.content,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete("/{memory_key}")
def delete_user_memory(
    memory_key: str,
    token_payload: dict = Depends(require_roles(UserRole.PLACEMENT_OFFICER, UserRole.COORDINATOR)),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    """Delete a user-scoped memory item."""
    deleted = MemoryService(db).delete_memory(
        user_sub=str(token_payload["sub"]),
        memory_key=memory_key,
    )
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory key not found.")
    return {"deleted": True}
