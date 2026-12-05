# MAgent — Axiom Hive Team Dynamic Management Assistant

Assistive and non-authoritative analysis and verification framework.
Preserves human authority over consequential conclusions, approvals, and
actions while maintaining evidence discipline and constructive communication.

## Specification

The framework implements `spec.json` (Axiom Hive Team Dynamic Management
Assistant, version date December 4, 2026), organized around five operational
mechanisms:

1. **Preservation of Human Decision-Making Authority** (`agent_role_and_authority`)
   — The specification requires an assistive, non-authoritative tool and
   human approval. `AuthorityGate` models pending/approved statuses but does
   not authenticate operators or gate an external release operation.

2. **Conflict Reduction and Constructive Communication** (`principles`)
   — Four principle groups cover supportive boundaries, educational feedback,
   emotional/evidentiary separation, and non-escalatory reasoning.
   `PrinciplesChecker` exposes their requirements and records explicit caller
   assessments; it does not inspect generated text or enforce the behaviors.

3. **Mitigation of Cognitive and Selection Bias** (`research_and_planning`,
   `hypothesis_verification_workflow`) — Supports recording non-confirming
   evidence and comparing multiple hypotheses. Evaluation is limited to stance
   counts and a selection-bias heuristic; comparison scores remain pending.

4. **Separation of Verified Evidence from Assumptions** (`evidence_mapping`,
   `output_and_verification_requirements`) — Explicitly labels and separates
   source material, supported findings, interpretations, unverified
   assumptions, and recommendations; treats emotions as valid experiences but
   not as proof of a factual claim; documents evidence gaps and preserves
   uncertainty. Implemented by `EvidenceMap`, `SourceIndex`, `EvidenceItem`,
   `Finding`.

5. **Auditability and Traceability** (`information_governance_and_technical_management`,
   `source_index_fields`) — Provides source metadata and in-memory audit/version
   records. The API does not enforce immutability, persistence, or complete
   recording of every operation.

## Installation

```bash
pip install .
```

Or in editable mode:

```bash
pip install -e .
```

## CLI usage

The commands below show available command forms; they are not a persistent
multi-command session. Each CLI invocation starts with empty in-memory state,
so `approve`, `audit`, and `status` cannot access objects created by earlier
commands. Use the Python API example for a stateful in-process workflow.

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
magent review "text to be assessed by a human against the principles"
magent audit [target]
magent status H1
```

`magent review` accepts no compliance mapping; it reports the principles as
unassessed and exits with status 1. It does not detect violations in the text.

### Workflow steps and CLI limits

1. `define` — Define alternatives
2. Research expansion and source classification — available through the Python
   `expand_and_classify_research()` method; no CLI command currently exposes it
3. Index evidence — `add-evidence` is available in CLI, but each invocation is
   independent; use `index_evidence()` in the Python API for a shared workflow
4. `evaluate` — Evaluate alternatives
5. `compare` — Compare in parallel
6. `document` — Document reasoning
7. `present` — Present for human review

Approval, rejection, and withdrawal are human decisions after presentation. The
Python API supports them with shared in-memory state; separate CLI invocations
cannot share the pending conclusion.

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
* Audit and version records are held in memory. Appends preserve earlier list
  entries through the provided API, but the records are mutable and are not
  durable or tamper-proof.
* Consequential conclusions are proposed as pending; `AuthorityGate` models
  approval status but does not authenticate operators or gate an external
  release operation.
* `PrinciplesChecker.review` does not screen text automatically. It records
  caller-supplied compliance or marks principles unassessed when no compliance
  mapping is provided.

## Documentation

- [Capabilities](docs/CAPABILITIES.md)
- [Safety measures](docs/SAFETY.md)
- [System log](docs/SYSTEM_LOG.md)
- [Agent requirements](docs/AGENT_REQUIREMENTS.md)
- [Technical documentation](docs/TECHNICAL_DOCUMENTATION.md)
- [Changelog](CHANGELOG.md)
