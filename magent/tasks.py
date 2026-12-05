"""Persistent task requests, human decisions, feedback, and event history."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import uuid
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .schema import initialize_database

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
USER_ROLES = frozenset({"admin", "requester", "reviewer"})
_PASSWORD_HASH_ITERATIONS = 310_000
_AUDIT_GENESIS_HASH = "0" * 64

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


@dataclass(frozen=True)
class UserAccount:
    id: str
    username: str
    role: str
    active: bool
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "role": self.role,
            "active": self.active,
            "created_at": self.created_at,
        }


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
    author_user_id: Optional[str] = None

    def to_dict(self) -> Dict[str, str]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "author": self.author,
            "message": self.message,
            "created_at": self.created_at,
            "author_user_id": self.author_user_id,
        }


@dataclass
class TaskEvent:
    id: str
    task_id: str
    action: str
    actor: str
    detail: Dict[str, Any]
    created_at: str
    actor_user_id: Optional[str] = None
    audit_sequence: Optional[int] = None
    event_hash: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "action": self.action,
            "actor": self.actor,
            "detail": self.detail,
            "created_at": self.created_at,
            "actor_user_id": self.actor_user_id,
            "actor_verified": self.actor_user_id is not None,
            "audit_sequence": self.audit_sequence,
            "event_hash": self.event_hash,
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
    requester_user_id: Optional[str] = None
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
            "requester_user_id": self.requester_user_id,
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
        self.database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.database_path), timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA synchronous = FULL")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            initialize_database(connection)
        if os.name != "nt":
            os.chmod(self.database_path, 0o600)

    @staticmethod
    def _normalize_username(username: str) -> str:
        if not isinstance(username, str):
            raise TaskStoreError("username must be a string.")
        normalized = username.strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,63}", normalized):
            raise TaskStoreError(
                "username must be 3-64 characters using letters, numbers, '.', '_' or '-'."
            )
        return normalized

    @staticmethod
    def _hash_password(password: str) -> str:
        if not isinstance(password, str) or not 14 <= len(password) <= 1024:
            raise TaskStoreError("password must be between 14 and 1024 characters.")
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, _PASSWORD_HASH_ITERATIONS
        )
        return "pbkdf2_sha256${}${}${}".format(
            _PASSWORD_HASH_ITERATIONS,
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(digest).decode("ascii"),
        )

    @staticmethod
    def _verify_password(password: str, stored_hash: str) -> bool:
        try:
            algorithm, raw_iterations, salt_text, expected_text = stored_hash.split("$")
            if algorithm != "pbkdf2_sha256":
                return False
            iterations = int(raw_iterations)
            salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
            expected = base64.urlsafe_b64decode(expected_text.encode("ascii"))
            actual = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt, iterations
            )
            return hmac.compare_digest(actual, expected)
        except (AttributeError, ValueError, TypeError):
            return False

    @staticmethod
    def _user_from_row(row: sqlite3.Row) -> UserAccount:
        return UserAccount(
            id=row["id"],
            username=row["username"],
            role=row["role"],
            active=bool(row["active"]),
            created_at=row["created_at"],
        )

    def bootstrap_admin(self, username: str, password: str) -> UserAccount:
        """Create the first administrator once; later provisioning is admin-only."""
        username = self._normalize_username(username)
        password_hash = self._hash_password(password)
        user_id = str(uuid.uuid4())
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                if connection.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                    raise TaskStoreError(
                        "Bootstrap is disabled after the first account is created."
                    )
                connection.execute(
                    """
                    INSERT INTO users (id, username, password_hash, role, created_at, updated_at)
                    VALUES (?, ?, ?, 'admin', ?, ?)
                    """,
                    (user_id, username, password_hash, now, now),
                )
                self._append_audit(
                    connection,
                    actor_user_id=None,
                    actor_label="local-bootstrap",
                    action="admin_bootstrapped",
                    target_type="user",
                    target_id=user_id,
                    detail={"username": username, "role": "admin"},
                    created_at=now,
                )
                row = connection.execute(
                    "SELECT * FROM users WHERE id = ?", (user_id,)
                ).fetchone()
        return self._user_from_row(row)

    def create_user(
        self,
        username: str,
        password: str,
        role: str,
        actor_user_id: str,
    ) -> UserAccount:
        username = self._normalize_username(username)
        password_hash = self._hash_password(password)
        if role not in USER_ROLES:
            raise TaskStoreError(f"Unknown user role: {role}")
        user_id = str(uuid.uuid4())
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = connection.execute(
                    "SELECT role, active FROM users WHERE id = ?", (actor_user_id,)
                ).fetchone()
                if actor is None or not actor["active"] or actor["role"] != "admin":
                    raise TaskStoreError("An active administrator is required.")
                connection.execute(
                    """
                    INSERT INTO users (id, username, password_hash, role, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (user_id, username, password_hash, role, now, now),
                )
                self._append_audit(
                    connection,
                    actor_user_id=actor_user_id,
                    actor_label=username,
                    action="user_created",
                    target_type="user",
                    target_id=user_id,
                    detail={"username": username, "role": role},
                    created_at=now,
                )
                row = connection.execute(
                    "SELECT * FROM users WHERE id = ?", (user_id,)
                ).fetchone()
        return self._user_from_row(row)

    def authenticate_user(
        self, username: str, password: str
    ) -> Optional[UserAccount]:
        if not isinstance(username, str) or not isinstance(password, str):
            return None
        normalized = username.strip().lower()
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ? COLLATE NOCASE",
                (normalized,),
            ).fetchone()
            failures = connection.execute(
                """
                SELECT COUNT(*) AS count FROM login_attempts
                WHERE username = ? COLLATE NOCASE
                  AND succeeded = 0 AND attempted_at >= ?
                """,
                (normalized[:64], datetime.fromtimestamp(
                    datetime.now(timezone.utc).timestamp() - 900, timezone.utc
                ).isoformat()),
            ).fetchone()["count"]
        if failures >= 10 or row is None or not row["active"]:
            self._verify_password(password, self._dummy_password_hash())
            self._record_login_attempt(normalized, False)
            return None
        if not self._verify_password(password, row["password_hash"]):
            self._record_login_attempt(normalized, False)
            return None
        self._record_login_attempt(normalized, True)
        return self._user_from_row(row)

    def _record_login_attempt(self, username: str, succeeded: bool) -> None:
        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO login_attempts (username, attempted_at, succeeded)
                    VALUES (?, ?, ?)
                    """,
                    (username[:64], utc_now(), int(succeeded)),
                )

    @staticmethod
    def _dummy_password_hash() -> str:
        salt = b"MAgent-dummy-salt"
        digest = hashlib.pbkdf2_hmac(
            "sha256", b"not-a-real-password", salt, _PASSWORD_HASH_ITERATIONS
        )
        return "pbkdf2_sha256${}${}${}".format(
            _PASSWORD_HASH_ITERATIONS,
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(digest).decode("ascii"),
        )

    def get_user(self, user_id: str) -> Optional[UserAccount]:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
        return self._user_from_row(row) if row is not None else None

    def users(self) -> List[UserAccount]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM users ORDER BY username COLLATE NOCASE"
            ).fetchall()
        return [self._user_from_row(row) for row in rows]

    def set_user_active(
        self, user_id: str, active: bool, actor_user_id: str
    ) -> UserAccount:
        if not isinstance(active, bool):
            raise TaskStoreError("active must be bool.")
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._require_active_actor(
                    connection, actor_user_id, {"admin"}
                )
                target = connection.execute(
                    "SELECT * FROM users WHERE id = ?", (user_id,)
                ).fetchone()
                if target is None:
                    raise TaskStoreError("Unknown user account.")
                if not active and target["role"] == "admin" and target["active"]:
                    active_admins = connection.execute(
                        "SELECT COUNT(*) AS count FROM users "
                        "WHERE role = 'admin' AND active = 1"
                    ).fetchone()["count"]
                    if active_admins <= 1:
                        raise TaskStoreError("The last active administrator cannot be disabled.")
                connection.execute(
                    "UPDATE users SET active = ?, updated_at = ? WHERE id = ?",
                    (int(active), now, user_id),
                )
                self._append_audit(
                    connection,
                    actor_user_id=actor_user_id,
                    actor_label=actor["username"],
                    action="user_activated" if active else "user_deactivated",
                    target_type="user",
                    target_id=user_id,
                    detail={"active": active},
                    created_at=now,
                )
                updated = connection.execute(
                    "SELECT * FROM users WHERE id = ?", (user_id,)
                ).fetchone()
        return self._user_from_row(updated)

    @staticmethod
    def _append_audit(
        connection: sqlite3.Connection,
        actor_user_id: Optional[str],
        actor_label: str,
        action: str,
        target_type: str,
        target_id: str,
        detail: Dict[str, Any],
        created_at: str,
    ) -> int:
        previous = connection.execute(
            "SELECT sequence, event_hash FROM audit_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        previous_hash = previous["event_hash"] if previous else _AUDIT_GENESIS_HASH
        sequence = (previous["sequence"] + 1) if previous else 1
        payload = {
            "sequence": sequence,
            "actor_user_id": actor_user_id,
            "actor_label": actor_label,
            "actor_verified": actor_user_id is not None,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "detail": detail,
            "created_at": created_at,
            "previous_hash": previous_hash,
        }
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        event_hash = hashlib.sha256(canonical).hexdigest()
        connection.execute(
            """
            INSERT INTO audit_events (
                sequence, actor_user_id, actor_label, actor_verified, action,
                target_type, target_id, detail_json, created_at, previous_hash,
                event_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sequence,
                actor_user_id,
                actor_label,
                int(actor_user_id is not None),
                action,
                target_type,
                target_id,
                json.dumps(detail, sort_keys=True, ensure_ascii=False),
                created_at,
                previous_hash,
                event_hash,
            ),
        )
        return sequence

    def verify_audit_chain(self) -> Dict[str, Any]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM audit_events ORDER BY sequence"
            ).fetchall()
        previous_hash = _AUDIT_GENESIS_HASH
        expected_sequence = 1
        for row in rows:
            payload = {
                "sequence": row["sequence"],
                "actor_user_id": row["actor_user_id"],
                "actor_label": row["actor_label"],
                "actor_verified": bool(row["actor_verified"]),
                "action": row["action"],
                "target_type": row["target_type"],
                "target_id": row["target_id"],
                "detail": json.loads(row["detail_json"]),
                "created_at": row["created_at"],
                "previous_hash": row["previous_hash"],
            }
            canonical = json.dumps(
                payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
            actual_hash = hashlib.sha256(canonical).hexdigest()
            if (
                row["sequence"] != expected_sequence
                or row["previous_hash"] != previous_hash
                or row["event_hash"] != actual_hash
            ):
                return {
                    "valid": False,
                    "failed_sequence": row["sequence"],
                    "checked": expected_sequence - 1,
                }
            previous_hash = row["event_hash"]
            expected_sequence += 1
        return {
            "valid": True,
            "checked": len(rows),
            "checkpoint": {
                "sequence": rows[-1]["sequence"] if rows else 0,
                "hash": previous_hash,
            },
        }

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
        actor_user_id: Optional[str] = None,
    ) -> None:
        audit_sequence = TaskStore._append_audit(
            connection,
            actor_user_id=actor_user_id,
            actor_label=actor,
            action=action,
            target_type="task",
            target_id=task_id,
            detail=detail,
            created_at=created_at,
        )
        connection.execute(
            """
            INSERT INTO task_events (
                id, task_id, action, actor, detail_json, created_at,
                actor_user_id, audit_sequence
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                task_id,
                action,
                actor,
                json.dumps(detail, sort_keys=True, ensure_ascii=False),
                created_at,
                actor_user_id,
                audit_sequence,
            ),
        )

    @staticmethod
    def _require_active_actor(
        connection: sqlite3.Connection,
        actor_user_id: Optional[str],
        allowed_roles: Set[str],
    ) -> sqlite3.Row:
        if not actor_user_id:
            raise TaskStoreError("An authenticated user account is required.")
        row = connection.execute(
            "SELECT id, username, role, active FROM users WHERE id = ?",
            (actor_user_id,),
        ).fetchone()
        if row is None or not row["active"]:
            raise TaskStoreError("An active user account is required.")
        if row["role"] not in allowed_roles:
            raise TaskStoreError("This user role is not permitted to perform the action.")
        return row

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
            requester_user_id=row["requester_user_id"],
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
        requester_user_id: Optional[str] = None,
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
                user = self._require_active_actor(
                    connection, requester_user_id, set(USER_ROLES)
                )
                if requester.strip().lower() != user["username"].lower():
                    raise TaskStoreError("Requester must match the authenticated account.")
                connection.execute(
                    """
                    INSERT INTO task_requests (
                        id, title, request_text, requester, objective, scope,
                        status, created_at, updated_at, requester_user_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        task_id,
                        title,
                        request_text,
                        user["username"],
                        objective,
                        scope,
                        PENDING_APPROVAL,
                        now,
                        now,
                        requester_user_id,
                    ),
                )
                self._event(
                    connection,
                    task_id,
                    "submitted",
                    user["username"],
                    {"status": PENDING_APPROVAL},
                    now,
                    requester_user_id,
                )
        task = self.get(task_id)
        if task is None:
            raise RuntimeError("Submitted task was not available after commit.")
        return task

    def list(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        requester_user_id: Optional[str] = None,
    ) -> List[TaskRequest]:
        if limit < 1 or limit > 500:
            raise TaskStoreError("limit must be between 1 and 500.")
        if status is not None and status not in TASK_STATUSES:
            raise TaskStoreError(f"Unknown task status: {status}")
        query = "SELECT * FROM task_requests"
        parameters: List[Any] = []
        if status is not None:
            query += " WHERE status = ?"
            parameters.append(status)
        if requester_user_id is not None:
            query += " AND " if " WHERE " in query else " WHERE "
            query += "requester_user_id = ?"
            parameters.append(requester_user_id)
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
                SELECT te.*, ae.event_hash
                FROM task_events AS te
                LEFT JOIN audit_events AS ae ON ae.sequence = te.audit_sequence
                WHERE te.task_id = ?
                ORDER BY te.created_at, te.id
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
                author_user_id=item["author_user_id"],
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
                actor_user_id=item["actor_user_id"],
                audit_sequence=item["audit_sequence"],
                event_hash=item["event_hash"],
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
        actor_user_id: Optional[str] = None,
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
                user = self._require_active_actor(
                    connection, actor_user_id, {"admin", "reviewer"}
                )
                if actor.strip().lower() != user["username"].lower():
                    raise TaskStoreError("Actor must match the authenticated account.")
                actor = user["username"]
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
                connection.execute(
                    """
                    INSERT INTO human_decisions (
                        id, object_type, object_id, content_version, decision,
                        actor_user_id, reason, created_at, content_hash
                    ) VALUES (?, 'task', ?, NULL, ?, ?, ?, ?, NULL)
                    """,
                    (
                        str(uuid.uuid4()),
                        task_id,
                        status,
                        actor_user_id,
                        reason,
                        now,
                    ),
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
                    actor_user_id,
                )
        task = self.get(task_id)
        if task is None:
            raise RuntimeError("Updated task was not available after commit.")
        return task

    def add_feedback(
        self,
        task_id: str,
        author: str,
        message: str,
        author_user_id: Optional[str] = None,
    ) -> TaskFeedback:
        author = self._required_text("author", author, 200)
        message = self._required_text("message", message, 10_000)
        feedback_id = str(uuid.uuid4())
        now = utc_now()

        with closing(self._connect()) as connection:
            with connection:
                user = self._require_active_actor(
                    connection, author_user_id, set(USER_ROLES)
                )
                if author.strip().lower() != user["username"].lower():
                    raise TaskStoreError("Feedback author must match the authenticated account.")
                author = user["username"]
                exists = connection.execute(
                    "SELECT 1 FROM task_requests WHERE id = ?", (task_id,)
                ).fetchone()
                if exists is None:
                    raise TaskNotFoundError(f"Unknown task id: {task_id}")
                connection.execute(
                    """
                    INSERT INTO task_feedback (
                        id, task_id, author, message, created_at, author_user_id
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (feedback_id, task_id, author, message, now, author_user_id),
                )
                self._event(
                    connection,
                    task_id,
                    "feedback_added",
                    author,
                    {"feedback_id": feedback_id},
                    now,
                    author_user_id,
                )
        return TaskFeedback(
            feedback_id, task_id, author, message, now, author_user_id
        )
