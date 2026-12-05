# MAgent — Axiom Hive Team Dynamic Management Assistant

MAgent is an assistive, non-authoritative framework for reviewing team-dynamic
questions and task requests. It supports respectful, educational feedback;
considers practical outcomes and ethical effects rather than relying on stated
intent alone; treats emotions as valid experiences rather than proof of a
factual claim; and keeps source material, findings, interpretations,
assumptions, and recommendations distinct.

The system does not impersonate commanders, make consequential decisions, or
execute approved tasks. Human users retain authority over task and conclusion
decisions. If evidence is insufficient, record the gap and preserve uncertainty
instead of forcing a conclusion.

## Install

Core package:

```powershell
python -m pip install .
```

Optional web app:

```powershell
python -m pip install ".[web]"
```

The core uses Python's standard library and SQLite. The optional web extra
installs Flask and Waitress. The default database is
`~/.magent/tasks.sqlite3`; use `--db` or `MAGENT_DB_PATH` to select another
database.

## Accounts and roles

The CLI and web app use local SQLite accounts with PBKDF2-HMAC-SHA256 password
hashes. The roles are `admin`, `requester`, and `reviewer`. Requesters can
access their own task and hypothesis records; reviewers and administrators
can access all records. Only reviewers and administrators can attest evidence,
mark findings verified, or decide conclusions and task requests.

Create the first administrator once:

```powershell
magent user bootstrap-admin --username admin
```

The CLI prompts for a password and confirmation. An administrator can create
accounts and list account metadata:

```powershell
magent user create --username admin --new-username educator --role requester
magent user create --username admin --new-username reviewer --role reviewer
magent user list --username admin
```

Authenticated commands prompt for the account password on each invocation.
Never pass passwords as command-line arguments.

## Persistent hypothesis workflow

The `workflow` command family stores hypotheses, research queries and source
metadata, evidence, attestations, findings, workflow steps, conclusion versions,
human decisions, and audit events in the same versioned SQLite database as task
requests.

### 1. Define a hypothesis

```powershell
magent workflow define --username educator H1 "Alternative one" `
  "Describe the alternative" "State boundaries" "Compare evidence" `
  "No external actions"
```

### 2. Record research and source information

Queries are recorded, not executed: MAgent does not crawl repositories or the
internet. Each source record requires provenance, methodology, relevance, and
limitations. If no source timestamp is supplied, the record time is stored.

```powershell
magent workflow research --username educator H1 `
  --query "supporting evidence" --query "non-confirming evidence" `
  --source-json '{"provenance":"source register","methodology":"document review","relevance":"directly related","limitations":"coverage may be incomplete"}'
```

### 3. Index evidence and request a reviewer attestation

The first evidence submission completes step 3; more evidence may be added
until evaluation begins. Provide both supporting and non-confirming evidence
when available.

```powershell
magent workflow evidence --username educator H1 E1 "Source text or summary" `
  --stance supporting --type direct --provenance "source A" `
  --methodology "document review" --relevance "directly related" `
  --limitations "Partial coverage"

magent workflow evidence --username educator H1 E2 "Counterevidence" `
  --stance non_confirming --type indirect --provenance "source B" `
  --methodology "cross-check" --relevance "relevant alternative" `
  --limitations "Indirect evidence"

magent workflow attest --username reviewer E1 --note "Source and hash checked"
magent workflow attest --username reviewer E2 --note "Source and hash checked"
```

Evidence is not marked verified by its submitter. Attestations are bound to
the evidence content hash.

### 4–6. Evaluate, compare, and document

```powershell
magent workflow step --username educator H1 4 `
  --details-json '{"criteria":["source reliability","scope fit"]}'

magent workflow step --username educator H1 5 `
  --details-json '{"hypothesis_ids":["H1"],"criteria":["source reliability","scope fit"]}'

magent workflow step --username educator H1 6 `
  --details-json '{"reasoning":"Evidence remains mixed; preserve uncertainty."}'
```

Comparison criteria must match the evaluation criteria for every listed
hypothesis. Step details are recorded as supplied; the application does not
independently determine factual accuracy or score the alternatives.

### 7. Propose and decide a conclusion

```powershell
magent workflow conclusion create --username educator H1 C1 `
  --content "The evidence is not sufficient to resolve the alternatives." `
  --supported-by E1 --supported-by E2 `
  --uncertainty "Further source review may change this assessment."

magent workflow conclusion show --username reviewer C1
```

The `show` result includes the current version and content hash. A reviewer
must submit both when deciding; a stale version, mismatched hash, changed
content, or changed evidence binding is rejected:

```powershell
magent workflow conclusion decide --username reviewer C1 approve `
  --version 1 --content-hash "<hash-from-show>" --reason "Reviewed version 1"
