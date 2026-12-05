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
7. **2026-12-05 — Persistent task workflow:** added a SQLite task store, persistent task CLI commands, HTML task desk and JSON API, authenticated human decisions, feedback/event history, and a single-container Docker Compose runtime.
8. **2026-12-05 — Authentication and workflow hardening:** introduced local role-based accounts; versioned, atomic SQLite migrations; persistent hypothesis research/evidence/findings/conclusions; evidence attestations and exact-version/hash decisions; and a shared, verifiable audit chain. Added migration, access-control, persistence, audit-integrity, authority-copy, and version-history tests.
9. **2026-12-05 — Documentation and verification reconciliation:** updated the technical guide, requirements, safety and capability descriptions to distinguish persistent workflow commands from legacy in-memory analysis. Full unittest discovery passed 32 tests; core and web package build/install checks succeeded.
10. **2026-12-05 — Documentation inventory and accuracy pass:** mapped tracked project files and their dependencies; added the tracked planning artifact to the inventory; corrected stale audit, evidence, account-attribution, and web-route descriptions; and clarified that this log is based on available repository records rather than a complete operational log. This documentation-only pass did not rerun tests; the verification results above are from the preceding implementation validation.
11. **2026-12-05 — Scope and research workflow update:** removed task submission/review/feedback commands from the CLI while retaining account administration and the persistent hypothesis workflow; kept task operations web-only; added visible query-angle expansion and repository-tagged plans plus manually supplied source classifications and technical-accuracy review metadata; documented human-only action/claim review and explicit integration, persistence, interface, and enforcement exclusions. Full unittest discovery passed 34 tests; the core wheel built successfully; `spec.json` parsed and `git diff --check` passed.

This chronology reflects changes recorded in the repository changelog and current documentation. It is not a substitute for version-control history and cannot establish that unrecorded past changes never occurred. Exact dates are those recorded in the available project records; they do not prove a complete operational timeline.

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
| `magent/web.py` | `create_app()`, `main()` | HTML task desk, JSON API, session authentication, role/object checks, CSRF |
| `magent/auth.py` | `_is_loopback_host()` | Host-boundary helper; account operations are centralized in `TaskStore` |
| `magent/schema.py` | migration registry, `initialize_database()` | Versioned schema and transactional migration application |
| `magent/workflow_store.py` | `WorkflowStore` | Authenticated persistent hypothesis, evidence, conclusion, decision, and audit records |
| `magent/templates/login.html` | Login form | Local account login |
| `magent/templates/index.html` | Task form and request list | Browser task submissions and recent request overview |
| `magent/templates/task_detail.html` | Request, control, feedback, and history views | Human decisions and task record details |
| `test_tasks.py` | `TaskStoreTests` | SQLite lifecycle and CLI persistence tests |
| `test_task_web.py` | `TaskWebTests` | Web persistence, API, authentication, and CSRF tests |
| `test_schema_migrations.py` | `SchemaMigrationTests` | Fresh setup, legacy-data migration, rollback, and retry |
| `test_workflow_store.py` | `WorkflowStoreTests` | Persisted analysis, permissions, attestations, decision hashes, and CLI |
| `test_governance_authority.py` | focused test classes | Version history and defensive-copy regression coverage |
| `Dockerfile`, `compose.yaml` | Single application container and named SQLite volume | Local container runtime |

### Control-flow record (design-time)

1. **Startup / init** — `magent init` prints the system role and configured spec path. It does not load or validate that file; no state is mutated.
2. **Hypothesis definition (control)** — `define_alternative()` creates a `Hypothesis` in `DEFINED` status, appends an `AuditEntry` (action=`define_alternative`), and marks workflow step 1 complete.
3. **Evidence indexing (control)** — `index_evidence()` creates `EvidenceItem` records (supporting or non_confirming stance), appends an `AuditEntry` (action=`index_evidence`), marks step 3 complete.
4. **Evaluation (control)** — `evaluate_alternatives()` counts evidence stances and sets the selection-bias heuristic; consistency/alignment/structural checks remain unchecked; appends an `AuditEntry` (action=`evaluate_alternatives`), marks step 4 complete.
5. **Parallel comparison (control)** — `compare_in_parallel()` summarizes hypotheses and creates pending criterion scores; it does not rank or evaluate them; appends an `AuditEntry` (action=`compare_in_parallel`), marks step 5 complete.
6. **Reasoning documentation (control)** — `document_reasoning()` records decision/rationale/risks/gaps; appends an `AuditEntry` (action=`document_reasoning`), marks step 6 complete.
7. **Human-presentation boundary (control)** — `present_for_human_review()` calls `authority.propose_conclusion(...)`, creating a `ConsequentialConclusion` in `pending` status; appends an `AuditEntry` (action=`present_for_human_review`), marks step 7 complete. The conclusion is NOT released.
8. **Legacy human approval/reject/withdraw (control + user boundary)** — `approve_conclusion`, `reject_conclusion`, and `withdraw_conclusion` change in-memory status and set operator/timestamp fields. This legacy API does not authenticate the operator or append persistent audit entries; returned conclusion objects are defensive copies. Persistent workflow decisions instead use authenticated roles, exact content hashes, and the SQLite audit chain.
9. **Audit export (control)** — `AuditTrail.export()`, `entries_for_target()`, and `entries_by_action()` return detached snapshots from the current process. Audit entries are frozen and nested detail is read-only; these in-memory records are not persisted.
10. **Principles review (control + user boundary)** — `PrinciplesChecker.assess(compliance)` / `review(text, compliance=None)` records caller-supplied compliance determinations; no text auto-detection occurs. With no compliance mapping, principles are flagged as unassessed.
11. **Task request lifecycle (control + user boundary)** — `TaskStore.submit()` persists a request as `pending_approval`; authenticated requester/reviewer/admin accounts are checked by role and object access. `transition()` records the verified actor's task decision and audit event in the same SQLite transaction; `add_feedback()` appends account-attributed feedback and an event. A stopped request requires explicit reapproval. No executor is connected.
12. **Persistent hypothesis workflow (control + user boundary)** — authenticated workflow commands store sources, evidence, attestations, findings, steps, conclusion versions, human decisions, and audit events in the shared SQLite schema. Attestations bind evidence hashes; conclusion decisions bind the exact current version and content hash. This is separate from the legacy in-memory workflow.

