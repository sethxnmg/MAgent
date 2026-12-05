# Changelog — MAgent (Axiom Hive Team Dynamic Management Assistant)

## 0.1.0 (2026-12-05)

### Initial implementation from specification (`spec.json`)

**Created project scaffold**
- `pyproject.toml` — project metadata, `magent` console entry point, standard-library-only dependencies.
- `spec.json` — the governing Axiom Hive Team Dynamic Management Assistant specification (version date December 4, 2026).
- `README.md` — usage overview and CLI reference.
- `magent/__init__.py` — public package API and version.

**Created core modules**
- `magent/models.py` — `Hypothesis`, `HypothesisStatus`.
- `magent/authority.py` — `AuthorityGate`, `ConsequentialConclusion` (human decision-making authority; no autonomous release).
- `magent/evidence.py` — `SourceIndex`, `EvidenceItem`, `Finding`, `FindingType`, `EvidenceMap` (evidence/assumption separation; evidence gaps).
- `magent/governance.py` — `AuditTrail`, `AuditEntry`, `VersionedRecord` (append-only audit trail; non-destructive versioning).
- `magent/workflow.py` — `HypothesisVerificationWorkflow`, `WorkflowStep` (7-step hypothesis verification).
- `magent/principles.py` — `PrinciplesChecker`, `PrinciplesReview`, `ReviewFinding`, `ReviewSeverity` (constructive-communication principles review).
- `magent/cli.py` — CLI: `init`, `define`, `add-evidence`, `add-finding`, `evaluate`, `compare`, `document`, `present`, `approve`, `reject`, `review`, `audit`, `status`.

**Created tests**
- `test_principles.py` — unittest suite for principles requirements and compliance assessment.

### Design-correction pass (2026-12-05)

Strict adherence review identified and corrected three categories of unspecified/introduced details:

1. **Removed invented auto-detection logic** — `principles.py` previously contained hand-written regexes (`DISMISSIVE_PATTERNS`, `ESCALATORY_PATTERNS`, `PERSONAL_ATTACK_PATTERNS`, `EMOTION_AS_EVIDENCE_PATTERNS`) and a broken `passed` flag. The spec defines principles as behavioral requirements with no detection algorithm. Replaced with verbatim requirement statements plus an explicit `assess(compliance, notes)` / `review(text, compliance=None)` mechanism where compliance is determined by the caller, never auto-inferred.

2. **Removed no-op authority method** — `authority.py` `assert_non_commander()` performed no check and implied a guarantee it did not provide. Removed.

3. **Fixed `workflow.py`** — replaced inline `__import__("datetime")` hack in `VerificationRecord.created_at` with a proper imported `utc_now()`.

### Spec-alignment pass (2026-12-05)

Aligned code with the latest `spec.json`:
- `purpose` updated to "affect team dynamics... preserving human authority over decisions... strictly adhering to stated project objectives".
- `principles` reduced to exactly the two supplied principles (`supportive_response_boundaries`, `educational_feedback_and_corrective_action`) with verbatim refined requirement text.
- Removed `emotional_and_evidentiary_separation` and `non_escalatory_reasoning` (not present in the spec).
- Rewrote `test_principles.py` to test only spec-backed behavior.

### Documentation pass (2026-12-05)
- Added `CHANGELOG.md`, `docs/CAPABILITIES.md`, `docs/SAFETY.md`,
  `docs/SYSTEM_LOG.md`, `docs/AGENT_REQUIREMENTS.md`, and
  `docs/TECHNICAL_DOCUMENTATION.md`.
- Updated `README.md` with links to the detailed documentation.

### Verification pass (2026-12-05)
- 8 principles and terminology unittest cases pass.
- Python sources compile successfully.
- `magent init` and `magent terms` execute successfully.

### Agent requirements expansion (2026-12-05)
- Expanded `spec.json` with emotional/evidentiary separation, non-escalatory
  reasoning, multiple-perspective support, ethical outcome assessment, and
  beginner/educator documentation requirements.
- Synchronized `magent/principles.py` with the four specification principle
  groups and added tests that compare the registry directly with `spec.json`.
- Updated agent requirements, capability, safety, technical, system-log, and
  README documentation to distinguish behavior requirements from automated
  enforcement.
- Ran the focused principles suite after the update: all 10 tests passed.

### Documentation accuracy pass (2026-12-05)
- Expanded the technical documentation to inventory repository source, test,
  documentation, and generated metadata files; clarified architecture, data
  flow, process-local state, and subsystem limits.
- Corrected capability and safety descriptions to distinguish requirements
  from enforced behavior, including the limits of authority status checks,
  audit immutability, evidence validation, and automated principle review.
- Documented control-space and user-space requirements, CLI/API differences,
  and the lack of state persistence between CLI invocations.
- Updated README examples and design notes to state these limitations.
