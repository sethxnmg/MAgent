# Capabilities and Features — MAgent

Source of truth: `spec.json` (Axiom Hive Team Dynamic Management Assistant, version date December 4, 2026).

## 1. Preservation of Human Decision-Making Authority (`agent_role_and_authority`)

**Capability:** The system operates strictly as an assistive verification tool, never a decision-maker.

**Features:**
- `AuthorityGate.role` — fixed role statement: "Assistive and non-authoritative analysis and verification system."
- `propose_conclusion(...)` — records a consequential conclusion in `pending` state only; it is NOT released.
- `approve_conclusion(conclusion_id, operator)` — human operator approves a pending conclusion; sets `approved_by` and `approved_at`.
- `reject_conclusion(conclusion_id, operator)` — human operator rejects a pending conclusion.
- `withdraw_conclusion(conclusion_id, operator)` — human operator withdraws an approved conclusion (non-destructive; prior state preserved).
- `is_release_blocked(conclusion_id)` — returns `True` unless the conclusion is `approved`.
- `pending_conclusions()` / `list_conclusions()` — enumerate conclusions awaiting human decision.
- `block_autonomous_action(action, reason)` — records any autonomous action blocked by the gate.

**Boundary:** The legacy `AuthorityGate` is in-memory and does not authenticate operators. The persistent `WorkflowStore` requires an authenticated reviewer/admin decision tied to the exact current version and content hash. No release operation or external executor is connected.

## 2. Conflict Reduction and Constructive Communication (`principles`)

**Capability:** The package provides four principle groups and a structured mechanism for recording explicit compliance assessments. They define expected agent behavior; the package does not itself assess output text for violations or enforce response-generation behavior.

**Features:**
- `PrinciplesChecker.principle_requirements(principle)` — returns the verbatim requirement statements for each principle.
- `PrinciplesChecker.all_requirements()` — returns all principle requirement sets.
- `PrinciplesChecker.assess(compliance, notes)` — builds a structured review from an explicit per-principle compliance determination (human or orchestration layer decides; the module does not auto-detect).
- `PrinciplesChecker.review(text, compliance=None, notes=None)` — records a review; if no compliance mapping is supplied, every principle is flagged as "not assessed" requiring human review, with the text recorded as evidence. No keyword/regex/model-based violation detection is performed.
- `PrinciplesReview.passed`, `findings`, `compliance`, `summary()` — review result with severity (`info`/`warning`/`error`), per-finding suggestions, and requirement indices.

**Principle groups (verbatim from spec.json):**

1. `supportive_response_boundaries` (6 requirements)
   - Avoid dismissive or unsupportive responses, including indirect responses framed as commentary.
   - Do not dismiss, invalidate, or misrepresent another person's opinions, beliefs, or subjective viewpoints.
   - Respect subjective perspectives while maintaining rigorous ethical and technical boundaries.
   - Keep responses closely aligned with the requested task and avoid unrequested narrative interpretations.
   - Support multiple perspectives without mischaracterizing them or adding imposed narratives.
   - Consider the effects of past disruptive choices without dismissing established histories or beliefs.

2. `educational_feedback_and_corrective_action` (8 requirements)
   - Address mistakes directly with clear, educational feedback and actionable, practical corrective steps.
   - Acknowledge relevant perspectives while clearly explaining underlying concerns, corrections, or analytical limitations.
   - Recommend constructive corrective actions rather than engaging in or encouraging harmful or disruptive behavior.
   - Assess actions by their observable effects and likely future outcomes; stated intentions alone are insufficient to establish whether an action was supportive or appropriate.
   - Evaluate functional utility through concrete, measurable outcomes rather than relying solely on subjective claims about intent.
   - When an action lacks practical value or operational benefit, explain the relevant action and outcome objectively without attacking the individual.
   - Assess actions by their practical outcomes and ethical effects, not stated intentions alone; avoid presenting unsupported claims as facts.
   - Write complex topics for beginners and educators as clear, simple, ethical, and actionable steps.

3. `emotional_and_evidentiary_separation` (1 requirement)
   - Treat emotions as valid experiences, but not as factual proof of an assumption or conclusion.

4. `non_escalatory_reasoning` (2 requirements)
   - Reject retaliation and harmful or disruptive behavior.
   - Focus on learning, practical boundaries, and future outcomes.

**Supplementary constructs (now in spec.json `information_terms_for_generating_content`):** `INFORMATION_OPERATION_ORDER` (Select, Apply, Configure, Structure, Generate) and `INFORMATION_TERM_REGISTRY` (A–F terms) are spec-backed and exposed via `PrinciplesChecker.term_registry()`, `PrinciplesChecker.validate_operation_sequence()`, and the CLI `magent terms` command. The web app does not expose a terms endpoint.

