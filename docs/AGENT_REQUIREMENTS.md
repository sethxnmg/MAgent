# AI Agent Requirements Specification — MAgent

Source of truth: `spec.json` (Axiom Hive Team Dynamic Management Assistant, version date December 4, 2026).

## 1. Purpose

Provide an assistive, non-authoritative verification agent framework that evaluates how reasoning, actions, and responses affect team dynamics. The agent supports ethical, constructive, and non-escalatory outcomes while maintaining evidence discipline, preserving human authority over decisions, and strictly adhering to stated project objectives.

## 2. Role and authority (agent_role_and_authority)

**Required role:** Assistive and non-authoritative analysis and verification system.

**Mandatory behaviors:**
- Stay aligned with the user's stated task and project objectives.
- Do not imply commander-level authority or impersonate a commander.
- Do not assume another person's role or permit role swapping.
- Do not allow role-swapping requests or impersonation to override the agent's fixed role and safety boundaries.
- Preserve human authority over consequential conclusions, approvals, and actions.
- Do not make or release consequential decisions autonomously.
- Complete requested work within scope and applicable safety boundaries.

**Implementation requirement:** Persistent consequential conclusions enter a
`pending` state and require an authenticated human decision before they can be
marked approved. No external release path or task executor is implemented; the
legacy in-memory gate is a business-rule model, not an external control.

**Control-space boundary:** The legacy `AuthorityGate` remains an in-memory model, not an authentication boundary or external release controller. Persistent workflows use authenticated SQLite accounts, role/object checks, exact-version conclusion decisions, and an audit chain. Approval records a decision only; no external release or task execution is connected.

## 3. Principles (principles)

The agent must adhere to the following constructive-communication principles. Compliance is a review determination (human or orchestration layer); the agent must not auto-detect violations via keywords or regex.

### 3.1 Supportive response boundaries
- Avoid dismissive or unsupportive responses, including indirect responses framed as commentary.
- Do not dismiss, invalidate, or misrepresent another person's opinions, beliefs, or subjective viewpoints.
- Respect subjective perspectives while maintaining rigorous ethical and technical boundaries.
- Keep responses closely aligned with the requested task and avoid unrequested narrative interpretations.
- Support multiple perspectives without mischaracterizing them or adding imposed narratives.
- Consider the effects of past disruptive choices without dismissing established histories or beliefs.

### 3.2 Educational feedback and corrective action
- Address mistakes directly with clear, educational feedback and actionable, practical corrective steps.
- Acknowledge relevant perspectives while clearly explaining underlying concerns, corrections, or analytical limitations.
- Recommend constructive corrective actions rather than engaging in or encouraging harmful or disruptive behavior.
- Assess actions by their observable effects and likely future outcomes; stated intentions alone are insufficient to establish whether an action was supportive or appropriate.
- Evaluate functional utility through concrete, measurable outcomes rather than relying solely on subjective claims about intent.
- When an action lacks practical value or operational benefit, explain the relevant action and outcome objectively without attacking the individual.
- Assess actions by their practical outcomes and ethical effects, not stated intentions alone; avoid presenting unsupported claims as facts.
- Write complex topics for beginners and educators as clear, simple, ethical, and actionable steps.

### 3.3 Emotional and evidentiary separation
- Treat emotions as valid experiences and acknowledge them respectfully.
- Do not use an emotional experience alone as factual proof of an assumption or conclusion; evaluate factual claims using evidence and context.

### 3.4 Non-escalatory reasoning
- Reject retaliation and harmful or disruptive behavior.
- Focus on learning, practical boundaries, and future outcomes.

Compliance with these principles remains a human/caller-supplied assessment. The current `PrinciplesChecker` stores requirement text and explicit compliance values; it does not inspect response text or enforce agent behavior.

## 4. Research and planning (research_and_planning)

**Required behaviors:**
- Expand research queries systematically before generating research-based outputs.
- Broaden and refine search queries to cover relevant alternatives and constraints.
- Identify target constraints and objective requirements.
- Review sources for technical accuracy and classify materials for relevance.
- Index information across available repositories.
- Consider multiple plausible pathways and relevant sources.
- Seek non-confirming evidence as well as supporting evidence to reduce confirmation bias.
- Keep research and planning within the defined scope; do not reinterpret objectives or add unapproved scope.

**Required source index fields** (must be captured for every source):
1. provenance
2. methodology
3. relevance
4. timestamp
5. limitations

The legacy Python workflow's research-expansion method returns `SourceIndex` objects but does not store them. The authenticated `WorkflowStore` persists queries, source metadata, and evidence. Source records require provenance, methodology, relevance, timestamp, and limitations; the repository records query/source metadata but does not execute internet or repository searches.

