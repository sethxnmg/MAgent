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

**Guarantee:** No consequential conclusion is released autonomously. Final approvals rest exclusively with human operators.

## 2. Conflict Reduction and Constructive Communication (`principles`)

**Capability:** Outputs are assessed against constructive-communication principles; errors are directed toward education and correction, not escalation or personal attack.

**Features:**
- `PrinciplesChecker.principle_requirements(principle)` — returns the verbatim requirement statements for each principle.
- `PrinciplesChecker.all_requirements()` — returns all principle requirement sets.
- `PrinciplesChecker.assess(compliance, notes)` — builds a structured review from an explicit per-principle compliance determination (human or orchestration layer decides; the module does not auto-detect).
- `PrinciplesChecker.review(text, compliance=None, notes=None)` — records a review; if no compliance mapping is supplied, every principle is flagged as "not assessed" requiring human review, with the text recorded as evidence. No keyword/regex violation detection is performed.
- `PrinciplesReview.passed`, `findings`, `compliance`, `summary()` — review result with severity (`info`/`warning`/`error`), per-finding suggestions, and requirement indices.

**Principles implemented (verbatim from spec):**
1. `supportive_response_boundaries` — 4 requirements (avoid dismissal/commentary; do not invalidate opinions/beliefs/viewpoints; respect subjective perspectives within boundaries; stay task-aligned, no unrequested narrative).
2. `educational_feedback_and_corrective_action` — 6 requirements (direct educational feedback + corrective steps; acknowledge perspectives; recommend constructive corrective actions; assess by effects/outcomes not intent; evaluate functional utility through concrete outcomes; explain valueless actions objectively without attacking the individual).

## 3. Mitigation of Cognitive and Selection Bias (`research_and_planning`, `hypothesis_verification_workflow`)

**Capability:** Evaluates multiple competing hypotheses concurrently against uniform criteria, seeking non-confirming as well as supporting evidence to counter confirmation bias.

**Features (7-step workflow, `HypothesisVerificationWorkflow`):**
1. `define_alternative(...)` — record each hypothesis separately with boundaries, objective, scope, tags.
2. `expand_and_classify_research(...)` — queries and sources classified for technical accuracy.
3. `index_evidence(...)` — records supporting AND `non_confirming` evidence per hypothesis (counteracts confirmation bias).
4. `evaluate_alternatives(...)` — checks logical consistency, evidence alignment, selection-bias risk (high if no non-confirming evidence), counterarguments, structural integrity.
5. `compare_in_parallel(...)` — assesses all hypotheses concurrently against consistent criteria; no conclusion is forced.
6. `document_reasoning(...)` — records decision, rationale, verification checks, operational risks, scope changes, evidence gaps, open questions.
7. `present_for_human_review(...)` — proposes a conclusion for human approval (never auto-released).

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
- Output requirements: outputs stay focused on the requested operation; uncertainty and limitations stated clearly; unverified assumptions labeled; consequential conclusions presented for human review.

## 5. Auditability and Traceability (`information_governance_and_technical_management`)

**Capability:** Maintains traceable records of analytical decisions and operational adjustments; non-destructive updates preserve prior information.

**Features:**
- `AuditTrail.append(entry)` / `log(action, actor, target, detail)` — append-only audit entries; entries are never edited or deleted.
- `AuditTrail.entries()`, `entries_for_target(target)`, `entries_by_action(action)`, `export()` — audit trail query and export.
- `VersionedRecord` — non-destructive versioning: `add_version(data, actor)` appends a new version preserving prior versions; `current()` / `history()` expose the trail.
- `AuditEntry` — entry_id, action, actor, target, detail, timestamp (all immutable once appended).

## Cross-cutting

## 6. Registered information terminology (`information_terms_for_generating_content`)

**Capability:** Maintains an evidence-grounded A–F information-listing registry without inventing terms that were not supplied.

**Features:**
- A — `Select`: select terms according to strict definitions and update cross-references incrementally.
- B — `Apply`: apply terms strictly according to defined parameters and operational scopes.
- C — `Configure`: categorize information with identifiers and execute processes step by step.
- D — `Structure`: organize registered categories and A–F listing types with evidence discipline.
- E — `Generate`: generate content supported by provided information and preserve uncertainty.
- F — unassigned; no sixth term is claimed.
- `magent terms` prints the registry.
- `INFORMATION_OPERATION_ORDER` preserves the supplied Select-through-Generate sequence.
- `validate_operation_sequence(...)` verifies the exact sequence and rejects invented or reordered entries.

- **Decision standard:** Evaluate actions/claims using evidence, context, practical outcomes, ethical requirements, and stated scope; when evidence is insufficient, state the gap and preserve uncertainty rather than forcing a conclusion.
- **Intended outcome:** Transparent framework for evaluating competing hypotheses and their effects on team dynamics; distinguish evidence from interpretation; support constructive correction; document analytical limits; preserve human authority.
- **Dependencies:** Python standard library only; no third-party dependencies.
- **Interface:** `magent` console script (CLI) and `magent` Python package API.

## Known limitation (environment)

No Python interpreter is installed in this environment (only Microsoft Store stubs). Execution, import, lint, and typecheck have not been run. Validate with `pip install -e .` and `magent init` once Python 3.9+ is available.
