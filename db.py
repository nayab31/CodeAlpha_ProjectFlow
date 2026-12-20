"""
db.py — Backend / data layer for ProjectFlow.

Pure-Python + SQLite (no external services needed), so the whole app can be
uploaded as-is. Handles users, projects, members, tasks, comments,
notifications and an activity log.
"""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.environ.get(
    "PROJECTFLOW_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "projectflow.db")
)

STATUSES = ["To Do", "In Progress", "Review", "Done"]
PRIORITIES = ["Low", "Medium", "High", "Urgent"]
AVATAR_COLORS = ["#6C5CE7", "#00B894", "#E17055", "#0984E3", "#E84393", "#FDCB6E", "#00CEC9", "#D63031"]

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo(os.environ.get("APP_TZ", "Asia/Kolkata"))
except Exception:  # tzdata missing -> fall back to UTC
    LOCAL_TZ = timezone.utc


# --------------------------------------------------------------------------- #
# Connection helpers
# --------------------------------------------------------------------------- #
def _conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def _q(sql, params=(), one=False):
    conn = _conn()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    rows = [dict(r) for r in rows]
    if one:
        return rows[0] if rows else None
    return rows


def _x(sql, params=()):
    conn = _conn()
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


# --------------------------------------------------------------------------- #
# Schema
# --------------------------------------------------------------------------- #
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    pw_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    color TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    emoji TEXT DEFAULT '🚀',
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role TEXT NOT NULL DEFAULT 'member',
    joined_at TEXT NOT NULL,
    PRIMARY KEY (project_id, user_id)
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'To Do',
    priority TEXT NOT NULL DEFAULT 'Medium',
    assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    creator_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    due_date TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    project_id INTEGER,
    task_id INTEGER,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks(project_id);
