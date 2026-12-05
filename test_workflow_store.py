import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from magent.cli import main
from magent.evidence import EvidenceItem, Finding, FindingType, SourceIndex
from magent.models import Hypothesis
from magent.tasks import APPROVED, TaskStore
from magent.workflow_store import WorkflowStore, WorkflowStoreError


class WorkflowStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "shared.sqlite3"
        self.tasks = TaskStore(self.database_path)
        self.admin = self.tasks.bootstrap_admin("admin", "Admin-Long-Passphrase-2030")
        self.requester = self.tasks.create_user(
            "requester", "Requester-Long-Passphrase-2030", "requester", self.admin.id
        )
        self.other_requester = self.tasks.create_user(
            "other-requester",
            "Other-Requester-Long-Passphrase-2030",
            "requester",
            self.admin.id,
        )
        self.reviewer = self.tasks.create_user(
            "reviewer", "Reviewer-Long-Passphrase-2030", "reviewer", self.admin.id
        )
        self.workflow = WorkflowStore(self.database_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def define_hypothesis(self) -> str:
        result = self.workflow.define_hypothesis(
            Hypothesis(
                id="hypothesis-1",
                name="Alternative A",
                description="Assess the stated outcome.",
                boundaries="Stay within the submitted scope.",
                objective="Compare evidence.",
                scope="No external action.",
            ),
            self.requester.id,
        )
        self.assertEqual(result["status"], "defined")
        return result["id"]

    def complete_research_and_evidence(self, hypothesis_id: str) -> list[str]:
        self.workflow.expand_research(
            hypothesis_id,
            ["supporting evidence", "non-confirming evidence"],
            [
                {
                    "provenance": "source register",
                    "methodology": "document review",
                    "relevance": "directly related",
                    "limitations": "coverage may be incomplete",
                }
            ],
            self.requester.id,
        )
        ids = ["evidence-1", "evidence-2"]
        first = EvidenceItem(
            id=ids[0],
            hypothesis_id=hypothesis_id,
            source=SourceIndex(
                "source-a", "review", "supporting", limitations="No known limits."
            ),
            content="First source material.",
            evidence_type="direct",
            stance="supporting",
        )
        second = EvidenceItem(
            id=ids[1],
            hypothesis_id=hypothesis_id,
            source=SourceIndex(
                "source-b", "review", "counterpoint", limitations="Coverage is partial."
            ),
            content="Non-confirming source material.",
            evidence_type="indirect",
            stance="non_confirming",
        )
        self.workflow.index_evidence(hypothesis_id, [first], self.requester.id)
        self.workflow.index_evidence(hypothesis_id, [second], self.requester.id)
        self.workflow.attest_evidence(ids[0], "Source checked.", self.reviewer.id)
        self.workflow.attest_evidence(ids[1], "Source checked.", self.reviewer.id)
        return ids

    def test_workflow_persists_with_tasks_and_decisions_bind_exact_hash(self) -> None:
        task = self.tasks.submit(
            "Task",
            "A scoped request.",
            self.requester.username,
            "Support human review.",
            "No external action.",
            requester_user_id=self.requester.id,
        )
        self.tasks.transition(
            task.id,
            APPROVED,
            self.reviewer.username,
            actor_user_id=self.reviewer.id,
        )
        hypothesis_id = self.define_hypothesis()
        evidence_ids = self.complete_research_and_evidence(hypothesis_id)
        self.workflow.add_finding(
            Finding(
                id="finding-1",
                hypothesis_id=hypothesis_id,
                finding_type=FindingType.SUPPORTED_FINDING,
                content="Evidence was reviewed, with counterevidence retained.",
                evidence_refs=evidence_ids,
                verified=True,
                uncertainty="The source set may be incomplete.",
            ),
            self.reviewer.id,
        )
        self.workflow.complete_step(
            hypothesis_id, 4, {"criteria": ["source reliability"]}, self.requester.id
        )
        with self.assertRaisesRegex(WorkflowStoreError, "identical evaluation criteria"):
            self.workflow.complete_step(
                hypothesis_id,
                5,
                {
                    "hypothesis_ids": [hypothesis_id],
                    "criteria": ["different criteria"],
                },
                self.requester.id,
            )
        self.workflow.complete_step(
            hypothesis_id,
            5,
            {
                "hypothesis_ids": [hypothesis_id],
                "criteria": ["source reliability"],
            },
            self.requester.id,
        )
        self.workflow.complete_step(
            hypothesis_id,
            6,
            {"reasoning": "Evidence is mixed."},
            self.requester.id,
        )
        conclusion = self.workflow.create_conclusion(
            "conclusion-1",
            hypothesis_id,
            "The available evidence is insufficient to resolve the alternatives.",
            evidence_ids,
            "Further evidence is needed.",
            self.requester.id,
        )
        version = conclusion["versions"][0]
        with self.assertRaisesRegex(WorkflowStoreError, "version and hash"):
            self.workflow.decide_conclusion(
                "conclusion-1",
                1,
                "0" * 64,
                "approve",
                "Review complete.",
                self.reviewer.id,
            )
        decided = self.workflow.decide_conclusion(
            "conclusion-1",
            1,
            version["content_hash"],
            "approve",
            "Human review complete.",
            self.reviewer.id,
        )

        reopened = WorkflowStore(self.database_path)
        persisted = reopened.get_hypothesis(hypothesis_id, self.requester.id)
        persisted_conclusion = reopened.get_conclusion(
            "conclusion-1", self.reviewer.id
        )
        self.assertIsNotNone(persisted)
        self.assertEqual(len(persisted["evidence"]), 2)
        self.assertEqual(len(persisted["research"]), 11)
        self.assertEqual(persisted_conclusion["status"], "approved")
        self.assertEqual(decided["decisions"][0]["content_hash"], version["content_hash"])

        with closing(sqlite3.connect(self.database_path)) as connection:
            task_decisions = connection.execute(
                "SELECT COUNT(*) FROM human_decisions WHERE object_type = 'task'"
            ).fetchone()[0]
            conclusion_decisions = connection.execute(
                """
                SELECT content_version, content_hash FROM human_decisions
                WHERE object_type = 'conclusion'
                """
            ).fetchone()
        self.assertEqual(task_decisions, 1)
        self.assertEqual(
            (conclusion_decisions[0], conclusion_decisions[1]),
            (1, version["content_hash"]),
        )
        self.assertTrue(reopened.tasks.verify_audit_chain()["valid"])

    def test_access_and_attestation_roles_are_enforced(self) -> None:
        hypothesis_id = self.define_hypothesis()
        self.workflow.expand_research(
            hypothesis_id, ["query"], [], self.requester.id
        )
        evidence = EvidenceItem(
            id="evidence-1",
            hypothesis_id=hypothesis_id,
            source=SourceIndex(
                "source", "review", "relevant", limitations="Coverage is partial."
            ),
            content="Source record.",
            evidence_type="direct",
            stance="supporting",
        )
        self.workflow.index_evidence(hypothesis_id, [evidence], self.requester.id)

        with self.assertRaisesRegex(WorkflowStoreError, "role"):
            self.workflow.attest_evidence("evidence-1", "Checked.", self.requester.id)
        with self.assertRaisesRegex(WorkflowStoreError, "not available"):
            self.workflow.get_hypothesis(hypothesis_id, self.other_requester.id)
        with self.assertRaisesRegex(WorkflowStoreError, "active user"):
            self.workflow.get_hypothesis(hypothesis_id, "not-a-user")

    def test_research_queries_and_sources_are_indexed_by_repository(self) -> None:
        hypothesis_id = self.define_hypothesis()
        inserted = self.workflow.expand_research_across_repositories(
            hypothesis_id,
            ["stated outcome"],
            ["repo-one", "repo-two"],
            [
                {
                    "provenance": "repository readme",
                    "methodology": "manual source review",
                    "relevance": "describes the stated outcome",
                    "limitations": "may not cover all implementations",
                    "classification": "repository_code",
                    "technical_accuracy_status": "reviewed",
                    "technical_accuracy_notes": "Checked against the related test.",
                    "repository": "repo-one",
                    "location": "README.md",
                }
            ],
            self.requester.id,
        )

        self.assertEqual(len(inserted), 11)
        persisted = self.workflow.get_hypothesis(hypothesis_id, self.requester.id)
        assert persisted is not None
        queries = [
            item["details"]
            for item in persisted["research"]
            if item["type"] == "query"
        ]
        self.assertEqual(
            {query["category"] for query in queries},
            {
                "baseline",
                "supporting_evidence",
                "non_confirming_evidence",
                "technical_accuracy",
                "limitations_and_alternatives",
            },
        )
        self.assertEqual(
            {query["repository"] for query in queries}, {"repo-one", "repo-two"}
        )
        source = next(
            item["details"]
            for item in persisted["research"]
            if item["type"] == "source"
        )
        self.assertEqual(source["classification"], "repository_code")
        self.assertEqual(source["technical_accuracy_status"], "reviewed")
        self.assertEqual(source["repository"], "repo-one")
        self.assertEqual(source["location"], "README.md")

    def test_research_rejects_review_status_without_review_notes(self) -> None:
        hypothesis_id = self.define_hypothesis()
        with self.assertRaisesRegex(WorkflowStoreError, "requires technical-accuracy review notes"):
            self.workflow.expand_research(
                hypothesis_id,
                ["query"],
                [
                    {
                        "provenance": "source",
                        "methodology": "manual review",
                        "relevance": "relevant",
                        "limitations": "partial",
                        "classification": "technical",
                        "technical_accuracy_status": "reviewed",
                    }
                ],
                self.requester.id,
            )

    def test_decision_rejects_stale_version_after_revision(self) -> None:
        hypothesis_id = self.define_hypothesis()
        evidence_ids = self.complete_research_and_evidence(hypothesis_id)
        for step in (4, 5, 6):
            details = {
                4: {"criteria": ["source quality"]},
                5: {
                    "hypothesis_ids": [hypothesis_id],
                    "criteria": ["source quality"],
                },
                6: {"reasoning": "Record remaining uncertainty."},
            }[step]
            self.workflow.complete_step(
                hypothesis_id, step, details, self.requester.id
            )
        original = self.workflow.create_conclusion(
            "conclusion-1",
            hypothesis_id,
            "First draft.",
            [evidence_ids[0]],
            "Uncertainty remains.",
            self.requester.id,
        )
        new_version = self.workflow.add_conclusion_version(
            "conclusion-1",
            "Revised draft.",
            evidence_ids,
            "Uncertainty remains.",
            self.requester.id,
        )
        with self.assertRaisesRegex(WorkflowStoreError, "version and hash"):
            self.workflow.decide_conclusion(
                "conclusion-1",
                1,
                original["versions"][0]["content_hash"],
                "reject",
                "Stale review.",
                self.reviewer.id,
            )
        self.assertEqual(new_version["current_version"], 2)

    def test_decision_rejects_modified_conclusion_content(self) -> None:
        hypothesis_id = self.define_hypothesis()
        evidence_ids = self.complete_research_and_evidence(hypothesis_id)
        for step, details in (
            (4, {"criteria": ["source quality"]}),
            (
                5,
                {
                    "hypothesis_ids": [hypothesis_id],
                    "criteria": ["source quality"],
                },
            ),
            (6, {"reasoning": "Record remaining uncertainty."}),
        ):
            self.workflow.complete_step(
                hypothesis_id, step, details, self.requester.id
            )
        conclusion = self.workflow.create_conclusion(
            "conclusion-1",
            hypothesis_id,
            "Original conclusion.",
            [evidence_ids[0]],
            "Some uncertainty remains.",
            self.requester.id,
        )
        version = conclusion["versions"][0]
        with closing(sqlite3.connect(self.database_path)) as connection:
            with connection:
                connection.execute(
                    """
                    UPDATE conclusion_versions SET content = ?
                    WHERE conclusion_id = ? AND version = 1
                    """,
                    ("Altered outside the repository API.", "conclusion-1"),
                )
        with self.assertRaisesRegex(WorkflowStoreError, "content hash"):
            self.workflow.decide_conclusion(
                "conclusion-1",
                1,
                version["content_hash"],
                "approve",
                "Review complete.",
                self.reviewer.id,
            )

    def test_workflow_cli_uses_authenticated_shared_database(self) -> None:
        output = io.StringIO()
        arguments = [
            "workflow",
            "define",
            "--db",
            str(self.database_path),
            "--username",
            self.requester.username,
            "cli-hypothesis",
            "CLI alternative",
            "Description.",
            "Scope boundary.",
            "Compare evidence.",
            "No external action.",
        ]
        with patch(
            "magent.cli.getpass.getpass",
            return_value="Requester-Long-Passphrase-2030",
        ):
            with contextlib.redirect_stdout(output):
                result = main(arguments)
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(output.getvalue())["id"], "cli-hypothesis")
        persisted = WorkflowStore(self.database_path).get_hypothesis(
            "cli-hypothesis", self.requester.id
        )
        self.assertIsNotNone(persisted)
        research_output = io.StringIO()
        research_arguments = [
            "workflow",
            "research",
            "--db",
            str(self.database_path),
            "--username",
            self.requester.username,
            "cli-hypothesis",
            "--query",
            "stated outcome",
            "--repository",
            "repo-one",
            "--repository",
            "repo-two",
        ]
        with patch(
            "magent.cli.getpass.getpass",
            return_value="Requester-Long-Passphrase-2030",
        ):
            with contextlib.redirect_stdout(research_output):
                result = main(research_arguments)
        self.assertEqual(result, 0)
        cli_plan = json.loads(research_output.getvalue())
        self.assertEqual(len(cli_plan), 10)
        self.assertEqual(
            {item["details"]["repository"] for item in cli_plan},
            {"repo-one", "repo-two"},
        )


if __name__ == "__main__":
    unittest.main()
