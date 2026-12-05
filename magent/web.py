"""Flask interface for persistent task submissions and human feedback."""

from __future__ import annotations

import hmac
import os
import secrets
from typing import Any, Dict, Optional, Tuple

from flask import (
    Flask,
    Response,
    abort,
    flash,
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


def create_app(
    database_path: Optional[str] = None,
    approval_token: Optional[str] = None,
) -> Flask:
    """Create the web app, sharing persistent task state through SQLite.

    Approval, rejection, stop, and completion routes require HTTP Basic
    authentication using the configured approval token. The username is
    recorded as the human operator. No task executor is connected to approval.
    """
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("MAGENT_SESSION_SECRET") or secrets.token_hex(32),
        APPROVAL_TOKEN=approval_token
        if approval_token is not None
        else os.environ.get("MAGENT_APPROVAL_TOKEN", ""),
        MAX_CONTENT_LENGTH=64 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
    )
    store = TaskStore(database_path or default_database_path())
    app.extensions["magent_task_store"] = store

    def csrf_token() -> str:
        token = session.get("_csrf_token")
        if token is None:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def check_form_csrf() -> Optional[Response]:
        if request.method == "POST" and not request.path.startswith("/api/"):
            expected = session.get("_csrf_token", "")
            supplied = request.form.get("_csrf_token", "")
            if not expected or not supplied or not hmac.compare_digest(expected, supplied):
                abort(400, description="Form expired or invalid; reload and try again.")
        return None

    def json_body() -> Optional[Dict[str, Any]]:
        if not request.is_json:
            return None
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else None

    def operator_or_error() -> Tuple[Optional[str], Optional[Tuple[Response, int]]]:
        configured_token = app.config["APPROVAL_TOKEN"]
        if not configured_token:
            return None, (
                jsonify(
                    {
                        "error": (
                            "Human approval controls are disabled. Configure "
                            "MAGENT_APPROVAL_TOKEN before enabling them."
                        )
                    }
                ),
                503,
            )
        credentials = request.authorization
        if (
            credentials is None
            or not credentials.username
            or not credentials.password
            or not hmac.compare_digest(credentials.password, configured_token)
        ):
            response = jsonify({"error": "Valid operator credentials are required."})
            response.headers["WWW-Authenticate"] = 'Basic realm="MAgent human approval"'
            return None, (response, 401)
        return credentials.username.strip(), None

    def json_transition(task_id: str, new_status: str) -> Tuple[Response, int]:
        operator, error = operator_or_error()
        if error is not None:
            return error
        data = json_body()
        if data is None:
            return jsonify({"error": "A JSON object body is required."}), 400
        reason = data.get("reason", "")
        try:
            task = store.transition(task_id, new_status, operator or "", reason)
        except TaskNotFoundError as exc:
            return jsonify({"error": str(exc)}), 404
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 409
        return jsonify(task.to_dict()), 200

    def form_transition(task_id: str, new_status: str) -> Response | Tuple[Response, int]:
        operator, error = operator_or_error()
        if error is not None:
            return error
        try:
            store.transition(
                task_id,
                new_status,
                operator or "",
                request.form.get("reason", ""),
            )
        except TaskNotFoundError:
            abort(404)
        except TaskStoreError as exc:
            flash(str(exc), "error")
            return redirect(url_for("task_detail", task_id=task_id))
        flash(f"Task moved to {new_status}.", "success")
        return redirect(url_for("task_detail", task_id=task_id))

    @app.get("/healthz")
    def health() -> Tuple[Response, int]:
        return jsonify({"status": "ok"}), 200

    @app.get("/")
    def index() -> str:
        tasks = store.list(limit=100)
        return render_template(
            "index.html",
            tasks=tasks,
            approval_enabled=bool(app.config["APPROVAL_TOKEN"]),
        )

    @app.post("/tasks")
    def submit_from_form() -> Response:
        try:
            task = store.submit(
                title=request.form.get("title", ""),
                request_text=request.form.get("request_text", ""),
                requester=request.form.get("requester", ""),
                objective=request.form.get("objective", ""),
                scope=request.form.get("scope", ""),
            )
        except TaskStoreError as exc:
            flash(str(exc), "error")
            return redirect(url_for("index"))
        flash("Task submitted. It remains pending until a human approves it.", "success")
        return redirect(url_for("task_detail", task_id=task.id))

    @app.get("/tasks/<task_id>")
    def task_detail(task_id: str) -> str:
        task = store.get(task_id)
        if task is None:
            abort(404)
        return render_template(
            "task_detail.html",
            task=task,
            approval_enabled=bool(app.config["APPROVAL_TOKEN"]),
        )

    @app.post("/tasks/<task_id>/feedback")
    def feedback_from_form(task_id: str) -> Response:
        try:
            store.add_feedback(
                task_id,
                request.form.get("author", ""),
                request.form.get("message", ""),
            )
        except TaskNotFoundError:
            abort(404)
        except TaskStoreError as exc:
            flash(str(exc), "error")
            return redirect(url_for("task_detail", task_id=task_id))
        flash("Feedback recorded.", "success")
        return redirect(url_for("task_detail", task_id=task_id))

    @app.get("/api/tasks")
    def list_tasks() -> Tuple[Response, int]:
        status = request.args.get("status")
        try:
            tasks = store.list(status=status)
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
                requester=data.get("requester", ""),
                objective=data.get("objective", ""),
                scope=data.get("scope", ""),
            )
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(task.to_dict()), 201

    @app.get("/api/tasks/<task_id>")
    def get_task(task_id: str) -> Tuple[Response, int]:
        task = store.get(task_id)
        if task is None:
            return jsonify({"error": f"Unknown task id: {task_id}"}), 404
        return jsonify(task.to_dict()), 200

    @app.post("/api/tasks/<task_id>/feedback")
    def add_feedback(task_id: str) -> Tuple[Response, int]:
        data = json_body()
        if data is None:
            return jsonify({"error": "A JSON object body is required."}), 400
        try:
            feedback = store.add_feedback(
                task_id,
                data.get("author", ""),
                data.get("message", ""),
            )
        except TaskNotFoundError as exc:
            return jsonify({"error": str(exc)}), 404
        except TaskStoreError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(feedback.to_dict()), 201

    @app.post("/api/tasks/<task_id>/approve")
    def approve_task(task_id: str) -> Tuple[Response, int]:
        return json_transition(task_id, APPROVED)

    @app.post("/api/tasks/<task_id>/stop")
    def stop_task(task_id: str) -> Tuple[Response, int]:
        return json_transition(task_id, STOPPED)

    @app.post("/api/tasks/<task_id>/reject")
    def reject_task(task_id: str) -> Tuple[Response, int]:
        return json_transition(task_id, REJECTED)

    @app.post("/api/tasks/<task_id>/complete")
    def complete_task(task_id: str) -> Tuple[Response, int]:
        return json_transition(task_id, COMPLETED)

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
    """Run the web application with Waitress."""
    from waitress import serve

    host = os.environ.get("MAGENT_HOST", "127.0.0.1")
    port = int(os.environ.get("MAGENT_PORT", "8000"))
    serve(create_app(), host=host, port=port, threads=4)


if __name__ == "__main__":
    main()
