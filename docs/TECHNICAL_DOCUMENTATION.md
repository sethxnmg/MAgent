# MAgent Technical Documentation

## 1. System purpose

MAgent is a Python 3.9+ framework for evaluating competing hypotheses and
team-dynamic effects. The analysis framework and SQLite task store use the
standard library; the optional web interface uses Flask and Waitress. The
system combines a 7-step verification workflow, human-controlled consequential
decisions, evidence/assumption separation, constructive-principles review, a
registered information-term sequence, and a separate persistent task workflow.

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
- `TaskStore` persists task submissions, decisions, feedback, and events in
  SQLite; the CLI task commands and web app share this store.
- The task store is separate from the process-local hypothesis workflow and
  its mutable in-memory `AuditTrail`.

## 3. Repository file inventory

### 3.1 `pyproject.toml`

Defines package build and installation behavior.

Core sections:

- `[build-system]` selects `setuptools>=61.0` and the setuptools build backend.
- `[project]` declares package name `magent`, version `0.1.0`, description,
  Python minimum version `>=3.9`, MIT license metadata, and discovery keywords.
- `[project.scripts]` maps the `magent` console command to `magent.cli:main`.
- `[project.scripts]` also maps `magent-web` to `magent.web:main`.
- `[project.optional-dependencies]` defines Flask and Waitress under the `web`
  extra.
- `[tool.setuptools.packages.find]` selects `magent*` packages from the repository
  root.
- `[tool.setuptools.package-data]` includes HTML templates in installed wheels.

Interactions:

- Package installation exposes `magent.cli.main` as the executable entry point.
- Core runtime has no third-party dependencies. The optional web extra installs
  Flask and Waitress.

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
- `task submit|list|show|approve|stop|reject|complete|feedback` operates on
  the persistent SQLite task store and does not call `_framework()`.

`main()`

- Parses arguments.
- Selects an analysis handler from `COMMAND_HANDLERS` or a task handler from
  `TASK_COMMAND_HANDLERS`.
- Converts `KeyError` and `ValueError` into stderr errors with a nonzero exit.

CLI state limitation:

- `_framework()` creates new state for every analysis CLI process.
- Separate analysis invocations do not share hypotheses, evidence, conclusions,
  or audit entries. The separate `task` command group persists its records in
  SQLite across invocations.
- `expand_and_classify_research()`, `withdraw_conclusion()`, and
  `list_blocked_actions()` are not CLI subcommands.
- A persistent storage/service layer is not included for the hypothesis-analysis
  workflow; SQLite is used only for the task-request interface.

## 5. Test files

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

### 5.2 `test_tasks.py`

Exercises the SQLite store and task CLI using temporary files. It checks initial
pending state, persistence across store instances, valid and invalid state
transitions, stopped-task reapproval, attributed feedback/events, validation,
missing IDs, and a submit-then-approve CLI sequence.

### 5.3 `test_task_web.py`

Exercises the Flask test client against a temporary SQLite database. It covers
task creation, feedback, authenticated approval, persistence across app
instances, refusal when approval is not configured, and CSRF rejection for
browser forms.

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

### `Dockerfile`, `compose.yaml`, `.dockerignore`, and `.gitignore`

The Dockerfile builds the optional web runtime, creates a non-root application
user, and exposes port 8000 with a `/healthz` probe. Compose runs one app
container, requires an approval token, persists `/data` in a named volume, binds
to host loopback, and applies container hardening settings. The ignore files
exclude local environments, secrets, SQLite data, caches, Git metadata, and
build outputs from their respective contexts.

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

Other environment artifacts such as `.venv/`, `__pycache__/`, and the local
SQLite database may be generated locally, but are runtime data rather than
source files.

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
  -> CLI `magent terms`
```

F remains unassigned.

## 8.4 Persistent task-submission and feedback flow

```text
CLI: magent task submit         HTML: POST /tasks         JSON: POST /api/tasks
               \                    |                         /
                +-------------------+-------------------------+
                                    |
                                    v
                         TaskStore.submit()
                                    |
                    SQLite task_requests + submitted event
                                    |
             pending_approval --human approve--> approved
                    |                                |
                    +--stop/reject                   +--stop/complete
                    |
                  stopped --fresh human approval--> approved
                                    |
                    feedback and decisions append events
