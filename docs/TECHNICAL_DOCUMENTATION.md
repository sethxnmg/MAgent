# MAgent Technical Documentation

## 1. System purpose

MAgent is a Python 3.9+ standard-library framework for evaluating competing
hypotheses and team-dynamic effects. It combines a 7-step verification workflow,
human-controlled consequential decisions, evidence/assumption separation,
append-only audit records, constructive-principles review, and a registered
information-term sequence.

The governing specification is `spec.json`. Runtime code implements the
mechanisms described there; it does not infer approvals, detect principle
violations from text patterns, or autonomously release consequential conclusions.

## 2. Architecture overview

```text
spec.json
   |
   v
README / requirements / capability documents

CLI (magent.cli)
   |
   v
HypothesisVerificationWorkflow
   |--------------|---------------|----------------|
   v              v               v                v
AuthorityGate  EvidenceMap     AuditTrail    PrinciplesChecker
   |              |               |                |
   v              v               v                v
Conclusion     Evidence/       AuditEntry       PrinciplesReview
data model     Finding data    VersionedRecord  / term registry
                models
```

Core relationships:

- `magent.cli` parses commands and creates one in-memory workflow instance.
- `HypothesisVerificationWorkflow` coordinates all operational steps.
- `AuthorityGate` owns proposed conclusions and permits status changes only
  through human operator methods.
- `EvidenceMap` owns evidence, findings, evidence gaps, and hypothesis indexes.
- `AuditTrail` receives audit entries and version data in mutable, process-local containers.
- `PrinciplesChecker` exposes principle requirements and term definitions.
- `Hypothesis` and `HypothesisStatus` represent workflow state.
- `spec.json` supplies the normative data and requirements.

## 3. Repository file inventory

### 3.1 `pyproject.toml`

Defines package build and installation behavior.

Core sections:

- `[build-system]` selects `setuptools>=61.0` and the setuptools build backend.
- `[project]` declares package name `magent`, version `0.1.0`, description,
  Python minimum version `>=3.9`, MIT license metadata, and discovery keywords.
- `[project.scripts]` maps the `magent` console command to `magent.cli:main`.
- `[tool.setuptools.packages.find]` selects `magent*` packages from the repository
  root.

Interactions:

- Package installation exposes `magent.cli.main` as the executable entry point.
- No third-party runtime dependencies are declared.

### 3.2 `spec.json`

This is the authoritative design specification for the repository.

Major sections:

- `role`, `purpose`, `organization`, and `version_date` establish system identity.
- `principles` defines four constructive-communication and evidence-discipline principle groups.
- `agent_role_and_authority` requires an assistive, non-authoritative system and
  preserves human approval authority.
- `research_and_planning` defines systematic research, source classification,
  multiple hypotheses, non-confirming evidence, and source-index fields.
- `evidence_mapping` requires separation of source, findings, interpretations,
  assumptions, recommendations, gaps, and uncertainty.
- `hypothesis_verification_workflow` defines the numbered seven-step process.
- `information_governance_and_technical_management` defines traceability,
  non-destructive updates, governance, and sensitive-task behavior.
- `output_and_verification_requirements` defines output scope and verification rules.
- `information_terms_for_generating_content` registers A–E operation mappings
  and marks F as unassigned.
- `decision_standard` defines the evidence/context/practical-outcome basis for
  decisions and uncertainty behavior.
- `intended_outcome` states the desired framework behavior.

Interactions:

- Python constants in `magent/principles.py` reproduce the four principle groups
  and information registry.
- Documentation files explain the requirements without adding new execution rules.
- CLI `--spec` parameters accept a specification path but are currently
  informational; they do not load or enforce `spec.json` at runtime.

### 3.3 `README.md`

Provides the primary repository overview and usage guide.

Core sections:

- System identity and specification summary.
- The five operational mechanisms.
- Installation and CLI examples.
- Workflow step sequence.
- Python API example.
- Design notes and documentation links.

Interactions:

- References public modules and CLI commands implemented under `magent/`.
- Links detailed files under `docs/`.
- The README is packaging metadata through `pyproject.toml`.

### 3.4 `CHANGELOG.md`

