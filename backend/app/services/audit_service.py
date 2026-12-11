"""Tamper-evident hash-chained audit logging and security event recording."""

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import AuditLog

GENESIS_HASH = "0" * 64
SENSITIVE_KEYS = ("password", "secret", "token", "api_key", "authorization")


def redact_sensitive(data: dict[str, Any] | None) -> dict[str, Any] | None:
    """Recursively redact sensitive keys before writing to audit logs."""
    if data is None:
        return None
    out: dict[str, Any] = {}
    for k, v in data.items():
        if any(s in str(k).lower() for s in SENSITIVE_KEYS):
            out[k] = "***REDACTED***"
        elif isinstance(v, dict):
            out[k] = redact_sensitive(v)
        else:
            out[k] = v
    return out


def _compute_record_hash(
    *,
    prev_hash: str,
    actor_type: str,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict[str, Any] | None,
) -> str:
    canonical = json.dumps(
        {
            "prev_hash": prev_hash,
            "actor_type": actor_type,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "details": details or {},
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def record_audit_event(
    db: Session,
    *,
    actor_type: str,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict[str, Any] | None = None,
    actor_user_id: int | None = None,
    ip_address: str | None = None,
    commit: bool = True,
) -> AuditLog:
    """Append a hash-chained, redacted AuditLog record."""
    last = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    prev_hash = (last.record_hash or GENESIS_HASH) if last else GENESIS_HASH
    safe_details = redact_sensitive(details)

    rec_hash = _compute_record_hash(
        prev_hash=prev_hash,
        actor_type=actor_type,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=safe_details,
    )

    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_type=actor_type,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=safe_details,
        ip_address=ip_address,
        prev_hash=prev_hash,
        record_hash=rec_hash,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry


def verify_audit_chain(db: Session) -> dict[str, Any]:
    """Verify integrity of hash-chained AuditLog rows."""
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.record_hash.is_not(None))
        .order_by(AuditLog.id.asc())
    ).all()

    expected_prev = GENESIS_HASH
    broken_ids: list[int] = []

    for row in rows:
        expected_hash = _compute_record_hash(
            prev_hash=row.prev_hash or GENESIS_HASH,
            actor_type=row.actor_type,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            details=row.details,
        )
        if row.prev_hash != expected_prev or row.record_hash != expected_hash:
            broken_ids.append(row.id)
        expected_prev = row.record_hash or expected_prev

    return {
        "total_chained_records": len(rows),
        "chain_valid": len(broken_ids) == 0,
        "broken_record_ids": broken_ids,
    }