```

The task CLI and web app share the same configured database. The legacy
hypothesis-analysis workflow remains separate and in-memory. Approval changes
recorded task state only; no task executor is connected.

## 9. File-by-file task and runtime additions

### 9.1 `magent/tasks.py`

Provides the standard-library SQLite persistence layer.

- Status constants and `_ALLOWED_TRANSITIONS` define the finite state machine.
- `TaskStoreError` reports invalid request fields, statuses, and transitions;
  `TaskNotFoundError` distinguishes missing task IDs.
- `TaskFeedback`, `TaskEvent`, and `TaskRequest` are dataclasses with JSON-ready
  `to_dict()` methods. A task response includes its feedback and event history.
- `default_database_path()` reads `MAGENT_DB_PATH`; otherwise it selects
  `~/.magent/tasks.sqlite3`.
- `TaskStore.__init__()` creates the database parent directory and initializes
  the `task_requests`, `task_feedback`, and `task_events` tables and indexes.
  SQLite foreign keys and a bounded busy timeout are enabled on each connection.
- `_required_text()` validates required text and field-specific maximum lengths.
- `submit()` creates a `pending_approval` record and `submitted` event.
- `transition()` uses an immediate transaction to validate the old status,
  update the request, and append the event atomically. Stopped requests must be
  explicitly reapproved; rejected and completed requests are terminal.
- `add_feedback()` verifies the task exists, inserts the feedback, and appends
  a related event in one transaction.
- `get()` and `list()` retrieve task state and its associated history.

The event and feedback tables are append-only through this API, not protected
against direct database edits. SQLite durability is not cryptographic audit
integrity or a user-identity system.

### 9.2 `magent/cli.py` task command group

The existing hypothesis-analysis command handlers remain in-memory. The `task`
subparser is a separate persistent interface:

- `submit` requires `--title`, `--request`, `--requester`, `--objective`, and
  `--scope`.
- `list` accepts optional `--status` and bounded `--limit`.
- `show <task_id>` returns task details, feedback, and history.
- `approve`, `stop`, `reject`, and `complete` require `--operator` and accept
  an optional `--reason`.
- `feedback <task_id>` requires `--author` and `--message`.
- All subcommands accept `--db`; absent that option they use the shared default
  database path.

Handlers use `TaskStore` and emit JSON to standard output. Validation errors
are written to standard error and return a nonzero exit status.

### 9.3 `magent/web.py`

`create_app(database_path=None, approval_token=None)` creates a Flask app and
injects a shared `TaskStore` into `app.extensions`. It does not create an app
or database at module import time.

- Configuration reads `MAGENT_APPROVAL_TOKEN`, `MAGENT_SESSION_SECRET`,
  `MAGENT_HOST`, `MAGENT_PORT`, and `MAGENT_DB_PATH`; the default host is
  `127.0.0.1` and the default port is `8000`.
- Browser POST forms require a session-bound CSRF token. JSON endpoints use the
  `/api/` prefix and require JSON request bodies.
- Human decision routes require HTTP Basic authentication with the configured
  shared token; the username is recorded as the operator label. With no token,
  these routes return `503`. This does not provide per-user accounts.
- HTML routes provide the task list, request detail, feedback, and human control
  forms. JSON routes list, submit, retrieve, add feedback, and transition tasks.
- `TaskNotFoundError` maps to HTTP 404. Invalid transition requests map to 409;
  malformed submissions and feedback map to 400.
- `main()` serves the app through Waitress, not Flask's development server.
  `magent-web` is the package entry point.

### 9.4 `magent/templates/index.html` and `task_detail.html`

`index.html` displays recent tasks and the submission form. `task_detail.html`
shows request scope, status, last action, feedback, and event history, with
status-appropriate GO/STOP/reject/complete controls. All browser POST forms
include CSRF tokens. Approval buttons are disabled when no token is configured.
Jinja autoescaping is retained for user-submitted text; no JavaScript or external
assets are required.

### 9.5 `test_tasks.py` and `test_task_web.py`

`test_tasks.py` uses temporary SQLite files to cover initial pending status,
reopen/persistence behavior, transactionally recorded transitions, required
reapproval, feedback history, invalid input, missing IDs, and CLI submit/approve
across invocations.

`test_task_web.py` uses Flask's test client and temporary files to cover JSON
submission, feedback, authenticated approval, persistence across app instances,
refusal without a configured token, and CSRF rejection for browser forms.

### 9.6 `Dockerfile`, `compose.yaml`, `.dockerignore`, and `.gitignore`

- `Dockerfile` builds a Python 3.12 slim image, installs the optional web extra,
  runs as UID/GID 10001, uses a read-only root filesystem-compatible layout,
  and serves on container port 8000. Health checks call `/healthz`.
- `compose.yaml` starts one app container, requires `MAGENT_APPROVAL_TOKEN`,
  mounts the named `magent_data` volume at `/data`, and binds host port 8000 to
  `127.0.0.1` only. It drops Linux capabilities and enables
  `no-new-privileges`.
- `.dockerignore` excludes Git metadata, virtual environments, caches, database
  files, and build outputs from the container build context.
- `.gitignore` excludes local environments, secrets, generated bytecode,
  SQLite files, and package build artifacts from version control.

The named volume survives `docker compose down`; `docker compose down -v`
removes it and its stored task database.

## 10. State, dependencies, and boundaries

- The hypothesis-analysis framework and its `AuditTrail` are in-memory and
  process-local. Separate analysis CLI invocations do not share hypotheses or
  conclusions.
- Task records, decisions, feedback, and task events persist in SQLite across
  CLI invocations and web requests. The CLI and web interface use the same
  database when configured with the same path.
- The core and task store use the Python standard library. The web extra adds
  Flask and Waitress. Setuptools is required to build/install the package.
- The HTTP approval token is shared-secret authentication. The CLI accepts an
  operator label without authenticating it. Neither interface has per-user
  roles, and the database is not tamper-proof.
- No model is downloaded and no training is performed. Device selection and
  training remain deferred until the model purpose, hardware constraints, and
  an approved dataset are established.

## 11. Verification status and known gaps

Focused tests cover the task store, CLI persistence, web routes, browser CSRF,
and web decision-token behavior, in addition to the existing principles tests.
Exact test results are recorded in `CHANGELOG.md` after execution.

Not implemented: task execution, remote deployment identity management/TLS,
cryptographic audit sealing, cross-process persistence for the separate
hypothesis-analysis workflow, or automated enforcement of the AI behavioral
requirements.