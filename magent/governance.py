"""Governance: auditability, traceability, non-destructive updates.

Mechanism 5: Auditability and Traceability.

Maintains traceable records of analytical decisions and operational adjustments.
Prefers update practices that preserve prior information and traceability
(non-destructive updates), preserving an auditable trail of analytical
adjustments.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Dict, List, Mapping, Optional
from uuid import uuid4


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze(item) for item in value)
    return copy.deepcopy(value)


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_thaw(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return [_thaw(item) for item in value]
    return copy.deepcopy(value)


@dataclass(frozen=True)
class AuditEntry:
    """A single immutable audit record."""

    action: str
    actor: str  # "system" or human operator id
    target: str  # hypothesis_id, conclusion_id, or "workflow"
    detail: Mapping[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=utc_now)
    entry_id: str = field(default_factory=lambda: f"audit-{uuid4().hex}")

    def __post_init__(self) -> None:
        if not self.action.strip() or not self.actor.strip() or not self.target.strip():
            raise ValueError("Audit action, actor, and target are required.")
        object.__setattr__(self, "detail", _freeze(dict(self.detail)))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entry_id": self.entry_id,
            "action": self.action,
            "actor": self.actor,
            "target": self.target,
            "detail": _thaw(self.detail),
            "timestamp": self.timestamp,
        }


@dataclass
class VersionedRecord:
    """A non-destructively versioned record: new versions append, prior
    versions are preserved for traceability."""

    key: str
    versions: List[Dict[str, Any]] = field(default_factory=list)
    current_version: int = 0

    def add_version(self, data: Dict[str, Any], actor: str) -> int:
        if not isinstance(self.key, str) or not self.key.strip():
            raise ValueError("Version key is required.")
        if not isinstance(actor, str) or not actor.strip():
            raise ValueError("Version actor is required.")
        if not isinstance(data, dict):
            raise TypeError("Version data must be a dictionary.")
        version = self.current_version + 1
        entry = {
            "version": version,
            "data": copy.deepcopy(data),
            "actor": actor,
            "timestamp": utc_now(),
        }
        self.versions.append(entry)
        self.current_version = version
        return version

    def current(self) -> Optional[Dict[str, Any]]:
        if not self.versions:
            return None
        return copy.deepcopy(self.versions[-1])

    def history(self) -> List[Dict[str, Any]]:
        return copy.deepcopy(self.versions)


class AuditTrail:
    """Append-only audit trail. Entries are never edited or deleted
    (non-destructive), preserving an auditable trail of adjustments."""

    def __init__(self) -> None:
        self._entries: List[AuditEntry] = []
        self._records: Dict[str, VersionedRecord] = {}

    def append(self, entry: AuditEntry) -> AuditEntry:
        stored = AuditEntry(
            action=entry.action,
            actor=entry.actor,
            target=entry.target,
            detail=entry.detail,
            timestamp=entry.timestamp,
            entry_id=entry.entry_id,
        )
        self._entries.append(stored)
        return stored

    def log(
        self,
        action: str,
        actor: str,
        target: str,
        detail: Optional[Dict[str, Any]] = None,
    ) -> AuditEntry:
        entry = AuditEntry(
            action=action,
            actor=actor,
            target=target,
            detail=dict(detail or {}),
        )
        return self.append(entry)

    def version_record(
        self,
        key: str,
        data: Dict[str, Any],
        actor: str,
    ) -> int:
        """Store a new version of a record non-destructively."""
        if not key.strip() or not actor.strip():
            raise ValueError("Version key and actor are required.")
        rec = self._records.setdefault(key, VersionedRecord(key=key))
        return rec.add_version(data, actor)

    def record_history(self, key: str) -> List[Dict[str, Any]]:
        rec = self._records.get(key)
        return rec.history() if rec else []

    def entries(self) -> List[AuditEntry]:
        return list(self._entries)

    def entries_for_target(self, target: str) -> List[AuditEntry]:
        return [e for e in self.entries() if e.target == target]

    def entries_by_action(self, action: str) -> List[AuditEntry]:
        return [e for e in self.entries() if e.action == action]

    def export(self) -> List[Dict[str, Any]]:
        return [e.to_dict() for e in self._entries]
