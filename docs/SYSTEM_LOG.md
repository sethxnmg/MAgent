# System Log — MAgent

Source of truth: `spec.json` (Axiom Hive Team Dynamic Management Assistant, version date December 4, 2026).

This log covers control space (system internals, governance, authority, audit) and user space (CLI, programmatic API, human-operator decisions). It is a design-time and repository-change record, not a live operational log. `AuditTrail` can collect selected in-process workflow events; it does not persist them across process exit.

## System change history

The repository-level chronology is maintained in [`CHANGELOG.md`](../CHANGELOG.md). Its recorded milestones are:

1. **2026-12-05 — Initial implementation:** package scaffold, specification, core Python modules, CLI, and principles tests.
2. **2026-12-05 — Design-correction pass:** removed unsupported text-pattern detection and a no-op authority check; corrected timestamp creation.
3. **2026-12-05 — Specification alignment:** reduced principles to the two groups in `spec.json` and removed unsupported principle categories.
4. **2026-12-05 — Documentation pass:** added capability, safety, system-log, agent-requirements, and technical-documentation files and linked them from the README.
5. **2026-12-05 — Documentation accuracy pass:** clarified in-memory CLI behavior, non-enforced safeguards, interface differences, and control/user-space boundaries in the README and detailed documentation.
6. **2026-12-05 — Agent requirements expansion:** added the requested emotional/evidentiary and non-escalation principles, multiple-perspective and educator-oriented requirements to `spec.json`, the structured principles registry, tests, and supporting documentation.
7. **2026-12-05 — Persistent task workflow:** added a SQLite task store, persistent task CLI commands, HTML task desk and JSON API, operator-gated decisions, feedback/event history, task-store and web integration tests, and a single-container Docker Compose runtime.

This chronology reflects changes recorded in the repository changelog and current documentation. It is not a substitute for version-control history and cannot establish that unrecorded past changes never occurred.

---

## Control space — system internals

### Component inventory

| Module | Class / Function | Responsibility |
|--------|------------------|----------------|
| `magent/__init__.py` | `magent` package, `__version__` | Public API surface, version |
| `magent/models.py` | `Hypothesis`, `HypothesisStatus` | Competing-hypothesis data model |
| `magent/authority.py` | `AuthorityGate`, `ConsequentialConclusion` | Human decision-making authority gate |
| `magent/evidence.py` | `SourceIndex`, `EvidenceItem`, `Finding`, `FindingType`, `EvidenceMap` | Evidence/assumption separation and mapping |
| `magent/governance.py` | `AuditTrail`, `AuditEntry`, `VersionedRecord` | In-memory append-style audit and version records |
| `magent/workflow.py` | `HypothesisVerificationWorkflow`, `WorkflowStep` | 7-step hypothesis verification workflow |
| `magent/principles.py` | `PrinciplesChecker`, `PrinciplesReview`, `ReviewFinding`, `ReviewSeverity` | Explicit review against four constructive-communication principle groups |
| `magent/cli.py` | `main()`, command handlers | Command-line interface |
| `test_principles.py` | `PrinciplesTests` | Unit tests for principles |
| `magent/tasks.py` | `TaskStore`, request/feedback/event records | SQLite-backed persistent task workflow and human state transitions |
| `magent/web.py` | `create_app()`, `main()` | HTML task desk, JSON API, CSRF protection, operator-token checks |
| `magent/templates/index.html` | Task form and request list | Browser task submissions and recent request overview |
| `magent/templates/task_detail.html` | Request, control, feedback, and history views | Human decisions and task record details |
| `test_tasks.py` | `TaskStoreTests` | SQLite lifecycle and CLI persistence tests |
| `test_task_web.py` | `TaskWebTests` | Web persistence, API, authentication, and CSRF tests |
| `Dockerfile`, `compose.yaml` | Single application container and named SQLite volume | Local container runtime |

### Control-flow record (design-time)

