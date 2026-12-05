"""Versioned SQLite schema for MAgent's persistent workflows."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone


SCHEMA_VERSION = 2


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ensure_column(
    connection: sqlite3.Connection,
    table: str,
    column: str,
    definition: str,
) -> None:
    existing = {
        row["name"]
        for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
    }
    if column not in existing:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def initialize_database(connection: sqlite3.Connection) -> None:
    """Apply schema migrations atomically without discarding legacy task data."""
    connection.row_factory = sqlite3.Row
    connection.execute("BEGIN IMMEDIATE")
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL
            )
            """
        )
        current_version = connection.execute("PRAGMA user_version").fetchone()[0]
        if current_version > SCHEMA_VERSION:
            raise RuntimeError(
                f"Database schema version {current_version} is newer than "
                f"supported version {SCHEMA_VERSION}."
            )

        if current_version < 1:
            statements = (
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('admin', 'requester', 'reviewer')),
                    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    actor_user_id TEXT REFERENCES users(id),
                    actor_label TEXT NOT NULL,
                    actor_verified INTEGER NOT NULL CHECK (actor_verified IN (0, 1)),
                    action TEXT NOT NULL,
                    target_type TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL UNIQUE,
                    CHECK (actor_verified = 0 OR actor_user_id IS NOT NULL)
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS task_requests (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    request_text TEXT NOT NULL,
                    requester TEXT NOT NULL,
                    objective TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (
                        status IN (
                            'pending_approval', 'approved', 'stopped',
                            'rejected', 'completed'
                        )
                    ),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_action_by TEXT,
                    last_action_at TEXT,
                    last_action_reason TEXT NOT NULL DEFAULT ''
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS task_feedback (
                    id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL REFERENCES task_requests(id),
                    author TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS task_events (
                    id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL REFERENCES task_requests(id),
                    action TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS hypotheses (
                    id TEXT PRIMARY KEY,
                    owner_user_id TEXT REFERENCES users(id),
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    boundaries TEXT NOT NULL,
                    objective TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    status TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS research_items (
                    id TEXT PRIMARY KEY,
                    hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
                    item_type TEXT NOT NULL CHECK (item_type IN ('query', 'source')),
                    details_json TEXT NOT NULL,
                    created_by TEXT REFERENCES users(id),
                    created_at TEXT NOT NULL
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS evidence_items (
                    id TEXT PRIMARY KEY,
                    hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
                    source_json TEXT NOT NULL,
                    content TEXT NOT NULL,
                    evidence_type TEXT NOT NULL CHECK (
                        evidence_type IN ('direct', 'indirect')
                    ),
                    stance TEXT NOT NULL CHECK (
                        stance IN ('supporting', 'non_confirming')
                    ),
                    verified INTEGER NOT NULL DEFAULT 0 CHECK (verified IN (0, 1)),
                    content_hash TEXT NOT NULL,
                    created_by TEXT REFERENCES users(id),
                    created_at TEXT NOT NULL
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS evidence_attestations (
                    id TEXT PRIMARY KEY,
                    evidence_id TEXT NOT NULL REFERENCES evidence_items(id),
                    evidence_hash TEXT NOT NULL,
                    attested_by TEXT NOT NULL REFERENCES users(id),
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS findings (
                    id TEXT PRIMARY KEY,
                    hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
                    finding_type TEXT NOT NULL CHECK (
                        finding_type IN (
                            'source_material', 'supported_finding', 'interpretation',
                            'assumption', 'recommendation'
                        )
                    ),
                    content TEXT NOT NULL,
                    evidence_refs_json TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0 CHECK (verified IN (0, 1)),
                    uncertainty TEXT NOT NULL,
                    created_by TEXT REFERENCES users(id),
                    created_at TEXT NOT NULL
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS workflow_steps (
                    hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
                    step INTEGER NOT NULL CHECK (step BETWEEN 1 AND 7),
                    status TEXT NOT NULL CHECK (status IN ('pending', 'completed')),
                    details_json TEXT NOT NULL,
                    completed_by TEXT REFERENCES users(id),
                    created_at TEXT NOT NULL,
                    completed_at TEXT,
                    PRIMARY KEY (hypothesis_id, step)
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS conclusions (
                    id TEXT PRIMARY KEY,
                    hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
                    status TEXT NOT NULL CHECK (
                        status IN ('pending', 'approved', 'rejected', 'withdrawn')
                    ),
                    current_version INTEGER NOT NULL CHECK (current_version > 0),
                    created_by TEXT REFERENCES users(id),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS conclusion_versions (
                    conclusion_id TEXT NOT NULL REFERENCES conclusions(id),
                    version INTEGER NOT NULL CHECK (version > 0),
                    content TEXT NOT NULL,
                    supported_by_json TEXT NOT NULL,
                    uncertainty TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    created_by TEXT REFERENCES users(id),
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (conclusion_id, version)
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS human_decisions (
                    id TEXT PRIMARY KEY,
                    object_type TEXT NOT NULL CHECK (
                        object_type IN ('task', 'conclusion')
                    ),
                    object_id TEXT NOT NULL,
                    content_version INTEGER,
                    decision TEXT NOT NULL,
                    actor_user_id TEXT NOT NULL REFERENCES users(id),
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    CHECK (
                        (object_type = 'conclusion' AND content_version IS NOT NULL)
                        OR (object_type = 'task' AND content_version IS NULL)
                    )
                )
                """,
                """
                CREATE TABLE IF NOT EXISTS login_attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL COLLATE NOCASE,
                    attempted_at TEXT NOT NULL,
                    succeeded INTEGER NOT NULL CHECK (succeeded IN (0, 1))
                )
                """,
                "CREATE INDEX IF NOT EXISTS idx_task_requests_status "
                "ON task_requests(status, created_at DESC)",
                "CREATE INDEX IF NOT EXISTS idx_task_feedback_task "
                "ON task_feedback(task_id, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_task_events_task "
                "ON task_events(task_id, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_audit_events_target "
                "ON audit_events(target_type, target_id, sequence)",
                "CREATE INDEX IF NOT EXISTS idx_evidence_hypothesis "
                "ON evidence_items(hypothesis_id, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_findings_hypothesis "
                "ON findings(hypothesis_id, created_at)",
            )
            for statement in statements:
                connection.execute(statement)

            _ensure_column(
                connection,
                "task_requests",
                "requester_user_id",
                "TEXT REFERENCES users(id)",
            )
            _ensure_column(
                connection,
                "task_feedback",
                "author_user_id",
                "TEXT REFERENCES users(id)",
            )
            _ensure_column(
                connection,
                "task_events",
                "actor_user_id",
                "TEXT REFERENCES users(id)",
            )
            _ensure_column(
                connection,
                "task_events",
                "audit_sequence",
                "INTEGER REFERENCES audit_events(sequence)",
            )
            connection.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (1, _utc_now()),
            )
            connection.execute("PRAGMA user_version = 1")
            current_version = 1

        if current_version < 2:
            _ensure_column(
                connection,
                "human_decisions",
                "content_hash",
                "TEXT",
            )
            connection.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (2, _utc_now()),
            )
            connection.execute("PRAGMA user_version = 2")

        connection.commit()
    except Exception:
        connection.rollback()
        raise
