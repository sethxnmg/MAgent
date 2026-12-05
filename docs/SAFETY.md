# Safety Measures and Supporting Designs — MAgent

Source of truth: `spec.json` (Axiom Hive Team Dynamic Management Assistant, version date December 4, 2026).

## Safety measures

### S1. Human review boundary for consequential conclusions
- **Mechanism:** Persistent conclusions start as `pending`. Only an authenticated reviewer or administrator can approve, reject, or withdraw them. A decision must identify the current conclusion version and matching content hash; stored content and evidence bindings are revalidated before the decision is accepted.
- **Effect and limit:** Approval changes stored review status only. There is no external release or task executor. The legacy `AuthorityGate` remains an in-memory utility and is not the persistent security boundary.
- **Prohibited behavior:** The specified agent must not assume commander-level authority, impersonate a commander, or permit role swapping.

### S2. No automated principle-violation detection
- **Mechanism:** `PrinciplesChecker` does not scan text with regexes or keywords. Compliance is determined explicitly by a caller (human reviewer or orchestration layer) via `assess(compliance, ...)`. When no compliance mapping is supplied, every principle is flagged as "not assessed" and requires human review.
- **Effect:** Prevents false positives/negatives from unsupported pattern matching from being presented as authoritative judgments. Compliance determination remains a human responsibility.

### S3. Evidence and analytical-label separation
- **Mechanism:** `WorkflowStore` persists evidence and the five finding types separately. Evidence records require source provenance, methodology, relevance, timestamp, and limitations; submitters cannot set evidence as verified. Reviewers/admins create attestations bound to SHA-256 content hashes. Verified findings require a reviewer/admin and attested evidence references.
- **Effect and limit:** Hashes establish content integrity relative to stored values, not factual truth. A user can still misclassify source or finding content; human review is necessary.

### S4. Confirmation-bias support
- **Mechanism:** `index_evidence()` accepts `supporting` and `non_confirming` stances. `evaluate_alternatives()` flags `selection_bias_risk` as `"high"` when no non-confirming evidence exists. `compare_in_parallel()` builds summaries against shared criteria without forcing a conclusion.
- **Effect and limit:** These fields and a simple count heuristic can prompt consideration of counter-evidence. `workflow research` expands user-supplied seeds into query angles and repository-tagged plans, but does not execute searches, retrieve sources, generate evidence, or establish that bias has been eliminated.

### S5. Persistent audit and non-destructive versions
- **Mechanism:** Persistent workflow mutations, task decisions, and attestations append audit events transactionally. Events form a sequence-numbered SHA-256 chain; `magent audit-verify` checks continuity and content. Conclusion revisions create new version rows; decisions retain version, hash, actor, reason, and time.
- **Effect and limit:** A chain detects alterations that do not also recompute the chain. A privileged database owner can rewrite records and recompute hashes. External checkpoints are needed for stronger tamper evidence. Legacy `AuditTrail` remains in-memory.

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
- **Review practice:** A human/orchestrator checklist separates the reviewed claim or action, source material, interpretations/assumptions, stated intent, observable outcomes, ethical effects, affected perspectives, supporting/non-confirming evidence, uncertainty, and constructive recommendations.
- **Effect and limit:** These are behavioral requirements, not executable safety controls in the current package. Human review remains necessary; no automatic text or behavior judgment is made.

### S10. Persistent task approval and identity boundary
- **Mechanism:** Task requests begin at `pending_approval`. SQLite transactions record transitions in both `human_decisions` and the audit chain. Task reads/writes are web-only and role-/object-scoped. Web forms and JSON mutations use per-user sessions and CSRF protection. Login attempts are throttled per username after 10 failed attempts within 15 minutes; this is not general request rate limiting. Public mode requires a trusted proxy address and HTTPS forwarding header.
- **Effect and limit:** Approval changes stored workflow state only. There is no executor. Database owners can modify or delete the SQLite file; chain verification is tamper-evident only when checkpoints are kept separately.
- **Deployment boundary:** The web server binds to loopback by default and Compose publishes only on host loopback. Public deployment additionally needs a properly configured TLS proxy and secret management.

## Supporting designs

### D1. Standard-library core and optional web dependencies
- The analysis framework and SQLite task store use the Python standard library. The web interface adds optional Flask and Waitress dependencies. Package metadata requires Python 3.9+ and setuptools for building. This limits the core dependency set but does not remove build-tool or Python supply-chain considerations.

### D2. Structured data models
- Data structures such as `Hypothesis`, `EvidenceItem`, `Finding`, `SourceIndex`, `ConsequentialConclusion`, `AuditEntry`, and `VersionedRecord` organize records. Only some types provide `to_dict()`; this is not a uniform serialization contract.

### D3. Persistent and legacy interfaces
- The authenticated `magent workflow` CLI and web task desk share a versioned SQLite database, local accounts, and audit events. Task submission, reads, review, and feedback have no CLI commands. The web app does not expose the hypothesis workflow.
- Original top-level hypothesis-analysis commands and `HypothesisVerificationWorkflow` remain process-local compatibility interfaces. Their state does not persist across separate invocations.

### D4. Test coverage
- `test_principles.py` covers all four registered principle groups, consistency with `spec.json`, explicit compliance assessment, and unknown-principle handling.
- `test_tasks.py` covers SQLite persistence, state transitions, feedback/event recording, validation, and the absence of task CLI commands.
- `test_task_web.py` covers session login, requester object access, reviewer
  decisions, feedback attribution, public HTTPS-proxy checks, and browser-form
  CSRF protection.
- `test_schema_migrations.py` covers fresh schema creation, legacy task preservation, and rollback/retry behavior.
- `test_workflow_store.py` covers workflow persistence, role/object authorization, evidence attestation, content/version-bound decisions, and authenticated CLI usage.
- These tests do not automatically enforce agent behavior in generated responses or prove the database tamper-proof.

### D5. Documentation and change traceability
- `CHANGELOG.md` records repository-level changes; the documentation files describe requirements, capabilities, safety boundaries, technical structure, and system-log boundaries. Task request events persist in SQLite; the separate hypothesis-analysis audit trail remains in-memory.

### D6. Verification claims
- Verification statements should identify their source and scope (for example, test results recorded in `CHANGELOG.md` versus checks run for a particular documentation update). Do not imply that the package's complete behavior is covered by its current test suite.

## What is NOT implemented in this release
- Automated text scanning / keyword / regex violation detection.
- An executor for approved task requests or any external action integration.
- External identity-provider integration, multi-factor authentication, or protection against privileged database access.
- The app does not terminate TLS or provide general request rate limiting.
- Failed login attempts are throttled per username after 10 failures within 15
  minutes. This is not a substitute for deployment-level monitoring, MFA, or
  external identity management; MFA and external identity providers are out of
  scope.
- Repository/web search, automated source retrieval, cloud database, or
  external-service integration.
- CLI task requests and browser-based hypothesis workflows.
- Role-swapping or commander-mode functionality (explicitly prohibited by `agent_role_and_authority`).
