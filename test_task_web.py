import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from magent.web import create_app


ADMIN_PASSWORD = "Admin-Long-Passphrase-2030"
REQUESTER_PASSWORD = "Requester-Long-Passphrase-2030"
OTHER_REQUESTER_PASSWORD = "Other-Long-Passphrase-2030"
REVIEWER_PASSWORD = "Reviewer-Long-Passphrase-2030"


class TaskWebTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "web.sqlite3"
        self.app = create_app(self.database_path)
        self.app.config["SECRET_KEY"] = "test-session-secret-with-sufficient-length"
        self.app.config["TESTING"] = True
        self.store = self.app.extensions["magent_task_store"]
        self.admin = self.store.bootstrap_admin("admin", ADMIN_PASSWORD)
        self.requester = self.store.create_user(
            "requester", REQUESTER_PASSWORD, "requester", self.admin.id
        )
        self.other_requester = self.store.create_user(
            "requester2", OTHER_REQUESTER_PASSWORD, "requester", self.admin.id
        )
        self.reviewer = self.store.create_user(
            "reviewer", REVIEWER_PASSWORD, "reviewer", self.admin.id
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @staticmethod
    def task_data():
        return {
            "title": "Check proposal",
            "request_text": "Review the supplied proposal.",
            "objective": "Prepare a review.",
            "scope": "No external actions.",
        }

    def login(self, client, username: str, password: str) -> str:
        csrf = client.get("/api/csrf").get_json()["csrf_token"]
        response = client.post(
            "/api/login",
            json={"username": username, "password": password},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(response.status_code, 200)
        return response.get_json()["csrf_token"]

    def test_authentication_covers_data_routes_and_csrf(self) -> None:
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.client.get("/api/tasks").status_code, 401)
        self.assertEqual(self.client.get("/api/tasks/missing").status_code, 401)
        self.assertEqual(self.client.get("/healthz").status_code, 200)

        csrf = self.client.get("/api/csrf").get_json()["csrf_token"]
        unauthenticated = self.client.post(
            "/api/tasks",
            json=self.task_data(),
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(unauthenticated.status_code, 401)

        self.login(self.client, "requester", REQUESTER_PASSWORD)
        missing_csrf = self.client.post("/api/tasks", json=self.task_data())
        self.assertEqual(missing_csrf.status_code, 400)

    def test_role_scoping_and_conclusion_free_task_decisions(self) -> None:
        requester_csrf = self.login(
            self.client, "requester", REQUESTER_PASSWORD
        )
        submitted = self.client.post(
            "/api/tasks",
            json=self.task_data(),
            headers={"X-CSRF-Token": requester_csrf},
        )
        self.assertEqual(submitted.status_code, 201)
        task_id = submitted.get_json()["id"]
        self.assertEqual(submitted.get_json()["requester"], "requester")
        self.assertEqual(
            self.client.post(
                f"/api/tasks/{task_id}/approve",
                json={},
                headers={"X-CSRF-Token": requester_csrf},
            ).status_code,
            403,
        )

        other_client = self.app.test_client()
        other_csrf = self.login(
            other_client, "requester2", OTHER_REQUESTER_PASSWORD
        )
        other_task = other_client.post(
            "/api/tasks",
            json=self.task_data(),
            headers={"X-CSRF-Token": other_csrf},
        ).get_json()
        self.assertEqual(len(self.client.get("/api/tasks").get_json()), 1)
        self.assertEqual(
            self.client.get(f"/api/tasks/{other_task['id']}").status_code, 404
        )

        reviewer_client = self.app.test_client()
        reviewer_csrf = self.login(
            reviewer_client, "reviewer", REVIEWER_PASSWORD
        )
        self.assertEqual(len(reviewer_client.get("/api/tasks").get_json()), 2)
        decision = reviewer_client.post(
            f"/api/tasks/{task_id}/approve",
            json={"reason": "Human review completed."},
            headers={"X-CSRF-Token": reviewer_csrf},
        )
        self.assertEqual(decision.status_code, 200)
        event = decision.get_json()["events"][-1]
        self.assertEqual(event["actor_user_id"], self.reviewer.id)
        self.assertTrue(event["actor_verified"])

    def test_feedback_is_attributed_to_authenticated_account(self) -> None:
        csrf = self.login(self.client, "requester", REQUESTER_PASSWORD)
        task = self.client.post(
            "/api/tasks",
            json=self.task_data(),
            headers={"X-CSRF-Token": csrf},
        ).get_json()
        feedback = self.client.post(
            f"/api/tasks/{task['id']}/feedback",
            json={"message": "Please include limitations."},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(feedback.status_code, 201)
        self.assertEqual(feedback.get_json()["author"], "requester")
        self.assertEqual(feedback.get_json()["author_user_id"], self.requester.id)

    def test_browser_forms_require_csrf_token(self) -> None:
        self.login(self.client, "requester", REQUESTER_PASSWORD)
        response = self.client.post("/tasks", data=self.task_data())
        self.assertEqual(response.status_code, 400)

    def test_public_mode_requires_a_trusted_https_proxy(self) -> None:
        with patch.dict(
            os.environ,
            {
                "MAGENT_PUBLIC_MODE": "1",
                "MAGENT_SESSION_SECRET": "p" * 40,
                "MAGENT_TRUSTED_PROXY_CIDRS": "127.0.0.1/32",
            },
        ):
            public_app = create_app(Path(self.temp_dir.name) / "public.sqlite3")
            public_app.config["TESTING"] = True
            public_client = public_app.test_client()
            rejected = public_client.get(
                "/api/csrf",
                environ_base={"REMOTE_ADDR": "192.0.2.10"},
                headers={"X-Forwarded-Proto": "https"},
            )
            accepted = public_client.get(
                "/api/csrf",
                environ_base={"REMOTE_ADDR": "127.0.0.1"},
                headers={"X-Forwarded-Proto": "https"},
            )
        self.assertEqual(rejected.status_code, 403)
        self.assertEqual(accepted.status_code, 200)


if __name__ == "__main__":
    unittest.main()