CREATE INDEX IF NOT EXISTS idx_comments_task ON comments(task_id);
CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_activity_project ON activity(project_id);
"""


def init_db(seed_demo=None):
    conn = _conn()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
    if seed_demo is None:
        seed_demo = os.environ.get("SEED_DEMO", "1") == "1"
    if seed_demo and not _q("SELECT id FROM users LIMIT 1"):
        _seed_demo()


# --------------------------------------------------------------------------- #
# Auth / users
# --------------------------------------------------------------------------- #
def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()


def create_user(username, email, name, password):
    username, email, name = username.strip(), email.strip().lower(), name.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.]{3,20}", username):
        return None, "Username must be 3–20 characters (letters, numbers, _ or .)."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return None, "Please enter a valid email address."
    if not name:
        return None, "Please enter your name."
    if len(password) < 6:
        return None, "Password must be at least 6 characters."
    if _q("SELECT id FROM users WHERE username = ? OR email = ?", (username, email), one=True):
        return None, "That username or email is already registered."
    salt = secrets.token_hex(16)
    color = AVATAR_COLORS[secrets.randbelow(len(AVATAR_COLORS))]
    uid = _x(
        "INSERT INTO users (username, email, name, pw_hash, salt, color, created_at) VALUES (?,?,?,?,?,?,?)",
        (username, email, name, _hash(password, salt), salt, color, _now()),
    )
    return get_user(uid), None


def authenticate(identifier, password):
    row = _q(
        "SELECT * FROM users WHERE username = ? OR email = ?",
        (identifier.strip(), identifier.strip().lower()),
        one=True,
    )
    if not row or not hmac.compare_digest(row["pw_hash"], _hash(password, row["salt"])):
        return None
    return _public_user(row)


def _public_user(row):
    return {k: row[k] for k in ("id", "username", "email", "name", "color")}


def get_user(user_id):
    row = _q("SELECT * FROM users WHERE id = ?", (user_id,), one=True)
    return _public_user(row) if row else None


# --------------------------------------------------------------------------- #
# Projects & members
# --------------------------------------------------------------------------- #
def create_project(owner_id, name, description="", emoji="🚀"):
    pid = _x(
        "INSERT INTO projects (name, description, emoji, owner_id, created_at) VALUES (?,?,?,?,?)",
        (name.strip(), description.strip(), emoji, owner_id, _now()),
    )
    _x(
        "INSERT INTO members (project_id, user_id, role, joined_at) VALUES (?,?,?,?)",
        (pid, owner_id, "owner", _now()),
    )
    log_activity(pid, owner_id, "created the project")
    return pid


def get_project(project_id):
    return _q("SELECT * FROM projects WHERE id = ?", (project_id,), one=True)


def user_projects(user_id):
    return _q(
        """SELECT p.*,
                  (SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id) AS task_count,
                  (SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id AND t.status = 'Done') AS done_count,
                  (SELECT COUNT(*) FROM members m2 WHERE m2.project_id = p.id) AS member_count
           FROM projects p JOIN members m ON m.project_id = p.id
           WHERE m.user_id = ? ORDER BY p.created_at DESC""",
        (user_id,),
    )


def is_member(project_id, user_id):
    return bool(
        _q("SELECT 1 FROM members WHERE project_id = ? AND user_id = ?", (project_id, user_id), one=True)
    )


def project_members(project_id):
    return _q(
        """SELECT u.id, u.username, u.name, u.email, u.color, m.role
           FROM members m JOIN users u ON u.id = m.user_id
           WHERE m.project_id = ? ORDER BY (m.role = 'owner') DESC, u.name""",
        (project_id,),
    )


def add_member(project_id, identifier, actor_id):
    identifier = identifier.strip().lstrip("@")
    if not identifier:
        return False, "Enter a username or email."
    user = _q(
        "SELECT * FROM users WHERE username = ? OR email = ?", (identifier, identifier.lower()), one=True
    )
    if not user:
        return False, f"No user found for “{identifier}”. They need to sign up first."
    if is_member(project_id, user["id"]):
        return False, f"{user['name']} is already in this project."
    _x(
        "INSERT INTO members (project_id, user_id, role, joined_at) VALUES (?,?,?,?)",
        (project_id, user["id"], "member", _now()),
    )
    actor, proj = get_user(actor_id), get_project(project_id)
    log_activity(project_id, actor_id, f"added {user['name']} to the project")
    notify(user["id"], f"{actor['name']} added you to the project “{proj['name']}”", project_id)
    return True, f"{user['name']} was added to the project."


def remove_member(project_id, user_id, actor_id):
    proj = get_project(project_id)
    if proj["owner_id"] != actor_id or user_id == proj["owner_id"]:
        return False
    u = get_user(user_id)
    _x("UPDATE tasks SET assignee_id = NULL WHERE project_id = ? AND assignee_id = ?", (project_id, user_id))
    _x("DELETE FROM members WHERE project_id = ? AND user_id = ?", (project_id, user_id))
    log_activity(project_id, actor_id, f"removed {u['name']} from the project")
    return True


def delete_project(project_id, actor_id):
    proj = get_project(project_id)
    if not proj or proj["owner_id"] != actor_id:
        return False
    _x("DELETE FROM notifications WHERE project_id = ?", (project_id,))
    _x("DELETE FROM projects WHERE id = ?", (project_id,))
    return True


# --------------------------------------------------------------------------- #
# Tasks
# --------------------------------------------------------------------------- #
_ORDER = """ORDER BY CASE t.priority WHEN 'Urgent' THEN 0 WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END,
            COALESCE(t.due_date, '9999-12-31'), t.id"""

_TASK_SELECT = """SELECT t.*, a.name AS assignee_name, a.color AS assignee_color, a.username AS assignee_username,
                         c.name AS creator_name,
                         (SELECT COUNT(*) FROM comments cm WHERE cm.task_id = t.id) AS comment_count
                  FROM tasks t
                  LEFT JOIN users a ON a.id = t.assignee_id
                  LEFT JOIN users c ON c.id = t.creator_id"""


def create_task(project_id, creator_id, title, description="", status="To Do", priority="Medium",
                assignee_id=None, due_date=None):
    now = _now()
    tid = _x(
        """INSERT INTO tasks (project_id, title, description, status, priority, assignee_id, creator_id,
                              due_date, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (project_id, title.strip(), description.strip(), status, priority, assignee_id, creator_id,
         due_date, now, now),
    )
    actor = get_user(creator_id)
    log_activity(project_id, creator_id, f"created task “{title.strip()}”", )
    if assignee_id and assignee_id != creator_id:
        notify(assignee_id, f"{actor['name']} assigned you “{title.strip()}”", project_id, tid)
    return tid


def get_task(task_id):
    return _q(_TASK_SELECT + " WHERE t.id = ?", (task_id,), one=True)