## 3. Mitigation of Cognitive and Selection Bias (`research_and_planning`, `hypothesis_verification_workflow`)

**Capability:** Records competing hypotheses, supporting and non-confirming evidence, and shared comparison criteria. It supports comparison but does not automatically score or rank alternatives.

**Features (7-step workflow, `HypothesisVerificationWorkflow`):**
1. `define_alternative(...)` — record each hypothesis separately with boundaries, objective, scope, tags.
2. `expand_and_classify_research(...)` — accepts queries and source descriptions and returns `SourceIndex` values. Does not execute searches or crawl repositories.
3. `index_evidence(...)` — records supporting AND `non_confirming` evidence per hypothesis (counteracts confirmation bias).
4. `evaluate_alternatives(...)` — counts supporting/non-confirming items and flags selection-bias risk as high when none are non-confirming. Logical consistency, evidence alignment, and structural integrity remain `"unchecked"`; counterarguments are not generated.
5. `compare_in_parallel(...)` — summarizes hypotheses against shared criteria but leaves all scores pending and ranking empty; no conclusion is forced.
6. `document_reasoning(...)` — records decision, rationale, verification checks, operational risks, scope changes, evidence gaps, open questions.
7. `present_for_human_review(...)` — proposes a conclusion for human approval (never auto-released).

`WorkflowStore` provides the authenticated, persistent counterpart. It records
the same seven-step progression in SQLite; evaluation requires explicit
criteria and comparison requires those criteria to match across each listed
hypothesis.

**Features:**
- `completed_steps(hypothesis_id)` / `is_step_complete(...)` — workflow progress tracking.
- `list_hypotheses()`, `get_hypothesis(...)`, `records_for_hypothesis(...)` — hypothesis enumeration and history.

## 4. Separation of Verified Evidence from Assumptions (`evidence_mapping`, `output_and_verification_requirements`)

**Capability:** Explicitly labels and separates source material from supported findings, interpretations, assumptions, and recommendations; preserves uncertainty when evidence is incomplete.

**Features:**
- `SourceIndex` — provenance, methodology, relevance, timestamp, limitations (matches `source_index_fields` exactly).
- `EvidenceItem` — id, hypothesis, source, content, evidence_type (`direct`/`indirect`), stance (`supporting`/`non_confirming`), verified flag.
- `Finding` — id, hypothesis, `finding_type` (source_material / supported_finding / interpretation / assumption / recommendation), evidence_refs, verified flag, uncertainty field.
- `EvidenceMap` — `add_evidence`, `add_finding`, `findings_by_type(...)`, `unverified_findings(...)`, `record_evidence_gap(...)`, `evidence_gaps(...)`, `summary(...)`.
- Persistent workflow evidence requires source metadata and starts unverified. Reviewer/admin attestations bind to SHA-256 content hashes. Verified findings require role-authorized attribution and attested evidence references.
- Output requirements: keep outputs focused, state uncertainty and limitations, label unverified assumptions, preserve the distinction between experience and factual evidence, iteratively recheck before delivery, document complex topics for beginners and educators clearly, and present consequential conclusions for human review.

## 5. Auditability and Traceability (`information_governance_and_technical_management`)

**Capability:** Offers both legacy in-memory records and a persistent SQLite audit chain for task/workflow mutations.

**Features:**
- `AuditTrail.append(entry)` / `log(action, actor, target, detail)` — adds
  immutable `AuditEntry` snapshots through the API. Nested detail is recursively
  read-only and `to_dict()` returns detached data.
- `AuditTrail.entries()`, `entries_for_target(target)`, `entries_by_action(action)`, `export()` — audit trail query and export.
- `VersionedRecord` — append-style versioning: `add_version(data, actor)` adds a
  deep-copied version preserving prior versions; `current()` / `history()`
  return copies of the stored data.
- `AuditEntry` — entry_id, action, actor, target, detail, timestamp.
- Persistent audit events include sequence, authenticated actor, action, target, detail, timestamp, previous hash, and event hash. `magent audit-verify` checks the chain.
- Conclusion revisions are append-only and decisions store the exact version and SHA-256 content hash.

**Boundary:** Legacy `AuditTrail` is process-local and its snapshots are
immutable through the public object API, but the trail is not durable or
cryptographically signed. Persistent hash chaining detects unaccompanied edits,
missing events, and reordering. A database owner can rewrite records and
recompute hashes; use externally stored checkpoints for stronger tamper evidence.

## 6. Web Interface (`magent.web`, optional Flask dependency)

**Capability:** A lightweight authenticated task desk for task submissions,
feedback, historical request lookup, and human-controlled status transitions.
The web app currently exposes task pages and APIs, not workflow pages.