Records implementation milestones, corrections, terminology changes,
documentation additions, and known verification information.

It is an append-oriented human-maintained record rather than a runtime audit
trail. Runtime analytical adjustments belong in `AuditTrail`, not this file.

## 4. Python package file documentation

### 4.1 `magent/__init__.py`

This is the package export facade.

Core components:

- `__version__ = "0.1.0"` defines the package version.
- Imports authority, evidence, governance, model, principle, and workflow types.
- `__all__` explicitly exposes the supported public API.

Important design:

- Importing `magent` should provide a stable convenience API.
- Internal modules remain accessible to Python and CLI code.
- Public exports include terminology constants but do not execute workflows.

Interactions:

- `magent.cli` imports implementation modules directly.
- External callers import public types from `magent`.
- The package version is independent of the specification's version date.

### 4.2 `magent/models.py`

Defines hypothesis lifecycle data structures.

`utc_now()`

- Generates an ISO-8601 UTC timestamp with timezone information.
- Used for hypothesis creation and status updates.

`HypothesisStatus`

Defines string constants for:

- `defined`
- `researching`
- `indexed`
- `evaluated`
- `compared`
- `documented`
- `reviewing`
- `approved`
- `rejected`

`Hypothesis`

Dataclass fields:

- `id`, `name`, and `description` identify and explain the alternative.
- `boundaries`, `objective`, and `scope` preserve task constraints.
- `status` tracks workflow progress.
- `created_at` and `updated_at` provide timestamps.
- `tags` supports repository taxonomy.
- `metadata` allows additional supported data.

`touch()`

- Updates `updated_at` whenever workflow processing advances the hypothesis.

Interactions:

- Created and mutated by `HypothesisVerificationWorkflow`.
- Summarized by CLI status and comparison commands.
- No persistence layer is implemented; instances live in process memory.

### 4.3 `magent/authority.py`

Implements mechanism 1: preservation of human decision-making authority.

`utc_now()`

- Supplies UTC timestamps for conclusions and blocked actions.

`ConsequentialConclusion`

Dataclass fields:

- `id`: stable conclusion identifier.
- `hypothesis_id`: originating hypothesis.
- `content`: proposed conclusion text.
- `supported_by`: evidence or finding identifiers.
- `uncertainty`: documented limitations.
- `status`: defaults to `pending`.
- `approved_by`, `approved_at`: set only by human decision methods.
- `created_at`, `metadata`: creation and traceability data.

`to_dict()` creates a JSON-serializable representation.

`AuthorityGate`

Internal state:

- `_conclusions` maps conclusion IDs to conclusion objects.
- `_role` fixes the assistive/non-authoritative role statement.
- `_blocked_actions` retains records of blocked autonomous actions.

Core blocks:

- `propose_conclusion()` creates or replaces the entry for a conclusion ID with
  `status="pending"`; reusing an ID replaces the prior object in the gate's map.
- `approve_conclusion()` accepts only a pending conclusion and a human operator
  identifier.
- `reject_conclusion()` accepts only a pending conclusion.
- `withdraw_conclusion()` accepts only an approved conclusion and reverses its
  release status non-destructively.
- `get_conclusion()`, `list_conclusions()`, and `pending_conclusions()` expose
  state for review.
- `is_release_blocked()` returns `True` unless the conclusion is approved.
- `block_autonomous_action()` records an attempted or conceptual blocked action.

Safety behavior and limits:

- It cannot infer or validate operator identity cryptographically.
- Approval is a method-level business rule, not an authentication system.
- No external side effect or consequential release is performed or gated.
- Conclusion objects and status fields are mutable; direct caller mutation can
  bypass the status methods.

Interactions:

- `HypothesisVerificationWorkflow.present_for_human_review()` calls
  `propose_conclusion()`.
- CLI approval/rejection handlers call human decision methods.
- Workflow and audit code remain separate; authority decisions do not mutate
  evidence or governance automatically.

### 4.4 `magent/evidence.py`

Implements mechanism 4: separation of evidence, findings, interpretations,
assumptions, and recommendations.

`FindingType`

Defines exact finding categories:

- `source_material`
- `supported_finding`
- `interpretation`
- `assumption`
- `recommendation`

`SourceIndex`

