"""Command-line interface for the Axiom Hive verification framework."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from typing import List, Optional

from .authority import AuthorityGate
from .evidence import (
    EvidenceItem,
    EvidenceMap,
    Finding,
    FindingType,
    SourceIndex,
    VALID_EVIDENCE_TYPES,
    VALID_FINDING_TYPES,
    VALID_STANCES,
)
from .governance import AuditEntry, AuditTrail
from .models import Hypothesis
from .principles import PrinciplesChecker, ReviewSeverity
from .tasks import (
    APPROVED,
    COMPLETED,
    REJECTED,
    STOPPED,
    TASK_STATUSES,
    TaskStore,
    TaskStoreError,
    UserAccount,
    USER_ROLES,
    default_database_path,
)
from .workflow import (
    HypothesisVerificationWorkflow,
    WorkflowStep,
)
from .workflow_store import WorkflowStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="magent",
        description="Axiom Hive Team Dynamic Management Assistant - assistive verification framework.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--spec", default="spec.json", help="Path to spec.json (informational).")

    # init
    p_init = sub.add_parser("init", help="Initialize the framework and print the spec role.")
    add_common(p_init)

    # define
    p_def = sub.add_parser("define", help="Step 1: define a hypothesis alternative.")
    add_common(p_def)
    p_def.add_argument("id")
    p_def.add_argument("name")
    p_def.add_argument("description")
    p_def.add_argument("boundaries")
    p_def.add_argument("objective")
    p_def.add_argument("scope")
    p_def.add_argument("--tag", action="append", default=[])

    # add-evidence
    p_ev = sub.add_parser("add-evidence", help="Step 3: index evidence for a hypothesis.")
    add_common(p_ev)
    p_ev.add_argument("hypothesis_id")
    p_ev.add_argument("evidence_id")
    p_ev.add_argument("content")
    p_ev.add_argument("--stance", choices=["supporting", "non_confirming"], default="supporting")
    p_ev.add_argument("--type", choices=["direct", "indirect"], default="direct")
    p_ev.add_argument("--provenance", default="")
    p_ev.add_argument("--methodology", default="")
    p_ev.add_argument("--relevance", default="")
    p_ev.add_argument("--limitations", default="")

    # add-finding
    p_fi = sub.add_parser("add-finding", help="Add a labeled finding separated from source material.")
    add_common(p_fi)
    p_fi.add_argument("hypothesis_id")
    p_fi.add_argument("finding_id")
    p_fi.add_argument(
        "finding_type",
        choices=[
            FindingType.SOURCE_MATERIAL,
            FindingType.SUPPORTED_FINDING,
            FindingType.INTERPRETATION,
            FindingType.ASSUMPTION,
            FindingType.RECOMMENDATION,
        ],
    )
    p_fi.add_argument("content")
    p_fi.add_argument("--evidence-ref", action="append", default=[])
    p_fi.add_argument("--verified", action="store_true")
    p_fi.add_argument("--uncertainty", default="")

    # evaluate
    p_eval = sub.add_parser("evaluate", help="Step 4: evaluate alternatives.")
    add_common(p_eval)
    p_eval.add_argument("hypothesis_ids", nargs="+")

    # compare
    p_cmp = sub.add_parser("compare", help="Step 5: compare hypotheses in parallel.")
    add_common(p_cmp)
    p_cmp.add_argument("hypothesis_ids", nargs="+")

    # document
    p_doc = sub.add_parser("document", help="Step 6: document reasoning.")
    add_common(p_doc)
    p_doc.add_argument("hypothesis_id")
    p_doc.add_argument("decision")
    p_doc.add_argument("rationale")
    p_doc.add_argument("--risk", action="append", default=[])
    p_doc.add_argument("--scope-change", action="append", default=[])
    p_doc.add_argument("--open-question", action="append", default=[])

    # present
    p_pres = sub.add_parser("present", help="Step 7: present conclusion for human review.")
    add_common(p_pres)
    p_pres.add_argument("hypothesis_id")
    p_pres.add_argument("content")
    p_pres.add_argument("--supported-by", action="append", default=[])
    p_pres.add_argument("--uncertainty", default="")

    # approve
    p_app = sub.add_parser("approve", help="Human operator approves a pending conclusion.")
    add_common(p_app)
    p_app.add_argument("conclusion_id")
    p_app.add_argument("operator")

    # reject
    p_rej = sub.add_parser("reject", help="Human operator rejects a pending conclusion.")
    add_common(p_rej)
    p_rej.add_argument("conclusion_id")
    p_rej.add_argument("operator")

    # review (principles)
    p_review = sub.add_parser("review", help="Review text against constructive-communication principles.")
    add_common(p_review)
    p_review.add_argument("text")

    # terms
    p_terms = sub.add_parser("terms", help="Show registered information terminology.")
    add_common(p_terms)

    # audit
    p_audit = sub.add_parser("audit", help="Show audit trail.")
    add_common(p_audit)
    p_audit.add_argument("target", nargs="?")

    # status
    p_status = sub.add_parser("status", help="Show workflow status for a hypothesis.")
    add_common(p_status)
    p_status.add_argument("hypothesis_id")

    # Persistent human-controlled task requests and feedback.
    p_task = sub.add_parser("task", help="Submit and manage agent task requests.")
    task_sub = p_task.add_subparsers(dest="task_action", required=True)

    def add_task_database(
        p: argparse.ArgumentParser, include_username: bool = True
    ) -> None:
        p.add_argument(
            "--db",
            default=str(default_database_path()),
            help="SQLite database path (default: MAGENT_DB_PATH or ~/.magent/tasks.sqlite3).",
        )
        if include_username:
            p.add_argument("--username", required=True, help="Local account username.")

    p_task_submit = task_sub.add_parser("submit", help="Submit a task for human approval.")
    add_task_database(p_task_submit)
    p_task_submit.add_argument("--title", required=True)
    p_task_submit.add_argument("--request", dest="request_text", required=True)
    p_task_submit.add_argument("--objective", required=True)
    p_task_submit.add_argument("--scope", required=True)

    p_task_list = task_sub.add_parser("list", help="List persisted task requests.")
    add_task_database(p_task_list)
    p_task_list.add_argument("--status", choices=sorted(TASK_STATUSES))
    p_task_list.add_argument("--limit", type=int, default=100)

    p_task_show = task_sub.add_parser("show", help="Show task details, feedback, and history.")
    add_task_database(p_task_show)
    p_task_show.add_argument("task_id")

    for action, help_text in (
        ("approve", "Give explicit human GO approval to a pending or stopped task."),
        ("stop", "Stop an approved task or pause a pending task."),
        ("reject", "Reject a pending or stopped task."),
        ("complete", "Mark an approved task complete."),
    ):
        p_transition = task_sub.add_parser(action, help=help_text)
        add_task_database(p_transition)
        p_transition.add_argument("task_id")
        p_transition.add_argument("--reason", default="")

    p_task_feedback = task_sub.add_parser("feedback", help="Append feedback to a task.")
    add_task_database(p_task_feedback)
    p_task_feedback.add_argument("task_id")
    p_task_feedback.add_argument("--message", required=True)

    p_user = sub.add_parser("user", help="Bootstrap and administer local accounts.")
    user_sub = p_user.add_subparsers(dest="user_action", required=True)
    p_user_bootstrap = user_sub.add_parser(
        "bootstrap-admin", help="Create the first administrator account once."
    )
    add_task_database(p_user_bootstrap, include_username=False)
    p_user_bootstrap.add_argument("--username", required=True)
    p_user_create = user_sub.add_parser(
        "create", help="Create a requester or reviewer account as an administrator."
    )
    add_task_database(p_user_create)
    p_user_create.add_argument("--new-username", required=True)
    p_user_create.add_argument("--role", choices=sorted(USER_ROLES), required=True)
    p_user_list = user_sub.add_parser("list", help="List local accounts as an administrator.")
    add_task_database(p_user_list)

    p_audit_verify = sub.add_parser(
        "audit-verify", help="Verify the persistent SQLite audit hash chain."
    )
    p_audit_verify.add_argument(
        "--db",
        default=str(default_database_path()),
        help="SQLite database path (default: MAGENT_DB_PATH or ~/.magent/tasks.sqlite3).",
    )

    p_workflow = sub.add_parser(
        "workflow", help="Persist and review authenticated hypothesis workflows."
    )
    workflow_sub = p_workflow.add_subparsers(dest="workflow_action", required=True)

    def add_workflow_database(p: argparse.ArgumentParser) -> None:
        p.add_argument(
            "--db",
            default=str(default_database_path()),
            help="SQLite database shared with task requests.",
        )
        p.add_argument("--username", required=True, help="Local account username.")

    p_wf_define = workflow_sub.add_parser("define", help="Persist a hypothesis.")
    add_workflow_database(p_wf_define)
    p_wf_define.add_argument("id")
    p_wf_define.add_argument("name")
    p_wf_define.add_argument("description")
    p_wf_define.add_argument("boundaries")
    p_wf_define.add_argument("objective")
    p_wf_define.add_argument("scope")
    p_wf_define.add_argument("--tag", action="append", default=[])

    p_wf_list = workflow_sub.add_parser("list", help="List hypotheses visible to the account.")
    add_workflow_database(p_wf_list)

    p_wf_show = workflow_sub.add_parser("show", help="Show a persisted hypothesis.")
    add_workflow_database(p_wf_show)
    p_wf_show.add_argument("hypothesis_id")

    p_wf_research = workflow_sub.add_parser(
        "research", help="Record research queries and source metadata."
    )
    add_workflow_database(p_wf_research)
    p_wf_research.add_argument("hypothesis_id")
    p_wf_research.add_argument("--query", action="append", required=True)
    p_wf_research.add_argument(
        "--source-json",
        action="append",
        default=[],
        help="Source metadata JSON (provenance, methodology, relevance, limitations, timestamp).",
    )

    p_wf_evidence = workflow_sub.add_parser(
        "evidence", help="Persist evidence with a content hash."
    )
    add_workflow_database(p_wf_evidence)
    p_wf_evidence.add_argument("hypothesis_id")
    p_wf_evidence.add_argument("evidence_id")
    p_wf_evidence.add_argument("content")
    p_wf_evidence.add_argument("--stance", choices=sorted(VALID_STANCES), default="supporting")
    p_wf_evidence.add_argument("--type", choices=sorted(VALID_EVIDENCE_TYPES), default="direct")
    p_wf_evidence.add_argument("--provenance", required=True)
    p_wf_evidence.add_argument("--methodology", required=True)
    p_wf_evidence.add_argument("--relevance", required=True)
    p_wf_evidence.add_argument("--limitations", required=True)

    p_wf_attest = workflow_sub.add_parser(
        "attest", help="Attest evidence as an authenticated reviewer or administrator."
    )
    add_workflow_database(p_wf_attest)
    p_wf_attest.add_argument("evidence_id")
    p_wf_attest.add_argument("--note", required=True)

    p_wf_finding = workflow_sub.add_parser(
        "finding", help="Persist a finding and its evidence references."
    )
    add_workflow_database(p_wf_finding)
    p_wf_finding.add_argument("hypothesis_id")
    p_wf_finding.add_argument("finding_id")
    p_wf_finding.add_argument("finding_type", choices=sorted(VALID_FINDING_TYPES))
    p_wf_finding.add_argument("content")
    p_wf_finding.add_argument("--evidence-ref", action="append", default=[])
    p_wf_finding.add_argument("--verified", action="store_true")
    p_wf_finding.add_argument("--uncertainty", default="")

    p_wf_step = workflow_sub.add_parser(
        "step", help="Record completion details for workflow step 4, 5, or 6."
    )
    add_workflow_database(p_wf_step)
    p_wf_step.add_argument("hypothesis_id")
    p_wf_step.add_argument("step", type=int, choices=[4, 5, 6])
    p_wf_step.add_argument(
        "--details-json", required=True, help="JSON object describing the completed step."
    )

    p_wf_conclusion = workflow_sub.add_parser(
        "conclusion", help="Create, version, decide, or inspect a conclusion."
    )
    conclusion_sub = p_wf_conclusion.add_subparsers(
        dest="conclusion_action", required=True
    )
    p_conclusion_create = conclusion_sub.add_parser("create")
    add_workflow_database(p_conclusion_create)
    p_conclusion_create.add_argument("hypothesis_id")
    p_conclusion_create.add_argument("conclusion_id")
    p_conclusion_create.add_argument("--content", required=True)
    p_conclusion_create.add_argument("--supported-by", action="append", required=True)
    p_conclusion_create.add_argument("--uncertainty", required=True)

    p_conclusion_version = conclusion_sub.add_parser("version")
    add_workflow_database(p_conclusion_version)
    p_conclusion_version.add_argument("conclusion_id")
    p_conclusion_version.add_argument("--content", required=True)
    p_conclusion_version.add_argument("--supported-by", action="append", required=True)
    p_conclusion_version.add_argument("--uncertainty", required=True)

    p_conclusion_decide = conclusion_sub.add_parser("decide")
    add_workflow_database(p_conclusion_decide)
    p_conclusion_decide.add_argument("conclusion_id")
    p_conclusion_decide.add_argument("decision", choices=["approve", "reject", "withdraw"])
    p_conclusion_decide.add_argument("--version", type=int, required=True)
    p_conclusion_decide.add_argument("--content-hash", required=True)
    p_conclusion_decide.add_argument("--reason", default="")

    p_conclusion_show = conclusion_sub.add_parser("show")
    add_workflow_database(p_conclusion_show)
    p_conclusion_show.add_argument("conclusion_id")

    return parser


def _framework() -> HypothesisVerificationWorkflow:
    authority = AuthorityGate()
    evidence = EvidenceMap()
    governance = AuditTrail()
    principles = PrinciplesChecker()
    return HypothesisVerificationWorkflow(authority, evidence, governance, principles)


def cmd_init(args: argparse.Namespace) -> int:
    print("Axiom Hive Team Dynamic Management Assistant")
    print("Role:", AuthorityGate().role)
    print("Spec:", args.spec)
    return 0


def cmd_define(args: argparse.Namespace) -> int:
    wf = _framework()
    hyp = wf.define_alternative(
        hypothesis_id=args.id,
        name=args.name,
        description=args.description,
        boundaries=args.boundaries,
        objective=args.objective,
        scope=args.scope,
        tags=args.tag,
    )
    print(json.dumps({
        "id": hyp.id,
        "name": hyp.name,
        "status": hyp.status,
        "steps_complete": wf.completed_steps(hyp.id),
    }, indent=2))
    return 0


def cmd_add_evidence(args: argparse.Namespace) -> int:
    wf = _framework()
    source = SourceIndex(
        provenance=args.provenance,
        methodology=args.methodology,
        relevance=args.relevance,
        limitations=args.limitations,
    )
    item = EvidenceItem(
        id=args.evidence_id,
        hypothesis_id=args.hypothesis_id,
        source=source,
        content=args.content,
        evidence_type=args.type,
        stance=args.stance,
    )
    wf.evidence.add_evidence(item)
    print(json.dumps({
        "evidence_id": item.id,
        "hypothesis_id": item.hypothesis_id,
        "stance": item.stance,
        "verified": item.verified,
    }, indent=2))
    return 0


def cmd_add_finding(args: argparse.Namespace) -> int:
    wf = _framework()
    finding = Finding(
        id=args.finding_id,
        hypothesis_id=args.hypothesis_id,
        finding_type=args.finding_type,
        content=args.content,
        evidence_refs=args.evidence_ref,
        verified=args.verified,
        uncertainty=args.uncertainty,
    )
    wf.evidence.add_finding(finding)
    print(json.dumps({
        "finding_id": finding.id,
        "finding_type": finding.finding_type,
        "verified": finding.verified,
        "uncertainty": finding.uncertainty,
    }, indent=2))
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    wf = _framework()
    results = wf.evaluate_alternatives(args.hypothesis_ids)
    print(json.dumps(results, indent=2))
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    wf = _framework()
    comparison = wf.compare_in_parallel(args.hypothesis_ids)
    print(json.dumps(comparison, indent=2))
    return 0


def cmd_document(args: argparse.Namespace) -> int:
    wf = _framework()
    record = wf.document_reasoning(
        hypothesis_id=args.hypothesis_id,
        decision=args.decision,
        rationale=args.rationale,
        operational_risks=args.risk,
        scope_changes=args.scope_change,
        open_questions=args.open_question,
    )
    print(json.dumps({
        "hypothesis_id": record.hypothesis_id,
        "step": record.step,
        "evidence_gaps": record.evidence_gaps,
        "open_questions": record.open_questions,
        "operational_risks": record.operational_risks,
    }, indent=2))
    return 0


def cmd_present(args: argparse.Namespace) -> int:
    wf = _framework()
    conclusion = wf.present_for_human_review(
        hypothesis_id=args.hypothesis_id,
        conclusion_content=args.content,
        supported_by=args.supported_by,
        uncertainty=args.uncertainty,
    )
    print(json.dumps({
        "conclusion_id": conclusion.id,
        "status": conclusion.status,
        "note": "Conclusion is PENDING human approval; not autonomously released.",
    }, indent=2))
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    wf = _framework()
    conclusion = wf.authority.approve_conclusion(args.conclusion_id, args.operator)
    print(json.dumps({
        "conclusion_id": conclusion.id,
        "status": conclusion.status,
        "approved_by": conclusion.approved_by,
        "approved_at": conclusion.approved_at,
    }, indent=2))
    return 0


def cmd_reject(args: argparse.Namespace) -> int:
    wf = _framework()
    conclusion = wf.authority.reject_conclusion(args.conclusion_id, args.operator)
    print(json.dumps({
        "conclusion_id": conclusion.id,
        "status": conclusion.status,
        "rejected_by": conclusion.approved_by,
        "rejected_at": conclusion.approved_at,
    }, indent=2))
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    checker = PrinciplesChecker()
    review = checker.review(args.text)
    print(review.summary())
    return 0 if review.passed else 1


def cmd_terms(args: argparse.Namespace) -> int:
    print(json.dumps(PrinciplesChecker().term_registry(), indent=2))
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    wf = _framework()
    entries = (
        wf.governance.entries_for_target(args.target)
        if args.target
        else wf.governance.entries()
    )
    print(json.dumps([e.to_dict() for e in entries], indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    wf = _framework()
    hyp = wf.get_hypothesis(args.hypothesis_id)
    if hyp is None:
        print(f"Unknown hypothesis: {args.hypothesis_id}", file=sys.stderr)
        return 1
    summary = wf.evidence.summary(args.hypothesis_id)
    print(json.dumps({
        "id": hyp.id,
        "name": hyp.name,
        "status": hyp.status,
        "steps_complete": wf.completed_steps(args.hypothesis_id),
        "evidence": summary,
    }, indent=2))
    return 0


def cmd_task_submit(args: argparse.Namespace) -> int:
    store = TaskStore(args.db)
    user = _authenticate_cli(store, args.username)
    task = store.submit(
        title=args.title,
        request_text=args.request_text,
        requester=user.username,
        objective=args.objective,
        scope=args.scope,
        requester_user_id=user.id,
    )
    print(json.dumps(task.to_dict(), indent=2))
    return 0


def cmd_task_list(args: argparse.Namespace) -> int:
    store = TaskStore(args.db)
    user = _authenticate_cli(store, args.username)
    tasks = store.list(
        status=args.status,
        limit=args.limit,
        requester_user_id=None if user.role in {"admin", "reviewer"} else user.id,
    )
    print(json.dumps([task.to_dict() for task in tasks], indent=2))
    return 0


def cmd_task_show(args: argparse.Namespace) -> int:
    store = TaskStore(args.db)
    user = _authenticate_cli(store, args.username)
    task = store.get(args.task_id)
    if task is None:
        raise KeyError(f"Unknown task id: {args.task_id}")
    if user.role not in {"admin", "reviewer"} and task.requester_user_id != user.id:
        raise KeyError(f"Unknown task id: {args.task_id}")
    print(json.dumps(task.to_dict(), indent=2))
    return 0


def _cmd_task_transition(args: argparse.Namespace, status: str) -> int:
    store = TaskStore(args.db)
    user = _authenticate_cli(store, args.username)
    task = store.transition(
        task_id=args.task_id,
        status=status,
        actor=user.username,
        reason=args.reason,
        actor_user_id=user.id,
    )
    print(json.dumps(task.to_dict(), indent=2))
    return 0


def cmd_task_approve(args: argparse.Namespace) -> int:
    return _cmd_task_transition(args, APPROVED)


def cmd_task_stop(args: argparse.Namespace) -> int:
    return _cmd_task_transition(args, STOPPED)


def cmd_task_reject(args: argparse.Namespace) -> int:
    return _cmd_task_transition(args, REJECTED)


def cmd_task_complete(args: argparse.Namespace) -> int:
    return _cmd_task_transition(args, COMPLETED)


def cmd_task_feedback(args: argparse.Namespace) -> int:
    store = TaskStore(args.db)
    user = _authenticate_cli(store, args.username)
    task = store.get(args.task_id)
    if task is None or (
        user.role not in {"admin", "reviewer"}
        and task.requester_user_id != user.id
    ):
        raise KeyError(f"Unknown task id: {args.task_id}")
    feedback = store.add_feedback(
        task_id=args.task_id,
        author=user.username,
        message=args.message,
        author_user_id=user.id,
    )
    print(json.dumps(feedback.to_dict(), indent=2))
    return 0


def _authenticate_cli(store: TaskStore, username: str) -> UserAccount:
    password = getpass.getpass(f"Password for {username}: ")
    user = store.authenticate_user(username, password)
    if user is None:
        raise TaskStoreError("Authentication failed.")
    return user


def cmd_user_bootstrap(args: argparse.Namespace) -> int:
    store = TaskStore(args.db)
    password = getpass.getpass("New administrator password: ")
    confirmation = getpass.getpass("Confirm administrator password: ")
    if password != confirmation:
        raise TaskStoreError("Passwords do not match.")
    user = store.bootstrap_admin(args.username, password)
    print(json.dumps(user.to_dict(), indent=2))
    return 0


def cmd_user_create(args: argparse.Namespace) -> int:
    store = TaskStore(args.db)
    admin = _authenticate_cli(store, args.username)
    password = getpass.getpass(f"New password for {args.new_username}: ")
    confirmation = getpass.getpass("Confirm new password: ")
    if password != confirmation:
        raise TaskStoreError("Passwords do not match.")
    user = store.create_user(
        args.new_username, password, args.role, actor_user_id=admin.id
    )
    print(json.dumps(user.to_dict(), indent=2))
    return 0


def cmd_user_list(args: argparse.Namespace) -> int:
    store = TaskStore(args.db)
    admin = _authenticate_cli(store, args.username)
    if admin.role != "admin":
        raise TaskStoreError("An administrator is required.")
    print(json.dumps([user.to_dict() for user in store.users()], indent=2))
    return 0


def cmd_audit_verify(args: argparse.Namespace) -> int:
    result = TaskStore(args.db).verify_audit_chain()
    print(json.dumps(result, indent=2))
    return 0 if result["valid"] else 1


def _authenticated_workflow(args: argparse.Namespace) -> tuple[WorkflowStore, UserAccount]:
    store = WorkflowStore(args.db)
    return store, _authenticate_cli(store.tasks, args.username)


def cmd_workflow_define(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    hypothesis = Hypothesis(
        id=args.id,
        name=args.name,
        description=args.description,
        boundaries=args.boundaries,
        objective=args.objective,
        scope=args.scope,
        tags=args.tag,
    )
    print(json.dumps(store.define_hypothesis(hypothesis, user.id), indent=2))
    return 0


def cmd_workflow_list(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    print(json.dumps(store.list_hypotheses(user.id), indent=2))
    return 0


def cmd_workflow_show(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    result = store.get_hypothesis(args.hypothesis_id, user.id)
    if result is None:
        raise KeyError(f"Unknown hypothesis id: {args.hypothesis_id}")
    print(json.dumps(result, indent=2))
    return 0


def cmd_workflow_research(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    sources = [json.loads(source) for source in args.source_json]
    print(
        json.dumps(
            store.expand_research(
                args.hypothesis_id, args.query, sources, user.id
            ),
            indent=2,
        )
    )
    return 0


def cmd_workflow_evidence(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    item = EvidenceItem(
        id=args.evidence_id,
        hypothesis_id=args.hypothesis_id,
        source=SourceIndex(
            provenance=args.provenance,
            methodology=args.methodology,
            relevance=args.relevance,
            limitations=args.limitations,
        ),
        content=args.content,
        evidence_type=args.type,
        stance=args.stance,
    )
    print(json.dumps(store.index_evidence(args.hypothesis_id, [item], user.id), indent=2))
    return 0


def cmd_workflow_attest(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    print(json.dumps(store.attest_evidence(args.evidence_id, args.note, user.id), indent=2))
    return 0


def cmd_workflow_finding(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    finding = Finding(
        id=args.finding_id,
        hypothesis_id=args.hypothesis_id,
        finding_type=args.finding_type,
        content=args.content,
        evidence_refs=args.evidence_ref,
        verified=args.verified,
        uncertainty=args.uncertainty,
    )
    print(json.dumps(store.add_finding(finding, user.id), indent=2))
    return 0


def cmd_workflow_step(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    details = json.loads(args.details_json)
    print(
        json.dumps(
            store.complete_step(args.hypothesis_id, args.step, details, user.id),
            indent=2,
        )
    )
    return 0


def cmd_workflow_conclusion_create(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    result = store.create_conclusion(
        args.conclusion_id,
        args.hypothesis_id,
        args.content,
        args.supported_by,
        args.uncertainty,
        user.id,
    )
    print(json.dumps(result, indent=2))
    return 0


def cmd_workflow_conclusion_version(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    result = store.add_conclusion_version(
        args.conclusion_id,
        args.content,
        args.supported_by,
        args.uncertainty,
        user.id,
    )
    print(json.dumps(result, indent=2))
    return 0


def cmd_workflow_conclusion_decide(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    result = store.decide_conclusion(
        args.conclusion_id,
        args.version,
        args.content_hash,
        args.decision,
        args.reason,
        user.id,
    )
    print(json.dumps(result, indent=2))
    return 0


def cmd_workflow_conclusion_show(args: argparse.Namespace) -> int:
    store, user = _authenticated_workflow(args)
    result = store.get_conclusion(args.conclusion_id, user.id)
    if result is None:
        raise KeyError(f"Unknown conclusion id: {args.conclusion_id}")
    print(json.dumps(result, indent=2))
    return 0


TASK_COMMAND_HANDLERS = {
    "submit": cmd_task_submit,
    "list": cmd_task_list,
    "show": cmd_task_show,
    "approve": cmd_task_approve,
    "stop": cmd_task_stop,
    "reject": cmd_task_reject,
    "complete": cmd_task_complete,
    "feedback": cmd_task_feedback,
}

USER_COMMAND_HANDLERS = {
    "bootstrap-admin": cmd_user_bootstrap,
    "create": cmd_user_create,
    "list": cmd_user_list,
}

WORKFLOW_COMMAND_HANDLERS = {
    "define": cmd_workflow_define,
    "list": cmd_workflow_list,
    "show": cmd_workflow_show,
    "research": cmd_workflow_research,
    "evidence": cmd_workflow_evidence,
    "attest": cmd_workflow_attest,
    "finding": cmd_workflow_finding,
    "step": cmd_workflow_step,
}

CONCLUSION_COMMAND_HANDLERS = {
    "create": cmd_workflow_conclusion_create,
    "version": cmd_workflow_conclusion_version,
    "decide": cmd_workflow_conclusion_decide,
    "show": cmd_workflow_conclusion_show,
}


COMMAND_HANDLERS = {
    "init": cmd_init,
    "define": cmd_define,
    "add-evidence": cmd_add_evidence,
    "add-finding": cmd_add_finding,
    "evaluate": cmd_evaluate,
    "compare": cmd_compare,
    "document": cmd_document,
    "present": cmd_present,
    "approve": cmd_approve,
    "reject": cmd_reject,
    "review": cmd_review,
    "terms": cmd_terms,
    "audit": cmd_audit,
    "status": cmd_status,
}


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "task":
            handler = TASK_COMMAND_HANDLERS[args.task_action]
        elif args.command == "user":
            handler = USER_COMMAND_HANDLERS[args.user_action]
        elif args.command == "workflow":
            if args.workflow_action == "conclusion":
                handler = CONCLUSION_COMMAND_HANDLERS[args.conclusion_action]
            else:
                handler = WORKFLOW_COMMAND_HANDLERS[args.workflow_action]
        elif args.command == "audit-verify":
            handler = cmd_audit_verify
        else:
            handler = COMMAND_HANDLERS[args.command]
        return handler(args)
    except (KeyError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