1. **Startup / init** — `magent init` prints the system role and configured spec path. It does not load or validate that file; no state is mutated.
2. **Hypothesis definition (control)** — `define_alternative()` creates a `Hypothesis` in `DEFINED` status, appends an `AuditEntry` (action=`define_alternative`), and marks workflow step 1 complete.
3. **Evidence indexing (control)** — `index_evidence()` creates `EvidenceItem` records (supporting or non_confirming stance), appends an `AuditEntry` (action=`index_evidence`), marks step 3 complete.
4. **Evaluation (control)** — `evaluate_alternatives()` counts evidence stances and sets the selection-bias heuristic; consistency/alignment/structural checks remain unchecked; appends an `AuditEntry` (action=`evaluate_alternatives`), marks step 4 complete.
5. **Parallel comparison (control)** — `compare_in_parallel()` summarizes hypotheses and creates pending criterion scores; it does not rank or evaluate them; appends an `AuditEntry` (action=`compare_in_parallel`), marks step 5 complete.
6. **Reasoning documentation (control)** — `document_reasoning()` records decision/rationale/risks/gaps; appends an `AuditEntry` (action=`document_reasoning`), marks step 6 complete.
7. **Human-presentation boundary (control)** — `present_for_human_review()` calls `authority.propose_conclusion(...)`, creating a `ConsequentialConclusion` in `pending` status; appends an `AuditEntry` (action=`present_for_human_review`), marks step 7 complete. The conclusion is NOT released.
8. **Human approval/reject/withdraw (control + user boundary)** — `approve_conclusion`, `reject_conclusion`, `withdraw_conclusion` change in-memory status and set operator/timestamp fields. The methods do not authenticate the operator or append their own audit entries. Status validation is not an external release-control mechanism.
9. **Audit export (control)** — `AuditTrail.export()`, `entries_for_target()`, and `entries_by_action()` return entries held by that process. Entries are append-style by API convention, not immutable; fields and nested data can be mutated directly.
10. **Principles review (control + user boundary)** — `PrinciplesChecker.assess(compliance)` / `review(text, compliance=None)` records caller-supplied compliance determinations; no text auto-detection occurs. With no compliance mapping, principles are flagged as unassessed.
11. **Task request lifecycle (control + user boundary)** — `TaskStore.submit()` persists a request as `pending_approval`; `transition()` validates human-supplied approve/stop/reject/complete decisions and appends an event in the same SQLite transaction; `add_feedback()` appends attributed feedback and an event. A stopped request requires explicit reapproval. No executor is connected.

### Control-space requirements

- **Authority boundary:** treat the product as assistive and non-authoritative; keep consequential decisions and approvals with human operators. Do not impersonate commanders or enable role swapping. The package models conclusion status but does not authenticate operators or enforce access control.
- **Evidence discipline:** distinguish source material, supported findings, interpretations, assumptions, and recommendations; carry source metadata and uncertainty where callers provide them.
- **Communication and non-escalation:** acknowledge emotion as a valid experience without treating it alone as proof; support multiple perspectives without imposed narratives; reject retaliation and focus on ethical, practical outcomes. These are agent behavior requirements, not automatic package checks.
- **Bias checks:** seek supporting and non-confirming evidence and compare alternatives using shared criteria. Current evaluation reports counts and a selection-bias heuristic; other listed checks and comparison scores are not automatically evaluated.
- **Analysis audit and change history:** use the audit/version APIs where traceability is needed. These records remain process-local, mutable, and not cryptographically protected. Task events are persisted separately in SQLite but can be changed by a database administrator.
- **Specification boundary:** `--spec` is informational; runtime code does not load or enforce the JSON requirements file.
- **Output discipline:** keep work in the stated scope and disclose uncertainty. This is an agent/operator requirement, not an automatic output validator.

### Audit fields (per `AuditEntry`)
- `entry_id`, `action`, `actor` (conventionally `"system"` or a human operator id; not validated), `target` (hypothesis/conclusion/workflow id), `detail`, `timestamp`.

### Versioning model (append-style)
- `VersionedRecord.add_version(data, actor)` appends a new version; prior versions are never overwritten or deleted. `current()` returns the latest; `history()` returns all versions.

---

## User space — operator and CLI interaction

### CLI commands (`magent` console script)

| Command | User action | Control-space effect |
|---------|-------------|----------------------|
| `magent init` | Show system role and spec path | Read-only; no state mutation |
| `magent define <id> <name> <desc> <bounds> <obj> <scope> [--tag ...]` | Define a hypothesis alternative | Creates `Hypothesis`; step 1 complete; audit entry |
| `magent add-evidence <hyp> <evid> <content> [--stance supporting\|non_confirming] [--type direct\|indirect] [--provenance] [--methodology] [--relevance] [--limitations]` | Add evidence to the in-memory map | Creates `EvidenceItem` directly; does not execute workflow step 3 or append an audit entry |
| `magent add-finding <hyp> <fid> <type> <content> [--evidence-ref ...] [--verified] [--uncertainty]` | Add a labeled finding | Creates `Finding` directly; does not append an audit entry |
| `magent evaluate <hyp>...` | Evaluate alternatives | Runs step 4 checks; audit entry |
| `magent compare <hyp>...` | Compare hypotheses in parallel | Runs step 5; no forced conclusion; audit entry |
| `magent document <hyp> <decision> <rationale> [--risk ...] [--scope-change ...] [--open-question ...]` | Document reasoning | Runs step 6; audit entry |
| `magent present <hyp> <content> [--supported-by ...] [--uncertainty]` | Present conclusion for human review | Proposes `ConsequentialConclusion` in `pending`; step 7 complete; audit entry. NOT auto-released. |
| `magent approve <conclusion_id> <operator>` | Human operator approves a pending conclusion | Sets status=`approved`, `approved_by`, `approved_at` |
| `magent reject <conclusion_id> <operator>` | Human operator rejects a pending conclusion | Sets status=`rejected`, `approved_by`, `approved_at` |
| `magent review <text>` | Prepare a principles review | No compliance mapping is accepted by the CLI; all four principle groups are flagged "not assessed" and the command exits nonzero |
| `magent terms` | Show the registered information terms | Read-only output of A–F terminology registry |
| `magent audit [target]` | Show audit trail | Read-only export of `AuditTrail` entries |
| `magent status <hyp>` | Show hypothesis status and evidence summary | Read-only view of `Hypothesis` + `EvidenceMap.summary()` |
| `magent task submit|list|show|approve|stop|reject|complete|feedback` | Persist and manage task requests | SQLite state shared with the web app; explicit operator decisions; no task executor |