Captures source metadata:

- `provenance`
- `methodology`
- `relevance`
- `timestamp`
- `limitations`

It serializes through `to_dict()`.

`EvidenceItem`

Represents one evidence record:

- Identifiers and hypothesis association.
- Source metadata.
- Raw content.
- Direct or indirect evidence type.
- Supporting or non-confirming stance.
- Verification flag and creation metadata.

`Finding`

Represents a labeled analytical output:

- Finding type.
- Content.
- Evidence references.
- Verification flag.
- Uncertainty text.
- Creation and optional metadata.

`EvidenceMap`

Maintains in-memory indexes:

- Evidence by evidence ID.
- Findings by finding ID.
- Evidence IDs by hypothesis.
- Finding IDs by hypothesis.
- Evidence gaps by hypothesis.

Core operations:

- `add_evidence()` and `add_finding()` register records.
- `get_*()` and `*_for_hypothesis()` perform lookups.
- `findings_by_type()` filters by category.
- `record_evidence_gap()` preserves missing information.
- `evidence_gaps()` and `unverified_findings()` expose uncertainty.
- `summary()` groups evidence/finding counts, gaps, and unverified IDs.

Interactions:

- Workflow step 3 constructs `SourceIndex` and `EvidenceItem` objects.
- Workflow step 4 counts supporting/non-confirming evidence.
- Workflow step 6 retrieves recorded evidence gaps.
- CLI `add-evidence` and `add-finding` create records directly in the map.
- Conclusions may reference evidence IDs but do not perform lookup validation.

### 4.5 `magent/governance.py`

Implements mechanism 5: auditability and traceability.

`AuditEntry`

Mutable dataclass fields:

- `entry_id`
- `action`
- `actor`
- `target`
- `detail`
- `timestamp`

`to_dict()` produces an export representation.

`VersionedRecord`

Stores prior versions in `_versions`-style list behavior:

- `key` identifies the record.
- `versions` contains timestamped, actor-attributed snapshots.
- `current_version` increments for each append.
- `add_version()` copies input data into a new version.
- `current()` returns the latest version.
- `history()` returns a shallow copy list of entries.

`AuditTrail`

Internal state:

- `_entries` retains append-only audit entries.
- `_records` retains versioned record objects.

Core operations:

- `append()` and `log()` add entries.
- `entries()` and filtered query methods expose entries.
- `export()` serializes entries.
- `version_record()` creates or updates a versioned record.
- `record_history()` retrieves prior versions.

Limitations:

- It is in-memory and process-local.
- It does not write to disk or an external audit database.
- It does not cryptographically sign or immutably seal entries.
- Audit entries and nested `detail` values can be changed through direct object
  access. "Append-only" describes the intended API use, not enforced immutability.

Interactions:

- Workflow methods append one entry for every major state transition.
- CLI audit/status commands expose entries and summaries.
- Authority actions do not automatically append authority entries; callers would
  need to integrate or extend the workflow/governance boundary.

### 4.6 `magent/principles.py`

Implements structured reviews for four principle groups and the information-term registry.

Timestamp helper:

- `utc_now()` provides UTC timestamps for review records.

`INFORMATION_OPERATION_ORDER`

- Stores the exact sequence:
  `Select`, `Apply`, `Configure`, `Structure`, `Generate`.

`INFORMATION_TERM_REGISTRY`

- Maps A–E to supplied operation terms and definitions.
- Maps F to `term=None` and explicitly states that no sixth term was supplied.
- No unsupported sixth term is created.

`ReviewSeverity`

Provides `info`, `warning`, and `error` string constants.

`PRINCIPLE_REQUIREMENTS`

Stores the specification-backed requirement statements for:

- `supportive_response_boundaries`
- `educational_feedback_and_corrective_action`
- `emotional_and_evidentiary_separation`
- `non_escalatory_reasoning`

`PRINCIPLE_ORDER` fixes their evaluation order. Tests compare this registry to
the `principles` object in `spec.json` to prevent silent drift.

`PRINCIPLE_ORDER`

Controls deterministic review iteration:

1. `supportive_response_boundaries`
2. `educational_feedback_and_corrective_action`
3. `emotional_and_evidentiary_separation`
4. `non_escalatory_reasoning`

