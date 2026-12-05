"""Individual user authentication for the web interface.

Users are stored in the same SQLite database as task records. Passwords are
hashed with PBKDF2-HMAC-SHA256; plaintext passwords are never stored. Two
roles are supported: "admin" (full control) and "operator" (task decisions).
"""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import hashlib
import hmac
import os
import secrets
import sqlite3


VALID_ROLES = ("admin", "operator")


class AuthenticationError(ValueError):
    """Raised when authentication data is invalid."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        200_000,
    )
    return f"pbkdf2_sha256$1:{len(salt)}:{salt}:{digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, _, rest = stored.partition("$")
        if algorithm != "pbkdf2_sha256":
            return False
        count_text, salt_text, digest_text = rest.split(":", 2)
        count = int(count_text)
        expected = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_text),
            count,
        )
        return hmac.compare_digest(expected.hex(), digest_text)
    except (ValueError, TypeError):
        return False


class UserStore:
    """SQLite-backed user registry with role assignment."""

    def __init__(self, database_path) -> None:
        self.database_path = Path(database_path)
        if str(self.database_path) == ":memory:":
            raise AuthenticationError("A file-backed database is required.")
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
                    CREATE TABLE IF NOT EXISTS users (
                        id TEXT PRIMARY KEY,
                        username TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        role TEXT NOT NULL CHECK (role IN ('admin', 'operator')),
                        created_at TEXT NOT NULL
                    );
                    """
                )

    def add_user(self, username: str, password: str, role: str = "operator") -> None:
        if not isinstance(username, str) or not username.strip():
            raise AuthenticationError("username must be a non-empty string.")
        if not isinstance(password, str) or not password:
            raise AuthenticationError("password must be a non-empty string.")
        if role not in VALID_ROLES:
            raise AuthenticationError(f"Unknown role: {role}")
        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO users (id, username, password_hash, role, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        username.strip(),
                        username.strip(),
                        hash_password(password),
                        role,
                        utc_now(),
                    ),
                )

    def authenticate(self, username: str, password: str) -> Optional[dict]:
        if not isinstance(username, str) or not username.strip():
            raise AuthenticationError("username is required.")
        if not isinstance(password, str) or not password:
            raise AuthenticationError("password is required.")
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?", (username.strip(),)
            ).fetchone()
        if row is None or not verify_password(password, row["password_hash"]):
            return None
        return {"username": row["username"], "role": row["role"]}

    def get_user(self, username: str) -> Optional[dict]:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
        if row is None:
            return None
        return {"username": row["username"], "role": row["role"]}

    def user_count(self) -> int:
        with closing(self._connect()) as connection:
            row = connection.execute("SELECT COUNT(*) AS n FROM users").fetchone()
        return int(row["n"])


def _is_loopback_host(host: str = "") -> bool:
    if not host:
        host = os.environ.get("MAGENT_HOST", "127.0.0.1")
    host = host.split(":")[0]
    return host in ("127.0.0.1", "localhost", "::1")