### Web interface user-space commands (`magent-web`, requires Flask)

| Endpoint | Method | Purpose | Human decision boundary |
|----------|--------|---------|------------------------|
| `GET /` | Show submission form and recent task requests | Read-only | None |
| `POST /tasks` | Submit a task request | Creates `pending_approval` record | CSRF token for browser form |
| `GET /tasks/<id>` | Show task, feedback, and event history | Read-only | None |
| `POST /tasks/<id>/feedback` | Add feedback | Appends feedback/event | CSRF token for browser form |
| `GET /api/tasks[?status=...]` | List task requests | Read-only | None |
| `POST /api/tasks` | Submit a task request | Creates `pending_approval` record | JSON body |
| `GET /api/tasks/<id>` | Retrieve a task and history | Read-only | None |
| `POST /api/tasks/<id>/feedback` | Add feedback | Appends feedback/event | JSON body |
| `POST /api/tasks/<id>/approve` | Approve (GO) | Sets status to `approved` | Basic auth with configured token; username recorded |
| `POST /api/tasks/<id>/stop` | Stop or pause | Sets status to `stopped` | Basic auth with configured token; username recorded |
| `POST /api/tasks/<id>/reject` | Reject request | Sets status to `rejected` | Basic auth with configured token; username recorded |
| `POST /api/tasks/<id>/complete` | Mark approved request complete | Sets status to `completed` | Basic auth with configured token; username recorded |
| `GET /healthz` | Container health check | Read-only | None |

**State limitation:** The hypothesis-analysis framework remains process-local; its hypotheses, conclusions, and audit entries are not persisted between commands or requests. The task CLI and web task desk share SQLite and persist their own request, feedback, decision, and event records. This does not connect approval to an executor.

### User-space requirements

- Supply the task objective, scope, hypothesis boundaries, and source details; do not treat missing metadata as validated facts.
- Provide supporting and non-confirming material when available, and identify evidence gaps and limitations.
- Treat evaluation output as a checklist/heuristic, not as proof of logical consistency or technical correctness.
- A human operator is responsible for an explicit approval decision. The operator string is caller-supplied and is not an authenticated identity.
- Task requesters provide title, request text, requester, objective, and scope. Operators review the request and its feedback before deciding.
- Web decision controls require the configured shared token; the username is recorded as an operator label, not a verified account identity. CLI operator labels are caller-supplied.
- A stopped task needs explicit reapproval to proceed. Approval records status only; it does not execute the task.
- Review text against the published principle requirements and supply the compliance mapping explicitly; `magent review` without a mapping reports unassessed principles and exits nonzero.
- Use the Python API with shared objects for a stateful hypothesis-analysis workflow. Task requests instead persist in SQLite across CLI and web requests.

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

The Python API can share state while caller-owned objects remain in the same process; state is lost when the process exits. `expand_and_classify_research()` is available in the Python workflow but has no CLI subcommand. `withdraw_conclusion()` is also Python-only.

### Human-operator responsibilities (user space)
- Provide compliance determinations for principles review (`assess(compliance=...)`); a text-only review does not determine compliance.
- Approve, reject, or withdraw consequential conclusions (`approve_conclusion` / `reject_conclusion` / `withdraw_conclusion`), via CLI or web endpoints.
- Supply evidence gaps, limitations, and uncertainty fields when data is incomplete; the implementation does not infer them.
- Define hypothesis boundaries, objective, and scope within project objectives.
- Use `operator` identification in web approve/reject/withdraw requests; the operator string is caller-supplied and is not an authenticated identity.

---

## Log boundaries

- **Included:** All module/class/function definitions, CLI commands, control-flow steps, audit fields, versioning model, and human-operator responsibilities as implemented in the repository.
- **Runtime boundary:** This file is not an execution log. The hypothesis-analysis `AuditTrail` remains in-memory and is lost at process exit. Task requests, decisions, feedback, and events persist in the configured SQLite database; this history is not cryptographically immutable.
- **Verification boundary:** `CHANGELOG.md` records test and CLI verification claims from implementation work. Tests cover principles, SQLite task transitions and CLI persistence, plus web API/authentication/CSRF behavior; they do not prove all requirements or tamper resistance.
- **Excluded by design:** No autonomous task executor, cloud database, or external service integration is connected to the workflow.
