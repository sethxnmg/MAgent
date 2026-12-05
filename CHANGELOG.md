# Changelog — MAgent (Axiom Hive Team Dynamic Management Assistant)

## 0.1.0 (2026-12-05)

### Initial implementation from specification (`spec.json`)

**Created project scaffold**
- `pyproject.toml` — project metadata, `magent` and `magent-web` console entry points, optional `web` extra (Flask).
- `spec.json` — the governing Axiom Hive Team Dynamic Management Assistant specification (version date December 4, 2026).
- `README.md` — usage overview and CLI reference.
- `magent/__init__.py` — public package API and version; optional `create_app` export when Flask is installed.

**Created core modules**
- `magent/models.py` — `Hypothesis`, `HypothesisStatus`.
- `magent/authority.py` — `AuthorityGate`, `ConsequentialConclusion` (human decision-making authority; no autonomous release).
- `magent/evidence.py` — `SourceIndex`, `EvidenceItem`, `Finding`, `FindingType`, `EvidenceMap` (evidence/assumption separation; evidence gaps).
- `magent/governance.py` — `AuditTrail`, `AuditEntry`, `VersionedRecord` (append-only audit trail; non-destructive versioning).
- `magent/workflow.py` — `HypothesisVerificationWorkflow`, `WorkflowStep` (7-step hypothesis verification).
- `magent/principles.py` — `PrinciplesChecker`, `PrinciplesReview`, `ReviewFinding`, `ReviewSeverity` (constructive-communication principles review).
- `magent/cli.py` — CLI: `init`, `define`, `add-evidence`, `add-finding`, `evaluate`, `compare`, `document`, `present`, `approve`, `reject`, `review`, `audit`, `status`.
- Web app module — Flask task submission, task status, and feedback.

**Created tests**
- `test_principles.py` — unittest suite for principles requirements and compliance assessment.

**Created documentation**
- `CHANGELOG.md`, `docs/CAPABILITIES.md`, `docs/SAFETY.md`, `docs/SYSTEM_LOG.md`, `docs/AGENT_REQUIREMENTS.md`, `docs/HARDWARE_RESEARCH.md`, `docs/TECHNICAL_DOCUMENTATION.md`.

### Design-correction pass (2026-12-05)

Strict adherence review identified and corrected three categories of unspecified/introduced details:

1. **Removed invented auto-detection logic** — `principles.py` previously contained hand-written regexes and a broken `passed` flag. The spec defines principles as behavioral requirements with no detection algorithm. Replaced with verbatim requirement statements plus an explicit `assess(compliance, notes)` / `review(text, compliance=None)` mechanism where compliance is determined by the caller, never auto-inferred.

2. **Removed no-op authority method** — `authority.py` `assert_non_commander()` performed no check and implied a guarantee it did not provide. Removed.

3. **Fixed `workflow.py`** — replaced inline `__import__("datetime")` hack in `VerificationRecord.created_at` with a proper imported `utc_now()`.

### Spec-alignment pass (2026-12-05)

Aligned code with the latest `spec.json`:
- `purpose` updated to "affect team dynamics... preserving human authority over decisions... strictly adhering to stated project objectives".
- `principles` aligned to the four supplied principle groups (`supportive_response_boundaries`, `educational_feedback_and_corrective_action`, `emotional_and_evidentiary_separation`, `non_escalatory_reasoning`) with verbatim requirement text from `spec.json`.
- `information_terms_for_generating_content` (Select/Apply/Configure/Structure/Generate, A–F terms) is spec-backed and exposed via `PrinciplesChecker`.
- Rewrote `test_principles.py` to test all four spec-backed principle groups.

### Access-control hardening pass (2026-12-05)

- `magent/web.py`: gated task listing, task details, task submission, and feedback (HTML forms and JSON API) behind the same operator credentials used for approval decisions, closing unauthenticated read/write access.
- `magent/web.py`: recorded the authenticated operator as `requester`/`author` on submissions and feedback instead of an unverified form field.
- `magent/evidence.py`: enforced unique evidence/finding IDs, validated evidence type and stance, and validated that evidence references exist and belong to the referencing hypothesis (`EvidenceMapError`).
- `magent/governance.py`: `AuditTrail.entries()` now returns copies instead of references to internal entries.
- `magent/authority.py`: rejection and withdrawal now record `rejected_by`/`rejected_at` and `withdrawn_by`/`withdrawn_at` separately from approval attribution.
- `magent/workflow.py`: enforced step-ordering prerequisites (a hypothesis must complete step N-1 before entering step N).