### Control-space requirements

- **Authority boundary:** treat the product as assistive and non-authoritative; keep consequential decisions and approvals with human operators. Do not impersonate commanders or enable role swapping. Legacy `AuthorityGate` models status only; persistent task/workflow decisions require authenticated accounts and role/object checks.
- **Evidence discipline:** distinguish source material, supported findings, interpretations, assumptions, and recommendations; carry source metadata and uncertainty where callers provide them.
- **Communication and non-escalation:** acknowledge emotion as a valid experience without treating it alone as proof; support multiple perspectives without imposed narratives; reject retaliation and focus on ethical, practical outcomes. These are agent behavior requirements, not automatic package checks.
- **Bias checks:** seek supporting and non-confirming evidence and compare alternatives using shared criteria. Current evaluation reports counts and a selection-bias heuristic; other listed checks and comparison scores are not automatically evaluated.
- **Analysis audit and change history:** legacy `AuditTrail` and versions remain process-local. Persistent task/workflow mutations write hash-chained audit events transactionally; the chain detects unaccompanied changes but does not resist a privileged database owner who rewrites records and recomputes hashes.
- **Specification boundary:** `--spec` is informational; runtime code does not load or enforce the JSON requirements file.
- **Output discipline:** keep work in the stated scope and disclose uncertainty. This is an agent/operator requirement, not an automatic output validator.

### Audit fields (per `AuditEntry`)
- `entry_id`, `action`, `actor` (required non-empty label, but not authenticated by the legacy in-memory API), `target` (hypothesis/conclusion/workflow id), `detail`, `timestamp`.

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
| `magent approve <conclusion_id> <operator>` | Legacy in-memory human approval | Sets status=`approved`, `approved_by`, `approved_at`; no account auth or cross-run persistence |
| `magent reject <conclusion_id> <operator>` | Legacy in-memory human rejection | Sets status=`rejected`, `rejected_by`, `rejected_at`; no account auth or cross-run persistence |
| `magent review <text>` | Prepare a principles review | No compliance mapping is accepted by the CLI; all four principle groups are flagged "not assessed" and the command exits nonzero |
| `magent terms` | Show the registered information terms | Read-only output of A–F terminology registry |
| `magent audit [target]` | Show audit trail | Read-only export of `AuditTrail` entries |
| `magent status <hyp>` | Show hypothesis status and evidence summary | Read-only view of `Hypothesis` + `EvidenceMap.summary()` |
| Web task desk and JSON task API | Persist and manage task requests | SQLite state; explicit human decisions; no task CLI commands or executor |
| `magent user bootstrap-admin|create|list` | Bootstrap and manage local accounts | Password hashes and roles persist in shared SQLite |
| `magent workflow define|list|show|research|evidence|attest|finding|step|conclusion` | Persist hypothesis research and decision flow | Authenticated operations; expanded query plans and manual source metadata; evidence and conclusion hashes; human reviewer decision |

### Web interface user-space commands (`magent-web`, requires Flask)

