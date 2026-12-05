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

**Boundary:** The package has no release operation; proposals remain pending until an approval method changes their in-memory status. This is not an end-to-end release gate: operator identity is not authenticated, conclusion objects are mutable, and external consumers are not controlled. Final approval is a required human responsibility under the specification.

## 2. Conflict Reduction and Constructive Communication (`principles`)

**Capability:** The package provides four principle groups and a structured mechanism for recording explicit compliance assessments. They define expected agent behavior; the package does not itself assess output text for violations or enforce response-generation behavior.

**Features:**
- `PrinciplesChecker.principle_requirements(principle)` — returns the verbatim requirement statements for each principle.
- `PrinciplesChecker.all_requirements()` — returns all principle requirement sets.
- `PrinciplesChecker.assess(compliance, notes)` — builds a structured review from an explicit per-principle compliance determination (human or orchestration layer decides; the module does not auto-detect).
- `PrinciplesChecker.review(text, compliance=None, notes=None)` — records a review; if no compliance mapping is supplied, every principle is flagged as "not assessed" requiring human review, with the text recorded as evidence. No keyword/regex/model-based violation detection is performed.
- `PrinciplesReview.passed`, `findings`, `compliance`, `summary()` — review result with severity (`info`/`warning`/`error`), per-finding suggestions, and requirement indices.

**Principle groups (verbatim from spec):**
1. `supportive_response_boundaries` — respectful treatment of viewpoints, support for multiple perspectives, and no imposed narratives or dismissal of established histories.
2. `educational_feedback_and_corrective_action` — clear corrective guidance, acknowledgment of perspectives, practical and ethical outcome assessment, evidence discipline, and beginner/educator-friendly documentation.
3. `emotional_and_evidentiary_separation` — emotions are valid experiences, not factual proof of assumptions or conclusions.
4. `non_escalatory_reasoning` — reject retaliation and harmful/disruptive behavior; focus on learning, practical boundaries, and future outcomes.

## 3. Mitigation of Cognitive and Selection Bias (`research_and_planning`, `hypothesis_verification_workflow`)

**Capability:** Evaluates multiple competing hypotheses concurrently against uniform criteria, seeking non-confirming as well as supporting evidence to counter confirmation bias.

**Features (7-step workflow, `HypothesisVerificationWorkflow`):**
1. `define_alternative(...)` — record each hypothesis separately with boundaries, objective, scope, tags.
2. `expand_and_classify_research(...)` — accepts queries and source descriptions and returns `SourceIndex` values. It does not execute searches, crawl repositories, or independently check source accuracy.
3. `index_evidence(...)` — records supporting AND `non_confirming` evidence per hypothesis (counteracts confirmation bias).
4. `evaluate_alternatives(...)` — counts supporting/non-confirming items and flags selection-bias risk as high when none are non-confirming. Logical consistency, evidence alignment, and structural integrity remain `"unchecked"`; counterarguments are not generated.
5. `compare_in_parallel(...)` — summarizes hypotheses against shared criteria but leaves all scores pending and ranking empty; no conclusion is forced.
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
- Output requirements: keep outputs focused, state uncertainty and limitations, label unverified assumptions, preserve the distinction between experience and factual evidence, and present consequential conclusions for human review.

## 5. Auditability and Traceability (`information_governance_and_technical_management`)

**Capability:** Provides in-memory append-style audit and version-record containers. The API does not provide durable storage, cryptographic integrity, or enforcement against direct mutation.

**Features:**
- `AuditTrail.append(entry)` / `log(action, actor, target, detail)` — adds entries through the provided API. This is append-only by convention; entries and their nested data are not made immutable by Python.
- `AuditTrail.entries()`, `entries_for_target(target)`, `entries_by_action(action)`, `export()` — audit trail query and export.
- `VersionedRecord` — append-style versioning: `add_version(data, actor)` adds a version preserving prior versions in its list; `current()` / `history()` expose the trail. Returned structures are not deeply immutable.
- `AuditEntry` — entry_id, action, actor, target, detail, timestamp. These fields are not frozen or protected from mutation.

## Cross-cutting

- **Decision standard:** Evaluate actions/claims using evidence, context, practical outcomes, ethical requirements, and stated scope; when evidence is insufficient, state the gap and preserve uncertainty rather than forcing a conclusion.
- **Intended outcome:** Transparent framework for evaluating competing hypotheses and their effects on team dynamics; distinguish evidence from interpretation; support constructive correction; document analytical limits; preserve human authority.
- **Dependencies:** Python standard library at runtime; `setuptools>=61.0` is the package build requirement.
- **Interface:** `magent` console script (CLI) and `magent` Python package API. The CLI currently constructs fresh in-memory state for every invocation, so separate CLI commands do not form a persistent workflow. The Python API can share state only while caller-owned objects remain in the same process.

## Implementation boundaries

- The command-line interface is not a storage service. `define`, `add-evidence`,
  `present`, `approve`, `audit`, and `status` each execute in a separate process
  and do not share data. In particular, a conclusion created by one invocation
  is unavailable to a later `approve` invocation.
- `expand_and_classify_research()` is available through the Python workflow API,
  but has no CLI subcommand. It returns source-index objects; it does not persist
  them in `EvidenceMap`.
- `withdraw_conclusion()` and `list_blocked_actions()` are Python API methods,
  not CLI commands.
- `evaluate_alternatives()` computes evidence stance counts and a heuristic
  selection-bias indicator. Its logical-consistency, evidence-alignment, and
  structural-integrity results remain `"unchecked"`; it does not perform those
  validations.
- `compare_in_parallel()` leaves scores `"pending"` and ranking empty. It does
  not rank alternatives or choose a preferred conclusion.
- Principle requirements such as non-escalation, ethical outcome review, role
  boundaries, and audience-appropriate documentation are behavioral requirements
  for an AI agent; the Python package does not enforce them automatically.
- Authority state changes and evidence-map mutations are not automatically
  recorded in `AuditTrail` unless the workflow method explicitly appends an
  entry. The CLI's fresh state also means its `audit` output is empty in a new
  invocation.