Dataclasses:

- `ReviewFinding` records principle, requirement index, severity, message,
  suggestion, and optional evidence.
- `PrinciplesReview` records pass state, findings, timestamp, and compliance map.
- `add_finding()` appends a finding and marks its principle non-compliant.
- `mark_compliant()` marks a supplied principle compliant.
- `summary()` renders human-readable findings.

`PrinciplesChecker`

Core operations:

- `principle_requirements()` validates a principle name and returns a copy.
- `all_requirements()` returns a copy of every requirement list.
- `term_registry()` returns a copy of A–F registry data.
- `validate_operation_sequence()` requires exact Select-to-Generate order.
- `assess(compliance, notes)` constructs an explicit review. Missing principle
  entries are treated as non-compliant for that review, and no text inference
  occurs.
- `review(text, compliance=None, notes=None)` either records explicit caller
  compliance or marks every principle as unassessed.

Safety property:

- Text is never scanned with keywords or regular expressions.
- Principle judgment remains human or caller-driven.

Interactions:

- Exported by `magent/__init__.py`.
- CLI `review` calls `review(text)` and exits nonzero when unassessed.
- CLI `terms` prints `term_registry()`.
- Workflow stores an optional checker but does not currently use it internally
  to gate workflow steps.

### 4.7 `magent/workflow.py`

This module is the process orchestrator.

`utc_now()` supplies timestamps for verification records.

`WorkflowStep`

Defines stable integer identifiers for all seven steps.

`VerificationRecord`

Stores per-hypothesis:

- Hypothesis ID.
- Workflow step.
- Findings.
- Verification checks.
- Operational risks.
- Scope changes.
- Evidence gaps.
- Open questions.
- Creation timestamp.

`HypothesisVerificationWorkflow`

Constructor dependencies:

- `AuthorityGate`
- `EvidenceMap`
- `AuditTrail`
- Optional `PrinciplesChecker`

It owns in-memory dictionaries/lists for hypotheses, records, and completed steps.

Step 1: `define_alternative()`

- Creates `Hypothesis`.
- Stores it by ID.
- Marks step 1 complete.
- Appends `define_alternative` audit detail.

Step 2: `expand_and_classify_research()`

- Requires an existing hypothesis.
- Changes status to `researching`.
- Creates and returns `SourceIndex` objects from supplied source dictionaries.
- Does not pass a supplied timestamp into `SourceIndex`, store the returned
  indexes, or otherwise retain the sources; the dataclass default supplies the
  timestamp.
- Marks step 2 complete and appends audit detail.

Step 3: `index_evidence()`

- Requires an existing hypothesis.
- Converts item dictionaries to `EvidenceItem`.
- Registers evidence in `EvidenceMap`.
- Builds source metadata from the supplied item dictionary. If timestamp is
  omitted, this code path supplies an empty string rather than the dataclass
  timestamp default.
- Does not validate the evidence stance/type, uniqueness, evidence references,
  or source completeness.
- Marks step 3 complete and appends an evidence-count audit entry.

Step 4: `evaluate_alternatives()`

- Iterates every supplied hypothesis.
- Counts supporting/non-confirming evidence.
- Sets logical consistency, evidence alignment, and structural integrity to
  `"unchecked"` and counterarguments to an empty list; it does not perform
  these checks.
- Flags selection-bias risk as high when no non-confirming evidence exists.
- Stores a `VerificationRecord` and audit entry.

Step 5: `compare_in_parallel()`

- Applies shared criteria to every hypothesis.
- Builds evidence summaries and pending criterion scores.
- Leaves the ranking empty and does not score criteria or force a conclusion.
- Appends a workflow-level audit entry.

Step 6: `document_reasoning()`

- Requires an existing hypothesis.
- Retrieves evidence gaps.
- Stores decision, rationale, checks, risks, scope changes, gaps, and questions.
- Appends audit detail and marks step 6 complete.

Step 7: `present_for_human_review()`

- Changes hypothesis status to `reviewing`.
- Calls `AuthorityGate.propose_conclusion()`.
- Creates a pending conclusion with conclusion ID
  `conclusion-{hypothesis_id}`.
