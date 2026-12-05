# MAgent v0.2.0 Corrective Specification Plan

## Goal
Convert the repository review findings into an implementation-ready corrective plan that unifies persistent task management with hypothesis verification, enforces evidence integrity, secures the web interface, and reconciles documentation/packaging.

## Scope (out of scope unless later requested)
- No source-code changes in this planning step (planning agent only).
- No runtime/pentest execution.

## Corrective Priorities

### P0 — Secure web interface
- Authenticate individual operators (not shared token).
- Apply authz to task reads, writes, feedback.
- Separate reviewer vs operator permissions; HTTPS for non-local.
- Preserve verified operator identity in audit records.

### P0 — Unify persistent workflow state
- Single persistent schema linking task requests, hypotheses, evidence, conclusions, human decisions.
- Do not conflate task approval with conclusion approval.
- Connect CLI workflow to persistent storage or mark as in-process API.

### P1 — Enforce evidence integrity
- Unique IDs for evidence/findings; validate references; hypothesis ownership; validate types/stances; separate caller-supplied verification from independent verification.

### P1 — Enforce workflow transitions
- Prerequisites enforced; distinguish completed vs pending checks; prevent misleading status.

### P1 — Strengthen audit records
- Persist events; immutable structures; sequence numbers + hash-chain; bind approvals to exact content/version; preserve prior approver identity/timestamp.

### P2 — Expand automated testing
- Integration, security, concurrency, packaging, recovery tests; missing edge cases listed in review.

### P2 — Reconcile documentation and packaging
- Update README, requirements, capabilities, safety, system log, technical docs, changelog, metadata; add LICENSE, .gitignore, CI; fix optional-dep console script.

## Implementation Tasks (ordered)
1. Security: replace shared Basic token with per-user auth + RBAC; add auth to all task routes; add CSRF validation tests.
2. Data model: design unified persistent schema (tasks, hypotheses, evidence, findings, conclusions, decisions, audit events) with migrations.
3. Evidence module: enforce uniqueness/validation/ownership.
4. Workflow module: enforce prerequisites; fix timestamp default; use PrinciplesChecker gating.
5. Authority module: fix rejection field naming; preserve approval attribution; version conclusions; immutable returns.
6. Governance: persistent immutable audit events with hash-chain.
7. CLI: connect to persistent storage or document in-process-only.
8. Packaging: fix magent-web console script conditionality; optional-dep handling; regenerate egg-info; add LICENSE/.gitignore/CI.
9. Documentation: reconcile all docs to current implementation.
10. Tests: add missing tests; run full suite.

## Validation
- Run existing tests (test_principles, test_tasks, test_task_web) after each phase.
- Add and run new tests for security, integrity, transitions, audit, packaging.
- Verify clean wheel/sdist build.

## Risks
- Large refactor touching multiple modules; mitigate by phased commits and tests.
- Backward compat of CLI; document breaking changes.

## Open Questions
- Preferred auth mechanism (session/JWT/OAuth)?
- Target DB (keep SQLite or migrate)?
- Whether to keep in-memory workflow as public API.

These should be resolved with user before implementation.