def project_tasks(project_id):
    return _q(_TASK_SELECT + " WHERE t.project_id = ? " + _ORDER, (project_id,))


def user_open_tasks(user_id):
    return _q(
        _TASK_SELECT
        + """ WHERE t.assignee_id = ? AND t.status != 'Done' ORDER BY COALESCE(t.due_date, '9999-12-31'), t.id""",
        (user_id,),
    )


_EDITABLE = {"title", "description", "status", "priority", "assignee_id", "due_date"}


def update_task(task_id, actor_id, **fields):
    old = get_task(task_id)
    if not old:
        return False
    fields = {k: v for k, v in fields.items() if k in _EDITABLE and v != old.get(k)}
    if not fields:
        return True
    if "title" in fields:
        fields["title"] = fields["title"].strip()
    sets = ", ".join(f"{k} = ?" for k in fields) + ", updated_at = ?"
    _x(f"UPDATE tasks SET {sets} WHERE id = ?", (*fields.values(), _now(), task_id))

    actor, title, pid = get_user(actor_id), old["title"], old["project_id"]
    if "status" in fields:
        log_activity(pid, actor_id, f"moved “{title}” to {fields['status']}")
        notify_many([old["assignee_id"], old["creator_id"]], actor_id,
                    f"{actor['name']} moved “{title}” to {fields['status']}", pid, task_id)
    if "assignee_id" in fields:
        new = fields["assignee_id"]
        if new:
            log_activity(pid, actor_id, f"assigned “{title}” to {get_user(new)['name']}")
            notify_many([new], actor_id, f"{actor['name']} assigned you “{title}”", pid, task_id)
        else:
            log_activity(pid, actor_id, f"unassigned “{title}”")
    other = set(fields) - {"status", "assignee_id"}
    if other:
        log_activity(pid, actor_id, f"updated “{title}”")
    return True


def delete_task(task_id, actor_id):
    t = get_task(task_id)
    if not t:
        return False
    proj = get_project(t["project_id"])
    if actor_id not in (t["creator_id"], proj["owner_id"]):
        return False
    _x("DELETE FROM notifications WHERE task_id = ?", (task_id,))
    _x("DELETE FROM tasks WHERE id = ?", (task_id,))
    log_activity(t["project_id"], actor_id, f"deleted task “{t['title']}”")
    return True


# --------------------------------------------------------------------------- #
# Comments
# --------------------------------------------------------------------------- #
def add_comment(task_id, user_id, body):
    body = body.strip()
    if not body:
        return None
    task = get_task(task_id)
    cid = _x(
        "INSERT INTO comments (task_id, user_id, body, created_at) VALUES (?,?,?,?)",
        (task_id, user_id, body, _now()),
    )
    actor = get_user(user_id)
    log_activity(task["project_id"], user_id, f"commented on “{task['title']}”")

    recipients = [task["assignee_id"], task["creator_id"]]
    mentioned = set()
    members = {m["username"].lower(): m["id"] for m in project_members(task["project_id"])}
    for uname in re.findall(r"@([A-Za-z0-9_.]+)", body):
        if uname.lower() in members:
            mentioned.add(members[uname.lower()])
    for uid in mentioned:
        notify_many([uid], user_id, f"{actor['name']} mentioned you on “{task['title']}”",
                    task["project_id"], task_id)
    notify_many([r for r in recipients if r not in mentioned], user_id,
                f"{actor['name']} commented on “{task['title']}”", task["project_id"], task_id)
    return cid


def task_comments(task_id):
    return _q(
        """SELECT c.*, u.name, u.username, u.color FROM comments c
           JOIN users u ON u.id = c.user_id WHERE c.task_id = ? ORDER BY c.id""",
        (task_id,),
    )


# --------------------------------------------------------------------------- #
# Notifications & activity
# --------------------------------------------------------------------------- #
def notify(user_id, message, project_id=None, task_id=None):
    _x(
        "INSERT INTO notifications (user_id, message, project_id, task_id, created_at) VALUES (?,?,?,?,?)",
        (user_id, message, project_id, task_id, _now()),
    )


def notify_many(user_ids, actor_id, message, project_id=None, task_id=None):
    for uid in {u for u in user_ids if u and u != actor_id}:
        notify(uid, message, project_id, task_id)


def user_notifications(user_id, limit=50):
    return _q("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT ?", (user_id, limit))