- Appends audit detail and marks step 7 complete.
- Never approves the conclusion.

Helper methods:

- `_require()` prevents unknown-hypothesis operations.
- `completed_steps()` returns sorted workflow IDs.
- `is_step_complete()` checks one step.
- `records_for_hypothesis()` filters verification records.

Interactions:

- Uses all four core support modules.
- State is process-local and not persisted.
- Audit entries document actions but do not constitute external durable audit storage.

### 4.8 `magent/cli.py`

Provides the `magent` command-line interface.

`build_parser()`

- Uses `argparse`.
- Defines subcommands and common `--spec` informational arguments.
- Registers constrained choice values for evidence stance, evidence type, and
  finding type.

`_framework()`

- Creates fresh in-memory instances of `AuthorityGate`, `EvidenceMap`,
  `AuditTrail`, `PrinciplesChecker`, and `HypothesisVerificationWorkflow`.

Command groups:

- `init` prints role and specification path.
- `define` executes workflow step 1.
- `add-evidence` creates a source/evidence pair and adds it to the evidence map.
- `add-finding` creates a labeled finding.
- `evaluate` executes step 4.
- `compare` executes step 5.
- `document` executes step 6.
- `present` executes step 7 and creates pending human review.
- `approve` calls the authority gate approval method.
- `reject` calls the authority gate rejection method.
- `review` creates a principles review.
- `terms` prints the A–F information registry.
- `audit` prints audit entries.
- `status` prints hypothesis status and evidence summary.

`main()`

- Parses arguments.
- Selects a handler from `COMMAND_HANDLERS`.
- Converts `KeyError` and `ValueError` into stderr errors with a nonzero exit.

CLI state limitation:

- `_framework()` creates new state for every CLI process.
- Therefore separate CLI invocations do not share hypotheses, evidence,
  conclusions, or audit entries. `approve` cannot approve a conclusion created
  by an earlier `present`; it receives an empty authority gate. `audit` and
  `status` likewise report only the fresh process's empty state.
- `expand_and_classify_research()`, `withdraw_conclusion()`, and
  `list_blocked_actions()` are not CLI subcommands.
- A persistent storage/service layer would be required for cross-process state;
  none is included.

## 5. Test file

### 5.1 `test_principles.py`

This unittest module validates principle and terminology behavior.

Test blocks:

- Principle order exactly matches the four supplied groups.
- The four principle groups and requirement text match `spec.json`.
- Key requirement statements are present in the checker.
- Unknown principles raise `KeyError`.
- Explicitly compliant reviews pass.
- One explicit non-compliant principle fails.
- Unspecified text compliance produces four unassessed findings.
- A–E operation order is exactly preserved.
- Reordered or altered sequences are rejected.
- A–F registry keys exist.
- A–E resolve to the supplied terms.
- F has no term and records the missing sixth category.

Scope limitation:

- It does not exercise the authority, evidence, workflow, governance, or CLI
  modules.
- It does not test in a persistent or multi-process environment.
- Principle checks validate the explicit-review mechanism and source alignment,
  not whether generated assistant responses actually comply.

## 6. Documentation files

### `docs/AGENT_REQUIREMENTS.md`

Translates `spec.json` into requirement IDs and acceptance criteria for role,
authority, principles, evidence, workflow, governance, interfaces, and exclusions.

### `docs/CAPABILITIES.md`

Describes implemented capabilities and maps them to public classes and methods.
It also records cross-cutting decision and dependency properties.

### `docs/SAFETY.md`

Documents safety mechanisms, supporting design choices, and excluded behavior.
It should be read with the authority and principles modules.

### `docs/SYSTEM_LOG.md`

Records control-space components, user-space commands, state flow, audit fields,
versioning behavior, human responsibilities, and verification boundaries.

### `docs/TECHNICAL_DOCUMENTATION.md`

This file. It provides file-by-file code and architecture documentation.

## 7. Generated and environment files

### `magent.egg-info/`

Setuptools-generated distribution metadata, not runtime application logic.
Files present in this repository snapshot:

- `PKG-INFO` — distribution metadata plus a copy of the package README captured
  when metadata was generated. It can become stale relative to `README.md`.
