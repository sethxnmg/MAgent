import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from magent.schema import initialize_database


class SchemaMigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "legacy.sqlite3"

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path)

    def test_fresh_database_has_latest_schema_and_row_factory(self) -> None:
        with closing(self.connect()) as connection:
            initialize_database(connection)
            self.assertIsInstance(connection.execute("PRAGMA user_version").fetchone(), sqlite3.Row)
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 2)
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(human_decisions)"
                ).fetchall()
            }
            self.assertIn("content_hash", columns)
            self.assertEqual(
                [row["version"] for row in connection.execute(
                    "SELECT version FROM schema_migrations ORDER BY version"
                )],
                [1, 2],
            )

    def test_existing_task_data_survives_migration(self) -> None:
        with closing(self.connect()) as connection:
            connection.execute(
                """
                CREATE TABLE task_requests (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, request_text TEXT NOT NULL,
                    requester TEXT NOT NULL, objective TEXT NOT NULL, scope TEXT NOT NULL,
                    status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    last_action_by TEXT, last_action_at TEXT,
                    last_action_reason TEXT NOT NULL DEFAULT ''
                )
                """
            )
            connection.execute(
                """
                INSERT INTO task_requests (
                    id, title, request_text, requester, objective, scope, status,
                    created_at, updated_at, last_action_reason
                ) VALUES ('legacy-1', 'Legacy task', 'request', 'old-user',
                          'objective', 'scope', 'pending_approval', 'created', 'updated', '')
                """
            )
            connection.commit()
            initialize_database(connection)
            row = connection.execute(
                "SELECT id, title, requester FROM task_requests WHERE id = 'legacy-1'"
            ).fetchone()
            self.assertEqual(
                (row["id"], row["title"], row["requester"]),
                ("legacy-1", "Legacy task", "old-user"),
            )
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 2)

    def test_failed_migration_rolls_back_schema_and_version(self) -> None:
        with closing(self.connect()) as connection:
            with patch(
                "magent.schema._ensure_column",
                side_effect=RuntimeError("simulated migration failure"),
            ):
                with self.assertRaisesRegex(RuntimeError, "simulated"):
                    initialize_database(connection)
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 0)
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            self.assertNotIn("users", tables)
            self.assertNotIn("human_decisions", tables)

    def test_version_two_failure_rolls_back_and_can_be_retried(self) -> None:
        with closing(self.connect()) as connection:
            initialize_database(connection)
            connection.execute(
                "ALTER TABLE human_decisions DROP COLUMN content_hash"
            )
            connection.execute("DELETE FROM schema_migrations WHERE version = 2")
            connection.execute("PRAGMA user_version = 1")
            connection.commit()

            with patch(
                "magent.schema._ensure_column",
                side_effect=RuntimeError("simulated v2 failure"),
            ):
                with self.assertRaisesRegex(RuntimeError, "v2 failure"):
                    initialize_database(connection)
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(human_decisions)"
                ).fetchall()
            }
            self.assertNotIn("content_hash", columns)
            self.assertEqual(
                [
                    row[0]
                    for row in connection.execute(
                        "SELECT version FROM schema_migrations ORDER BY version"
                    ).fetchall()
                ],
                [1],
            )

            initialize_database(connection)
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
