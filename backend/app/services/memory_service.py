"""Scoped long-term agent memory service (preferences, templates, aliases, outcomes)."""

from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent import AgentMemory

ALLOWED_MEMORY_TYPES = {
    "notification_preference",
    "notification_template",
    "department_alias",
    "workflow_settings",
    "workflow_outcome",
}

FORBIDDEN_KEY_FRAGMENTS = ("password", "secret", "token", "api_key", "ssn", "aadhaar")


class MemoryUpsertRequest(BaseModel):
    """Validated request to save a user-scoped long-term memory preference."""

    memory_type: Literal[
        "notification_preference",
        "notification_template",
        "department_alias",
        "workflow_settings",
        "workflow_outcome",
    ]
    content: dict[str, Any] = Field(default_factory=dict)


class MemoryItemOut(BaseModel):
    """Serialized long-term memory entry."""

    id: int
    user_sub: str | None = None
    memory_key: str
    memory_type: str
    content: dict[str, Any]


def _validate_no_secrets(key: str, content: dict[str, Any]) -> None:
    """Reject credentials or sensitive PII in agent memory."""
    lower_key = key.lower()
    if any(frag in lower_key for frag in FORBIDDEN_KEY_FRAGMENTS):
        raise ValueError("Credentials or sensitive identifiers cannot be stored in agent memory.")
    for k in content.keys():
        if any(frag in str(k).lower() for frag in FORBIDDEN_KEY_FRAGMENTS):
            raise ValueError(f"Forbidden key '{k}' in agent memory content.")


class MemoryService:
    """Manages user-scoped long-term preferences without storing credentials."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_memories(self, user_sub: str) -> list[MemoryItemOut]:
        """Return all long-term memory items scoped to `user_sub`."""
        rows = self.db.scalars(
            select(AgentMemory)
            .where(AgentMemory.user_sub == user_sub, AgentMemory.run_id.is_(None))
            .order_by(AgentMemory.id.asc())
        ).all()
        return [
            MemoryItemOut(
                id=r.id,
                user_sub=r.user_sub,
                memory_key=r.memory_key,
                memory_type=r.memory_type,
                content=r.content,
            )
            for r in rows
        ]

    def upsert_memory(
        self,
        *,
        user_sub: str,
        memory_key: str,
        memory_type: str,
        content: dict[str, Any],
    ) -> MemoryItemOut:
        """Create or update a user-scoped long-term memory item."""
        if memory_type not in ALLOWED_MEMORY_TYPES:
            raise ValueError(f"Unsupported memory_type '{memory_type}'.")
        _validate_no_secrets(memory_key, content)

        existing = self.db.scalar(
            select(AgentMemory).where(
                AgentMemory.user_sub == user_sub,
                AgentMemory.memory_key == memory_key,
                AgentMemory.run_id.is_(None),
            )
        )
        if existing is None:
            row = AgentMemory(
                user_sub=user_sub,
                run_id=None,
                memory_key=memory_key,
                memory_type=memory_type,
                content=content,
            )
            self.db.add(row)
        else:
            existing.memory_type = memory_type
            existing.content = content
            row = existing

        self.db.commit()
        self.db.refresh(row)
        return MemoryItemOut(
            id=row.id,
            user_sub=row.user_sub,
            memory_key=row.memory_key,
            memory_type=row.memory_type,
            content=row.content,
        )

    def delete_memory(self, *, user_sub: str, memory_key: str) -> bool:
        """Delete a user-scoped memory item. Returns True if deleted."""
        existing = self.db.scalar(
            select(AgentMemory).where(
                AgentMemory.user_sub == user_sub,
                AgentMemory.memory_key == memory_key,
                AgentMemory.run_id.is_(None),
            )
        )
        if existing is None:
            return False
        self.db.delete(existing)
        self.db.commit()
        return True