- `SOURCES.txt` — file manifest used by setuptools when building a source
  distribution.
- `dependency_links.txt` — generated dependency-link metadata; it is empty in
  this snapshot.
- `entry_points.txt` — generated console-script declaration for
  `magent = magent.cli:main`.
- `top_level.txt` — generated list of top-level import packages (`magent`).

Other environment artifacts such as `.venv/` or `__pycache__/` may be generated
locally, but they are not source files in the listed repository snapshot.

## 8. End-to-end execution flows

### 8.1 In-process Python hypothesis flow

```text
define_alternative()
  -> create Hypothesis
  -> append audit entry
  -> mark step 1 complete

index_evidence()
  -> create EvidenceItem
  -> add evidence to EvidenceMap

evaluate
  -> count evidence stances
  -> calculate selection-bias indicator
  -> append audit entry

compare
  -> summarize evidence per hypothesis
  -> leave ranking/conclusion open

document
  -> store verification record
  -> capture evidence gaps

present
  -> create pending ConsequentialConclusion
  -> never set approved status

approve or reject
  -> explicit human operator updates status
```

The steps above describe an in-process Python workflow with shared objects, not
a stateful sequence of CLI invocations. Each CLI command creates a new framework
instance, so commands in the diagram cannot exchange state across process
boundaries.

### 8.2 Principles review flow

```text
PrinciplesChecker.review(text)
  -> if compliance mapping supplied: assess explicit values
  -> otherwise: mark all principles unassessed
  -> return PrinciplesReview
```

No keyword, regex, or model inference is used.

### 8.3 A–F terminology flow

```text
Spec A–E entries
  -> INFORMATION_OPERATION_ORDER
  -> INFORMATION_TERM_REGISTRY
  -> PrinciplesChecker.term_registry()
  -> CLI `magent terms` or web `GET /principles/requirements`
```

F remains unassigned.

### 8.4 Web task-submission and feedback flow

```text
POST /tasks/define
  -> create Hypothesis (step 1)
  -> append audit entry
  -> return JSON (201)

POST /tasks/<id>/evidence
  -> create EvidenceItem (step 3)
  -> add to EvidenceMap
  -> return JSON (201)

POST /tasks/<id>/present
  -> create pending ConsequentialConclusion (step 7)
  -> never set approved status
  -> return JSON (202)

POST /conclusions/<id>/approve
  Body: { "operator": "alice" }
  -> AuthorityGate.approve_conclusion()
  -> status = approved, approved_by = "alice"
  -> return JSON (200)

GET /tasks/<id>/status
  -> return Hypothesis status + EvidenceMap summary (200)

GET /audit
  -> return AuditTrail.export() (200)
```

The web app follows the same stateless model as the CLI: each request builds a
fresh in-memory framework instance, so state does not persist across requests.


## 9. State and persistence model

The framework uses in-memory Python objects:

- Workflows own hypothesis and record dictionaries.
- Evidence maps own evidence/finding dictionaries.
- Authority gates own conclusion dictionaries.
- Audit trails own entries and version records.

Process boundaries do not persist state. A restart clears all data, and separate
CLI invocations do not share workflow state. Durable storage would require a
repository/database adapter and must preserve existing audit and authority rules.

## 10. Verification and known gaps

Verification recorded in `CHANGELOG.md` (not a claim that every subsystem has
been tested):

- 10 principles and terminology unittest cases pass after the requirements expansion.
- The `magent terms` CLI command prints A–F registry data.
- The package API exports the terminology constants and checker.

Not covered by the current implementation:

- Cross-process persistence.
- Cryptographic audit sealing.
- Authentication or authorization for operator identity.
- Validation that conclusion-supported IDs exist in evidence.
- Automated runtime loading/enforcement of `spec.json`.
- Full test coverage for CLI, authority, evidence, workflow, and governance.

The test module contains focused principles/terminology tests only. The project
does not currently test the CLI's fresh-state limitation, persistence, full
workflow behavior, operator authentication, or audit immutability.

### 4.9 `magent/web.py` — Web application (optional Flask dependency)

**Purpose:** Lightweight HTTP interface over the same verification framework,
exposing task submission, workflow operations, and human feedback through REST
endpoints. Requires `pip install magent[web]` (Flask >= 3.0).