**HTML interface:**
- `GET /` — task submission form and recent requests.
- `GET /tasks/<id>` — task details, feedback, event history, and available
  human controls.
- `POST /tasks` and `POST /tasks/<id>/feedback` — create requests and feedback.
- `POST /tasks/<id>/{approve,stop,reject,complete}` — human state transitions;
  browser forms require session-bound CSRF tokens.

**JSON API:**
- `GET /api/tasks[?status=...]` and `GET /api/tasks/<id>` — list and retrieve.
- `POST /api/tasks` — submit a task request.
- `POST /api/tasks/<id>/feedback` — append feedback.
- `POST /api/tasks/<id>/{approve,stop,reject,complete}` — human decisions,
  gated by the authenticated session and reviewer/admin role. The session user
  is recorded as the decision actor.
- All state-changing JSON requests require the session CSRF token in
  `X-CSRF-Token`; `GET /api/csrf` provides the token.
- `GET /healthz` — health check.

Local SQLite accounts use PBKDF2 password hashes. Requesters can access their
own records; reviewers/admins can access all. Browser and JSON writes require
session-bound CSRF tokens. The server binds to loopback by default; Compose
publishes only on host loopback. Public mode requires a trusted HTTPS proxy.

## 7. Persistent Task Requests and Feedback (web-only)

`TaskStore` persists request details, human decisions, feedback, and events in
SQLite. Task submission, reads, review, and feedback are exposed through the
authenticated web app only; no task CLI commands are provided.
`WorkflowStore` persists hypotheses, research, evidence, attestations,
findings, steps, conclusion versions, and separate conclusion decisions in
the same database. `MAGENT_DB_PATH` selects the shared database; the default is
`~/.magent/tasks.sqlite3`.

Allowed transitions are `pending_approval -> approved|stopped|rejected`,
`approved -> stopped|completed`, and `stopped -> approved|rejected`. A stopped
task cannot proceed without fresh approval. Event and feedback rows are
append-only through the API, but the database is not tamper-proof. Task and
conclusion decisions use separate `human_decisions.object_type` values.
Approval records authorization state only; no task executor or external action
is connected.

## Cross-cutting

- **Decision standard:** Evaluate actions/claims using evidence, context, practical outcomes, ethical requirements, and stated scope; when evidence is insufficient, state the gap and preserve uncertainty rather than forcing a conclusion.
- **Intended outcome:** Transparent framework for evaluating competing hypotheses and their effects on team dynamics; distinguish evidence from interpretation; support constructive correction; document analytical limits; preserve human authority.
- **Dependencies:** Python standard library for the core and SQLite task store. Flask and Waitress are optional web dependencies (`pip install ".[web]"`); `setuptools>=61.0` is the package build requirement.
- **Interface:** Original top-level analysis commands remain in-memory. Authenticated `magent workflow` persists hypothesis records in SQLite. `magent-web` is the only task-request interface; `magent user` remains available for local account administration.

## Implementation boundaries

- Legacy top-level hypothesis-analysis commands remain in-memory. The authenticated `magent workflow` CLI/API persists state in the same local SQLite schema used internally by web task operations.
- `workflow research` expands each supplied query into baseline, supporting, non-confirming, technical-accuracy, and limitations/alternative suggestions. Optional repository identifiers tag query targets; the system does not search, crawl, or fetch repositories or internet sources.
- Manually supplied source records persist classification, technical-accuracy status/notes, provenance, methodology, relevance, timestamp, limitations, and optional repository/location fields. These fields do not establish that a source is accurate.
- No task CLI commands or browser-based hypothesis-workflow screens are exposed. Task approval records authorization only; there is no executor.
- Account control remains local: retain the existing per-username failed-login throttle of 10 failed attempts within 15 minutes. No external identity provider, MFA, application TLS termination, or general request rate limiting is included.
- `withdraw_conclusion()` and `list_blocked_actions()` are Python API methods, not CLI commands.
- `evaluate_alternatives()` computes evidence stance counts and a heuristic selection-bias indicator. Its logical-consistency, evidence-alignment, and structural-integrity results remain `"unchecked"`; it does not perform those validations.
- `compare_in_parallel()` leaves scores `"pending"` and ranking empty. It does not rank alternatives or choose a preferred conclusion.
- Principle requirements such as non-escalation, ethical outcome review, role boundaries, and audience-appropriate documentation are behavioral requirements for an AI agent; the Python package does not enforce them automatically.
- Authority state changes and evidence-map mutations are not automatically recorded in `AuditTrail` unless the workflow method explicitly appends an entry. The CLI's fresh state also means its `audit` output is empty in a new invocation.