| Endpoint | Method | Purpose | Human decision boundary |
|----------|--------|---------|------------------------|
| `/auth/login` | GET/POST | Authenticate a local account | Session identity; POST requires CSRF |
| `/auth/logout` | POST | End the authenticated session | CSRF-protected |
| `/api/login` | POST | Authenticate JSON API caller | Session identity; requires CSRF token from `/api/csrf` |
| `/api/csrf` | GET | Create/obtain a session-bound CSRF token | Session bootstrap |
| `GET /` | Show submission form and recent task requests | Read-only | Authenticated session; requester/reviewer/admin scope |
| `POST /tasks` | Submit a task request | Creates `pending_approval` record | Session auth + form CSRF token |
| `GET /tasks/<id>` | Show task, feedback, and event history | Read-only | Authenticated session + role/object access |
| `POST /tasks/<id>/feedback` | Add feedback | Appends feedback/event | Session auth + form CSRF token |
| `GET /api/tasks[?status=...]` | List task requests | Read-only | Authenticated session + role/object access |
| `POST /api/tasks` | Submit a task request | Creates `pending_approval` record | JSON body + session auth + `X-CSRF-Token` |
| `GET /api/tasks/<id>` | Retrieve a task and history | Read-only | Authenticated session + role/object access |
| `POST /api/tasks/<id>/feedback` | Add feedback | Appends feedback/event | JSON body + session auth + `X-CSRF-Token` |
| `POST /api/tasks/<id>/approve` and `POST /tasks/<id>/approve` | Approve (GO) | Sets status to `approved` | Authenticated reviewer/admin; JSON body or form + CSRF |
| `POST /api/tasks/<id>/stop` and `POST /tasks/<id>/stop` | Stop or pause | Sets status to `stopped` | Authenticated reviewer/admin; JSON body or form + CSRF |
| `POST /api/tasks/<id>/reject` and `POST /tasks/<id>/reject` | Reject request | Sets status to `rejected` | Authenticated reviewer/admin; JSON body or form + CSRF |
| `POST /api/tasks/<id>/complete` and `POST /tasks/<id>/complete` | Mark approved request complete | Sets status to `completed` | Authenticated reviewer/admin; JSON body or form + CSRF |
| `GET /healthz` | Container health check | Read-only | None |

**State limitation:** Legacy top-level hypothesis-analysis commands remain process-local. The authenticated hypothesis workflow and web task desk share SQLite persistence. Task operations are web-only; the web app does not expose the hypothesis workflow. No approval connects to an executor.

### User-space requirements

- Supply the task objective, scope, hypothesis boundaries, and source details; do not treat missing metadata as validated facts.
- Provide supporting and non-confirming material when available, and identify evidence gaps and limitations.
- Treat evaluation output as a checklist/heuristic, not as proof of logical consistency or technical correctness.
- A human reviewer/admin is responsible for explicit approval; account identity and role are checked for persistent CLI and web operations.
- Task requesters provide title, request text, objective, and scope. The requester identity and feedback author are derived from the authenticated account.
- Research users supply seed queries and optional repository identifiers. The CLI records five query angles but does not execute searches; source classification and technical-accuracy review status/notes are user supplied.
- Action/claim review should separate intent from observed outcomes and consider ethical effects, perspectives, evidence, uncertainty, and constructive recommendations. This review remains human/orchestrator assessed.
- CLI commands prompt for passwords; web browser forms use session-bound CSRF tokens. Public mode requires a trusted HTTPS proxy.
- JSON API callers must obtain a CSRF token from `GET /api/csrf` and submit it
  in the `X-CSRF-Token` header for state-changing requests.
- A stopped task needs explicit reapproval to proceed. Approval records status only; it does not execute the task.
- Review text against the published principle requirements and supply the compliance mapping explicitly; `magent review` without a mapping reports unassessed principles and exits nonzero.
- Use the legacy Python API with shared objects only for process-local analysis. Use authenticated `magent workflow` commands for cross-run hypothesis persistence. Manage task requests in the web app; no task CLI commands exist.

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
- Approve or reject persistent conclusions only as a reviewer/admin, against the exact version and hash. Legacy Python `AuthorityGate` methods remain in-memory and do not authenticate the supplied operator string.
- Supply evidence gaps, limitations, and uncertainty fields when data is incomplete; the implementation does not infer them.
- Define hypothesis boundaries, objective, and scope within project objectives.
- Persistent audit attribution is derived from the authenticated account; the legacy Python API's operator strings are caller-supplied.

---

## Log boundaries

- **Included:** All module/class/function definitions, CLI commands, control-flow steps, audit fields, versioning model, and human-operator responsibilities as implemented in the repository.
- **Runtime boundary:** This file is not an execution log. The hypothesis-analysis `AuditTrail` remains in-memory and is lost at process exit. Task requests, decisions, feedback, and events persist in the configured SQLite database; this history is not cryptographically immutable.
- **Verification boundary:** The prior full `unittest discover -v` run passed 32 tests; the scope/research update run passed 34 tests on 2026-12-05, including task-web access control, CLI-surface, repository-plan, source-review metadata, migration, audit, and version regressions. A core wheel built successfully for the update; earlier core and web variants built and installed with pip. Passing tests do not prove every requirement or tamper resistance.
- **Excluded by design:** Task CLI and browser hypothesis workflows, repository/internet search or source retrieval, automated behavioral enforcement, autonomous task executor, cloud database, external service integration, external identity provider, MFA, application TLS termination, and general request rate limiting. The existing per-username failed-login throttle remains 10 attempts within 15 minutes.
