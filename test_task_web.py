import base64
import tempfile
import unittest
from pathlib import Path

from magent.web import create_app


class TaskWebTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "web.sqlite3"
        self.app = create_app(self.database_path, approval_token="test-token")
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @staticmethod
    def auth_header(username: str = "operator", password: str = "test-token") -> str:
        token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
        return f"Basic {token}"

    @staticmethod
    def task_data():
        return {
            "title": "Check proposal",
            "request_text": "Review the supplied proposal.",
            "requester": "educator",
            "objective": "Prepare a review.",
            "scope": "No external actions.",
        }

    def test_api_persists_submission_feedback_and_approval(self) -> None:
        submitted = self.client.post("/api/tasks", json=self.task_data())
        self.assertEqual(submitted.status_code, 201)
        task_id = submitted.get_json()["id"]
        self.assertEqual(submitted.get_json()["status"], "pending_approval")

        feedback = self.client.post(
            f"/api/tasks/{task_id}/feedback",
            json={"author": "reviewer", "message": "Add the source."},
        )
        self.assertEqual(feedback.status_code, 201)

        unauthorized = self.client.post(f"/api/tasks/{task_id}/approve", json={})
        self.assertEqual(unauthorized.status_code, 401)

        approved = self.client.post(
            f"/api/tasks/{task_id}/approve",
            json={"reason": "Reviewed by a human."},
            headers={"Authorization": self.auth_header()},
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.get_json()["status"], "approved")
        self.assertEqual(approved.get_json()["last_action_by"], "operator")

        reopened_app = create_app(self.database_path, approval_token="test-token")
        reopened_app.config["TESTING"] = True
        persisted = reopened_app.test_client().get(f"/api/tasks/{task_id}")
        self.assertEqual(persisted.status_code, 200)
        body = persisted.get_json()
        self.assertEqual(body["feedback"][0]["message"], "Add the source.")
        self.assertEqual(body["events"][-1]["detail"]["to"], "approved")

    def test_browser_forms_require_csrf_token(self) -> None:
        response = self.client.post("/tasks", data=self.task_data())
        self.assertEqual(response.status_code, 400)

    def test_api_human_decisions_are_disabled_without_token(self) -> None:
        pending = self.client.post("/api/tasks", json=self.task_data()).get_json()
        app_without_token = create_app(self.database_path)
        app_without_token.config["TESTING"] = True

        response = app_without_token.test_client().post(
            f"/api/tasks/{pending['id']}/approve",
            json={},
            headers={"Authorization": self.auth_header()},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            app_without_token.test_client().get(f"/api/tasks/{pending['id']}").get_json()[
                "status"
            ],
            "pending_approval",
        )


if __name__ == "__main__":
    unittest.main()
