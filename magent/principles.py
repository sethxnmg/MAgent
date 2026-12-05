"""Principles review.

Mechanism 2: Conflict Reduction and Constructive Communication.

Implements supportive_response_boundaries, non_escalatory_reasoning,
educational_feedback_and_corrective_action, and
emotional_and_evidentiary_separation.

Reviews output text for dismissive language, escalation, treating emotion as
evidence, and personal attacks; emits corrective-action findings rather than
blocking output.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReviewSeverity:
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class ReviewFinding:
    principle: str
    severity: str
    message: str
    suggestion: str
    matched_text: Optional[str] = None


@dataclass
class PrinciplesReview:
    """Result of reviewing text against the four constructive-communication
    principles."""

    passed: bool
    findings: List[ReviewFinding] = field(default_factory=list)
    reviewed_at: str = field(default_factory=utc_now)

    def add_finding(
        self,
        principle: str,
        severity: str,
        message: str,
        suggestion: str,
        matched_text: Optional[str] = None,
    ) -> None:
        self.findings.append(
            ReviewFinding(
                principle=principle,
                severity=severity,
                message=message,
                suggestion=suggestion,
                matched_text=matched_text,
            )
        )
        if severity == ReviewSeverity.ERROR:
            self.passed = False

    def summary(self) -> str:
        if not self.findings:
            return "No principle violations detected."
        lines = [f"Principles review: {len(self.findings)} finding(s)."]
        for f in self.findings:
            lines.append(
                f"  [{f.severity}] {f.principle}: {f.message} -> {f.suggestion}"
            )
        return "\n".join(lines)


# Dismissive / invalidating language patterns (supportive_response_boundaries).
DISMISSIVE_PATTERNS = [
    r"\byou'?re (wrong|mistaken|confused|overreacting)\b",
    r"\bthat'?s (ridiculous|absurd|laughable|nonsense)\b",
    r"\bignore (that|this|it)\b",
    r"\b(nonsense|garbage|nonsensical)\b",
    r"\bno one cares\b",
    r"\bstop (complaining|whining)\b",
]

# Escalatory / retaliation language (non_escalatory_reasoning).
ESCALATORY_PATTERNS = [
    r"\b(retaliat|get back|payback|revenge)\b",
    r"\bescalate\b",
    r"\bfight back\b",
    r"\bmake them (pay|regret)\b",
    r"\bteach them a lesson\b",
]

# Personal attacks / ad hominem (educational_feedback).
PERSONAL_ATTACK_PATTERNS = [
    r"\b(you are|you'?re) (incompetent|stupid|lazy|unprofessional)\b",
    r\b(your|you'?re) (fault|blame)\b",
    r\battack the person\b",
]

# Emotion-as-evidence patterns (emotional_and_evidentiary_separation).
EMOTION_AS_EVIDENCE_PATTERNS = [
    r"\bbecause (you|they|he|she|it) (feel|feels)\b",
    r"\b(it|that) must be true because\b.*\b(feel|feels|upset|angry)\b",
    r"\b(feelings|emotions) prove\b",
    r"\b(feel|feels) like (it|that) is (accurate|true|correct)\b",
]


class PrinciplesChecker:
    """Scans text for principle violations and suggests corrective actions."""

    def __init__(self) -> None:
        self._compiled: Dict[str, List[re.Pattern[str]]] = {
            "supportive_response_boundaries": [
                re.compile(p, re.IGNORECASE) for p in DISMISSIVE_PATTERNS
            ],
            "non_escalatory_reasoning": [
                re.compile(p, re.IGNORECASE) for p in ESCALATORY_PATTERNS
            ],
            "educational_feedback_and_corrective_action": [
                re.compile(p, re.IGNORECASE) for p in PERSONAL_ATTACK_PATTERNS
            ],
            "emotional_and_evidentiary_separation": [
                re.compile(p, re.IGNORECASE) for p in EMOTION_AS_EVIDENCE_PATTERNS
            ],
        }

    def review(self, text: str) -> PrinciplesReview:
        review = PrinciplesReview(passed=True)
        for principle, patterns in self._compiled.items():
            for pattern in patterns:
                match = pattern.search(text)
                if match:
                    matched = match.group(0)
                    review.add_finding(
                        principle=principle,
                        severity=ReviewSeverity.WARNING,
                        message=(
                            f"Potential {principle.replace('_', ' ')} violation "
                            f"detected."
                        ),
                        suggestion=self._suggestion(principle),
                        matched_text=matched,
                    )
        return review

    def _suggestion(self, principle: str) -> str:
        suggestions = {
            "supportive_response_boundaries": (
                "Rephrase to avoid dismissal or invalidation; acknowledge the "
                "perspective while staying aligned with the task."
            ),
            "non_escalatory_reasoning": (
                "Redirect toward learning, correction, and future outcomes; "
                "remove retaliatory or escalatory language."
            ),
            "educational_feedback_and_corrective_action": (
                "Address the action/effect, not the person; offer concrete "
                "corrective steps without personal attack."
            ),
            "emotional_and_evidentiary_separation": (
                "Acknowledge feelings as valid but do not treat them alone as "
                "evidence; separate emotional processing from evidence assessment."
            ),
        }
        return suggestions.get(principle, "Review and revise the flagged passage.")
