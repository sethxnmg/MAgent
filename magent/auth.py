"""Network host helpers for the web application.

User authentication and role management are implemented by :mod:`magent.tasks`
so the CLI, web app, and persistent workflow share one account store.
"""

from __future__ import annotations

import os


def _is_loopback_host(host: str = "") -> bool:
    if not host:
        host = os.environ.get("MAGENT_HOST", "127.0.0.1")
    host = host.split(":")[0]
    return host in ("127.0.0.1", "localhost", "::1")
