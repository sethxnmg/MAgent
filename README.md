# MAgent — Axiom Hive Team Dynamic Management Assistant

Assistive and non-authoritative analysis and verification framework.
Preserves human authority over consequential conclusions, approvals, and
actions while maintaining evidence discipline and constructive communication.

## Specification

The framework implements `spec.json` (Axiom Hive Team Dynamic Management
Assistant, version date December 4, 2026), organized around five operational
mechanisms:

1. **Preservation of Human Decision-Making Authority** (`agent_role_and_authority`)
   — The specification requires an assistive, non-authoritative tool and
   human approval. `AuthorityGate` models pending/approved statuses but does
   not authenticate operators or gate an external release operation.

2. **Conflict Reduction and Constructive Communication** (`principles`)
   — Four principle groups cover supportive boundaries, educational feedback,
   emotional/evidentiary separation, and non-escalatory reasoning.
   `PrinciplesChecker` exposes their requirements and records explicit caller
   assessments; it does not inspect generated text or enforce the behaviors.

3. **Mitigation of Cognitive and Selection Bias** (`research_and_planning`,
   `hypothesis_verification_workflow`) — Supports recording non-confirming
   evidence and comparing multiple hypotheses. Evaluation is limited to stance
   counts and a selection-bias heuristic; comparison scores remain pending.

4. **Separation of Verified Evidence from Assumptions** (`evidence_mapping`,
   `output_and_verification_requirements`) — Explicitly labels and separates
   source material, supported findings, interpretations, unverified
   assumptions, and recommendations; treats emotions as valid experiences but
   not as proof of a factual claim; documents evidence gaps and preserves
   uncertainty. Implemented by `EvidenceMap`, `SourceIndex`, `EvidenceItem`,
   `Finding`.

5. **Auditability and Traceability** (`information_governance_and_technical_management`,
   `source_index_fields`) — Provides source metadata and in-memory audit/version
   records. The API does not enforce immutability, persistence, or complete
   recording of every operation.

## Installation

```bash
pip install .
```

The persistent task web app uses the optional Flask and Waitress dependencies:

```bash
pip install ".[web]"
```

## CLI usage

The hypothesis-analysis commands below are not a persistent multi-command
session. Each invocation starts with empty in-memory analysis state, so those
commands cannot share hypotheses or conclusions. The separate `magent task`
command group is SQLite-backed and persists task requests, decisions, feedback,
and event history between invocations.

```bash
magent init
magent define H1 "Hypothesis one" "description" "boundaries" "objective" "scope" --tag team-dynamics
magent add-evidence H1 E1 "supporting content" --stance supporting --provenance repo --methodology review --relevance high
magent add-finding H1 F1 supported_finding "finding text" --evidence-ref E1 --verified
magent evaluate H1 H2
magent compare H1 H2
magent document H1 "decision" "rationale" --risk "risk text" --open-question "question"
magent present H1 "conclusion text" --supported-by F1 --uncertainty "gap note"
magent approve conclusion-H1 operator-name
magent review "text to be assessed by a human against the principles"
magent audit [target]
magent status H1
```

### Persistent task requests and feedback

Every request starts as `pending_approval`. GO, STOP, reject, and completion
decisions are recorded with an operator name and optional reason. A stopped
task cannot be completed directly; it must receive a fresh explicit approval.
Approval records authorization only: this release contains no task executor.

```powershell
magent task submit --title "Review sources" --request "Compare these sources" --requester "educator" --objective "Prepare a source review" --scope "No external actions"
magent task list
magent task show <task-id>
magent task approve <task-id> --operator "reviewer" --reason "Reviewed request"
magent task stop <task-id> --operator "reviewer" --reason "Pause for clarification"
magent task feedback <task-id> --author "educator" --message "Please include limitations"
```

`magent task reject` and `magent task complete` use the same
`--operator`/`--reason` pattern. The default database is
`~/.magent/tasks.sqlite3`; set `MAGENT_DB_PATH` or supply `--db` to choose another
SQLite file. `magent task list --status pending_approval` filters by status.
CLI operator names are descriptive input, not authenticated identities; run the
CLI only as a trusted local user.

### Web app

Set a private approval token before launching the optional web server. The
server binds to loopback by default:

```powershell
$env:MAGENT_APPROVAL_TOKEN = "replace-with-a-long-random-secret"
magent-web
```

