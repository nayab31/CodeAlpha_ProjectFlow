"""
ProjectFlow — a collaborative project management tool (Trello / Asana style)
built with Streamlit + SQLite.

Run:  streamlit run app.py
"""
import html
from datetime import date

import streamlit as st

import db

st.set_page_config(page_title="ProjectFlow", page_icon="🗂️", layout="wide", initial_sidebar_state="expanded")


@st.cache_resource
def _setup():
    db.init_db()
    return True


_setup()

LIVE_REFRESH_SECONDS = 5  # real-time feel: boards, comments & notifications poll every N seconds

STATUS_META = {
    "To Do": ("#6C5CE7", "📝"),
    "In Progress": ("#0984E3", "⚙️"),
    "Review": ("#E17055", "🔍"),
    "Done": ("#00B894", "✅"),
}
PRIORITY_COLORS = {"Low": "#55EFC4", "Medium": "#74B9FF", "High": "#FDCB6E", "Urgent": "#FF7675"}
EMOJIS = ["🚀", "🎨", "📱", "💻", "📊", "🧪", "📚", "🎯", "🛠️", "🌍", "🔥", "💡"]

# --------------------------------------------------------------------------- #
# Styling
# --------------------------------------------------------------------------- #
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stApp { font-family: 'Inter', sans-serif; }
.stApp { background: linear-gradient(180deg, #F6F5FF 0%, #FFFFFF 40%); }
#MainMenu, footer {visibility: hidden;}
.block-container { padding-top: 1.6rem; max-width: 1400px; }

/* Sidebar */
section[data-testid="stSidebar"] { background: linear-gradient(180deg, #2D2A5A 0%, #4B3F9E 100%); }
section[data-testid="stSidebar"] * { color: #F4F3FF !important; }
section[data-testid="stSidebar"] .stButton > button {
    background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.15);
    border-radius: 10px; text-align: left; justify-content: flex-start; font-weight: 500; }
section[data-testid="stSidebar"] .stButton > button:hover { background: rgba(255,255,255,0.22); }
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.2); }
.brand { font-size: 1.55rem; font-weight: 800; letter-spacing: -0.5px; margin-bottom: .2rem; }
.brand-sub { font-size: .78rem; opacity: .7; margin-bottom: 1rem; }
.userchip { display:flex; align-items:center; gap:10px; background: rgba(255,255,255,0.1);
    padding: 10px 12px; border-radius: 12px; margin-bottom: 10px; }
.side-title { font-size:.72rem; letter-spacing:1.2px; text-transform:uppercase; opacity:.65; margin:14px 0 6px; }

/* Hero */
.hero { background: linear-gradient(120deg, #6C5CE7 0%, #A29BFE 55%, #74B9FF 100%);
    color: white; border-radius: 20px; padding: 28px 34px; margin-bottom: 22px;
    box-shadow: 0 10px 30px rgba(108,92,231,.28); }
.hero h1 { color: white; margin: 0; font-size: 2rem; font-weight: 800; letter-spacing: -0.5px; }
.hero p { margin: 6px 0 0; opacity: .92; font-size: 1.02rem; }

/* Metrics */
.metric { background: white; border-radius: 16px; padding: 18px 20px; border: 1px solid #ECEBFA;
    box-shadow: 0 4px 14px rgba(80,70,160,.07); }
.metric .num { font-size: 2rem; font-weight: 800; color: #3B3486; line-height: 1.1; }
.metric .lbl { color: #7C7A99; font-size: .85rem; font-weight: 500; }

/* Avatars */
.avatar { display:inline-flex; align-items:center; justify-content:center; border-radius:50%;
    color:white !important; font-weight:700; flex-shrink:0; border: 2px solid white; }
.avatar-row .avatar { margin-left:-8px; } .avatar-row .avatar:first-child { margin-left:0; }

/* Project cards */
.proj-banner { border-radius: 14px; padding: 16px 18px; color: white;
    background: linear-gradient(120deg, #6C5CE7, #8E7CF8); margin-bottom: 8px; }
.proj-banner .t { font-size: 1.12rem; font-weight: 700; } .proj-banner .d { font-size:.82rem; opacity:.9; min-height: 2.2em; }

/* Board */
.col-head { border-radius: 12px; padding: 10px 14px; color: white; font-weight: 700;
    display:flex; justify-content:space-between; align-items:center; margin-bottom: 10px; }
.col-head .cnt { background: rgba(255,255,255,.28); border-radius: 20px; padding: 1px 10px; font-size:.82rem; }
.tcard-top { height: 5px; border-radius: 5px; margin-bottom: 8px; }
.tcard-title { font-weight: 650; font-size: .96rem; color: #25224A; margin-bottom: 6px; line-height: 1.3; }
.tcard-desc { color: #7C7A99; font-size: .8rem; margin-bottom: 8px; }
.badge { display:inline-block; font-size:.7rem; font-weight:600; padding:2px 9px; border-radius: 20px; margin-right:4px; }
.tcard-foot { display:flex; justify-content:space-between; align-items:center; margin-top:8px; color:#7C7A99; font-size:.78rem; }
.overdue { color: #D63031 !important; font-weight: 700; }

/* Comments */
.comment { display:flex; gap:12px; margin-bottom: 14px; }
.cbubble { background: white; border: 1px solid #ECEBFA; border-radius: 4px 14px 14px 14px;
    padding: 10px 14px; flex: 1; box-shadow: 0 2px 8px rgba(80,70,160,.05); }
.cmeta { font-size:.78rem; color:#7C7A99; margin-bottom:3px; } .cmeta b { color:#25224A; }
.mention { color:#6C5CE7; font-weight:600; }

/* Lists */
.row-item { background:white; border:1px solid #ECEBFA; border-radius:12px; padding:10px 14px; margin-bottom:8px;
    display:flex; gap:12px; align-items:center; }
.row-item.unread { border-left: 4px solid #6C5CE7; background:#F8F7FF; }
.small-muted { color:#7C7A99; font-size:.78rem; }

/* Auth */
.auth-hero { text-align:center; margin: 2.5rem 0 1.2rem; }
.auth-hero h1 { font-size: 2.8rem; font-weight: 800; background: linear-gradient(120deg,#6C5CE7,#0984E3);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent; margin-bottom: 0; }
.auth-hero p { color:#7C7A99; font-size:1.05rem; }
.feat { text-align:center; padding: 10px; } .feat .ic { font-size: 1.8rem; }
.stButton > button[kind="primary"] { background: linear-gradient(120deg,#6C5CE7,#8E7CF8); border:none; border-radius:10px; font-weight:600; }
.stButton > button { border-radius: 10px; }
</style>
""",
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
esc = html.escape


def go(page, **kw):
    st.session_state.page = page
    for k, v in kw.items():
        st.session_state[k] = v
    st.rerun()


def initials(name):
    parts = (name or "?").split()
    return "".join(p[0] for p in parts[:2]).upper()


def avatar(name, color, size=32):
    return (f'<span class="avatar" style="width:{size}px;height:{size}px;background:{color};'
            f'font-size:{int(size * 0.4)}px">{esc(initials(name))}</span>')


def render_mentions(text):
    import re
    safe = esc(text).replace("\n", "<br>")
    return re.sub(r"@([A-Za-z0-9_.]+)", r'<span class="mention">@\1</span>', safe)


def due_info(task):
    """returns (label, is_overdue)"""
    if not task["due_date"]:
        return None, False
    d = date.fromisoformat(task["due_date"])
    overdue = d < date.today() and task["status"] != "Done"
    return d.strftime("%d %b"), overdue


def hero(title, subtitle):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


user = st.session_state.get("user")


# --------------------------------------------------------------------------- #
# Auth screen
# --------------------------------------------------------------------------- #
def auth_view():
    st.markdown(
        '<div class="auth-hero"><h1>🗂️ ProjectFlow</h1>'
        "<p>Plan together. Ship faster. Collaborate on projects, tasks and ideas in one place.</p></div>",
        unsafe_allow_html=True,
    )
    f1, f2, f3 = st.columns(3)
    for col, ic, t, d in [
        (f1, "📋", "Kanban boards", "Drag work through To Do → Done"),
        (f2, "💬", "Task discussions", "Comment, @mention and decide together"),
        (f3, "🔔", "Live updates", "Instant notifications as things change"),
    ]:
        col.markdown(f'<div class="feat"><div class="ic">{ic}</div><b>{t}</b><br>'
                     f'<span class="small-muted">{d}</span></div>', unsafe_allow_html=True)

    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        with st.container(border=True):
            tab_login, tab_signup = st.tabs(["🔐 Log in", "✨ Sign up"])
            with tab_login:
                with st.form("login_form"):
                    ident = st.text_input("Username or email")
                    pw = st.text_input("Password", type="password")
                    if st.form_submit_button("Log in", type="primary", use_container_width=True):
                        u = db.authenticate(ident, pw)
                        if u:
                            st.session_state.user = u
                            go("dashboard")
                        else:
                            st.error("Invalid username/email or password.")
                st.caption("🧪 Demo accounts: **demo**, **alex** or **priya** — password **demo123**")
            with tab_signup:
                with st.form("signup_form"):
                    name = st.text_input("Full name")
                    c1, c2 = st.columns(2)
                    uname = c1.text_input("Username")
                    email = c2.text_input("Email")
                    pw1 = st.text_input("Password (min 6 chars)", type="password")
                    pw2 = st.text_input("Confirm password", type="password")
                    if st.form_submit_button("Create account", type="primary", use_container_width=True):
                        if pw1 != pw2:
                            st.error("Passwords do not match.")
                        else:
                            u, err = db.create_user(uname, email, name, pw1)
                            if err:
                                st.error(err)
                            else:
                                st.session_state.user = u
                                go("dashboard")


# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
@st.fragment(run_every=LIVE_REFRESH_SECONDS)
def live_badge(uid):
    """Polls notifications; shows unread count and pops a toast for fresh ones."""
    n = db.unread_count(uid)
    latest = db.latest_unread(uid)
    if latest and latest["id"] > st.session_state.get("last_toast_id", 0):
        if "last_toast_id" in st.session_state:  # don't toast the backlog at login
            st.toast(latest["message"], icon="🔔")
        st.session_state.last_toast_id = latest["id"]
    elif "last_toast_id" not in st.session_state:
        st.session_state.last_toast_id = latest["id"] if latest else 0
    st.markdown(f"🔔 **{n}** unread notification{'s' if n != 1 else ''}" if n else "🔔 You're all caught up",
                unsafe_allow_html=True)


def sidebar():
    with st.sidebar:
        st.markdown('<div class="brand">🗂️ ProjectFlow</div><div class="brand-sub">Collaborate • Track • Deliver</div>',
                    unsafe_allow_html=True)
        st.markdown(f'<div class="userchip">{avatar(user["name"], user["color"], 38)}'
                    f'<div><b>{esc(user["name"])}</b><br><span style="opacity:.7;font-size:.78rem">@{esc(user["username"])}</span></div></div>',
                    unsafe_allow_html=True)
        live_badge(user["id"])
        st.markdown('<div class="side-title">Navigate</div>', unsafe_allow_html=True)
        if st.button("🏠  Dashboard", use_container_width=True):
            go("dashboard")
        if st.button("🔔  Notifications", use_container_width=True):
            go("notifications")
        st.markdown('<div class="side-title">My projects</div>', unsafe_allow_html=True)
        for p in db.user_projects(user["id"]):
            if st.button(f"{p['emoji']}  {p['name']}", key=f"side_p_{p['id']}", use_container_width=True):
                go("board", project_id=p["id"])
        st.markdown("---")
        if st.button("🚪  Log out", use_container_width=True):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.rerun()


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
def dashboard_view():
    first = user["name"].split()[0]
    hero(f"Welcome back, {esc(first)} 👋", "Here's what's happening across your projects today.")

    projects = db.user_projects(user["id"])
    my_tasks = db.user_open_tasks(user["id"])
    overdue = [t for t in my_tasks if t["due_date"] and date.fromisoformat(t["due_date"]) < date.today()]
    total_done = sum(p["done_count"] for p in projects)

    cols = st.columns(4)
    for col, num, lbl in zip(cols, [len(projects), len(my_tasks), len(overdue), total_done],
                             ["Projects", "My open tasks", "Overdue", "Tasks completed"]):
        col.markdown(f'<div class="metric"><div class="num">{num}</div><div class="lbl">{lbl}</div></div>',
                     unsafe_allow_html=True)
    st.write("")

    with st.expander("➕  Create a new project", expanded=not projects):
        with st.form("new_project", clear_on_submit=True):
            c1, c2 = st.columns([3, 1])
            name = c1.text_input("Project name *", placeholder="e.g. Marketing Campaign Q1")
            emoji = c2.selectbox("Icon", EMOJIS)
            desc = st.text_area("Description", placeholder="What is this project about?", height=80)
            if st.form_submit_button("Create project", type="primary"):
                if not name.strip():
                    st.error("Please enter a project name.")
                else:
                    pid = db.create_project(user["id"], name, desc, emoji)
                    go("board", project_id=pid)

    left, right = st.columns([2, 1], gap="large")
    with left:
        st.subheader("📁 Your projects")
        if not projects:
            st.info("You have no projects yet — create your first one above!")
        pcols = st.columns(2)
        for i, p in enumerate(projects):
            with pcols[i % 2]:
                with st.container(border=True):
                    st.markdown(f'<div class="proj-banner"><div class="t">{p["emoji"]} {esc(p["name"])}</div>'
                                f'<div class="d">{esc((p["description"] or "No description")[:90])}</div></div>',
                                unsafe_allow_html=True)
                    pct = p["done_count"] / p["task_count"] if p["task_count"] else 0
                    st.progress(pct, text=f"{p['done_count']}/{p['task_count']} tasks done • 👥 {p['member_count']}")
                    if st.button("Open board →", key=f"open_{p['id']}", use_container_width=True):
                        go("board", project_id=p["id"])
    with right:
        st.subheader("✅ My tasks")
        if not my_tasks:
            st.success("Nothing assigned to you. Enjoy! 🎉")
        for t in my_tasks[:8]:
            lbl, od = due_info(t)
            proj = db.get_project(t["project_id"])
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{esc(t['title'])}**  \n<span class='small-muted'>{proj['emoji']} {esc(proj['name'])} • {t['status']}"
                        f"{' • <span class=overdue>⚠ ' + lbl + '</span>' if od else (' • 📅 ' + lbl if lbl else '')}</span>",
                        unsafe_allow_html=True)
            if c2.button("Open", key=f"mt_{t['id']}"):
                go("task", task_id=t["id"], project_id=t["project_id"])
        st.subheader("🕒 Recent activity")
        for a in db.recent_activity_for_user(user["id"], 8):
            st.markdown(f"<div class='small-muted'><b style='color:#25224A'>{esc(a['name'] or 'Someone')}</b> "
                        f"{esc(a['text'])} • {esc(a['project_name'])} • {db.time_ago(a['created_at'])}</div>",
                        unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Board
# --------------------------------------------------------------------------- #
def _move(task_id, new_status):
    db.update_task(task_id, user["id"], status=new_status)


def task_card(t, idx, last_idx):
    color = PRIORITY_COLORS[t["priority"]]
    lbl, od = due_info(t)
    assignee = (avatar(t["assignee_name"], t["assignee_color"], 26) if t["assignee_id"]
                else '<span class="small-muted">Unassigned</span>')
    desc = f'<div class="tcard-desc">{esc(t["description"][:70])}{"…" if len(t["description"]) > 70 else ""}</div>' if t["description"] else ""
    due = f'<span class="{"overdue" if od else ""}">{"⚠" if od else "📅"} {lbl}</span>' if lbl else ""
    with st.container(border=True):
        st.markdown(
            f'<div class="tcard-top" style="background:{color}"></div>'
            f'<div class="tcard-title">{esc(t["title"])}</div>{desc}'
            f'<span class="badge" style="background:{color}33;color:#2d2d2d">{t["priority"]}</span>'
            f'<div class="tcard-foot"><span>{due} &nbsp; 💬 {t["comment_count"]}</span>{assignee}</div>',
            unsafe_allow_html=True,
        )
        b1, b2, b3 = st.columns([1, 1, 2])
        b1.button("◀", key=f"l_{t['id']}", disabled=idx == 0, use_container_width=True,
                  on_click=_move, args=(t["id"], db.STATUSES[idx - 1] if idx else t["status"]))
        b2.button("▶", key=f"r_{t['id']}", disabled=idx == last_idx, use_container_width=True,
                  on_click=_move, args=(t["id"], db.STATUSES[idx + 1] if idx < last_idx else t["status"]))
        if b3.button("Open", key=f"o_{t['id']}", use_container_width=True):
            go("task", task_id=t["id"], project_id=t["project_id"])


@st.fragment(run_every=LIVE_REFRESH_SECONDS)
def live_board(project_id, f_assignee, f_priority, f_search):
    tasks = db.project_tasks(project_id)
    if f_assignee == "Me":
        tasks = [t for t in tasks if t["assignee_id"] == user["id"]]
    elif f_assignee == "Unassigned":
        tasks = [t for t in tasks if not t["assignee_id"]]
    elif f_assignee not in ("Everyone", None):
        tasks = [t for t in tasks if t["assignee_name"] == f_assignee]
    if f_priority:
        tasks = [t for t in tasks if t["priority"] in f_priority]
    if f_search:
        s = f_search.lower()
        tasks = [t for t in tasks if s in t["title"].lower() or s in (t["description"] or "").lower()]

    cols = st.columns(len(db.STATUSES), gap="small")
    last = len(db.STATUSES) - 1
    for i, (col, status) in enumerate(zip(cols, db.STATUSES)):
        items = [t for t in tasks if t["status"] == status]
        c, ic = STATUS_META[status]
        with col:
            st.markdown(f'<div class="col-head" style="background:{c}"><span>{ic} {status}</span>'
                        f'<span class="cnt">{len(items)}</span></div>', unsafe_allow_html=True)
            if not items:
                st.caption("No tasks here")
            for t in items:
                task_card(t, i, last)
    st.caption(f"🔄 Live — auto-refreshes every {LIVE_REFRESH_SECONDS}s so you always see teammates' changes.")


def new_task_form(project_id, members):
    names = {m["name"] + f" (@{m['username']})": m["id"] for m in members}
    with st.expander("➕  Add a task"):
        with st.form(f"new_task_{project_id}", clear_on_submit=True):
            title = st.text_input("Task title *")
            desc = st.text_area("Description", height=80)
            c1, c2, c3 = st.columns(3)
            assignee = c1.selectbox("Assign to", ["Unassigned"] + list(names))
            priority = c2.selectbox("Priority", db.PRIORITIES, index=1)
            status = c3.selectbox("Column", db.STATUSES)
            has_due = st.checkbox("Set a due date")
            due = st.date_input("Due date", value=date.today())
            if st.form_submit_button("Create task", type="primary"):
                if not title.strip():
                    st.error("Task title is required.")
                else:
                    db.create_task(project_id, user["id"], title, desc, status, priority,
                                   names.get(assignee), due.isoformat() if has_due else None)
                    st.rerun()


def team_tab(project, members):
    is_owner = project["owner_id"] == user["id"]
    st.markdown("#### 👥 Team members")
    for m in members:
        c1, c2 = st.columns([5, 1])
        c1.markdown(f'<div class="row-item">{avatar(m["name"], m["color"], 36)}<div><b>{esc(m["name"])}</b> '
                    f'<span class="small-muted">@{esc(m["username"])} • {m["role"]}</span></div></div>',
                    unsafe_allow_html=True)
        if is_owner and m["role"] != "owner":
            if c2.button("Remove", key=f"rm_{m['id']}"):
                db.remove_member(project["id"], m["id"], user["id"])
                st.rerun()
    with st.form("add_member", clear_on_submit=True):
        ident = st.text_input("Invite by username or email", placeholder="e.g. priya or priya@mail.com")
        if st.form_submit_button("Add to project", type="primary"):
            ok, msg = db.add_member(project["id"], ident, user["id"])
            (st.success if ok else st.error)(msg)
            if ok:
                st.rerun()
    if is_owner:
        with st.expander("⚠️ Danger zone"):
            sure = st.checkbox("I understand this permanently deletes the project and all its tasks.")
            if st.button("Delete project", disabled=not sure):
                db.delete_project(project["id"], user["id"])
                go("dashboard")


@st.fragment(run_every=LIVE_REFRESH_SECONDS)
def activity_tab(project_id):
    for a in db.project_activity(project_id):
        st.markdown(f'<div class="row-item">{avatar(a["name"] or "?", a["color"] or "#999", 30)}'
                    f'<div><b>{esc(a["name"] or "Someone")}</b> {esc(a["text"])}<br>'
                    f'<span class="small-muted">{db.time_ago(a["created_at"])}</span></div></div>',
                    unsafe_allow_html=True)


def board_view():
    project = db.get_project(st.session_state.get("project_id"))
    if not project or not db.is_member(project["id"], user["id"]):
        st.warning("Project not found or you don't have access.")
        if st.button("← Back to dashboard"):
            go("dashboard")
        return
    members = db.project_members(project["id"])
    hero(f'{project["emoji"]} {esc(project["name"])}', esc(project["description"] or "No description yet."))

    row = '<div class="avatar-row" style="display:flex">' + "".join(
        avatar(m["name"], m["color"], 34) for m in members) + "</div>"
    st.markdown(row, unsafe_allow_html=True)
    st.write("")

    tab_board, tab_team, tab_activity = st.tabs(["📋 Board", "👥 Team", "📜 Activity"])
    with tab_board:
        new_task_form(project["id"], members)
        f1, f2, f3 = st.columns([1.2, 1.2, 1.6])
        f_assignee = f1.selectbox("Assignee", ["Everyone", "Me", "Unassigned"] + [m["name"] for m in members
                                                                                 if m["id"] != user["id"]])
        f_priority = f2.multiselect("Priority", db.PRIORITIES)
        f_search = f3.text_input("Search", placeholder="🔎 Search tasks…")
        live_board(project["id"], f_assignee, f_priority, f_search)
    with tab_team:
        team_tab(project, members)
    with tab_activity:
        activity_tab(project["id"])


# --------------------------------------------------------------------------- #
# Task detail + comments
# --------------------------------------------------------------------------- #
@st.fragment(run_every=LIVE_REFRESH_SECONDS)
def live_comments(task_id):
    comments = db.task_comments(task_id)
    if not comments:
        st.caption("No comments yet — start the conversation below 👇")
    for c in comments:
        st.markdown(
            f'<div class="comment">{avatar(c["name"], c["color"], 36)}<div class="cbubble">'
            f'<div class="cmeta"><b>{esc(c["name"])}</b> • {db.time_ago(c["created_at"])}</div>'
            f'{render_mentions(c["body"])}</div></div>', unsafe_allow_html=True)


def task_view():
    task = db.get_task(st.session_state.get("task_id"))
    if not task or not db.is_member(task["project_id"], user["id"]):
        st.warning("Task not found or you don't have access.")
        if st.button("← Back to dashboard"):
            go("dashboard")
        return
    project = db.get_project(task["project_id"])
    members = db.project_members(project["id"])

    if st.button(f"← Back to {project['name']}"):
        go("board", project_id=project["id"])

    c, ic = STATUS_META[task["status"]]
    st.markdown(f'<div class="hero"><h1>{esc(task["title"])}</h1>'
                f'<p>{ic} {task["status"]} • Priority: {task["priority"]} • '
                f'Created by {esc(task["creator_name"])} {db.time_ago(task["created_at"])}</p></div>',
                unsafe_allow_html=True)

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("#### 💬 Discussion")
        live_comments(task["id"])
        with st.form(f"comment_{task['id']}", clear_on_submit=True):
            body = st.text_area("Add a comment", placeholder="Write a comment… use @username to mention a teammate",
                                height=90, label_visibility="collapsed")
            if st.form_submit_button("Post comment", type="primary"):
                if body.strip():
                    db.add_comment(task["id"], user["id"], body)
                    st.rerun()
                else:
                    st.warning("Comment can't be empty.")
        st.caption("Mentions: " + ", ".join(f"@{m['username']}" for m in members))

    with right:
        st.markdown("#### ⚙️ Task details")
        names = {f"{m['name']} (@{m['username']})": m["id"] for m in members}
        options = ["Unassigned"] + list(names)
        current = next((k for k, v in names.items() if v == task["assignee_id"]), "Unassigned")
        with st.form(f"edit_{task['id']}"):
            title = st.text_input("Title", task["title"])
            desc = st.text_area("Description", task["description"] or "", height=110)
            s1, s2 = st.columns(2)
            status = s1.selectbox("Status", db.STATUSES, index=db.STATUSES.index(task["status"]))
            priority = s2.selectbox("Priority", db.PRIORITIES, index=db.PRIORITIES.index(task["priority"]))
            assignee = st.selectbox("Assignee", options, index=options.index(current))
            has_due = st.checkbox("Has due date", value=bool(task["due_date"]))
            due = st.date_input("Due date", value=date.fromisoformat(task["due_date"]) if task["due_date"] else date.today())
            if st.form_submit_button("💾 Save changes", type="primary", use_container_width=True):
                if not title.strip():
                    st.error("Title can't be empty.")
                else:
                    db.update_task(task["id"], user["id"], title=title, description=desc.strip(),
                                   status=status, priority=priority, assignee_id=names.get(assignee),
                                   due_date=due.isoformat() if has_due else None)
                    st.toast("Task updated", icon="✅")
                    st.rerun()
        if user["id"] in (task["creator_id"], project["owner_id"]):
            with st.expander("🗑️ Delete task"):
                if st.button("Delete this task permanently"):
                    db.delete_task(task["id"], user["id"])
                    go("board", project_id=project["id"])


# --------------------------------------------------------------------------- #
# Notifications page
# --------------------------------------------------------------------------- #
@st.fragment(run_every=LIVE_REFRESH_SECONDS)
def notification_list():
    notes = db.user_notifications(user["id"])
    if not notes:
        st.info("No notifications yet. You'll see assignments, comments and mentions here.")
    for n in notes:
        c1, c2 = st.columns([6, 1])
        c1.markdown(f'<div class="row-item {"unread" if not n["is_read"] else ""}">'
                    f'{"🔵" if not n["is_read"] else "⚪"}<div>{esc(n["message"])}<br>'
                    f'<span class="small-muted">{db.time_ago(n["created_at"])}</span></div></div>',
                    unsafe_allow_html=True)
        if n["task_id"] and db.get_task(n["task_id"]):
            if c2.button("View", key=f"nv_{n['id']}"):
                db.mark_read(n["id"])
                go("task", task_id=n["task_id"], project_id=n["project_id"])
        elif not n["is_read"]:
            if c2.button("Dismiss", key=f"nd_{n['id']}"):
                db.mark_read(n["id"])
                st.rerun(scope="fragment")


def notifications_view():
    hero("🔔 Notifications", "Assignments, comments, mentions and project updates — all in one feed.")
    if st.button("✔ Mark all as read"):
        db.mark_all_read(user["id"])
        st.rerun()
    notification_list()


# --------------------------------------------------------------------------- #
# Router
# --------------------------------------------------------------------------- #
if not user:
    auth_view()
else:
    sidebar()
    page = st.session_state.get("page", "dashboard")
    {"dashboard": dashboard_view, "board": board_view, "task": task_view,
     "notifications": notifications_view}.get(page, dashboard_view)()