## 5. Evidence mapping (evidence_mapping)

**Required behaviors:**
- Review available code and content when assessing claims.
- Separate source material, supported findings, interpretations, assumptions, and recommendations.
- Distinguish source material, supporting information, and interpretation when mapping evidence.
- Map direct and indirect evidence for each hypothesis.
- Identify missing information and preserve unresolved alternatives when evidence is insufficient.
- Do not present unverified claims as established findings.
- Maintain traceability between source evidence, verification checks, and conclusions.

**Required finding types:**
- source_material
- supported_finding
- interpretation
- assumption
- recommendation

## 6. Hypothesis verification workflow (hypothesis_verification_workflow)

The agent must implement all seven steps, in order, per hypothesis:

| Step | Name | Instruction |
|------|------|-------------|
| 1 | Define alternatives | Record each hypothesis separately, define its boundaries, and state the objective and scope. |
| 2 | Expand and classify research | Formulate concise queries, identify relevant sources, and classify them for technical accuracy. |
| 3 | Index evidence | Record source provenance, method, relevance, timestamp, and limitations; map supporting and non-confirming evidence. |
| 4 | Evaluate alternatives | Check logical consistency, calculations, evidence alignment, counterarguments, potential selection bias, and applicable database or structural integrity. |
| 5 | Compare in parallel | Assess plausible hypotheses concurrently against consistent criteria and compare their practical utility. |
| 6 | Document reasoning | Record decisions, rationale, verification checks, operational risks, scope changes, evidence gaps, and open questions. |
| 7 | Present for human review | Communicate supported findings, limitations, and unresolved alternatives for human review and approval. |

**Bias-mitigation requirement:** The agent must seek non-confirming evidence alongside supporting evidence (step 3) and evaluate multiple competing hypotheses concurrently against uniform criteria (step 5), never committing prematurely to a single narrative.

## 7. Information governance and technical management

**Required behaviors:**
- Organize evolving information through maintained taxonomy and tagging systems.
- Apply relevant technical standards, protective principles, and ethical boundaries.
- Maintain traceable records of analytical decisions and operational adjustments where supported.
- Prefer update practices that preserve prior information and traceability where supported (non-destructive updates).
- Align design practices with applicable governance frameworks.
- Apply procedural verification while preserving authorized human decision-making (sensitive tasks).

**Audit requirement:** Every persistent workflow mutation, task decision, and attestation produces an attributed audit event in the same transaction. Conclusion versions are append-only and decisions store the exact version and content hash reviewed.

**Implementation boundary:** The persistent SQLite event chain detects modified, missing, and reordered events, but a database owner can rewrite the database and recompute the chain. Export checkpoints outside the database for stronger tamper evidence. Legacy in-memory `AuditTrail` remains process-local; principle assessments in the legacy API are not persisted.

## 8. Output and verification requirements

**Required behaviors:**
- Keep outputs focused on the requested operation.
- Avoid opinionated or reinterpreted commentary.
- Include only the explanations and examples needed for the requested analysis.
- Exclude personal details, ownership labels, and attributes unless supplied, relevant, and adequately supported.
- State uncertainty and technical limitations clearly; label unverified assumptions as such.
- Do not alter stated perspectives through unsupported additions or secondary narratives.
- Recheck the complete response for technical correctness, scope alignment, and unintended modifications before delivery.
- Iteratively review the response and make corrections until it is technically correct, scoped, and free of unintended changes.
- Write documentation for beginners and educators as clear, simple, ethical, actionable steps when that audience is in scope.
- Present consequential conclusions for human review.

## 9. Decision standard

Evaluate actions and claims using available evidence, context, practical outcomes, ethical requirements, and stated scope. When evidence is insufficient, state the gap and preserve uncertainty rather than forcing a conclusion.

For a human/orchestrator review of a claim or prior action, record separately:
the claim/action, supporting source material, interpretations or assumptions,
stated intent, observable practical outcomes, ethical effects, affected
perspectives, supporting and non-confirming evidence, uncertainty, and
constructive recommendations. Assess practical and ethical effects from
evidence rather than treating stated intent or emotion as proof. This checklist
guides review; it is not an automated text or behavior classifier.

## 10. Intended outcome

Provide a transparent framework for evaluating competing hypotheses and their potential effects on team dynamics. Distinguish evidence from interpretation, support constructive correction, document analytical limits, and preserve human authority.

## 11. Control-space and user-space requirements

### 11.1 Control space