def unread_count(user_id):
    return _q("SELECT COUNT(*) AS n FROM notifications WHERE user_id = ? AND is_read = 0", (user_id,), one=True)["n"]


def latest_unread(user_id):
    return _q(
        "SELECT * FROM notifications WHERE user_id = ? AND is_read = 0 ORDER BY id DESC LIMIT 1",
        (user_id,), one=True,
    )


def mark_read(notification_id):
    _x("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))


def mark_all_read(user_id):
    _x("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))


def log_activity(project_id, user_id, text):
    _x(
        "INSERT INTO activity (project_id, user_id, text, created_at) VALUES (?,?,?,?)",
        (project_id, user_id, text, _now()),
    )


def project_activity(project_id, limit=40):
    return _q(
        """SELECT a.*, u.name, u.color FROM activity a LEFT JOIN users u ON u.id = a.user_id
           WHERE a.project_id = ? ORDER BY a.id DESC LIMIT ?""",
        (project_id, limit),
    )


def recent_activity_for_user(user_id, limit=12):
    return _q(
        """SELECT a.*, u.name, u.color, p.name AS project_name FROM activity a
           JOIN members m ON m.project_id = a.project_id AND m.user_id = ?
           JOIN projects p ON p.id = a.project_id
           LEFT JOIN users u ON u.id = a.user_id ORDER BY a.id DESC LIMIT ?""",
        (user_id, limit),
    )


# --------------------------------------------------------------------------- #
# Time helpers
# --------------------------------------------------------------------------- #
def _parse(ts):
    return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def time_ago(ts):
    secs = int((datetime.now(timezone.utc) - _parse(ts)).total_seconds())
    if secs < 45:
        return "just now"
    if secs < 3600:
        return f"{max(1, secs // 60)} min ago"
    if secs < 86400:
        return f"{secs // 3600} h ago"
    if secs < 7 * 86400:
        return f"{secs // 86400} d ago"
    return _parse(ts).astimezone(LOCAL_TZ).strftime("%d %b %Y")


def fmt_datetime(ts):
    return _parse(ts).astimezone(LOCAL_TZ).strftime("%d %b %Y, %I:%M %p")


# --------------------------------------------------------------------------- #
# Demo data (only when DB is empty) so the app looks alive on first launch
# --------------------------------------------------------------------------- #
def _seed_demo():
    from datetime import date, timedelta

    demo, _ = create_user("demo", "demo@projectflow.app", "Demo User", "demo123")
    alex, _ = create_user("alex", "alex@projectflow.app", "Alex Sharma", "demo123")
    priya, _ = create_user("priya", "priya@projectflow.app", "Priya Das", "demo123")

    pid = create_project(demo["id"], "Website Redesign",
                         "Revamp the company website with a fresh look and faster performance.", "🎨")
    add_member(pid, "alex", demo["id"])
    add_member(pid, "priya", demo["id"])
    d = lambda n: (date.today() + timedelta(days=n)).isoformat()

    t1 = create_task(pid, demo["id"], "Design new landing page", "Hero section, features grid and pricing.",
                     "In Progress", "High", priya["id"], d(3))
    create_task(pid, demo["id"], "Set up CI/CD pipeline", "Auto-deploy preview builds for every PR.",
                "To Do", "Medium", alex["id"], d(7))
    create_task(pid, alex["id"], "Write copy for About page", "", "Review", "Low", demo["id"], d(2))
    create_task(pid, demo["id"], "Fix mobile navigation bug", "Menu doesn't close after tapping a link.",
                "To Do", "Urgent", alex["id"], d(-1))
    create_task(pid, priya["id"], "Choose colour palette & fonts", "", "Done", "Medium", priya["id"], d(-5))
    add_comment(t1, priya["id"], "First draft of the hero is ready — @demo can you take a look?")
    add_comment(t1, demo["id"], "Looks great! Let's make the CTA button a bit bigger.")

    pid2 = create_project(demo["id"], "Mobile App Launch", "Plan and track the v1.0 launch.", "📱")
    add_member(pid2, "alex", demo["id"])
    create_task(pid2, demo["id"], "Prepare app store screenshots", "", "To Do", "High", alex["id"], d(5))
    create_task(pid2, demo["id"], "Beta testing round 2", "", "In Progress", "Medium", demo["id"], d(10))
