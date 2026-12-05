"""Human authority gate.

Mechanism 1: Preservation of Human Decision-Making Authority.

The system operates strictly as an assistive verification tool. It blocks the
system from assuming command roles, swapping roles with users, or executing
consequential decisions autonomously. Final approvals and conclusions remain
explicitly with human operators.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ConsequentialConclusion:
    """A conclusion that requires human review before release.

    Fields:
        id: stable identifier
        hypothesis_id: originating hypothesis
        content: the conclusion text
        supported_by: list of evidence item ids
        uncertainty: documented uncertainty / limitations
        status: pending | approved | rejected | withdrawn
        approved_by: human operator id (set on approval)
        approved_at: timestamp of approval
        created_at: timestamp of creation
    """

    id: str
    hypothesis_id: str
    content: str
    supported_by: List[str] = field(default_factory=list)
    uncertainty: str = ""
    status: str = "pending"
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    rejected_by: Optional[str] = None
    rejected_at: Optional[str] = None
    withdrawn_by: Optional[str] = None
    withdrawn_at: Optional[str] = None
    created_at: str = field(default_factory=utc_now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "hypothesis_id": self.hypothesis_id,
            "content": self.content,
            "supported_by": list(self.supported_by),
            "uncertainty": self.uncertainty,
            "status": self.status,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "rejected_by": self.rejected_by,
            "rejected_at": self.rejected_at,
            "withdrawn_by": self.withdrawn_by,
            "withdrawn_at": self.withdrawn_at,
            "created_at": self.created_at,
            "metadata": copy.deepcopy(self.metadata),
        }


class AuthorityGate:
    """Enforces human authority over consequential conclusions.

    Rules (agent_role_and_authority):
      - Stay aligned with the user's stated task and project objectives.
      - Do not imply commander-level authority or impersonate a commander.
      - Do not assume another person's role or permit role swapping.
      - Preserve human authority over consequential conclusions, approvals,
        and actions.
      - Do not make or release consequential decisions autonomously.
      - Complete requested work within scope and applicable safety boundaries.
    """

    def __init__(self) -> None:
        self._conclusions: Dict[str, ConsequentialConclusion] = {}
        self._role = "Assistive and non-authoritative analysis and verification system."
        self._blocked_actions: List[Dict[str, Any]] = []

    def _clone(self, conclusion: ConsequentialConclusion) -> ConsequentialConclusion:
        return copy.deepcopy(conclusion)

    @property
    def role(self) -> str:
        return self._role

    def propose_conclusion(
        self,
        conclusion_id: str,
        hypothesis_id: str,
        content: str,
        supported_by: Optional[List[str]] = None,
        uncertainty: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ConsequentialConclusion:
        """Record a proposed consequential conclusion in pending state.

        The conclusion is NOT released. It awaits human approval via
        approve_conclusion().
        """
        if not conclusion_id.strip() or not hypothesis_id.strip() or not content.strip():
            raise ValueError("Conclusion id, hypothesis id, and content are required.")
        if conclusion_id in self._conclusions:
            raise ValueError(f"Conclusion id already exists: {conclusion_id}")
        conclusion = ConsequentialConclusion(
            id=conclusion_id,
            hypothesis_id=hypothesis_id,
            content=content,
            supported_by=list(supported_by or []),
            uncertainty=uncertainty,
            status="pending",
            metadata=dict(metadata or {}),
        )
        self._conclusions[conclusion_id] = conclusion
        return self._clone(conclusion)

    def approve_conclusion(self, conclusion_id: str, operator: str) -> ConsequentialConclusion:
        """Human operator approves a pending conclusion.

        Raises ValueError if the conclusion does not exist, is not pending,
        or is already approved/rejected/withdrawn.
        """
        if not operator.strip():
            raise ValueError("A human operator identity is required.")
        conclusion = self._conclusions.get(conclusion_id)
        if conclusion is None:
            raise ValueError(f"Unknown conclusion id: {conclusion_id}")
        if conclusion.status != "pending":
            raise ValueError(
                f"Conclusion {conclusion_id} is not pending (status={conclusion.status})"
            )
        conclusion.status = "approved"
        conclusion.approved_by = operator
        conclusion.approved_at = utc_now()
        return self._clone(conclusion)

    def reject_conclusion(self, conclusion_id: str, operator: str) -> ConsequentialConclusion:
        """Human operator rejects a pending conclusion."""
        if not operator.strip():
            raise ValueError("A human operator identity is required.")
        conclusion = self._conclusions.get(conclusion_id)
        if conclusion is None:
            raise ValueError(f"Unknown conclusion id: {conclusion_id}")
        if conclusion.status != "pending":
            raise ValueError(
                f"Conclusion {conclusion_id} is not pending (status={conclusion.status})"
            )
        conclusion.status = "rejected"
        conclusion.rejected_by = operator
        conclusion.rejected_at = utc_now()
        return self._clone(conclusion)

    def withdraw_conclusion(self, conclusion_id: str, operator: str) -> ConsequentialConclusion:
        """Human operator withdraws an approved conclusion (non-destructive)."""
        if not operator.strip():
            raise ValueError("A human operator identity is required.")
        conclusion = self._conclusions.get(conclusion_id)
        if conclusion is None:
            raise ValueError(f"Unknown conclusion id: {conclusion_id}")
        if conclusion.status != "approved":
            raise ValueError(
                f"Conclusion {conclusion_id} is not approved (status={conclusion.status})"
            )
        conclusion.status = "withdrawn"
        conclusion.withdrawn_by = operator
        conclusion.withdrawn_at = utc_now()
        return self._clone(conclusion)

    def get_conclusion(self, conclusion_id: str) -> Optional[ConsequentialConclusion]:
        conclusion = self._conclusions.get(conclusion_id)
        return self._clone(conclusion) if conclusion is not None else None

    def list_conclusions(self) -> List[ConsequentialConclusion]:
        return [self._clone(c) for c in self._conclusions.values()]

    def pending_conclusions(self) -> List[ConsequentialConclusion]:
        return [
            self._clone(c)
            for c in self._conclusions.values()
            if c.status == "pending"
        ]

    def is_release_blocked(self, conclusion_id: str) -> bool:
        """Return True if a consequential conclusion cannot be autonomously released."""
        conclusion = self._conclusions.get(conclusion_id)
        if conclusion is None:
            return True
        return self._clone(conclusion).status != "approved"

    def block_autonomous_action(self, action: str, reason: str) -> Dict[str, Any]:
        """Record an autonomous action that was blocked by the authority gate.

        This enforces "Do not make or release consequential decisions autonomously."
        """
        if not isinstance(action, str) or not action.strip():
            raise ValueError("Blocked action name is required.")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Blocked action reason is required.")
        entry = {
            "action": action,
            "reason": reason,
            "blocked_at": utc_now(),
            "blocked_by": "authority_gate",
        }
        self._blocked_actions.append(entry)
        return copy.deepcopy(entry)

    def list_blocked_actions(self) -> List[Dict[str, Any]]:
        return copy.deepcopy(self._blocked_actions)
