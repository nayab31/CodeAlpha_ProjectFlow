# 🗂️ ProjectFlow — Collaborative Project Management Tool

A Trello/Asana-style collaboration app built with **Streamlit + SQLite**.

## ✨ Features
- 🔐 **Auth system** – sign up / log in (PBKDF2-hashed passwords)
- 📁 **Group projects** – create projects, invite teammates by username or email
- 📋 **Kanban board** – To Do → In Progress → Review → Done, with filters and search
- 🧩 **Task cards** – priority, due date (overdue highlighting), assignee, description
- 💬 **Task discussion** – comments with `@mentions`
- 🔔 **Notifications** – assignments, status changes, comments, mentions, project invites (with pop-up toasts)
- ⚡ **Real-time updates** – boards, comments, activity and notifications auto-refresh every 5 s over Streamlit's live WebSocket session
- 📜 **Activity feed** per project, dashboard with stats

## 🗂️ Structure
```
projectflow/
├── app.py            # Streamlit UI (all pages)
├── db.py             # Backend: users, projects, tasks, comments, notifications
├── requirements.txt
├── test_smoke.py     # Backend sanity test
└── .streamlit/config.toml   # Theme
```

## ▶️ Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## ☁️ Deploy on Streamlit Community Cloud
1. Upload all these files to a **GitHub repo** (keep `app.py` in the repo root).
2. Go to https://share.streamlit.io → **New app** → pick the repo → main file `app.py` → **Deploy**.

> **Note:** Streamlit Cloud's disk is temporary, so the SQLite data resets when the app restarts/redeploys.
> That's fine for a demo/assignment. For permanent data, point `PROJECTFLOW_DB` to a persistent path or swap SQLite for a hosted DB.

## 🧪 Demo accounts
On first launch the app seeds sample data. Log in with `demo`, `alex` or `priya` — password **`demo123`**.
Open the app in two browser windows (e.g. `demo` and `alex`) to see live updates and notifications.
To start empty, set the env var `SEED_DEMO=0`.

## 🔧 Config (optional env vars)
| Variable | Default | Purpose |
|---|---|---|
| `PROJECTFLOW_DB` | `./projectflow.db` | SQLite file path |
| `SEED_DEMO` | `1` | Seed demo users/projects when DB is empty |
| `APP_TZ` | `Asia/Kolkata` | Timezone for displayed timestamps |
