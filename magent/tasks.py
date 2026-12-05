"""Persistent task requests, human decisions, feedback, and event history."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


PENDING_APPROVAL = "pending_approval"
APPROVED = "approved"
STOPPED = "stopped"
REJECTED = "rejected"
COMPLETED = "completed"
TASK_STATUSES = {
    PENDING_APPROVAL,
    APPROVED,
    STOPPED,
    REJECTED,
    COMPLETED,
}

_ALLOWED_TRANSITIONS: Dict[str, Set[str]] = {
    PENDING_APPROVAL: {APPROVED, STOPPED, REJECTED},
    APPROVED: {STOPPED, COMPLETED},
    STOPPED: {APPROVED, REJECTED},
    REJECTED: set(),
    COMPLETED: set(),
}


class TaskStoreError(ValueError):
    """Raised when a task request or state transition is invalid."""


class TaskNotFoundError(KeyError):
    """Raised when a task request does not exist."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def default_database_path() -> Path:
    configured = os.environ.get("MAGENT_DB_PATH")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".magent" / "tasks.sqlite3"


@dataclass
class TaskFeedback:
    id: str
    task_id: str
    author: str
    message: str
    created_at: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "author": self.author,
            "message": self.message,
            "created_at": self.created_at,
        }


@dataclass
class TaskEvent:
    id: str
    task_id: str
    action: str
    actor: str
    detail: Dict[str, Any]
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "action": self.action,
            "actor": self.actor,
            "detail": self.detail,
            "created_at": self.created_at,
        }


@dataclass
class TaskRequest:
    id: str
    title: str
    request_text: str
    requester: str
    objective: str
    scope: str
    status: str
    created_at: str
    updated_at: str
    last_action_by: Optional[str] = None
    last_action_at: Optional[str] = None
    last_action_reason: str = ""
    feedback: List[TaskFeedback] = field(default_factory=list)
    events: List[TaskEvent] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "request_text": self.request_text,
            "requester": self.requester,
            "objective": self.objective,
            "scope": self.scope,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_action_by": self.last_action_by,
            "last_action_at": self.last_action_at,
            "last_action_reason": self.last_action_reason,
            "feedback": [item.to_dict() for item in self.feedback],
            "events": [item.to_dict() for item in self.events],
        }


