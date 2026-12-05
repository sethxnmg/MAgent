"""Axiom Hive Team Dynamic Management Assistant.

Assistive and non-authoritative analysis and verification framework.
Preserves human authority over consequential conclusions, approvals, and actions.
"""

__version__ = "0.1.0"

from .authority import AuthorityGate, ConsequentialConclusion
from .evidence import (
    EvidenceItem,
    EvidenceMap,
    EvidenceMapError,
    Finding,
    FindingType,
    SourceIndex,
)
from .governance import AuditTrail, AuditEntry
from .models import Hypothesis, HypothesisStatus
from .principles import (
    INFORMATION_OPERATION_ORDER,
    INFORMATION_TERM_REGISTRY,
    PRINCIPLE_ORDER,
    PRINCIPLE_REQUIREMENTS,
    PrinciplesChecker,
    PrinciplesReview,
    ReviewFinding,
    ReviewSeverity,
)
from .workflow import HypothesisVerificationWorkflow, WorkflowStep
from .workflow_store import WorkflowStore, WorkflowStoreError

try:  # Optional web dependency (Flask). Core package works without it.
    from .web import create_app  # noqa: F401
except ImportError:  # pragma: no cover - Flask not installed
    create_app = None  # type: ignore[assignment]

__all__ = [
    "AuthorityGate",
    "ConsequentialConclusion",
    "EvidenceItem",
    "EvidenceMap",
    "Finding",
    "FindingType",
    "SourceIndex",
    "AuditTrail",
    "AuditEntry",
    "EvidenceMapError",
    "Hypothesis",
    "HypothesisStatus",
    "INFORMATION_OPERATION_ORDER",
    "INFORMATION_TERM_REGISTRY",
    "PRINCIPLE_ORDER",
    "PRINCIPLE_REQUIREMENTS",
    "PrinciplesChecker",
    "PrinciplesReview",
    "ReviewFinding",
    "ReviewSeverity",
    "HypothesisVerificationWorkflow",
    "WorkflowStep",
    "WorkflowStore",
    "WorkflowStoreError",
    "create_app",
]
