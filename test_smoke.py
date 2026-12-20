"""Quick checks:  python test_smoke.py"""
import os
import tempfile

os.environ["PROJECTFLOW_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
import db  # noqa: E402

db.init_db(seed_demo=False)
a, _ = db.create_user("amy", "amy@x.com", "Amy A", "secret1")
b, _ = db.create_user("bob", "bob@x.com", "Bob B", "secret1")
assert db.authenticate("amy", "secret1") and not db.authenticate("amy", "wrong")
assert db.create_user("amy", "z@x.com", "Dup", "secret1")[1]

pid = db.create_project(a["id"], "Demo", "d", "🚀")
assert db.add_member(pid, "bob", a["id"])[0]
assert db.unread_count(b["id"]) == 1  # added-to-project notification

tid = db.create_task(pid, a["id"], "Task 1", assignee_id=b["id"])
assert db.unread_count(b["id"]) == 2  # + assignment
db.add_comment(tid, b["id"], "hello @amy")
assert db.unread_count(a["id"]) == 1  # mention
db.update_task(tid, a["id"], status="Done")
assert db.get_task(tid)["status"] == "Done"
assert db.task_comments(tid)[0]["body"] == "hello @amy"
assert db.delete_task(tid, a["id"]) and db.delete_project(pid, a["id"])
print("backend OK")