### Persistent task workflow and container runtime (2026-12-05)

- Added a SQLite task store shared by `magent task` commands and the web app. Submissions begin in `pending_approval`; valid human transitions, feedback, and event history persist across invocations.
- Replaced the earlier stateless web prototype with a task desk, HTML forms, JSON API, CSRF protection for browser forms, and human decisions gated by the then-current authentication design.
- Added a single-application Docker image and Compose service with a named persistent volume, loopback-only host binding, non-root execution, read-only root filesystem, dropped capabilities, and required runtime-secret configuration.
- Added focused store/CLI and Flask integration tests.
- No request executor was added; approval records a GO state only. Local-model selection and training remain deferred until purpose, device constraints, and an approved dataset are supplied.

### Authentication, migrations, and persistent hypothesis workflow (2026-12-05)

- Added local accounts with `admin`, `requester`, and `reviewer` roles. Requester access is object-scoped; reviewer/admin access is role-gated. CLI passwords are prompted, and browser sessions use CSRF protection.
- Added schema versioning, `sqlite3.Row`, and transactional migrations, preserving legacy task rows and rolling back failed migrations.
- Added persistent hypothesis/research/evidence/finding/step/conclusion records in the shared SQLite schema. Evidence attestations and conclusion decisions bind to content hashes and exact versions.
- Persisted task and workflow decisions separately from task approval state; persistent mutations append hash-chained audit events transactionally.
- Added regression coverage for authentication and impersonation boundaries, persistence across CLI runs, migrations/rollback, exact-hash decisions, tampering/concurrent writes, defensive copies, and version history.
- Reconciled `TECHNICAL_DOCUMENTATION.md` and `SYSTEM_LOG.md` with the implemented design and recorded only observed verification.

### Documentation inventory and accuracy pass (2026-12-05)

- Expanded the technical guide's architecture/dependency map and accounted for
  tracked source, tests, documentation, build/runtime configuration, planning
  artifact, license, and generated package metadata. Local environments and
  build outputs are explicitly outside the tracked design inventory.
- Corrected stale descriptions of the immutable in-memory audit snapshots,
  defensive version copies, evidence validation, conclusion-ID handling,
  authenticated task attribution, CSRF requirements for JSON writes, and
  actual web login/API routes.
- Clarified that system history is based on available repository records, not
  a guaranteed complete operational log. Persistent workflow remains separate
  from legacy process-local analysis; privileged database owners can still
  rewrite the audit chain.
- Aligned capability, safety, and agent-requirements language with the
  implemented authenticated workflows and current limitations.

### Verification results (2026-12-05)

- `python -m unittest discover -v`: **32 tests passed**.
- Core package build/install: `pip install --no-deps .` succeeded; wheel `magent-0.1.0-py3-none-any.whl` built.
- Web-extra build/install: `pip install --no-deps '.[web]'` succeeded; the wheel built and installed with the preinstalled web dependencies.
- Installed `magent --help` returned the complete legacy and persistent command groups.
- `pytest` is not installed; unittest is the configured test runner used here.
- No local model was downloaded or trained; this remains deferred pending an approved use case, device constraints, and dataset.

### Scope and research workflow update (2026-12-05)

- Removed task submission, listing, review, and feedback commands from the CLI. Task operations remain available through the authenticated web app; local account administration and the persistent hypothesis workflow CLI remain available.
- Added persisted query-angle plans for baseline, supporting evidence, non-confirming evidence, technical accuracy, and limitations/alternatives. Optional repository identifiers tag planned searches; no search or source retrieval is executed.
- Extended manually supplied research source metadata with classification, technical-accuracy review status/notes, and optional repository/location fields. Human-supplied review status is not an automated accuracy finding.
- Clarified the action/claim review checklist: separate intent from observable outcomes and consider source evidence, ethical effects, perspectives, assumptions, uncertainty, and constructive recommendations. Behavioral guidance remains human/orchestrator assessed, not automatically enforced.
- Updated `spec.json`, the requirements, capabilities, safety, system log, technical guide, README, and hardware research notes to state the web-only task interface, local persistence boundaries, and excluded integrations/security features.

#### Verification for this update

- `python -m unittest discover -v`: **34 tests passed**.
- `python -m pip wheel --no-deps .`: core wheel built successfully.
- `python -m json.tool spec.json` and `git diff --check` passed.
