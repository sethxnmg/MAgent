"""Core data models for the verification framework."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class HypothesisStatus:
    DEFINED = "defined"
    RESEARCHING = "researching"
    INDEXED = "indexed"
    EVALUATED = "evaluated"
    COMPARED = "compared"
    DOCUMENTED = "documented"
    REVIEWING = "reviewing"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass
class Hypothesis:
    """A single competing hypothesis under verification.

    Each hypothesis is recorded separately with boundaries, objective, and scope
    (workflow step 1: Define alternatives).
    """

    id: str
    name: str
    description: str
    boundaries: str
    objective: str
    scope: str
    status: str = HypothesisStatus.DEFINED
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def touch(self) -> None:
        self.updated_at = utc_now()
