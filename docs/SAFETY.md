# Safety Measures and Supporting Designs — MAgent

Source of truth: `spec.json` (Axiom Hive Team Dynamic Management Assistant, version date December 4, 2026).

## Safety measures

### S1. Human review boundary for consequential conclusions
- **Mechanism:** `AuthorityGate.propose_conclusion()` creates a `pending` conclusion; `approve_conclusion()` changes a pending conclusion's status after receiving an operator identifier. `is_release_blocked()` reports blocked unless status is `approved`.
- **Effect and limit:** The code models a human approval state transition. It does not authenticate the operator, connect approval to an external release action, or itself prevent other application code from using conclusion content. `present_for_human_review()` does not release a conclusion.
- **Prohibited behavior:** The specified agent must not assume commander-level authority, impersonate a commander, or permit role swapping. The package does not implement a general role/identity enforcement system.

### S2. No automated principle-violation detection
- **Mechanism:** `PrinciplesChecker` does not scan text with regexes or keywords. Compliance is determined explicitly by a caller (human reviewer or orchestration layer) via `assess(compliance, ...)`. When no compliance mapping is supplied, every principle is flagged as "not assessed" and requires human review.
- **Effect:** Prevents false positives/negatives from unsupported pattern matching from being presented as authoritative judgments. Compliance determination remains a human responsibility.

### S3. Evidence and analytical-label separation
- **Mechanism:** `EvidenceMap` supports separate `source_material`, `supported_finding`, `interpretation`, `assumption`, and `recommendation` finding types. Callers can mark findings unverified and record evidence gaps.
- **Effect and limit:** The data model provides labels and gap fields; it does not verify claims, enforce finding-type validity at runtime, or prevent callers from mislabeling information. Uncertainty is retained only when callers provide it.

### S4. Confirmation-bias support
- **Mechanism:** `index_evidence()` accepts `supporting` and `non_confirming` stances. `evaluate_alternatives()` flags `selection_bias_risk` as `"high"` when no non-confirming evidence exists. `compare_in_parallel()` builds summaries against shared criteria without forcing a conclusion.
- **Effect and limit:** These fields and a simple count heuristic can prompt consideration of counter-evidence; the package does not conduct research, generate counterarguments, evaluate competing hypotheses substantively, or establish that bias has been eliminated.

### S5. Append-style audit and version records
- **Mechanism:** `AuditTrail` and `VersionedRecord` expose methods that append entries and versions while retaining earlier list entries.
- **Effect and limit:** Append-only behavior is by API convention, not a technical immutability guarantee. The dataclasses and nested dictionaries/lists remain mutable; state is in memory only, not durable, cryptographically sealed, or comprehensive. Only workflow operations that explicitly append audit entries are recorded.

### S6. Scope discipline
- **Mechanism:** Hypotheses carry `boundaries`, `objective`, and `scope` fields, and the specification requires the agent to stay within them.
- **Effect and limit:** The fields support documenting scope; the package does not enforce that later evidence, findings, or outputs stay within those limits.

### S7. Output verification as an operating requirement
- **Mechanism:** `spec.json` requires rechecking output for correctness, scope alignment, and unintended modifications. Consequential conclusions are represented as pending for human review.
- **Effect and limit:** This is a process requirement, not an automated package-level output validator. `PrinciplesChecker` does not inspect text to detect violations, and no response-generation pipeline is implemented here.

### S8. Respectful handling of emotion and perspective
- **Requirement:** Treat emotions as valid experiences without treating them alone as factual proof. Support multiple perspectives without mischaracterization or imposed narratives, and do not dismiss established histories or beliefs when considering past disruptive choices.
- **Effect and limit:** These requirements guide the agent's communication and evidence discipline. The package stores the requirements for explicit review but does not detect invalidation, verify histories, or enforce perspective-taking.

### S9. Non-escalation and ethical outcome assessment
- **Requirement:** Reject retaliation and harmful or disruptive behavior. Explain concerns through practical outcomes and ethical effects, not stated intentions alone, and focus on learning, practical boundaries, and future outcomes.
- **Effect and limit:** These are behavioral requirements, not executable safety controls in the current package. Human review remains necessary.

### S10. Persistent task approval boundary
- **Mechanism:** New requests begin at `pending_approval`. SQLite transactions enforce the documented status transitions and write the status change and event together. Web routes require the configured shared token via HTTP Basic authentication: approval/rejection/stop/completion were already token-gated, and task listing, task details, task submission, and feedback are now token-gated as well. Browser forms require CSRF tokens; the recorded operator username is recorded as requester/author.
- **Effect and limit:** Approval changes stored workflow state only. There is no executor connected to approvals, so the app does not carry out the submitted action. The shared token is not per-user identity management, the CLI trusts its local operator input, and database owners can edit or delete the file directly. SQLite history is not cryptographically immutable.
- **Deployment boundary:** The web server binds to loopback by default and Compose publishes only on host loopback. Do not expose it on an untrusted network without TLS, stronger identity/access management, and operational review.

## Supporting designs

### D1. Standard-library core and optional web dependencies
- The analysis framework and SQLite task store use the Python standard library. The web interface adds optional Flask and Waitress dependencies. Package metadata requires Python 3.9+ and setuptools for building. This limits the core dependency set but does not remove build-tool or Python supply-chain considerations.

### D2. Structured data models
- Data structures such as `Hypothesis`, `EvidenceItem`, `Finding`, `SourceIndex`, `ConsequentialConclusion`, `AuditEntry`, and `VersionedRecord` organize records. Only some types provide `to_dict()`; this is not a uniform serialization contract.

### D3. Separate analysis and task interfaces
- The original hypothesis-analysis CLI uses process-local state; separate invocations do not share hypotheses or conclusions. Some operations, including research expansion and conclusion withdrawal, remain Python-only.
- The task CLI group and web app use a shared SQLite task store. This persists task requests and feedback, but does not persist the separate hypothesis-analysis workflow.

### D4. Test coverage
- `test_principles.py` covers all four registered principle groups, consistency with `spec.json`, explicit compliance assessment, and unknown-principle handling.
- `test_tasks.py` covers SQLite persistence, state transitions, feedback/event recording, validation, and CLI use.
- `test_task_web.py` covers the JSON API, approval authentication, persistence across app instances, disabled approval controls, and browser-form CSRF protection.
- These tests do not automatically enforce agent behavior in generated responses or prove the database tamper-proof.

### D5. Documentation and change traceability
- `CHANGELOG.md` records repository-level changes; the documentation files describe requirements, capabilities, safety boundaries, technical structure, and system-log boundaries. Task request events persist in SQLite; the separate hypothesis-analysis audit trail remains in-memory.

### D6. Verification claims
- Verification statements should identify their source and scope (for example, test results recorded in `CHANGELOG.md` versus checks run for a particular documentation update). Do not imply that the package's complete behavior is covered by its current test suite.

## What is NOT implemented in this release
- Automated text scanning / keyword / regex violation detection.
- An executor for approved task requests or any external action integration.
- Per-user web accounts, roles, or durable operator identity verification.
- Remote-safe deployment features such as TLS termination, rate limiting, or account lockout.
- Cloud database or external service integration.
- Role-swapping or commander-mode functionality (explicitly prohibited by `agent_role_and_authority`).