**Application factory:** `create_app()` builds a Flask app. Each request
constructs a fresh in-memory `HypothesisVerificationWorkflow` (matching the
CLI's stateless model); state does not persist across requests.

**Dependency injection helper:** `_framework()` constructs
`AuthorityGate`, `EvidenceMap`, `AuditTrail`, `PrinciplesChecker`, and
`HypothesisVerificationWorkflow`, then returns the workflow.

**Endpoint reference:**

| Method | Path | Purpose | Workflow step |
|--------|------|---------|---------------|
| POST | `/tasks/define` | Submit a new hypothesis alternative | Step 1 |
| POST | `/tasks/<id>/evidence` | Index evidence for a hypothesis | Step 3 |
| POST | `/tasks/<id>/findings` | Add a labeled finding separated from source material | Evidence mapping |
| POST | `/tasks/<id>/evaluate` | Run step 4 (evaluate alternatives) | Step 4 |
| POST | `/tasks/compare` | Run step 5 (compare hypotheses in parallel) | Step 5 |
| POST | `/tasks/<id>/document` | Run step 6 (document reasoning) | Step 6 |
| POST | `/tasks/<id>/present` | Run step 7 (present conclusion for human review) | Step 7 |
| POST | `/conclusions/<id>/approve` | Human operator approves a pending conclusion | Authority |
| POST | `/conclusions/<id>/reject` | Human operator rejects a pending conclusion | Authority |
| POST | `/conclusions/<id>/withdraw` | Human operator withdraws an approved conclusion | Authority |
| GET | `/tasks/<id>/status` | Query workflow status and evidence summary | Query |
| GET | `/conclusions/<id>` | Query a conclusion's current state | Query |
| GET | `/audit` | Export the audit trail (read-only) | Query |
| GET | `/principles/requirements` | Return verbatim principle requirement statements | Query |
| POST | `/principles/review` | Review output text against constructive-communication principles | Query |

**Request/response:** All endpoints accept and return JSON. Missing required
fields return HTTP 400. Invalid state transitions (e.g., approving a non-
pending conclusion) return HTTP 409. Unknown resources return HTTP 404.
Successful creates return HTTP 201; successful presents return HTTP 202 (the
conclusion is pending, not released); successful queries return HTTP 200.

**Human feedback boundary:** Approve/reject/withdraw endpoints require an
`operator` field in the request body. The web app does not authenticate the
operator; it records the supplied identifier in the audit trail and
conclusion metadata. Final release authority remains with the human operator
and is not autonomously exercised by the web app.

**Console script:** `magent-web = "magent.web:create_app"` runs the Flask
development server on `127.0.0.1:5000` when invoked directly.

**Stateless model:** Each request builds a fresh framework instance. A
conclusion created by one request is unavailable to a later approve request
unless caller-owned objects are shared in the same process via the Python API.

## 10. State and persistence model

The framework uses in-memory Python objects:

- Workflows own hypothesis and record dictionaries.
- Evidence maps own evidence/finding dictionaries.
- Authority gates own conclusion dictionaries.
- Audit trails own entries and version records.

Process boundaries do not persist state. A restart clears all data, and separate
CLI invocations or web requests do not share workflow state. Durable storage
would require a repository/database adapter and must preserve existing audit
and authority rules.

## 11. Verification and known gaps

Verification recorded in `CHANGELOG.md` (not a claim that every subsystem has
been tested):

- Principles and terminology unittest cases pass after the requirements expansion.
- The package API exports the terminology constants, checker, and (when Flask
  is installed) `create_app`.

Not covered by the current implementation:

- Cross-process persistence.
- Cryptographic audit sealing.
- Authentication or authorization for operator identity.
- Validation that conclusion-supported IDs exist in evidence.
- Automated runtime loading/enforcement of `spec.json`.
- Full test coverage for CLI, authority, evidence, workflow, governance, and web app.
- Local model download, training, or inference integration.

The test module contains focused principles/terminology tests only. The project
does not currently test the CLI's fresh-state limitation, persistence, full
workflow behavior, operator authentication, audit immutability, or web app
endpoints.
