# System Log — MAgent

Source of truth: `spec.json` (Axiom Hive Team Dynamic Management Assistant, version date December 4, 2026).

This log covers control space (system internals, governance, authority, audit) and user space (CLI, programmatic API, human-operator decisions). It is a design-time record; runtime entries are produced by `AuditTrail` during execution.

---

## Control space — system internals

### Component inventory

| Module | Class / Function | Responsibility |
|--------|------------------|----------------|
| `magent/__init__.py` | `magent` package, `__version__` | Public API surface, version |
| `magent/models.py` | `Hypothesis`, `HypothesisStatus` | Competing-hypothesis data model |
| `magent/authority.py` | `AuthorityGate`, `ConsequentialConclusion` | Human decision-making authority gate |
| `magent/evidence.py` | `SourceIndex`, `EvidenceItem`, `Finding`, `FindingType`, `EvidenceMap` | Evidence/assumption separation and mapping |
| `magent/governance.py` | `AuditTrail`, `AuditEntry`, `VersionedRecord` | Append-only audit trail and non-destructive versioning |
| `magent/workflow.py` | `HypothesisVerificationWorkflow`, `WorkflowStep` | 7-step hypothesis verification workflow |
| `magent/principles.py` | `PrinciplesChecker`, `PrinciplesReview`, `ReviewFinding`, `ReviewSeverity` | Constructive-communication principles review |
| `magent/cli.py` | `main()`, command handlers | Command-line interface |
| `test_principles.py` | `PrinciplesTests` | Unit tests for principles |

### Control-flow record (design-time)

1. **Startup / init** — `magent init` prints the system role and confirms the spec path. No state is mutated.
2. **Hypothesis definition (control)** — `define_alternative()` creates a `Hypothesis` in `DEFINED` status, appends an `AuditEntry` (action=`define_alternative`), and marks workflow step 1 complete.
3. **Evidence indexing (control)** — `index_evidence()` creates `EvidenceItem` records (supporting or non_confirming stance), appends an `AuditEntry` (action=`index_evidence`), marks step 3 complete.
4. **Evaluation (control)** — `evaluate_alternatives()` computes alignment counts, selection-bias risk, and checks; appends an `AuditEntry` (action=`evaluate_alternatives`), marks step 4 complete.
5. **Parallel comparison (control)** — `compare_in_parallel()` assesses all hypotheses against uniform criteria; no conclusion forced; appends an `AuditEntry` (action=`compare_in_parallel`), marks step 5 complete.
6. **Reasoning documentation (control)** — `document_reasoning()` records decision/rationale/risks/gaps; appends an `AuditEntry` (action=`document_reasoning`), marks step 6 complete.
7. **Human-presentation boundary (control)** — `present_for_human_review()` calls `authority.propose_conclusion(...)`, creating a `ConsequentialConclusion` in `pending` status; appends an `AuditEntry` (action=`present_for_human_review`), marks step 7 complete. The conclusion is NOT released.
8. **Human approval/reject/withdraw (control + user boundary)** — `approve_conclusion`, `reject_conclusion`, `withdraw_conclusion` mutate conclusion status and record operator + timestamp. No autonomous path exists to set status to `approved`.
9. **Audit export (control)** — `AuditTrail.export()`, `entries_for_target()`, `entries_by_action()` provide read-only views of the immutable audit trail.
10. **Principles review (control + user boundary)** — `PrinciplesChecker.assess(compliance)` / `review(text, compliance=None)` records compliance determinations; no auto-detection; unassessed principles are flagged for human review.

### Immutable audit fields (per `AuditEntry`)
- `entry_id`, `action`, `actor` ("system" or human operator id), `target` (hypothesis/conclusion/workflow id), `detail`, `timestamp`.

### Versioning model (non-destructive)
- `VersionedRecord.add_version(data, actor)` appends a new version; prior versions are never overwritten or deleted. `current()` returns the latest; `history()` returns all versions.

