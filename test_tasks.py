import contextlib
import io
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from magent.cli import build_parser
from magent.tasks import (
    APPROVED,
    COMPLETED,
    PENDING_APPROVAL,
    STOPPED,
    TaskNotFoundError,
    TaskStore,
    TaskStoreError,
)


class TaskStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "tasks.sqlite3"
        self.store = TaskStore(self.database_path)
        self.admin = self.store.bootstrap_admin(
            "admin", "Admin-Long-Passphrase-2030"
        )
        self.requester = self.store.create_user(
            "requester", "Requester-Long-Passphrase-2030", "requester", self.admin.id
        )
        self.reviewer = self.store.create_user(
            "reviewer", "Reviewer-Long-Passphrase-2030", "reviewer", self.admin.id
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def submit(self):
        return self.store.submit(
            title="Prepare review",
            request_text="Collect the requested material.",
            requester=self.requester.username,
            objective="Support a human review.",
            scope="No external actions.",
            requester_user_id=self.requester.id,
        )

    def test_submit_persists_pending_task_and_initial_event(self) -> None:
        task = self.submit()

        reopened = TaskStore(self.database_path).get(task.id)

        self.assertIsNotNone(reopened)
        assert reopened is not None
        self.assertEqual(reopened.status, PENDING_APPROVAL)
        self.assertEqual([event.action for event in reopened.events], ["submitted"])
        self.assertEqual(reopened.events[0].actor, "requester")

    def test_stop_requires_explicit_reapproval_and_records_events(self) -> None:
        task = self.submit()
        stopped = self.store.transition(
            task.id,
            STOPPED,
            self.reviewer.username,
            "Pause for review",
            actor_user_id=self.reviewer.id,
        )

        with self.assertRaises(TaskStoreError):
            self.store.transition(
                task.id,
                COMPLETED,
                self.reviewer.username,
                actor_user_id=self.reviewer.id,
            )

        approved = self.store.transition(
            task.id,
            APPROVED,
            self.reviewer.username,
            "Resume",
            actor_user_id=self.reviewer.id,
        )
        completed = self.store.transition(
            task.id,
            COMPLETED,
            self.reviewer.username,
            "Reviewed",
            actor_user_id=self.reviewer.id,
        )

        self.assertEqual(stopped.status, STOPPED)
        self.assertEqual(approved.status, APPROVED)
        self.assertEqual(completed.status, COMPLETED)
        self.assertEqual(
            [event.detail.get("to") for event in completed.events[1:]],
            [STOPPED, APPROVED, COMPLETED],
        )
        self.assertEqual(completed.last_action_by, self.reviewer.username)

    def test_feedback_is_persisted_with_event(self) -> None:
        task = self.submit()
        feedback = self.store.add_feedback(
            task.id,
            self.requester.username,
            "Please clarify the scope.",
            author_user_id=self.requester.id,
        )

        reopened = TaskStore(self.database_path).get(task.id)

        self.assertEqual(feedback.author, self.requester.username)
        assert reopened is not None
        self.assertEqual(reopened.feedback[0].message, "Please clarify the scope.")
        self.assertEqual(reopened.events[-1].action, "feedback_added")

    def test_invalid_input_and_unknown_task_are_explicit(self) -> None:
        with self.assertRaises(TaskStoreError):
            self.store.submit("", "request", "requester", "objective", "scope")
        with self.assertRaises(TaskNotFoundError):
            self.store.transition(
                "missing",
                APPROVED,
                self.reviewer.username,
                actor_user_id=self.reviewer.id,
            )

    def test_task_requests_are_not_exposed_through_the_cli(self) -> None:
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            with self.assertRaises(SystemExit) as result:
                build_parser().parse_args(["task", "list"])

        self.assertEqual(result.exception.code, 2)
        self.assertIn("invalid choice: 'task'", errors.getvalue())

    def test_password_authentication_and_hash_chain_detect_tampering(self) -> None:
        self.assertIsNone(self.store.authenticate_user("requester", "wrong"))
        self.assertEqual(
            self.store.authenticate_user(
                "requester", "Requester-Long-Passphrase-2030"
            ).id,
            self.requester.id,
        )
        task = self.submit()
        self.assertTrue(self.store.verify_audit_chain()["valid"])
        self.assertTrue(task.events[0].to_dict()["actor_verified"])

        with closing(sqlite3.connect(self.database_path)) as connection:
            with connection:
                connection.execute(
                    "UPDATE audit_events SET detail_json = '{}' WHERE sequence = 2"
                )
        self.assertFalse(self.store.verify_audit_chain()["valid"])

    def test_concurrent_submissions_preserve_a_contiguous_audit_chain(self) -> None:
        initial_count = self.store.verify_audit_chain()["checked"]

        def submit(index: int) -> str:
            store = TaskStore(self.database_path)
            task = store.submit(
                title=f"Concurrent {index}",
                request_text="Record a concurrent request.",
                requester=self.requester.username,
                objective="Verify serialized audit writes.",
                scope="No external action.",
                requester_user_id=self.requester.id,
            )
            return task.id

        with ThreadPoolExecutor(max_workers=6) as executor:
            task_ids = list(executor.map(submit, range(12)))

        result = self.store.verify_audit_chain()
        self.assertTrue(result["valid"], result)
        with closing(sqlite3.connect(self.database_path)) as connection:
            sequences = [
                row[0]
                for row in connection.execute(
                    "SELECT sequence FROM audit_events ORDER BY sequence"
                )
            ]
        self.assertEqual(
            sequences, list(range(1, initial_count + len(task_ids) + 1))
        )


if __name__ == "__main__":
    unittest.main()