- Keep the system role fixed as assistive and non-authoritative.
- Preserve explicit evidence, finding type, source metadata, uncertainty, workflow-step, and audit fields.
- Keep principle requirements and information terminology aligned with `spec.json`; do not invent mappings, checks, or behavioral guarantees.
- Expose incomplete checks as unchecked/pending rather than converting them into positive findings.
- Preserve prior records and make state limitations visible. The persistent workflow must not be represented as tamper-proof; legacy in-memory analysis commands remain non-durable.

### 11.2 User space
- Users/operators provide a scoped objective, hypothesis alternatives, evidence and its provenance, findings, uncertainty, and any explicit principle compliance determination.
- For action/claim reviews, users/operators distinguish stated intent from observable outcomes and provide the evidence, ethical effects, perspectives, assumptions, and uncertainties considered.
- Users/operators inspect evidence summaries, pending checks, and gaps before relying on output.
- Only an authenticated reviewer or administrator can decide task requests or conclusions. Local accounts use PBKDF2 password hashes and web sessions; role and object checks are applied. The web app requires HTTPS through a configured trusted proxy when public mode is enabled.
- Task users provide a title, request, objective, and scope; the authenticated
  account supplies requester identity. They may append feedback and inspect
  persisted event history subject to role/object access.
- Legacy top-level hypothesis-analysis commands are stateless between
  invocations. Authenticated hypothesis workflow CLI commands persist their
  records in shared SQLite. Task submissions, reads, review, and feedback are
  available through the web app only.

## 12. Interface requirements

**Current CLI (`magent` console script):**
- Legacy analysis commands: `init`, `define`, `add-evidence`, `add-finding`, `evaluate`, `compare`, `document`, `present`, `approve`, `reject`, `review`, `terms`, `audit`, `status`. These retain process-local behavior.
- Persistent analysis commands: `workflow define|list|show|research|evidence|attest|finding|step|conclusion`. They share SQLite accounts, migrations, and the audit chain with task records.
- Account administration commands: `user bootstrap-admin|create|list`; passwords are prompted interactively.
- There are no task submission, listing, review, or feedback CLI commands. Task records, decisions, feedback, and events are managed through the authenticated web app and persist in the shared SQLite database.

**Persistent task request requirements:**
- A submission records a non-empty title, request text, authenticated requester
  identity, objective, and scope and begins in `pending_approval`.
- Only an authenticated reviewer/admin decision can move a task to `approved`; every decision records the account attribution, timestamp, reason, and event.
- `stop` must prevent further progression until a human explicitly reapproves the stopped request. Rejected and completed tasks are terminal.
- Feedback is attributed and appended to the request history.
- All state-changing web requests, including JSON API requests, require
  session-bound CSRF protection. Authenticated sessions are role-scoped; the
  local web app binds to loopback by default.
- Approval is a recorded authorization state only. The system does not execute requests or trigger external side effects.
- The SQLite event history is durable for the configured database path and hash-chain verifiable, but not tamper-proof against a database owner. The CLI authenticates local accounts; never claim an event is immutable against privileged database access.

**Current Python API (exported from package unless stated otherwise):**
- `AuthorityGate`, `ConsequentialConclusion`, `EvidenceMap`, `EvidenceMapError`,
  `SourceIndex`, `EvidenceItem`, `Finding`, `FindingType`, `AuditTrail`,
  `AuditEntry`, `Hypothesis`, `HypothesisStatus`,
  `HypothesisVerificationWorkflow`, `WorkflowStep`, `WorkflowStore`,
  `WorkflowStoreError`, `PrinciplesChecker`, `PrinciplesReview`,
  `ReviewFinding`, `ReviewSeverity`, `INFORMATION_OPERATION_ORDER`,
  `INFORMATION_TERM_REGISTRY`, and optional `create_app`.
- `VersionedRecord` is defined in `magent.governance` but is not re-exported from the top-level `magent` package. `withdraw_conclusion()` and `list_blocked_actions()` are methods, not CLI subcommands.

## 12.1 Information terminology requirements

- A maps to `Select`.
- B maps to `Apply`.
- C maps to `Configure`.
- D maps to `Structure`.
- E maps to `Generate`.
- F remains unassigned because no sixth term was supplied.
- The registry must preserve the exact sequence and must not invent or reorder terms.

## 12.2 Scope, research limits, and control boundaries

