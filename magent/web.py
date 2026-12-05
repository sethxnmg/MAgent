"""Authenticated Flask interface for task submissions and human feedback."""

from __future__ import annotations

import hmac
import ipaddress
import os
import secrets
from typing import Any, Dict, Optional, Tuple

from flask import (
    Flask,
    Response,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from .tasks import (
    APPROVED,
    COMPLETED,
    REJECTED,
    STOPPED,
    TaskNotFoundError,
    TaskStore,
    TaskStoreError,
    default_database_path,
)


def create_app(database_path: Optional[str] = None) -> Flask:
    """Create the web app with local accounts, roles, and session protection."""
    public_mode = os.environ.get("MAGENT_PUBLIC_MODE", "0") == "1"
    proxy_values = [
        item.strip()
        for item in os.environ.get("MAGENT_TRUSTED_PROXY_CIDRS", "").split(",")
        if item.strip()
    ]
    try:
        trusted_proxies = [
            ipaddress.ip_network(value, strict=False) for value in proxy_values
        ]
    except ValueError as exc:
        raise RuntimeError("Invalid network in MAGENT_TRUSTED_PROXY_CIDRS.") from exc

    session_secret = os.environ.get("MAGENT_SESSION_SECRET")
    if public_mode and (not session_secret or len(session_secret) < 32):
        raise RuntimeError(
            "Public mode requires MAGENT_SESSION_SECRET with at least 32 characters."
        )
    if public_mode and not trusted_proxies:
        raise RuntimeError(
            "Public mode requires explicit MAGENT_TRUSTED_PROXY_CIDRS configuration."
        )

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=session_secret or secrets.token_hex(32),
        PUBLIC_MODE=public_mode,
        TRUSTED_PROXIES=trusted_proxies,
        MAX_CONTENT_LENGTH=64 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=public_mode,
    )
    store = TaskStore(database_path or default_database_path())
    app.extensions["mაგენტ_task_store"] = store

    def csrf_token() -> str:
        token = session.get("_csrf_token")
        if token is None:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def enforce_request_boundaries() -> Optional[Response]:
        if app.config["PUBLIC_MODE"]:
            try:
                remote_ip = ipaddress.ip_address(request.remote_addr or "")
            except ValueError:
                abort(403)
            if not any(
                remote_ip in network for network in app.config["TRUSTED_PROXIES"]
            ):
                abort(403)
            if request.headers.get("X-Forwarded-Proto", "").lower() != "https":
                abort(400, description="Public requests must arrive through HTTPS.")

        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            expected = session.get("_csrf_token", "")
            supplied = request.form.get("_csrf_token", "") or request.headers.get(
                "X-CSRF-Token", ""
            )
            if not expected or not supplied or not hmac.compare_digest(
                expected, supplied
            ):
                abort(400, description="CSRF token is missing or invalid.")

        if request.endpoint in {
            "login",
            "login_form",
            "api_login",
            "csrf_token_endpoint",
            "health",
        }:
            return None

        user_id = session.get("user_id")
        user = store.get_user(user_id) if isinstance(user_id, str) else None
        if user is None or not user.active:
            session.clear()
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("login"))
        g.current_user = user
        return None

    def json_body() -> Optional[Dict[str, Any]]:
        if not request.is_json:
            return None
        value = request.get_json(silent=True)
        return value if isinstance(value, dict) else None

    def can_access_task(task: Any) -> bool:
        return (
            g.current_user.role in {"admin", "reviewer"}
            or task.requester_user_id == g.current_user.id
        )

    def transition(task_id: str, new_status: str) -> Tuple[Response, int]:
        if g.current_user.role not in {"admin", "reviewer"}:
            return jsonify({"error": "Reviewer or administrator role required."}), 403
        data = json_body()
        if data is None:
            return jsonify({"error": "A JSON object body is required."}), 400
        try:
            task = store.transition(
                task_id,
                new_status,
                g.current_user.username,
                data.get("reason", ""),
                actor_user_id=g.current_user.id,
            )
        except TaskNotFoundError as exc:
            return jsonify({"error": str(exc)}), 404
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 409
        return jsonify(task.to_dict()), 200

    def form_transition(
        task_id: str, new_status: str
    ) -> Response | Tuple[Response, int]:
        if g.current_user.role not in {"admin", "reviewer"}:
            abort(403)
        try:
            store.transition(
                task_id,
                new_status,
                g.current_user.username,
                request.form.get("reason", ""),
                actor_user_id=g.current_user.id,
            )
        except TaskNotFoundError:
            abort(404)
        except TaskStoreError as exc:
            flash(str(exc), "error")
            return redirect(url_for("task_detail", task_id=task_id))
        flash(f"Task moved to {new_status}.", "success")
        return redirect(url_for("task_detail", task_id=task_id))

    @app.get("/api/csrf")
    def csrf_token_endpoint() -> Tuple[Response, int]:
        response = jsonify({"csrf_token": csrf_token()})
        response.headers["Cache-Control"] = "no-store"
        return response, 200

    @app.get("/login")
    def login() -> str:
        return render_template("login.html")

    @app.post("/login")
    def login_form() -> Response:
        user = store.authenticate_user(
            request.form.get("username", ""), request.form.get("password", "")
        )
        if user is None:
            flash("Sign-in failed. Check your credentials or contact an administrator.", "error")
            return redirect(url_for("login"))
        session.clear()
        session["user_id"] = user.id
        flash("Signed in.", "success")
        return redirect(url_for("index"))

    @app.post("/api/login")
    def api_login() -> Tuple[Response, int]:
        data = json_body()
        if data is None:
            return jsonify({"error": "A JSON object body is required."}), 400
        user = store.authenticate_user(data.get("username", ""), data.get("password", ""))
        if user is None:
            return jsonify({"error": "Sign-in failed."}), 401
        session.clear()
        session["user_id"] = user.id
        response = jsonify({"user": user.to_dict(), "csrf_token": csrf_token()})
        response.headers["Cache-Control"] = "no-store"
        return response, 200

    @app.post("/logout")
    def logout() -> Response:
        session.clear()
        flash("Signed out.", "success")
        return redirect(url_for("login"))

    @app.post("/api/logout")
    def api_logout() -> Tuple[Response, int]:
        session.clear()
        return jsonify({"status": "signed_out"}), 200

    @app.get("/healthz")
    def health() -> Tuple[Response, int]:
        return jsonify({"status": "ok"}), 200

    @app.get("/")
    def index() -> str:
        can_decide = g.current_user.role in {"admin", "reviewer"}
        tasks = store.list(
            limit=100,
            requester_user_id=None if can_decide else g.current_user.id,
        )
        return render_template(
            "index.html",
            tasks=tasks,
            user=g.current_user,
            can_decide=can_decide,
        )

    @app.post("/tasks")
    def submit_from_form() -> Response:
        try:
            task = store.submit(
                title=request.form.get("title", ""),
                request_text=request.form.get("request_text", ""),
                requester=g.current_user.username,
                objective=request.form.get("objective", ""),
                scope=request.form.get("scope", ""),
                requester_user_id=g.current_user.id,
            )
        except TaskStoreError as exc:
            flash(str(exc), "error")
            return redirect(url_for("index"))
        flash("Task submitted. It remains pending until human review.", "success")
        return redirect(url_for("task_detail", task_id=task.id))

    @app.get("/tasks/<task_id>")
    def task_detail(task_id: str) -> str:
        task = store.get(task_id)
        if task is None or not can_access_task(task):
            abort(404)
        return render_template(
            "task_detail.html",
            task=task,
            user=g.current_user,
            can_decide=g.current_user.role in {"admin", "reviewer"},
        )

    @app.post("/tasks/<task_id>/feedback")
    def feedback_from_form(task_id: str) -> Response:
        task = store.get(task_id)
        if task is None or not can_access_task(task):
            abort(404)
        try:
            store.add_feedback(
                task_id,
                g.current_user.username,
                request.form.get("message", ""),
                author_user_id=g.current_user.id,
            )
        except TaskStoreError as exc:
            flash(str(exc), "error")
            return redirect(url_for("task_detail", task_id=task_id))
        flash("Feedback recorded.", "success")
        return redirect(url_for("task_detail", task_id=task_id))

    @app.get("/api/tasks")
    def list_tasks() -> Tuple[Response, int]:
        can_decide = g.current_user.role in {"admin", "reviewer"}
        try:
            tasks = store.list(
                status=request.args.get("status"),
                requester_user_id=None if can_decide else g.current_user.id,
            )
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify([task.to_dict() for task in tasks]), 200

    @app.post("/api/tasks")
    def submit_task() -> Tuple[Response, int]:
        data = json_body()
        if data is None:
            return jsonify({"error": "A JSON object body is required."}), 400
        try:
            task = store.submit(
                title=data.get("title", ""),
                request_text=data.get("request_text", ""),
                requester=g.current_user.username,
                objective=data.get("objective", ""),
                scope=data.get("scope", ""),
                requester_user_id=g.current_user.id,
            )
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(task.to_dict()), 201

    @app.get("/api/tasks/<task_id>")
    def get_task(task_id: str) -> Tuple[Response, int]:
        task = store.get(task_id)
        if task is None or not can_access_task(task):
            return jsonify({"error": "Unknown task id."}), 404
        return jsonify(task.to_dict()), 200

    @app.post("/api/tasks/<task_id>/feedback")
    def add_feedback(task_id: str) -> Tuple[Response, int]:
        data = json_body()
        if data is None:
            return jsonify({"error": "A JSON object body is required."}), 400
        task = store.get(task_id)
        if task is None or not can_access_task(task):
            return jsonify({"error": "Unknown task id."}), 404
        try:
            feedback = store.add_feedback(
                task_id,
                g.current_user.username,
                data.get("message", ""),
                author_user_id=g.current_user.id,
            )
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(feedback.to_dict()), 201

    @app.post("/api/tasks/<task_id>/approve")
    def approve_task(task_id: str) -> Tuple[Response, int]:
        return transition(task_id, APPROVED)

    @app.post("/api/tasks/<task_id>/stop")
    def stop_task(task_id: str) -> Tuple[Response, int]:
        return transition(task_id, STOPPED)

    @app.post("/api/tasks/<task_id>/reject")
    def reject_task(task_id: str) -> Tuple[Response, int]:
        return transition(task_id, REJECTED)

    @app.post("/api/tasks/<task_id>/complete")
    def complete_task(task_id: str) -> Tuple[Response, int]:
        return transition(task_id, COMPLETED)

    @app.post("/tasks/<task_id>/approve")
    def approve_task_form(task_id: str) -> Response | Tuple[Response, int]:
        return form_transition(task_id, APPROVED)

    @app.post("/tasks/<task_id>/stop")
    def stop_task_form(task_id: str) -> Response | Tuple[Response, int]:
        return form_transition(task_id, STOPPED)

    @app.post("/tasks/<task_id>/reject")
    def reject_task_form(task_id: str) -> Response | Tuple[Response, int]:
        return form_transition(task_id, REJECTED)

    @app.post("/tasks/<task_id>/complete")
    def complete_task_form(task_id: str) -> Response | Tuple[Response, int]:
        return form_transition(task_id, COMPLETED)

    return app


def main() -> None:
    """Run Waitress on the configured listener."""
    from waitress import serve

    host = os.environ.get("MAGENT_HOST", "127.0.0.1")
    port = int(os.environ.get("MAGENT_PORT", "8000"))
    serve(create_app(), host=host, port=port, threads=4)


if __name__ == "__main__":
    main()
