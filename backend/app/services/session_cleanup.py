"""Session wipe rules. A rule names one process or one directory. It never targets a profile root."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.cleanup import CleanupRule
from app.models.identity import User
from app.services.access import record_audit

PROCESS_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_. -]{0,78}$")
BROAD = {
    "documents",
    "appdata",
    "program files",
    "program files (x86)",
    "windows",
    "users",
    "games",
}


class CleanupError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def add_rule(db: Session, *, actor: User, kind: str, value: str) -> CleanupRule:
    stored = _check(kind, value)
    row = CleanupRule(kind=kind.strip().lower(), value=stored, is_active=True)
    db.add(row)
    db.flush()
    record_audit(
        db,
        actor=actor,
        action="cleanup_rule.added",
        entity_type="cleanup_rule",
        entity_id=str(row.id),
        detail=f"kind={row.kind}; value={stored}",
    )
    db.commit()
    db.refresh(row)
    return row


def list_rules(db: Session, *, active_only: bool = False) -> list[CleanupRule]:
    query = select(CleanupRule).order_by(CleanupRule.kind, CleanupRule.value)
    if active_only:
        query = query.where(CleanupRule.is_active.is_(True))
    return list(db.scalars(query))


def set_active(db: Session, *, actor: User, rule_id, is_active: bool) -> CleanupRule:
    row = db.get(CleanupRule, rule_id)
    if row is None:
        raise CleanupError(404, "Cleanup rule not found")
    row.is_active = is_active
    record_audit(
        db,
        actor=actor,
        action="cleanup_rule.updated",
        entity_type="cleanup_rule",
        entity_id=str(row.id),
        detail=f"active={is_active}; value={row.value}",
    )
    db.commit()
    db.refresh(row)
    return row


def _check(kind: str, value: str) -> str:
    name = kind.strip().lower()
    text = value.strip()
    if name == "process":
        if not PROCESS_NAME.match(text):
            raise CleanupError(422, "Process name has characters this PC will not close")
        return text
    if name != "directory":
        raise CleanupError(422, "Cleanup kind must be process or directory")
    if any(char in text for char in "*?&|;`$<>") or ".." in text.replace("/", "\\").split("\\"):
        raise CleanupError(422, "That directory is too broad to clear")
    parts = [part for part in text.replace("/", "\\").split("\\") if part]
    if len(parts) < 4:
        raise CleanupError(422, "That directory is too broad to clear")
    if parts[-1].lower() in BROAD:
        raise CleanupError(422, "That directory is too broad to clear")
    return text
