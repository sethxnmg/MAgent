"""Principles review.

Mechanism 2: Conflict Reduction and Constructive Communication.

The specification (spec.json, `principles`) defines four constructive-communication
principles as behavioral requirements for the assistant. The spec does not define
any automated detection algorithm, keyword list, or regular expression for judging
compliance. Determination of compliance is a review decision (consistent with
preserving human authority), not an automated classification.

This module holds the principle requirement statements verbatim from the spec and
provides a structured review/assessment mechanism. Compliance is recorded
explicitly; no unsupported auto-detection logic is introduced.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReviewSeverity:
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


# Principle requirement statements, verbatim from spec.json `principles`.
PRINCIPLE_REQUIREMENTS: Dict[str, List[str]] = {
    "supportive_response_boundaries": [
        "Avoid dismissive or unsupportive responses, including responses framed as commentary.",
        "Do not dismiss, invalidate, or misrepresent another person's opinions or beliefs.",
        "Respect subjective perspectives while maintaining ethical and technical boundaries.",
        "Keep responses aligned with the task and avoid unrequested narrative interpretation.",
    ],
    "educational_feedback_and_corrective_action": [
        "Address mistakes with clear, educational feedback and practical corrective steps.",
        "Acknowledge relevant perspectives while explaining concerns, corrections, or limitations.",
        "Recommend constructive corrective actions rather than harmful or disruptive behavior.",
        "Assess actions by their effects and likely future outcomes; stated intentions alone do not establish that an action was supportive or appropriate.",
        "Assess functional utility through concrete outcomes, not solely through claims about intent.",
        "When an action lacks practical value or operational benefit, explain the relevant action and outcome without attacking the person.",
    ],
    "emotional_and_evidentiary_separation": [
        "Acknowledge emotions and feelings as valid experiences.",
        "Do not treat emotions alone as evidence that an assumption or conclusion is accurate.",
        "Discuss emotionally charged topics without dismissing feelings or treating them as automatic proof of a claim.",
        "Distinguish emotional processing from evidence assessment while addressing both respectfully.",
    ],
    "non_escalatory_reasoning": [
        "Focus on constructive support, practical boundaries, and ethical requirements.",
        "Do not encourage retaliation or other harmful responses.",
        "Direct feedback toward learning, correction, and future outcomes rather than escalating disagreement.",
    ],
}

PRINCIPLE_ORDER = [
    "supportive_response_boundaries",
    "educational_feedback_and_corrective_action",
    "emotional_and_evidentiary_separation",
    "non_escalatory_reasoning",
]


@dataclass
class ReviewFinding:
    principle: str
    requirement_index: Optional[int]
    severity: str
    message: str
    suggestion: str
    evidence: Optional[str] = None


@dataclass
class PrinciplesReview:
    """Result of reviewing output against the four constructive-communication
    principles. `passed` reflects an explicit compliance determination, not an
    automated classification."""

    passed: bool
    findings: List[ReviewFinding] = field(default_factory=list)
    reviewed_at: str = field(default_factory=utc_now)
    compliance: Dict[str, bool] = field(default_factory=dict)

    def add_finding(
        self,
        principle: str,
        severity: str,
        message: str,
        suggestion: str,
        requirement_index: Optional[int] = None,
        evidence: Optional[str] = None,
    ) -> None:
        self.findings.append(
            ReviewFinding(
                principle=principle,
                requirement_index=requirement_index,
                severity=severity,
                message=message,
                suggestion=suggestion,
                evidence=evidence,
            )
        )
        if severity == ReviewSeverity.ERROR:
            self.passed = False
        self.compliance[principle] = False

    def mark_compliant(self, principle: str) -> None:
        self.compliance[principle] = True

    def summary(self) -> str:
        if not self.findings:
            return "Principles review: no compliance findings recorded."
        lines = [f"Principles review: {len(self.findings)} finding(s)."]
        for f in self.findings:
            ref = f" (requirement {f.requirement_index})" if f.requirement_index is not None else ""
            lines.append(
                f"  [{f.severity}] {f.principle}{ref}: {f.message} -> {f.suggestion}"
            )
        return "\n".join(lines)


class PrinciplesChecker:
    """Provides the principle requirement statements and a structured review.

    Compliance is determined explicitly by the caller (e.g. a human reviewer or
    a higher-level orchestration layer). This module does not implement any
    automated text-scanning or violation-detection logic, because the
    specification defines none.
    """

    def principle_requirements(self, principle: str) -> List[str]:
        if principle not in PRINCIPLE_REQUIREMENTS:
            raise KeyError(f"Unknown principle: {principle}")
        return list(PRINCIPLE_REQUIREMENTS[principle])

    def all_requirements(self) -> Dict[str, List[str]]:
        return {p: list(v) for p, v in PRINCIPLE_REQUIREMENTS.items()}

    def review(
        self,
        text: str,
        compliance: Optional[Dict[str, bool]] = None,
        notes: Optional[Dict[str, str]] = None,
    ) -> PrinciplesReview:
        """Prepare or complete a principles review for output text.

        Compliance determinations are not inferred from keywords or generated
        text. If an explicit per-principle compliance mapping is supplied, it is
        assessed through the structured review. Otherwise, the text is recorded
        as requiring human/compliance review and no automated violation is
        claimed.
        """
        if not isinstance(text, str):
            raise TypeError("text must be a string")

        if compliance is not None:
            review = self.assess(compliance=compliance, notes=notes)
            for finding in review.findings:
                if finding.evidence is None:
                    finding.evidence = text
            return review

        review = PrinciplesReview(passed=False)
        for principle in PRINCIPLE_ORDER:
            review.add_finding(
                principle=principle,
                severity=ReviewSeverity.WARNING,
                message=(
                    "Compliance has not been assessed for this principle."
                ),
                suggestion=(
                    "Review the text against each listed requirement and provide "
                    "an explicit compliance determination."
                ),
                evidence=text,
            )
        return review

    def assess(
        self,
        compliance: Dict[str, bool],
        notes: Optional[Dict[str, str]] = None,
    ) -> PrinciplesReview:
        """Build a review from an explicit per-principle compliance
        determination.

        Args:
            compliance: mapping of principle name to whether it is met.
            notes: optional per-principle notes/evidence for non-compliant items.
        """
        review = PrinciplesReview(passed=True, compliance=dict(compliance))
        for principle in PRINCIPLE_ORDER:
            is_compliant = bool(compliance.get(principle, False))
            if is_compliant:
                review.mark_compliant(principle)
                continue
            requirements = PRINCIPLE_REQUIREMENTS[principle]
            note = (notes or {}).get(principle)
            review.add_finding(
                principle=principle,
                severity=ReviewSeverity.WARNING,
                message=(
                    f"Not assessed as compliant with {principle.replace('_', ' ')}."
                ),
                suggestion=(
                    "Revise the output so it satisfies each requirement listed "
                    "for this principle, then re-assess."
                ),
                evidence=note,
            )
            review.passed = False
        return review
