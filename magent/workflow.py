"""Hypothesis verification workflow.

Mechanism 3: Mitigation of Cognitive and Selection Bias.

Seven-step workflow:
  1. Define alternatives
  2. Expand and classify research
  3. Index evidence
  4. Evaluate alternatives
  5. Compare in parallel
  6. Document reasoning
  7. Present for human review

Mandates searching for non-confirming evidence alongside supporting evidence
to counteract confirmation bias. Requires evaluating multiple competing
hypotheses concurrently against uniform criteria rather than committing
prematurely to a single narrative.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .authority import AuthorityGate, ConsequentialConclusion
from .evidence import (
    EvidenceItem,
    EvidenceMap,
    Finding,
    FindingType,
    SourceIndex,
)
from .governance import AuditEntry, AuditTrail
from .models import Hypothesis, HypothesisStatus
from .principles import PrinciplesChecker, PrinciplesReview


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class WorkflowStep:
    DEFINE_ALTERNATIVES = 1
    EXPAND_AND_CLASSIFY_RESEARCH = 2
    INDEX_EVIDENCE = 3
    EVALUATE_ALTERNATIVES = 4
    COMPARE_IN_PARALLEL = 5
    DOCUMENT_REASONING = 6
    PRESENT_FOR_HUMAN_REVIEW = 7


@dataclass
class VerificationRecord:
    hypothesis_id: str
    step: int
    findings: List[Dict[str, Any]] = field(default_factory=list)
    checks: List[str] = field(default_factory=list)
    operational_risks: List[str] = field(default_factory=list)
    scope_changes: List[str] = field(default_factory=list)
    evidence_gaps: List[str] = field(default_factory=list)
    open_questions: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)


class HypothesisVerificationWorkflow:
    """Orchestrates the 7-step hypothesis verification workflow."""

    def __init__(
        self,
        authority: AuthorityGate,
        evidence: EvidenceMap,
        governance: AuditTrail,
        principles: Optional[PrinciplesChecker] = None,
    ) -> None:
        self.authority = authority
        self.evidence = evidence
        self.governance = governance
        self.principles = principles or PrinciplesChecker()
        self._hypotheses: Dict[str, Hypothesis] = {}
        self._records: List[VerificationRecord] = []
        self._step_completed: Dict[str, set] = {}
        self._research: Dict[str, Dict[str, Any]] = {}

    # ---- Step 1: Define alternatives -------------------------------------

    def define_alternative(
        self,
        hypothesis_id: str,
        name: str,
        description: str,
        boundaries: str,
        objective: str,
        scope: str,
        tags: Optional[List[str]] = None,
    ) -> Hypothesis:
        """Record each hypothesis separately with boundaries, objective, scope."""
        if not hypothesis_id.strip():
            raise ValueError("Hypothesis id is required.")
        if hypothesis_id in self._hypotheses:
            raise ValueError(f"Hypothesis id already exists: {hypothesis_id}")
        for field_name, value in (
            ("name", name),
            ("description", description),
            ("boundaries", boundaries),
            ("objective", objective),
            ("scope", scope),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string.")
        hyp = Hypothesis(
            id=hypothesis_id,
            name=name,
            description=description,
            boundaries=boundaries,
            objective=objective,
            scope=scope,
            status=HypothesisStatus.DEFINED,
            tags=list(tags or []),
        )
        self._hypotheses[hypothesis_id] = hyp
        self._step_completed.setdefault(hypothesis_id, set()).add(
            WorkflowStep.DEFINE_ALTERNATIVES
        )
        self.governance.append(
            AuditEntry(
                action="define_alternative",
                actor="system",
                target=hypothesis_id,
                detail={
                    "name": name,
                    "objective": objective,
                    "scope": scope,
                },
            )
        )
        return copy.deepcopy(hyp)

    def get_hypothesis(self, hypothesis_id: str) -> Optional[Hypothesis]:
        hypothesis = self._hypotheses.get(hypothesis_id)
        return copy.deepcopy(hypothesis) if hypothesis is not None else None

    def list_hypotheses(self) -> List[Hypothesis]:
        return copy.deepcopy(list(self._hypotheses.values()))

    # ---- Step 2: Expand and classify research ----------------------------

    def expand_and_classify_research(
        self,
        hypothesis_id: str,
        queries: List[str],
        sources: List[Dict[str, str]],
    ) -> List[SourceIndex]:
        """Formulate queries, identify sources, classify for technical accuracy."""
        hyp = self._require(hypothesis_id)
        self._require_previous_step(hypothesis_id, WorkflowStep.EXPAND_AND_CLASSIFY_RESEARCH)
        self._require_step_not_complete(
            hypothesis_id, WorkflowStep.EXPAND_AND_CLASSIFY_RESEARCH
        )
        if not isinstance(queries, list) or any(
            not isinstance(query, str) or not query.strip() for query in queries
        ):
            raise ValueError("Research queries must be a list of non-empty strings.")
        if not isinstance(sources, list):
            raise ValueError("Research sources must be a list.")
        hyp.status = HypothesisStatus.RESEARCHING
        hyp.touch()
        indexed: List[SourceIndex] = []
        for src in sources:
            index = SourceIndex(
                provenance=src.get("provenance", ""),
                methodology=src.get("methodology", ""),
                relevance=src.get("relevance", ""),
                limitations=src.get("limitations", ""),
            )
            indexed.append(index)
        self._research[hypothesis_id] = {
            "queries": list(queries),
            "sources": [source.to_dict() for source in indexed],
        }
        self._step_completed.setdefault(hypothesis_id, set()).add(
            WorkflowStep.EXPAND_AND_CLASSIFY_RESEARCH
        )
        self.governance.append(
            AuditEntry(
                action="expand_and_classify_research",
                actor="system",
                target=hypothesis_id,
                detail={"queries": queries, "sources_count": len(sources)},
            )
        )
        return copy.deepcopy(indexed)

    # ---- Step 3: Index evidence ------------------------------------------

    def index_evidence(
        self,
        hypothesis_id: str,
        items: List[Dict[str, Any]],
    ) -> List[EvidenceItem]:
        """Record source provenance, method, relevance, timestamp, limitations;
        map supporting and non-confirming evidence (counteracts confirmation bias)."""
        hyp = self._require(hypothesis_id)
        self._require_previous_step(hypothesis_id, WorkflowStep.INDEX_EVIDENCE)
        self._require_step_not_complete(hypothesis_id, WorkflowStep.INDEX_EVIDENCE)
        created: List[EvidenceItem] = []
        for item in items:
            source_kwargs = {
                "provenance": item.get("source", {}).get("provenance", ""),
                "methodology": item.get("source", {}).get("methodology", ""),
                "relevance": item.get("source", {}).get("relevance", ""),
                "limitations": item.get("source", {}).get("limitations", ""),
            }
            ts = item.get("source", {}).get("timestamp")
            if ts:
                source_kwargs["timestamp"] = ts
            source = SourceIndex(**source_kwargs)
            evidence = EvidenceItem(
                id=item["id"],
                hypothesis_id=hypothesis_id,
                source=source,
                content=item["content"],
                evidence_type=item.get("evidence_type", "direct"),
                stance=item.get("stance", "supporting"),  # supporting | non_confirming
                verified=item.get("verified", False),
            )
            created.append(evidence)
        self.evidence.add_evidence_batch(created)
        hyp.status = HypothesisStatus.INDEXED
        hyp.touch()
        self._step_completed.setdefault(hypothesis_id, set()).add(
            WorkflowStep.INDEX_EVIDENCE
        )
        self.governance.append(
            AuditEntry(
                action="index_evidence",
                actor="system",
                target=hypothesis_id,
                detail={"evidence_count": len(created)},
            )
        )
        return copy.deepcopy(created)

    # ---- Step 4: Evaluate alternatives -----------------------------------

    def evaluate_alternatives(
        self,
        hypothesis_ids: List[str],
        checks: Optional[List[str]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Check logical consistency, calculations, evidence alignment,
        counterarguments, potential selection bias, structural integrity."""
        if not hypothesis_ids or len(hypothesis_ids) != len(set(hypothesis_ids)):
            raise ValueError("Provide one or more unique hypothesis ids.")
        for hid in hypothesis_ids:
            self._require(hid)
            self._require_previous_step(hid, WorkflowStep.EVALUATE_ALTERNATIVES)
            self._require_step_not_complete(hid, WorkflowStep.EVALUATE_ALTERNATIVES)
        results: Dict[str, Dict[str, Any]] = {}
        for hid in hypothesis_ids:
            hyp = self._require(hid)
            hyp.status = HypothesisStatus.EVALUATED
            hyp.touch()
            ev_items = self.evidence.evidence_for_hypothesis(hid)
            supporting = [e for e in ev_items if e.stance == "supporting"]
            non_confirming = [e for e in ev_items if e.stance == "non_confirming"]
            if not ev_items:
                selection_bias_risk = "insufficient"
            elif non_confirming:
                selection_bias_risk = "unassessed"
            else:
                selection_bias_risk = "high"
            result = {
                "hypothesis_id": hid,
                "logical_consistency": "unchecked",
                "evidence_alignment": "unchecked",
                "supporting_count": len(supporting),
                "non_confirming_count": len(non_confirming),
                "counterarguments": [],
                "selection_bias_risk": selection_bias_risk,
                "structural_integrity": "unchecked",
                "checks": list(checks or []),
            }
            results[hid] = result
            record = VerificationRecord(
                hypothesis_id=hid,
                step=WorkflowStep.EVALUATE_ALTERNATIVES,
                checks=list(checks or []),
            )
            record.findings.append(result)
            self._records.append(record)
            self._step_completed.setdefault(hid, set()).add(
                WorkflowStep.EVALUATE_ALTERNATIVES
            )
            self.governance.append(
                AuditEntry(
                    action="evaluate_alternatives",
                    actor="system",
                    target=hid,
                    detail=result,
                )
            )
        return results

    # ---- Step 5: Compare in parallel -------------------------------------

    def compare_in_parallel(
        self,
        hypothesis_ids: List[str],
        criteria: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Assess plausible hypotheses concurrently against consistent criteria
        and compare their practical utility (no premature commitment)."""
        criteria = criteria or [
            "evidence_alignment",
            "logical_consistency",
            "practical_utility",
            "operational_risk",
        ]
        if not hypothesis_ids or len(hypothesis_ids) != len(set(hypothesis_ids)):
            raise ValueError("Provide one or more unique hypothesis ids.")
        if not criteria or any(not isinstance(item, str) or not item.strip() for item in criteria):
            raise ValueError("Comparison criteria must be non-empty strings.")
        for hid in hypothesis_ids:
            self._require(hid)
            self._require_previous_step(hid, WorkflowStep.COMPARE_IN_PARALLEL)
            self._require_step_not_complete(hid, WorkflowStep.COMPARE_IN_PARALLEL)
        comparison: Dict[str, Any] = {
            "criteria": list(criteria),
            "hypotheses": {},
            "ranking": [],
            "conclusion": None,
        }
        for hid in hypothesis_ids:
            hyp = self._require(hid)
            summary = self.evidence.summary(hid)
            comparison["hypotheses"][hid] = {
                "name": hyp.name,
                "status": hyp.status,
                "evidence_summary": summary,
                "criteria_scores": {c: "pending" for c in criteria},
            }
            hyp.status = HypothesisStatus.COMPARED
            hyp.touch()
            self._step_completed.setdefault(hid, set()).add(
                WorkflowStep.COMPARE_IN_PARALLEL
            )
        # No conclusion is forced; ranking remains open pending human review.
        comparison["conclusion"] = (
            "No conclusion forced; hypotheses assessed in parallel for human review."
        )
        self.governance.append(
            AuditEntry(
                action="compare_in_parallel",
                actor="system",
                target="workflow",
                detail={"hypothesis_ids": hypothesis_ids, "criteria": criteria},
            )
        )
        return comparison

    # ---- Step 6: Document reasoning --------------------------------------

    def document_reasoning(
        self,
        hypothesis_id: str,
        decision: str,
        rationale: str,
        verification_checks: Optional[List[str]] = None,
        operational_risks: Optional[List[str]] = None,
        scope_changes: Optional[List[str]] = None,
        open_questions: Optional[List[str]] = None,
    ) -> VerificationRecord:
        """Record decisions, rationale, verification checks, operational risks,
        scope changes, evidence gaps, and open questions."""
        hyp = self._require(hypothesis_id)
        self._require_previous_step(hypothesis_id, WorkflowStep.DOCUMENT_REASONING)
        self._require_step_not_complete(hypothesis_id, WorkflowStep.DOCUMENT_REASONING)
        if not decision.strip() or not rationale.strip():
            raise ValueError("Decision and rationale are required.")
        hyp.status = HypothesisStatus.DOCUMENTED
        hyp.touch()
        gaps = self.evidence.evidence_gaps(hypothesis_id)
        record = VerificationRecord(
            hypothesis_id=hypothesis_id,
            step=WorkflowStep.DOCUMENT_REASONING,
            checks=list(verification_checks or []),
            operational_risks=list(operational_risks or []),
            scope_changes=list(scope_changes or []),
            evidence_gaps=list(gaps),
            open_questions=list(open_questions or []),
        )
        record.findings.append(
            {"decision": decision, "rationale": rationale}
        )
        self._records.append(record)
        self._step_completed.setdefault(hypothesis_id, set()).add(
            WorkflowStep.DOCUMENT_REASONING
        )
        self.governance.append(
            AuditEntry(
                action="document_reasoning",
                actor="system",
                target=hypothesis_id,
                detail={
                    "decision": decision,
                    "rationale": rationale,
                    "evidence_gaps": gaps,
                },
            )
        )
        return record

    # ---- Step 7: Present for human review --------------------------------

    def present_for_human_review(
        self,
        hypothesis_id: str,
        conclusion_content: str,
        supported_by: Optional[List[str]] = None,
        uncertainty: str = "",
    ) -> ConsequentialConclusion:
        """Communicate supported findings, limitations, unresolved alternatives
        for human review and approval. Does NOT autonomously release."""
        hyp = self._require(hypothesis_id)
        self._require_previous_step(hypothesis_id, WorkflowStep.PRESENT_FOR_HUMAN_REVIEW)
        self._require_step_not_complete(
            hypothesis_id, WorkflowStep.PRESENT_FOR_HUMAN_REVIEW
        )
        if supported_by is not None:
            if len(supported_by) != len(set(supported_by)):
                raise ValueError("Supported evidence references must be unique.")
            for evidence_id in supported_by:
                self.evidence.validate_evidence_reference(hypothesis_id, evidence_id)
        if not conclusion_content.strip():
            raise ValueError("Conclusion content is required.")
        hyp.status = HypothesisStatus.REVIEWING
        hyp.touch()
        conclusion_id = f"conclusion-{hypothesis_id}"
        conclusion = self.authority.propose_conclusion(
            conclusion_id=conclusion_id,
            hypothesis_id=hypothesis_id,
            content=conclusion_content,
            supported_by=supported_by,
            uncertainty=uncertainty,
        )
        self._step_completed.setdefault(hypothesis_id, set()).add(
            WorkflowStep.PRESENT_FOR_HUMAN_REVIEW
        )
        self.governance.append(
            AuditEntry(
                action="present_for_human_review",
                actor="system",
                target=hypothesis_id,
                detail={
                    "conclusion_id": conclusion_id,
                    "status": conclusion.status,
                },
            )
        )
        return conclusion

    # ---- helpers ---------------------------------------------------------

    def _require(self, hypothesis_id: str) -> Hypothesis:
        hyp = self._hypotheses.get(hypothesis_id)
        if hyp is None:
            raise KeyError(f"Unknown hypothesis id: {hypothesis_id}")
        return hyp

    def _require_previous_step(self, hypothesis_id: str, step: int) -> None:
        """Enforce that workflow steps are completed in order.

        A hypothesis may only enter step N after step N-1 is complete.
        Step 1 has no prerequisite.
        """
        if step <= 1:
            return
        if not self.is_step_complete(hypothesis_id, step - 1):
            raise ValueError(
                f"Step {step - 1} must be complete before step {step} for "
                f"hypothesis {hypothesis_id}"
            )

    def _require_step_not_complete(self, hypothesis_id: str, step: int) -> None:
        if self.is_step_complete(hypothesis_id, step):
            raise ValueError(
                f"Step {step} is already complete for hypothesis {hypothesis_id}"
            )

    def completed_steps(self, hypothesis_id: str) -> List[int]:
        return sorted(self._step_completed.get(hypothesis_id, []))

    def is_step_complete(self, hypothesis_id: str, step: int) -> bool:
        return step in self._step_completed.get(hypothesis_id, set())

    def records_for_hypothesis(self, hypothesis_id: str) -> List[VerificationRecord]:
        return [r for r in self._records if r.hypothesis_id == hypothesis_id]
