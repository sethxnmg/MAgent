"""Flask interface for persistent task submissions and human feedback.

Security model:

* Individual user accounts stored in SQLite; passwords are PBKDF2-hashed.
* Every route that reads or changes task data requires an authenticated session.
* Human decisions require the ``reviewer`` or ``admin`` role; requesters can
  only see their own tasks.
* Unsafe requests (forms and JSON) require a session-bound CSRF token.
* Public deployments must opt in with ``MAGENT_PUBLIC_MODE=1`` and are only
  accepted through a trusted TLS-terminating proxy listed in
  ``MAGENT_TRUSTED_PROXY_CIDRS``. Loopback-only binding stays as the default.
"""

from __future__ import annotations

import hmac
import ipaddress
import os
import secrets
from typing import Any, Dict, Optional, Tuple

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask.typing import ResponseReturnValue
from werkzeug.wrappers import Response

from .tasks import (
    APPROVED,
    COMPLETED,
    REJECTED,
    STOPPED,
    TaskNotFoundError,
    TaskStore,
    TaskStoreError,
    UserAccount,
    default_database_path,
)


def _parse_cidrs(raw: str) -> Tuple[ipaddress._BaseNetwork, ...]:
    networks = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            networks.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            continue
    return tuple(networks)


def create_app(database_path: Optional[str] = None) -> Flask:
    """Create the web app, sharing persistent task state through SQLite."""
    db_path = database_path or default_database_path()
    store = TaskStore(db_path)

    # Bootstrap the first administrator only when credentials are supplied.
    bootstrap_user = os.environ.get("MAGENT_ADMIN_USER")
    bootstrap_pass = os.environ.get("MAGENT_ADMIN_PASSWORD")
    if bootstrap_user and bootstrap_pass and not store.users():
        store.bootstrap_admin(bootstrap_user, bootstrap_pass)

    public_mode = os.environ.get("MAGENT_PUBLIC_MODE", "0") == "1"
    trusted_proxies = _parse_cidrs(os.environ.get("MAGENT_TRUSTED_PROXY_CIDRS", ""))

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("MAGENT_SESSION_SECRET") or secrets.token_hex(32),
        PUBLIC_MODE=public_mode,
        TRUSTED_PROXIES=trusted_proxies,
        REQUIRE_HTTPS=public_mode or os.environ.get("MAGENT_REQUIRE_HTTPS", "0") == "1",
        MAX_CONTENT_LENGTH=64 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=public_mode,
    )
    app.extensions["magent_task_store"] = store

    def current_user() -> Optional[UserAccount]:
        user_id = session.get("_user_id")
        if user_id is None:
            return None
        return store.get_user(user_id)

    def csrf_token() -> str:
        token = session.get("_csrf_token")
        if token is None:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    app.jinja_env.globals["csrf_token"] = csrf_token

    # ---- Request guards -------------------------------------------------

    def _trusted_https() -> bool:
        if not app.config["PUBLIC_MODE"]:
            return True
        remote = request.remote_addr or ""
        try:
            address = ipaddress.ip_address(remote)
        except ValueError:
            return False
        if not any(address in network for network in app.config["TRUSTED_PROXIES"]):
            return False
        return request.headers.get("X-Forwarded-Proto", "").lower() == "https"

    @app.before_request
    def _guard_public_mode() -> Optional[Response]:
        if not _trusted_https():
            abort(403, description="Public deployment requires a trusted HTTPS proxy.")
        return None

    def _supplied_csrf() -> str:
        if request.is_json:
            return request.headers.get("X-CSRF-Token", "")
        return request.form.get("_csrf_token", "")

    @app.before_request
    def _guard_csrf() -> Optional[Response]:
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return None
        expected = session.get("_csrf_token", "")
        supplied = _supplied_csrf()
        if not expected or not supplied or not hmac.compare_digest(expected, supplied):
            abort(400, description="Form expired or invalid; reload and try again.")
        return None

    @app.before_request
    def _guard_login() -> Optional[ResponseReturnValue]:
        if request.path in ("/healthz", "/api/csrf", "/api/login"):
            return None
        if current_user() is None:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("login_form", next=request.path))
        return None

    # ---- Authentication -------------------------------------------------

    @app.get("/api/csrf")
    def api_csrf() -> Tuple[Response, int]:
        return jsonify({"csrf_token": csrf_token()}), 200

    @app.post("/api/login")
    def api_login() -> Tuple[Response, int]:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "A JSON object body is required."}), 400
        username = payload.get("username", "")
        password = payload.get("password", "")
        user = store.authenticate_user(str(username), str(password))
        if user is None:
            return jsonify({"error": "Invalid credentials."}), 401
        session.pop("_csrf_token", None)
        session["_user_id"] = user.id
        return jsonify({"csrf_token": csrf_token(), "user": user.to_dict()}), 200

    @app.route("/auth/login", methods=["GET", "POST"])
    def login_form():
        if request.method == "GET":
            if current_user() is not None:
                return redirect(url_for("index"))
            return render_template("login.html")
        user = store.authenticate_user(
            request.form.get("username", ""), request.form.get("password", "")
        )
        if user is None:
            flash("Invalid credentials.", "error")
            return render_template("login.html"), 401
        session.pop("_csrf_token", None)
        session["_user_id"] = user.id
        next_url = request.form.get("next") or url_for("index")
        return redirect(next_url)

    @app.post("/auth/logout")
    def logout():
        session.pop("_user_id", None)
        session.pop("_csrf_token", None)
        return redirect(url_for("login_form"))

    @app.get("/healthz")
    def health() -> Tuple[Response, int]:
        return jsonify({"status": "ok"}), 200

    # ---- Helpers --------------------------------------------------------

    def json_body() -> Optional[Dict[str, Any]]:
        if not request.is_json:
            return None
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else None

    def _can_view(task) -> bool:
        user = current_user()
        if user is None:
            return False
        return user.role in ("admin", "reviewer") or task.requester_user_id == user.id

    def _can_decide() -> bool:
        user = current_user()
        return bool(user and user.role in ("admin", "reviewer"))

    # ---- HTML routes ----------------------------------------------------

    @app.get("/")
    def index() -> str:
        user = current_user()
        assert user is not None
        if user.role in ("admin", "reviewer"):
            tasks = store.list(limit=100)
        else:
            tasks = store.list(limit=100, requester_user_id=user.id)
        return render_template(
            "index.html",
            tasks=tasks,
            approval_enabled=user.role in ("admin", "reviewer"),
            user=user,
        )

    @app.post("/tasks")
    def submit_from_form() -> Response:
        user = current_user()
        assert user is not None
        try:
            task = store.submit(
                title=request.form.get("title", ""),
                request_text=request.form.get("request_text", ""),
                requester=user.username,
                objective=request.form.get("objective", ""),
                scope=request.form.get("scope", ""),
                requester_user_id=user.id,
            )
        except TaskStoreError as exc:
            flash(str(exc), "error")
            return redirect(url_for("index"))
        flash("Task submitted. It remains pending until a human approves it.", "success")
        return redirect(url_for("task_detail", task_id=task.id))

    @app.get("/tasks/<task_id>")
    def task_detail(task_id: str) -> str:
        task = store.get(task_id)
        if task is None or not _can_view(task):
            abort(404)
        user = current_user()
        return render_template(
            "task_detail.html",
            task=task,
            approval_enabled=bool(user and user.role in ("admin", "reviewer")),
            user=user,
        )

    @app.post("/tasks/<task_id>/feedback")
    def feedback_from_form(task_id: str) -> Response:
        task = store.get(task_id)
        user = current_user()
        assert user is not None
        if task is None or not _can_view(task):
            abort(404)
        try:
            store.add_feedback(
                task_id,
                author=user.username,
                message=request.form.get("message", ""),
                author_user_id=user.id,
            )
        except TaskNotFoundError:
            abort(404)
        except TaskStoreError as exc:
            flash(str(exc), "error")
            return redirect(url_for("task_detail", task_id=task_id))
        flash("Feedback recorded.", "success")
        return redirect(url_for("task_detail", task_id=task_id))

    # ---- JSON API -------------------------------------------------------

    @app.get("/api/tasks")
    def list_tasks() -> Tuple[Response, int]:
        user = current_user()
        assert user is not None
        status = request.args.get("status")
        try:
            if user.role in ("admin", "reviewer"):
                tasks = store.list(status=status)
            else:
                tasks = store.list(status=status, requester_user_id=user.id)
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify([task.to_dict() for task in tasks]), 200

    @app.post("/api/tasks")
    def submit_task() -> Tuple[Response, int]:
        user = current_user()
        assert user is not None
        data = json_body()
        if data is None:
            return jsonify({"error": "A JSON object body is required."}), 400
        try:
            task = store.submit(
                title=data.get("title", ""),
                request_text=data.get("request_text", ""),
                requester=user.username,
                objective=data.get("objective", ""),
                scope=data.get("scope", ""),
                requester_user_id=user.id,
            )
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(task.to_dict()), 201

    @app.get("/api/tasks/<task_id>")
    def get_task(task_id: str) -> Tuple[Response, int]:
        task = store.get(task_id)
        if task is None or not _can_view(task):
            return jsonify({"error": f"Unknown task id: {task_id}"}), 404
        return jsonify(task.to_dict()), 200

    @app.post("/api/tasks/<task_id>/feedback")
    def add_feedback(task_id: str) -> Tuple[Response, int]:
        user = current_user()
        assert user is not None
        data = json_body()
        if data is None:
            return jsonify({"error": "A JSON object body is required."}), 400
        task = store.get(task_id)
        if task is None or not _can_view(task):
            return jsonify({"error": f"Unknown task id: {task_id}"}), 404
        try:
            feedback = store.add_feedback(
                task_id,
                author=user.username,
                message=data.get("message", ""),
                author_user_id=user.id,
            )
        except TaskNotFoundError as exc:
            return jsonify({"error": str(exc)}), 404
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(feedback.to_dict()), 201

    # ---- Decision routes (reviewer or admin only) -----------------------

    def _json_transition(task_id: str, new_status: str) -> Tuple[Response, int]:
        if not _can_decide():
            return jsonify({"error": "Reviewer privileges required."}), 403
        user = current_user()
        assert user is not None
        data = json_body()
        if data is None:
            return jsonify({"error": "A JSON object body is required."}), 400
        try:
            task = store.transition(
                task_id,
                new_status,
                actor=user.username,
                reason=data.get("reason", ""),
                actor_user_id=user.id,
            )
        except TaskNotFoundError as exc:
            return jsonify({"error": str(exc)}), 404
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 409
        return jsonify(task.to_dict()), 200

    @app.post("/api/tasks/<task_id>/approve")
    def approve_task(task_id: str) -> Tuple[Response, int]:
        return _json_transition(task_id, APPROVED)

    @app.post("/api/tasks/<task_id>/stop")
    def stop_task(task_id: str) -> Tuple[Response, int]:
        return _json_transition(task_id, STOPPED)

    @app.post("/api/tasks/<task_id>/reject")
    def reject_task(task_id: str) -> Tuple[Response, int]:
        return _json_transition(task_id, REJECTED)

    @app.post("/api/tasks/<task_id>/complete")
    def complete_task(task_id: str) -> Tuple[Response, int]:
        return _json_transition(task_id, COMPLETED)

    def _form_transition(task_id, new_status: str) -> Response:
        if not _can_decide():
            abort(403)
        user = current_user()
        assert user is not None
        try:
            store.transition(
                task_id,
                new_status,
                actor=user.username,
                reason=request.form.get("reason", ""),
                actor_user_id=user.id,
            )
        except TaskNotFoundError:
            abort(404)
        except TaskStoreError as exc:
            flash(str(exc), "error")
            return redirect(url_for("task_detail", task_id=task_id))
        flash(f"Task moved to {new_status}.", "success")
        return redirect(url_for("task_detail", task_id=task_id))

    @app.post("/tasks/<task_id>/approve")
    def approve_task_form(task_id: str) -> Response:
        return _form_transition(task_id, APPROVED)

    @app.post("/tasks/<task_id>/stop")
    def stop_task_form(task_id: str) -> Response:
        return _form_transition(task_id, STOPPED)

    @app.post("/tasks/<task_id>/reject")
    def reject_task_form(task_id: str) -> Response:
        return _form_transition(task_id, REJECTED)

    @app.post("/tasks/<task_id>/complete")
    def complete_task_form(task_id: str) -> Response:
        return _form_transition(task_id, COMPLETED)

    return app


def main() -> None:
    """Run the web application with Waitress."""
    from waitress import serve

    host = os.environ.get("MAGENT_HOST", "127.0.0.1")
    port = int(os.environ.get("MAGENT_PORT", "8000"))

    app = create_app()
    serve(app, host=host, port=port, threads=4)


if __name__ == "__main__":
    main()