Open `http://127.0.0.1:8000`. The UI supports submissions, task details,
feedback, and human decisions. Decision controls require HTTP Basic
authentication: use the operator's name as the username and the configured
approval token as the password. Without a token, GO/STOP/reject/complete
controls are disabled and their endpoints return `503`.

The JSON API provides `GET /api/tasks`, `POST /api/tasks`,
`GET /api/tasks/<id>`, `POST /api/tasks/<id>/feedback`, and
`POST /api/tasks/<id>/{approve,stop,reject,complete}`. Submission JSON fields
are `title`, `request_text`, `requester`, `objective`, and `scope`; feedback
fields are `author` and `message`. Decision requests require JSON and Basic
authentication. Browser forms use CSRF tokens.

The web app stores requests in the same SQLite database as the CLI task
commands. The HTTP operator token is shared-token authentication, not
per-user account management. Keep the listener local; a remote deployment
needs TLS, authenticated user management, and operational review before use.

### Single-container runtime

Docker Compose runs one application container with a named volume for SQLite.
The host port is bound to `127.0.0.1` only. In PowerShell:

```powershell
$env:MAGENT_APPROVAL_TOKEN = "replace-with-a-long-random-secret"
docker compose up --build -d
docker compose ps
docker compose logs -f magent
```

The named `magent_data` volume survives `docker compose down`; avoid
`docker compose down -v` unless you intend to delete the persisted task database.
The container uses a non-root user, read-only root filesystem, dropped Linux
capabilities, and `no-new-privileges`. Set `MAGENT_APPROVAL_TOKEN` before
starting Compose because Compose requires it.

`magent review` accepts no compliance mapping; it reports the principles as
unassessed and exits with status 1. It does not detect violations in the text.

### Workflow steps and CLI limits

1. `define` — Define alternatives
2. Research expansion and source classification — available through the Python
   `expand_and_classify_research()` method; no CLI command currently exposes it
3. Index evidence — `add-evidence` is available in CLI, but each invocation is
   independent; use `index_evidence()` in the Python API for a shared workflow
4. `evaluate` — Evaluate alternatives
5. `compare` — Compare in parallel
6. `document` — Document reasoning
7. `present` — Present for human review

Approval, rejection, and withdrawal are human decisions after presentation. The
Python API supports them with shared in-memory state; separate CLI invocations
cannot share the pending conclusion.

## Python API

```python
from magent import (
    AuthorityGate, EvidenceMap, AuditTrail, PrinciplesChecker,
    HypothesisVerificationWorkflow, SourceIndex, EvidenceItem, Finding,
)

authority = AuthorityGate()
evidence = EvidenceMap()
governance = AuditTrail()
principles = PrinciplesChecker()
wf = HypothesisVerificationWorkflow(authority, evidence, governance, principles)

hyp = wf.define_alternative("H1", "Name", "desc", "bounds", "obj", "scope")
wf.index_evidence("H1", [{
    "id": "E1", "content": "...", "stance": "non_confirming",
    "source": {"provenance": "...", "methodology": "...", "relevance": "...", "limitations": "..."},
}])
conclusion = wf.present_for_human_review("H1", "conclusion text", supported_by=["E1"])
# conclusion.status == "pending" until a human operator calls:
authority.approve_conclusion("conclusion-H1", "operator")
```

## Design notes

* The hypothesis-analysis framework and SQLite task store use the Python
  standard library. The web app is optional and uses Flask/Waitress.
* Audit and version records are held in memory. Appends preserve earlier list
  entries through the provided API, but the records are mutable and are not
  durable or tamper-proof.
* Consequential conclusions are proposed as pending; `AuthorityGate` models
  approval status but does not authenticate operators or gate an external
  release operation.
* `PrinciplesChecker.review` does not screen text automatically. It records
  caller-supplied compliance or marks principles unassessed when no compliance
  mapping is provided.
* Task event and feedback rows persist in SQLite and are append-only through the
  store API, but the database is not tamper-proof and administrators can modify
  it directly. The task workflow is separate from the legacy hypothesis-analysis
  workflow.

## Documentation

- [Capabilities](docs/CAPABILITIES.md)
- [Safety measures](docs/SAFETY.md)
- [System log](docs/SYSTEM_LOG.md)
- [Agent requirements](docs/AGENT_REQUIREMENTS.md)
- [Technical documentation](docs/TECHNICAL_DOCUMENTATION.md)
- [Changelog](CHANGELOG.md)
