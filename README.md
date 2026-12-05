# MAgent — Axiom Hive Team Dynamic Management Assistant

Assistive and non-authoritative analysis and verification framework.
Preserves human authority over consequential conclusions, approvals, and
actions while maintaining evidence discipline and constructive communication.

## Specification

The framework implements `spec.json` (Axiom Hive Team Dynamic Management
Assistant, version date December 4, 2026), organized around five operational
mechanisms:

1. **Preservation of Human Decision-Making Authority** (`agent_role_and_authority`)
   — The system is an assistive verification tool, not a decision-maker. It
   blocks autonomous consequential decisions and role swapping; final approvals
   rest with human operators. Implemented by `AuthorityGate`.

2. **Conflict Reduction and Constructive Communication** (`principles`)
   — `supportive_response_boundaries` and
   `educational_feedback_and_corrective_action`. Avoids dismissal and
   invalidation; directs mistakes toward educational feedback and practical
   corrective action. Implemented by `PrinciplesChecker`.

3. **Mitigation of Cognitive and Selection Bias** (`research_and_planning`,
   `hypothesis_verification_workflow`) — Mandates non-confirming evidence
   alongside supporting evidence; evaluates multiple competing hypotheses
   concurrently against uniform criteria. Implemented by the 7-step
   `HypothesisVerificationWorkflow`.

4. **Separation of Verified Evidence from Assumptions** (`evidence_mapping`,
   `output_and_verification_requirements`) — Explicitly labels and separates
   source material, supported findings, interpretations, unverified
   assumptions, and recommendations; documents evidence gaps and preserves
   uncertainty. Implemented by `EvidenceMap`, `SourceIndex`, `EvidenceItem`,
   `Finding`.

5. **Auditability and Traceability** (`information_governance_and_technical_management`,
   `source_index_fields`) — Tracks source metadata (provenance, methodology,
   relevance, timestamp, limitations); enforces non-destructive updates and an
   auditable trail of analytical adjustments. Implemented by `AuditTrail`,
   `AuditEntry`, `VersionedRecord`.

## Installation

```bash
pip install .
```

Or in editable mode:

```bash
pip install -e .
```

## CLI usage

```bash
magent init
magent define H1 "Hypothesis one" "description" "boundaries" "objective" "scope" --tag team-dynamics
magent add-evidence H1 E1 "supporting content" --stance supporting --provenance repo --methodology review --relevance high
magent add-finding H1 F1 supported_finding "finding text" --evidence-ref E1 --verified
magent evaluate H1 H2
magent compare H1 H2
magent document H1 "decision" "rationale" --risk "risk text" --open-question "question"
magent present H1 "conclusion text" --supported-by F1 --uncertainty "gap note"
magent approve conclusion-H1 operator-name
magent review "text to check for principle violations"
magent audit [target]
magent status H1
```

### Workflow steps (per hypothesis)

1. `define` — Define alternatives
2. `add-evidence` — Expand and classify research / index evidence
3. `evaluate` — Evaluate alternatives
4. `compare` — Compare in parallel
5. `document` — Document reasoning
6. `present` — Present for human review
7. `approve`/`reject` — Human operator decides (no autonomous release)

## Python API

```python
from magent import (
    AuthorityGate, EvidenceMap, AuditTrail, PrinciplesChecker,
    HypothesisVerificationWorkflow, SourceIndex, EvidenceItem, Finding,
)

authority = AuthorityGate()
evidence = EvidenceMap()
governance = AuditTrail()
principles = PrinciplesChecker()
wf = HypothesisVerificationWorkflow(authority, evidence, governance, principles)

hyp = wf.define_alternative("H1", "Name", "desc", "bounds", "obj", "scope")
wf.index_evidence("H1", [{
    "id": "E1", "content": "...", "stance": "non_confirming",
    "source": {"provenance": "...", "methodology": "...", "relevance": "...", "limitations": "..."},
}])
conclusion = wf.present_for_human_review("H1", "conclusion text", supported_by=["E1"])
# conclusion.status == "pending" until a human operator calls:
authority.approve_conclusion("conclusion-H1", "operator")
```

## Design notes

* Standard library only — no third-party dependencies.
* All audit entries are append-only; prior versions are preserved
  (non-destructive updates).
* Consequential conclusions are never released autonomously — human approval
  is required via `AuthorityGate.approve_conclusion`.
* Output text can be screened with `PrinciplesChecker.review` to surface
  dismissive, escalatory, or emotion-as-evidence language with corrective
  suggestions.

## Documentation

- [Capabilities](docs/CAPABILITIES.md)
- [Safety measures](docs/SAFETY.md)
- [System log](docs/SYSTEM_LOG.md)
- [Agent requirements](docs/AGENT_REQUIREMENTS.md)
- [Changelog](CHANGELOG.md)