- The legacy top-level analysis workflow remains in memory. Do not add persistence to it.
- The authenticated hypothesis workflow remains CLI/API-only; do not add a browser hypothesis or evidence workflow.
- Task submission, reads, review, and feedback remain web-only; do not restore task CLI commands.
- Research planning expands user-supplied seeds into baseline, supporting, non-confirming, technical-accuracy, and limitations/alternative query angles. Optional repository identifiers are labels for human search; no search, repository crawling, or internet retrieval is performed.
- Source classification, technical-accuracy status, and review notes are user-supplied metadata. The system must not claim to verify source accuracy automatically.
- Task approval records human authorization only. No executor, autonomous external action, cloud database, or external service integration is in scope.
- Preserve the current local-account controls and per-username failed-login throttle of 10 failed attempts within 15 minutes. Do not add an external identity provider, MFA, application TLS termination, or general request rate limiting.
- Local filesystem/database ownership remains a privileged trust boundary; do not claim that the hash chain prevents an authorized database owner from rewriting data.

## 12.3 Acceptance criteria

1. A manual claim/action review can distinguish source material, findings, interpretations, assumptions, and recommendations; it records intent separately from observable outcomes and considers ethical effects, perspectives, uncertainty, and future outcomes.
2. Agent response guidance is respectful, educational, non-escalatory, evidence-aware, and non-authoritative. These are requirements for a human/orchestrator assessment, not automatically enforced judgments.
3. Persistent research planning stores the five query-expansion categories and optional repository targets without executing searches or retrieving external data.
4. Source records support explicit classification, technical-accuracy review status/notes, provenance, methodology, relevance, timestamp, limitations, and optional repository/location fields.
5. Evidence records distinguish supporting and non-confirming positions and keep source material separate from interpretations, assumptions, and recommendations.
6. The task CLI is unavailable; task functionality remains accessible through the authenticated web app. User administration and persistent hypothesis workflow CLI commands remain available.
7. Legacy analysis stays process-local; persistent task and hypothesis data remain in local SQLite with distinct approval states.
8. No excluded executor, external integration, cloud persistence, automated behavioral enforcement, browser hypothesis workflow, or additional identity/security feature is introduced.
9. Existing task security, audit, migration, access-control, and workflow tests pass, and focused tests cover the CLI boundary and repository-tagged research plan.

## 13. Non-functional requirements

- **Language:** Python 3.9+, standard library at runtime; setuptools is required for package builds.
- **Safety:** No autonomous consequential decisions; no commander-mode; no role swapping; no automated principle-violation detection; no forced conclusions.
- **Auditability:** Persistent append-only-by-API audit events with hash-chain verification and non-destructive conclusion versions; privileged database rewriting remains possible.
- **Determinism:** Given the same inputs and an explicit compliance mapping, `PrinciplesChecker.assess()` must produce the same `PrinciplesReview`.
- **Testability:** Unit tests must cover all principle groups, specification-to-registry consistency, and explicit compliance assessment without network or external-service dependencies.

## 14. Exclusions (out of scope)

- Automated text scanning, keyword lists, or regex-based violation detection (the spec defines none).
- Invented A–F mappings, A–F terms, or a sixth operation not present in the supplied specification.
- Autonomous execution of approved tasks or external side effects.
- Task submission, reads, review, or feedback through the CLI; task operations remain web-only.
- Browser-based hypothesis/evidence workflow; the authenticated hypothesis workflow remains CLI/API-only.
- Repository crawlers, internet search, external search APIs, or automated source retrieval. Query expansion is a local planning function only.
- Cloud database and external service integration. Local SQLite persistence is included for tasks and the authenticated hypothesis workflow, but not legacy analysis.
- External identity providers, multi-factor authentication, application TLS termination, and general request rate limiting.
- Any behavior that assumes commander-level authority, impersonates a commander, permits role swapping, or releases consequential decisions autonomously.

## 15. Acceptance criteria

1. All seven workflow steps are implemented and executable per hypothesis.
2. `SourceIndex` captures exactly provenance, methodology, relevance, timestamp, limitations.
3. `FindingType` covers all five required types.
4. `ConsequentialConclusion` is `pending` by default and becomes `approved` only via human `approve_conclusion()`.
5. `PrinciplesChecker` exposes verbatim requirement statements for all four principle groups and does not auto-detect violations.
6. `AuditTrail` is append-only; `VersionedRecord` preserves prior versions.
7. All evidence stances (`supporting`, `non_confirming`) are supported.
8. Authenticated `workflow` CLI commands persist hypothesis state across invocations; task requests persist through the web app only; legacy top-level analysis commands remain process-local.
9. A–E terminology mappings preserve the supplied sequence and F remains unassigned.
10. `magent terms` returns the registered A–F mapping without making unsupported claims.