```

Use `reject` for a pending conclusion or `withdraw` for an approved one. New
versions can be added only while a conclusion is pending:

```powershell
magent workflow conclusion version --username educator C1 `
  --content "Revised wording" --supported-by E1 `
  --uncertainty "Counterevidence remains."
```

`magent workflow list` and `magent workflow show <hypothesis-id>` display
authorized records. All these commands prompt for a password.

## Persistent task requests

Task submissions begin in `pending_approval`. Task approval is separate from
conclusion approval and only records a human decision; there is no task
executor.

```powershell
magent task submit --username educator --title "Review sources" `
  --request "Compare these sources" --objective "Prepare a source review" `
  --scope "No external actions"
magent task list --username educator
magent task show --username educator <task-id>
magent task feedback --username educator <task-id> --message "Include limitations"
magent task approve --username reviewer <task-id> --reason "Reviewed request"
magent task stop --username reviewer <task-id> --reason "Pause for clarification"
magent task reject --username reviewer <task-id> --reason "Outside scope"
magent task complete --username reviewer <task-id> --reason "Review finished"
```

Valid transitions are `pending_approval -> approved|stopped|rejected`,
`approved -> stopped|completed`, and `stopped -> approved|rejected`. A stopped
task requires fresh approval to proceed. Task state changes are written to
`human_decisions` and the audit chain in the same transaction.

## Web app

Bootstrap an administrator as above, then launch:

```powershell
magent-web
```

The local server defaults to `127.0.0.1:8000`. Sign in with an account created
in the shared SQLite database. Task routes require a session, and requesters see
only their own records; reviewers and administrators can review all records.
All state-changing requests require session-bound CSRF protection. Browser
forms include the token; JSON clients obtain one from `GET /api/csrf` and send
it in the `X-CSRF-Token` header. The web app does not expose hypothesis
workflow routes.

For a public deployment, configure `MAGENT_PUBLIC_MODE=1`,
`MAGENT_SESSION_SECRET`, and `MAGENT_TRUSTED_PROXY_CIDRS`. Requests are accepted
only when they come through a configured trusted proxy and carry
`X-Forwarded-Proto: https`. Do not trust forwarding headers from arbitrary
clients. Public deployment still requires a separately secured TLS-terminating
proxy and operational review.

The web app provides task HTML pages and JSON task endpoints. It does not yet
provide a browser interface for the hypothesis workflow.

## Single-container runtime

The Compose service binds to host loopback, uses a named SQLite volume, runs as
a non-root user, uses a read-only root filesystem, drops Linux capabilities,
and enables `no-new-privileges`. Set the initial bootstrap values before
starting:

```powershell
$env:MAGENT_ADMIN_USER = "admin"
$env:MAGENT_ADMIN_PASSWORD = "<secret-from-a-secure-source>"
$env:MAGENT_SESSION_SECRET = "<long-random-session-secret>"
docker compose up --build -d
docker compose ps
docker compose logs -f magent
```

The first startup creates the administrator if the database has no users.
Later starts do not replace accounts. Protect these environment values and the
Docker host. The named `magent_data` volume survives `docker compose down`;
`docker compose down -v` deletes it and the database.

## Legacy in-memory analysis commands

The original top-level commands (`define`, `add-evidence`, `evaluate`,
`compare`, `document`, `present`, `approve`, `reject`, and `status`) remain
process-local compatibility interfaces. Each command starts with empty
analysis state. Use `magent workflow` for authenticated, persistent analysis.
`magent review` records explicit/caller-supplied principle assessments; it does
not automatically detect violations in text. `magent terms` displays the
registered A–F terminology; F remains unassigned.

## Audit and limits

`magent audit-verify` verifies the persistent SQLite hash chain. It detects
changed, missing, or reordered events but cannot stop a database owner from
rewriting data and recomputing the chain. Export checkpoints and store them
outside the database for stronger tamper evidence. In-memory `AuditTrail` and
`AuthorityGate` remain available for the legacy Python workflow but are not the
durable authentication or approval boundary.

MAgent does not download or train a local model. Model and device choices remain
deferred until the use case, hardware constraints, and an approved dataset are
specified.

## Documentation

- [Capabilities](docs/CAPABILITIES.md)
- [Safety measures](docs/SAFETY.md)
- [System log](docs/SYSTEM_LOG.md)
- [Agent requirements](docs/AGENT_REQUIREMENTS.md)
- [Technical documentation](docs/TECHNICAL_DOCUMENTATION.md)
- [Hardware research](docs/HARDWARE_RESEARCH.md)
- [Changelog](CHANGELOG.md)