class TaskStore:
    """SQLite-backed store for task requests and human-controlled decisions.

    Every connection is short-lived and configured for foreign-key checking.
    Event and feedback rows are inserted through append-only methods; no API
    in this class updates or deletes those history rows.
    """

    def __init__(self, database_path: Optional[str | Path] = None) -> None:
        self.database_path = Path(database_path or default_database_path()).expanduser()
        if str(self.database_path) == ":memory:":
            raise TaskStoreError("A file-backed database is required for persistent state.")
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.database_path), timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            with connection:
                connection.executescript(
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
                    );
                    CREATE TABLE IF NOT EXISTS task_feedback (
                        id TEXT PRIMARY KEY,
                        task_id TEXT NOT NULL REFERENCES task_requests(id),
                        author TEXT NOT NULL,
                        message TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS task_events (
                        id TEXT PRIMARY KEY,
                        task_id TEXT NOT NULL REFERENCES task_requests(id),
                        action TEXT NOT NULL,
                        actor TEXT NOT NULL,
                        detail_json TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_task_requests_status
                        ON task_requests(status, created_at DESC);
                    CREATE INDEX IF NOT EXISTS idx_task_feedback_task
                        ON task_feedback(task_id, created_at);
                    CREATE INDEX IF NOT EXISTS idx_task_events_task
                        ON task_events(task_id, created_at);
                    """
                )

    @staticmethod
    def _required_text(name: str, value: str, max_length: int) -> str:
        if not isinstance(value, str) or not value.strip():
            raise TaskStoreError(f"{name} must be a non-empty string.")
        normalized = value.strip()
        if len(normalized) > max_length:
            raise TaskStoreError(f"{name} must be at most {max_length} characters.")
        return normalized

    @staticmethod
    def _event(
        connection: sqlite3.Connection,
        task_id: str,
        action: str,
        actor: str,
        detail: Dict[str, Any],
        created_at: str,
    ) -> None:
        connection.execute(
            """
            INSERT INTO task_events (id, task_id, action, actor, detail_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                task_id,
                action,
                actor,
                json.dumps(detail, sort_keys=True),
                created_at,
            ),
        )

    @staticmethod
    def _from_row(row: sqlite3.Row) -> TaskRequest:
        return TaskRequest(
            id=row["id"],
            title=row["title"],
            request_text=row["request_text"],
            requester=row["requester"],
            objective=row["objective"],
            scope=row["scope"],
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            last_action_by=row["last_action_by"],
            last_action_at=row["last_action_at"],
            last_action_reason=row["last_action_reason"],
        )

    def submit(
        self,
        title: str,
        request_text: str,
        requester: str,
        objective: str,
        scope: str,
    ) -> TaskRequest:
        title = self._required_text("title", title, 200)
        request_text = self._required_text("request_text", request_text, 20_000)
        requester = self._required_text("requester", requester, 200)
        objective = self._required_text("objective", objective, 2_000)
        scope = self._required_text("scope", scope, 2_000)
        task_id = str(uuid.uuid4())
        now = utc_now()

        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO task_requests (
                        id, title, request_text, requester, objective, scope,
                        status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        task_id,
                        title,
                        request_text,
                        requester,
                        objective,
                        scope,
                        PENDING_APPROVAL,
                        now,
                        now,
                    ),
                )
                self._event(
                    connection,
                    task_id,
                    "submitted",
                    requester,
                    {"status": PENDING_APPROVAL},
                    now,
                )
        task = self.get(task_id)
        if task is None:
            raise RuntimeError("Submitted task was not available after commit.")
        return task

    def list(self, status: Optional[str] = None, limit: int = 100) -> List[TaskRequest]:
        if limit < 1 or limit > 500:
            raise TaskStoreError("limit must be between 1 and 500.")
        if status is not None and status not in TASK_STATUSES:
            raise TaskStoreError(f"Unknown task status: {status}")
        query = "SELECT * FROM task_requests"
        parameters: List[Any] = []
        if status is not None:
            query += " WHERE status = ?"
            parameters.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        parameters.append(limit)

        with closing(self._connect()) as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [self._from_row(row) for row in rows]

    def get(self, task_id: str) -> Optional[TaskRequest]:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM task_requests WHERE id = ?", (task_id,)
            ).fetchone()
            if row is None:
                return None
            task = self._from_row(row)
            feedback_rows = connection.execute(
                "SELECT * FROM task_feedback WHERE task_id = ? ORDER BY created_at, id",
                (task_id,),
            ).fetchall()
            event_rows = connection.execute(
                """
                SELECT * FROM task_events
                WHERE task_id = ?
                ORDER BY created_at, id
                """,
                (task_id,),
            ).fetchall()
        task.feedback = [
            TaskFeedback(
                id=item["id"],
                task_id=item["task_id"],
                author=item["author"],
                message=item["message"],
                created_at=item["created_at"],
            )
            for item in feedback_rows
        ]
        task.events = [
            TaskEvent(
                id=item["id"],
                task_id=item["task_id"],
                action=item["action"],
                actor=item["actor"],
                detail=json.loads(item["detail_json"]),
                created_at=item["created_at"],
            )
            for item in event_rows
        ]
        return task

    def transition(
        self,
        task_id: str,
        status: str,
        actor: str,
        reason: str = "",
    ) -> TaskRequest:
        if status not in TASK_STATUSES:
            raise TaskStoreError(f"Unknown task status: {status}")
        actor = self._required_text("actor", actor, 200)
        if not isinstance(reason, str) or len(reason) > 2_000:
            raise TaskStoreError("reason must be a string of at most 2000 characters.")
        reason = reason.strip()
        now = utc_now()

        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    "SELECT status FROM task_requests WHERE id = ?", (task_id,)
                ).fetchone()
                if row is None:
                    raise TaskNotFoundError(f"Unknown task id: {task_id}")
                previous_status = row["status"]
                if status not in _ALLOWED_TRANSITIONS[previous_status]:
                    raise TaskStoreError(
                        f"Cannot change task {task_id} from {previous_status} to {status}."
                    )
                connection.execute(
                    """
                    UPDATE task_requests
                    SET status = ?, updated_at = ?, last_action_by = ?,
                        last_action_at = ?, last_action_reason = ?
                    WHERE id = ?
                    """,
                    (status, now, actor, now, reason, task_id),
                )
                self._event(
                    connection,
                    task_id,
                    "status_changed",
                    actor,
                    {
                        "from": previous_status,
                        "to": status,
                        "reason": reason,
                    },
                    now,
                )
        task = self.get(task_id)
        if task is None:
            raise RuntimeError("Updated task was not available after commit.")
        return task

    def add_feedback(self, task_id: str, author: str, message: str) -> TaskFeedback:
        author = self._required_text("author", author, 200)
        message = self._required_text("message", message, 10_000)
        feedback_id = str(uuid.uuid4())
        now = utc_now()

        with closing(self._connect()) as connection:
            with connection:
                exists = connection.execute(
                    "SELECT 1 FROM task_requests WHERE id = ?", (task_id,)
                ).fetchone()
                if exists is None:
                    raise TaskNotFoundError(f"Unknown task id: {task_id}")
                connection.execute(
                    """
                    INSERT INTO task_feedback (id, task_id, author, message, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (feedback_id, task_id, author, message, now),
                )
                self._event(
                    connection,
                    task_id,
                    "feedback_added",
                    author,
                    {"feedback_id": feedback_id},
                    now,
                )
        return TaskFeedback(feedback_id, task_id, author, message, now)
