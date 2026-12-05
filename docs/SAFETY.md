# Safety Measures and Supporting Designs — MAgent

Source of truth: `spec.json` (Axiom Hive Team Dynamic Management Assistant, version date December 4, 2026).

## Safety measures

### S1. No autonomous consequential decisions (human authority preservation)
- **Mechanism:** `AuthorityGate` enforces that all consequential conclusions enter a `pending` state and require explicit human approval via `approve_conclusion(conclusion_id, operator)`.
- **Effect:** The system cannot make or release consequential decisions, assume commander-level authority, impersonate a commander, or permit role swapping.
- **Enforcement point:** `present_for_human_review()` proposes but does not release; `is_release_blocked()` returns `True` until a human operator approves.

### S2. No automated principle-violation detection
- **Mechanism:** `PrinciplesChecker` does not scan text with regexes or keywords. Compliance is determined explicitly by a caller (human reviewer or orchestration layer) via `assess(compliance, ...)`. When no compliance mapping is supplied, every principle is flagged as "not assessed" and requires human review.
- **Effect:** Prevents false positives/negatives from unsupported pattern matching from being presented as authoritative judgments. Compliance determination remains a human responsibility.

### S3. Evidence-over-emotion separation
- **Mechanism:** `EvidenceMap` separates `source_material`, `supported_finding`, `interpretation`, `assumption`, and `recommendation`. Unverified assumptions are labeled; evidence gaps are recorded via `record_evidence_gap()`.
- **Effect:** Feelings/opinions are acknowledged as valid experiences but are never treated alone as proof of a claim. Uncertainty is preserved rather than forcing an unsupported conclusion.

### S4. Confirmation-bias mitigation
- **Mechanism:** `index_evidence()` records both `supporting` and `non_confirming` stances. `evaluate_alternatives()` flags `selection_bias_risk` as "high" when no non-confirming evidence exists. `compare_in_parallel()` assesses all hypotheses concurrently against uniform criteria with no forced conclusion.
- **Effect:** Counteracts premature commitment to a single narrative.

### S5. Append-only, non-destructive audit trail
- **Mechanism:** `AuditTrail` entries are immutable once appended; `VersionedRecord` preserves all prior versions when a record is updated.
- **Effect:** Every analytical adjustment and operational decision is traceable; no history is destroyed.

### S6. Scope discipline
- **Mechanism:** Hypotheses carry explicit `boundaries`, `objective`, and `scope`; research/planning stays within defined scope and does not reinterpret objectives or add unapproved scope.
- **Effect:** Prevents scope creep and unintended operational expansion.

### S7. Output verification before delivery
- **Mechanism:** Output requirements mandate rechecking the complete response for technical correctness, scope alignment, and unintended modifications before delivery; consequential conclusions are presented for human review.
- **Effect:** Reduces risk of delivering incorrect or out-of-scope content.

## Supporting designs

### D1. Standard-library-only implementation
- No third-party dependencies; runs on Python 3.9+ with only the standard library. Reduces supply-chain and dependency risk.

### D2. Structured data models
- All entities (`Hypothesis`, `EvidenceItem`, `Finding`, `SourceIndex`, `ConsequentialConclusion`, `AuditEntry`, `VersionedRecord`) are plain dataclasses with `to_dict()` / export support for serialization and audit export.

### D3. CLI and programmatic API parity
- Every capability is available both through the `magent` console script and the `magent` Python package API, enabling both interactive and integrated use.

### D4. Test coverage
- `test_principles.py` provides unittest coverage for principles requirements, compliance assessment, and unknown-principle handling.

### D5. Documented traceability
- `CHANGELOG.md`, `docs/CAPABILITIES.md`, `docs/SAFETY.md`, `docs/SYSTEM_LOG.md`, and `docs/AGENT_REQUIREMENTS.md` maintain a complete record of changes, features, safety measures, system log, and agent requirements.

### D6. Clear environment limitation statement
- All docs and README state that execution/lint/typecheck could not be performed because no Python interpreter is installed in this environment, preventing false claims of verified runtime behavior.

## What is NOT implemented (spec does not require it)
- Automated text scanning / keyword / regex violation detection.
- Any database, network, or external service integration.
- Role-swapping or commander-mode functionality (explicitly prohibited by `agent_role_and_authority`).
