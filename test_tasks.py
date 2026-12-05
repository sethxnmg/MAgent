import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from magent.cli import main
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

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def submit(self):
        return self.store.submit(
            title="Prepare review",
            request_text="Collect the requested material.",
            requester="requester",
            objective="Support a human review.",
            scope="No external actions.",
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
        stopped = self.store.transition(task.id, STOPPED, "operator-a", "Pause for review")

        with self.assertRaises(TaskStoreError):
            self.store.transition(task.id, COMPLETED, "operator-a")

        approved = self.store.transition(task.id, APPROVED, "operator-b", "Resume")
        completed = self.store.transition(task.id, COMPLETED, "operator-b", "Reviewed")

        self.assertEqual(stopped.status, STOPPED)
        self.assertEqual(approved.status, APPROVED)
        self.assertEqual(completed.status, COMPLETED)
        self.assertEqual(
            [event.detail.get("to") for event in completed.events[1:]],
            [STOPPED, APPROVED, COMPLETED],
        )
        self.assertEqual(completed.last_action_by, "operator-b")

    def test_feedback_is_persisted_with_event(self) -> None:
        task = self.submit()
        feedback = self.store.add_feedback(task.id, "reviewer", "Please clarify the scope.")

        reopened = TaskStore(self.database_path).get(task.id)

        self.assertEqual(feedback.author, "reviewer")
        assert reopened is not None
        self.assertEqual(reopened.feedback[0].message, "Please clarify the scope.")
        self.assertEqual(reopened.events[-1].action, "feedback_added")

    def test_invalid_input_and_unknown_task_are_explicit(self) -> None:
        with self.assertRaises(TaskStoreError):
            self.store.submit("", "request", "requester", "objective", "scope")
        with self.assertRaises(TaskNotFoundError):
            self.store.transition("missing", APPROVED, "operator")

    def test_cli_submit_then_approve_uses_persistent_store(self) -> None:
        output = io.StringIO()
        common = ["--db", str(self.database_path)]
        with contextlib.redirect_stdout(output):
            result = main(
                [
                    "task",
                    "submit",
                    *common,
                    "--title",
                    "CLI request",
                    "--request",
                    "Review this request.",
                    "--requester",
                    "cli-user",
                    "--objective",
                    "Test persistence.",
                    "--scope",
                    "No external action.",
                ]
            )
        self.assertEqual(result, 0)
        task_id = json.loads(output.getvalue())["id"]

        with contextlib.redirect_stdout(io.StringIO()):
            result = main(
                [
                    "task",
                    "approve",
                    task_id,
                    *common,
                    "--operator",
                    "human-reviewer",
                ]
            )

        self.assertEqual(result, 0)
        self.assertEqual(self.store.get(task_id).status, APPROVED)


if __name__ == "__main__":
    unittest.main()
