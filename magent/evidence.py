"""Evidence mapping.

Mechanism 4: Separation of Verified Evidence from Assumptions.

Separates source material, supported findings, interpretations, assumptions,
and recommendations. Maps direct and indirect evidence per hypothesis.
Preserves uncertainty and evidence gaps; never presents unverified claims as
established findings. Maintains traceability between source evidence,
verification checks, and conclusions.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class FindingType:
    SOURCE_MATERIAL = "source_material"
    SUPPORTED_FINDING = "supported_finding"
    INTERPRETATION = "interpretation"
    ASSUMPTION = "assumption"
    RECOMMENDATION = "recommendation"


EVIDENCE_TYPE_DIRECT = "direct"
EVIDENCE_TYPE_INDIRECT = "indirect"
STANCE_SUPPORTING = "supporting"
STANCE_NON_CONFIRMING = "non_confirming"

VALID_EVIDENCE_TYPES = frozenset({EVIDENCE_TYPE_DIRECT, EVIDENCE_TYPE_INDIRECT})
VALID_STANCES = frozenset({STANCE_SUPPORTING, STANCE_NON_CONFIRMING})
VALID_FINDING_TYPES = frozenset(
    {
        FindingType.SOURCE_MATERIAL,
        FindingType.SUPPORTED_FINDING,
        FindingType.INTERPRETATION,
        FindingType.ASSUMPTION,
        FindingType.RECOMMENDATION,
    }
)


class EvidenceMapError(ValueError):
    """Raised when evidence or finding integrity constraints are violated."""


@dataclass
class SourceIndex:
    """Source metadata for auditability and traceability (step 3: Index evidence)."""

    provenance: str
    methodology: str
    relevance: str
    timestamp: str = field(default_factory=utc_now)
    limitations: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {
            "provenance": self.provenance,
            "methodology": self.methodology,
            "relevance": self.relevance,
            "timestamp": self.timestamp,
            "limitations": self.limitations,
        }


@dataclass
class EvidenceItem:
    """A single piece of evidence mapped to a hypothesis."""

    id: str
    hypothesis_id: str
    source: SourceIndex
    content: str
    evidence_type: str  # "direct" or "indirect"
    stance: str  # "supporting" or "non_confirming"
    verified: bool = False
    created_at: str = field(default_factory=utc_now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "hypothesis_id": self.hypothesis_id,
            "source": self.source.to_dict(),
            "content": self.content,
            "evidence_type": self.evidence_type,
            "stance": self.stance,
            "verified": self.verified,
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }


@dataclass
class Finding:
    """A labeled output separated from raw source material."""

    id: str
    hypothesis_id: str
    finding_type: str  # FindingType
    content: str
    evidence_refs: List[str] = field(default_factory=list)  # evidence item ids
    verified: bool = False
    uncertainty: str = ""
    created_at: str = field(default_factory=utc_now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "hypothesis_id": self.hypothesis_id,
            "finding_type": self.finding_type,
            "content": self.content,
            "evidence_refs": list(self.evidence_refs),
            "verified": self.verified,
            "uncertainty": self.uncertainty,
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }


class EvidenceMap:
    """Maps evidence and findings per hypothesis with strict separation."""

    def __init__(self) -> None:
        self._evidence: Dict[str, EvidenceItem] = {}
        self._findings: Dict[str, Finding] = {}
        self._hypothesis_evidence: Dict[str, List[str]] = {}
        self._hypothesis_findings: Dict[str, List[str]] = {}
        self._evidence_gaps: Dict[str, List[str]] = {}

    def add_evidence(self, item: EvidenceItem) -> None:
        self.add_evidence_batch([item])

    def add_evidence_batch(self, items: List[EvidenceItem]) -> None:
        """Validate a complete evidence batch before changing the map."""
        batch_ids: set = set()
        for item in items:
            if not isinstance(item.id, str) or not item.id.strip():
                raise EvidenceMapError("Evidence id must be a non-empty string.")
            if not isinstance(item.hypothesis_id, str) or not item.hypothesis_id.strip():
                raise EvidenceMapError("Evidence hypothesis id must be a non-empty string.")
            if not isinstance(item.content, str) or not item.content.strip():
                raise EvidenceMapError(f"Evidence {item.id} must have non-empty content.")
            if item.id in self._evidence or item.id in batch_ids:
                raise EvidenceMapError(f"Duplicate evidence id: {item.id}")
            if item.evidence_type not in VALID_EVIDENCE_TYPES:
                raise EvidenceMapError(f"Invalid evidence type: {item.evidence_type}")
            if item.stance not in VALID_STANCES:
                raise EvidenceMapError(f"Invalid stance: {item.stance}")
            if not isinstance(item.verified, bool):
                raise EvidenceMapError(f"Evidence {item.id} verified must be bool.")
            batch_ids.add(item.id)

        for item in items:
            self._evidence[item.id] = copy.deepcopy(item)
            self._hypothesis_evidence.setdefault(item.hypothesis_id, []).append(item.id)

    def add_finding(self, finding: Finding) -> None:
        self.add_finding_batch([finding])

    def add_finding_batch(self, findings: List[Finding]) -> None:
        """Validate all finding IDs and evidence references before insertion."""
        batch_ids: set = set()
        for finding in findings:
            if not isinstance(finding.id, str) or not finding.id.strip():
                raise EvidenceMapError("Finding id must be a non-empty string.")
            if not isinstance(finding.hypothesis_id, str) or not finding.hypothesis_id.strip():
                raise EvidenceMapError("Finding hypothesis id must be a non-empty string.")
            if not isinstance(finding.content, str) or not finding.content.strip():
                raise EvidenceMapError(f"Finding {finding.id} must have non-empty content.")
            if finding.id in self._findings or finding.id in batch_ids:
                raise EvidenceMapError(f"Duplicate finding id: {finding.id}")
            if finding.finding_type not in VALID_FINDING_TYPES:
                raise EvidenceMapError(f"Invalid finding type: {finding.finding_type}")
            if not isinstance(finding.verified, bool):
                raise EvidenceMapError(f"Finding {finding.id} verified must be bool.")
            if len(finding.evidence_refs) != len(set(finding.evidence_refs)):
                raise EvidenceMapError(f"Finding {finding.id} has duplicate evidence references.")
            for ref in finding.evidence_refs:
                self.validate_evidence_reference(finding.hypothesis_id, ref)
            batch_ids.add(finding.id)

        for finding in findings:
            self._findings[finding.id] = copy.deepcopy(finding)
            self._hypothesis_findings.setdefault(finding.hypothesis_id, []).append(
                finding.id
            )

    def validate_evidence_reference(self, hypothesis_id: str, evidence_id: str) -> None:
        """Validate that an evidence reference exists and belongs to the hypothesis."""
        item = self._evidence.get(evidence_id)
        if item is None:
            raise EvidenceMapError(f"Unknown evidence reference: {evidence_id}")
        if item.hypothesis_id != hypothesis_id:
            raise EvidenceMapError(
                f"Evidence {evidence_id} belongs to hypothesis {item.hypothesis_id}, "
                f"not {hypothesis_id}"
            )

    def get_evidence(self, item_id: str) -> Optional[EvidenceItem]:
        item = self._evidence.get(item_id)
        return copy.deepcopy(item) if item is not None else None

    def get_finding(self, finding_id: str) -> Optional[Finding]:
        finding = self._findings.get(finding_id)
        return copy.deepcopy(finding) if finding is not None else None

    def evidence_for_hypothesis(self, hypothesis_id: str) -> List[EvidenceItem]:
        return [
            copy.deepcopy(self._evidence[eid])
            for eid in self._hypothesis_evidence.get(hypothesis_id, [])
        ]

    def findings_for_hypothesis(self, hypothesis_id: str) -> List[Finding]:
        return [
            copy.deepcopy(self._findings[fid])
            for fid in self._hypothesis_findings.get(hypothesis_id, [])
        ]

    def findings_by_type(
        self, hypothesis_id: str, finding_type: str
    ) -> List[Finding]:
        return [
            f
            for f in self.findings_for_hypothesis(hypothesis_id)
            if f.finding_type == finding_type
        ]

    def record_evidence_gap(self, hypothesis_id: str, gap: str) -> None:
        """Document missing information and preserve uncertainty."""
        if not hypothesis_id.strip() or not gap.strip():
            raise EvidenceMapError("Hypothesis id and evidence gap are required.")
        self._evidence_gaps.setdefault(hypothesis_id, []).append(gap.strip())

    def evidence_gaps(self, hypothesis_id: str) -> List[str]:
        return list(self._evidence_gaps.get(hypothesis_id, []))

    def unverified_findings(self, hypothesis_id: str) -> List[Finding]:
        """Findings that are not verified (assumptions/interpretations flagged)."""
        return [
            f for f in self.findings_for_hypothesis(hypothesis_id) if not f.verified
        ]

    def summary(self, hypothesis_id: str) -> Dict[str, Any]:
        return {
            "hypothesis_id": hypothesis_id,
            "evidence_count": len(self.evidence_for_hypothesis(hypothesis_id)),
            "finding_count": len(self.findings_for_hypothesis(hypothesis_id)),
            "by_type": {
                t: len(self.findings_by_type(hypothesis_id, t))
                for t in (
                    FindingType.SOURCE_MATERIAL,
                    FindingType.SUPPORTED_FINDING,
                    FindingType.INTERPRETATION,
                    FindingType.ASSUMPTION,
                    FindingType.RECOMMENDATION,
                )
            },
            "evidence_gaps": self.evidence_gaps(hypothesis_id),
            "unverified_findings": [f.id for f in self.unverified_findings(hypothesis_id)],
        }
