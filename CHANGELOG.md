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
- Removed all A–F letter / information-term / operation-sequence constructs (not present in the spec).
- Removed `magent terms` CLI command and `PrinciplesChecker.term_registry()` / `validate_operation_sequence()`.
- Rewrote `test_principles.py` to test only spec-backed behavior.

### Information terminology pass (2026-12-05)
- Added A–E mappings to the five supplied operations: `Select`, `Apply`, `Configure`, `Structure`, and `Generate`.
- Preserved F as explicitly unassigned because no sixth term was supplied.
- Added `magent terms`, `INFORMATION_OPERATION_ORDER`, `INFORMATION_TERM_REGISTRY`, `PrinciplesChecker.term_registry()`, and `PrinciplesChecker.validate_operation_sequence()`.
- Added `information_terms_for_generating_content` to `spec.json`.
- Added terminology assertions to `test_principles.py`.

### Documentation and verification pass (2026-12-05)
- Added `docs/CAPABILITIES.md`, `docs/SAFETY.md`, `docs/SYSTEM_LOG.md`, and `docs/AGENT_REQUIREMENTS.md`.
- Configured the workspace Python 3.15 interpreter.
- Ran 8 unittest cases: all passed.
- Verified `magent terms` produces the registered A–F mapping.