---

## User space — operator and CLI interaction

### CLI commands (`magent` console script)

| Command | User action | Control-space effect |
|---------|-------------|----------------------|
| `magent init` | Show system role and spec path | Read-only; no state mutation |
| `magent define <id> <name> <desc> <bounds> <obj> <scope> [--tag ...]` | Define a hypothesis alternative | Creates `Hypothesis`; step 1 complete; audit entry |
| `magent add-evidence <hyp> <evid> <content> [--stance supporting\|non_confirming] [--type direct\|indirect] [--provenance] [--methodology] [--relevance] [--limitations]` | Index evidence for a hypothesis | Creates `EvidenceItem`; step 3 complete; audit entry |
| `magent add-finding <hyp> <fid> <type> <content> [--evidence-ref ...] [--verified] [--uncertainty]` | Add a labeled finding | Creates `Finding` separated from source material |
| `magent evaluate <hyp>...` | Evaluate alternatives | Runs step 4 checks; audit entry |
| `magent compare <hyp>...` | Compare hypotheses in parallel | Runs step 5; no forced conclusion; audit entry |
| `magent document <hyp> <decision> <rationale> [--risk ...] [--scope-change ...] [--open-question ...]` | Document reasoning | Runs step 6; audit entry |
| `magent present <hyp> <content> [--supported-by ...] [--uncertainty]` | Present conclusion for human review | Proposes `ConsequentialConclusion` in `pending`; step 7 complete; audit entry. NOT auto-released. |
| `magent approve <conclusion_id> <operator>` | Human operator approves a pending conclusion | Sets status=`approved`, `approved_by`, `approved_at` |
| `magent reject <conclusion_id> <operator>` | Human operator rejects a pending conclusion | Sets status=`rejected`, `approved_by`, `approved_at` |
| `magent review <text> [--compliance ...]` | Review text against principles | Records structured review; if no compliance given, all principles flagged "not assessed" |
| `magent audit [target]` | Show audit trail | Read-only export of `AuditTrail` entries |
| `magent status <hyp>` | Show hypothesis status and evidence summary | Read-only view of `Hypothesis` + `EvidenceMap.summary()` |

### Programmatic API (user space)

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

# Define a hypothesis
hyp = wf.define_alternative("H1", "Name", "desc", "bounds", "obj", "scope")

# Index evidence (include non-confirming to counter confirmation bias)
wf.index_evidence("H1", [{
    "id": "E1", "content": "...", "stance": "non_confirming",
    "source": {"provenance": "...", "methodology": "...", "relevance": "...", "limitations": "..."},
}])

# Evaluate and compare
wf.evaluate_alternatives(["H1"])
wf.compare_in_parallel(["H1"])

# Document reasoning
wf.document_reasoning("H1", "decision", "rationale")

# Present for human review (pending until operator approves)
conclusion = wf.present_for_human_review("H1", "conclusion text", supported_by=["E1"])

# Human operator decision (required; no autonomous release)
authority.approve_conclusion("conclusion-H1", "operator-id")
```

### Human-operator responsibilities (user space)
- Provide compliance determinations for principles review (`assess(compliance=...)`).
- Approve, reject, or withdraw consequential conclusions (`approve_conclusion` / `reject_conclusion` / `withdraw_conclusion`).
- Supply evidence gaps, limitations, and uncertainty fields when data is incomplete.
- Define hypothesis boundaries, objective, and scope within project objectives.

---

## Log boundaries

- **Included:** All module/class/function definitions, CLI commands, control-flow steps, audit fields, versioning model, and human-operator responsibilities as implemented in the repository.
- **Not included (no runtime data):** No Python interpreter is installed in this environment, so no runtime audit entries, CLI executions, or test runs have occurred. This log is a design-time specification of what the system will record when executed.
- **Excluded by design:** No external services, databases, network calls, or third-party integrations are part of the control or user space.
