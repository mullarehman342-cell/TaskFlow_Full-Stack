"""TaskFlow: Flask + SQLite task manager with login and REST API."""
import os
import secrets
import sqlite3
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

from flask import Flask, g, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

BASE = Path(__file__).resolve().parent
PRIORITIES = ("low", "medium", "high")
STATUSES = ("todo", "doing", "done")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    priority TEXT NOT NULL DEFAULT 'medium',
    status TEXT NOT NULL DEFAULT 'todo',
    due_date TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def load_secret():
    """Use SECRET_KEY env var, else create a key file once (never committed)."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    key_file = BASE / ".secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
    return key_file.read_text()


def create_app(db_path=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=load_secret(),
        DATABASE=str(db_path or BASE / "taskflow.db"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
    )

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        conn = g.pop("db", None)
        if conn:
            conn.close()

    with app.app_context():
        db().executescript(SCHEMA)

    def error(message, code=400):
        return jsonify(error=message), code

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def text(data, key):
        value = data.get(key, "")
        return value.strip() if isinstance(value, str) else ""

    def login_required(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return error("Please log in first.", 401)
            return view(*args, **kwargs)
        return wrapper

    @app.before_request
    def require_json():
        # Blocks cross-site HTML form posts (simple CSRF protection).
        if request.path.startswith("/api/") and request.method in ("POST", "PUT", "DELETE"):
            if not request.is_json:
                return error("Content-Type must be application/json.", 415)

    def start_session(user):
        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        return {"id": user["id"], "name": user["name"], "email": user["email"]}

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.post("/api/register")
    def register():
        data = body()
        name, email = text(data, "name"), text(data, "email").lower()
        password = data.get("password")
        if not name or len(name) > 50:
            return error("Name is required (max 50 characters).")
        if "@" not in email or len(email) > 120:
            return error("Enter a valid email.")
        if not isinstance(password, str) or len(password) < 6:
            return error("Password must be at least 6 characters.")
        try:
            cur = db().execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            )
            db().commit()
        except sqlite3.IntegrityError:
            return error("This email is already registered.", 409)
        return jsonify(start_session({"id": cur.lastrowid, "name": name, "email": email})), 201

    @app.post("/api/login")
    def login():
        data = body()
        user = db().execute("SELECT * FROM users WHERE email = ?",
                            (text(data, "email").lower(),)).fetchone()
        password = data.get("password")
        if not user or not isinstance(password, str) or not check_password_hash(user["password_hash"], password):
            return error("Wrong email or password.", 401)
        return jsonify(start_session(user))

    @app.post("/api/logout")
    def logout():
        session.clear()
        return jsonify(message="Logged out.")

    @app.get("/api/me")
    @login_required
    def me():
        user = db().execute("SELECT id, name, email FROM users WHERE id = ?",
                            (session["user_id"],)).fetchone()
        if not user:
            session.clear()
            return error("Please log in first.", 401)
        return jsonify(dict(user))

    def validate_task(data):
        title, description = text(data, "title"), text(data, "description")
        priority = data.get("priority", "medium")
        status = data.get("status", "todo")
        due = data.get("due_date") or None
        if not title or len(title) > 100:
            return None, "Title is required (max 100 characters)."
        if len(description) > 500:
            return None, "Description is too long (max 500 characters)."
        if priority not in PRIORITIES or status not in STATUSES:
            return None, "Invalid priority or status."
        if due:
            try:
                due = date.fromisoformat(due).isoformat()
            except (ValueError, TypeError):
                return None, "Due date must be YYYY-MM-DD."
        return (title, description, priority, status, due), None

    def find_task(task_id):
        # user_id check: nobody can read or edit another user's task.
        row = db().execute("SELECT * FROM tasks WHERE id = ? AND user_id = ?",
                           (task_id, session["user_id"])).fetchone()
        return dict(row) if row else None

    @app.get("/api/tasks")
    @login_required
    def list_tasks():
        rows = db().execute(
            """SELECT * FROM tasks WHERE user_id = ?
               ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                        due_date IS NULL, due_date, id DESC""",
            (session["user_id"],)).fetchall()
        return jsonify([dict(r) for r in rows])

    @app.post("/api/tasks")
    @login_required
    def add_task():
        values, problem = validate_task(body())
        if problem:
            return error(problem)
        cur = db().execute(
            "INSERT INTO tasks (title, description, priority, status, due_date, user_id) VALUES (?,?,?,?,?,?)",
            (*values, session["user_id"]))
        db().commit()
        return jsonify(find_task(cur.lastrowid)), 201

    @app.put("/api/tasks/<int:task_id>")
    @login_required
    def update_task(task_id):
        task = find_task(task_id)
        if not task:
            return error("Task not found.", 404)
        values, problem = validate_task({**task, **body()})
        if problem:
            return error(problem)
        db().execute(
            "UPDATE tasks SET title=?, description=?, priority=?, status=?, due_date=? WHERE id=?",
            (*values, task_id))
        db().commit()
        return jsonify(find_task(task_id))

    @app.delete("/api/tasks/<int:task_id>")
    @login_required
    def delete_task(task_id):
        if not find_task(task_id):
            return error("Task not found.", 404)
        db().execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        db().commit()
        return jsonify(message="Task deleted.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
