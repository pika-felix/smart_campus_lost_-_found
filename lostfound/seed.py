"""Load the evaluation dataset as demo data (`flask --app lostfound seed`)."""
import json
import secrets
from pathlib import Path

from werkzeug.security import generate_password_hash

from . import vocab
from .db import get_db

DATASET = Path(__file__).resolve().parent.parent / "eval" / "dataset.json"


def _title(r):
    desc = r["description"].split(",")[0].strip()
    return desc[:1].upper() + desc[1:60]


# Local demo accounts (test values only — never real credentials).
DEMO_USERS = [
    ("2610123", "Demo Owner", "Computer Science", "owner@example.edu", "demo123#"),
    ("20260002", "Demo Finder", "Mechanical Engineering", "finder@example.edu", "demo-pass-2"),
]


def seed(path=DATASET):
    """Insert demo users + reports. Lost reports belong to the first demo
    user, found reports to the second. Returns (count, (login, password))."""
    data = json.loads(Path(path).read_text())
    db = get_db()
    ids = []
    for sn, name, dept, contact, pw in DEMO_USERS:
        row = db.execute("SELECT id FROM users WHERE student_number = ?", (sn,)).fetchone()
        if row is None:
            row = db.execute(
                "INSERT INTO users (student_number, name, department, contact, password_hash)"
                " VALUES (?,?,?,?,?) RETURNING id",
                (sn, name, dept, contact, generate_password_hash(pw))).fetchone()
        ids.append(row[0])
    owner = {"lost": ids[0], "found": ids[1]}
    n = 0
    for kind in ("found", "lost"):
        for r in data[kind]:
            hidden = "demo: has initials K.M. written inside" if kind == "found" else None
            db.execute(
                "INSERT INTO reports (user_id, kind, title, category, description, color,"
                " place, event_time, contact, hidden_detail, manage_token)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (owner[kind], kind, _title(r), r["category"] if r["category"] in vocab.CATEGORY_LABELS else "other",
                 r["description"], r["color"], r["place"], r["event_time"] or None,
                 f"demo-{r['id'].lower()}@example.edu", hidden, secrets.token_urlsafe(24)))
            n += 1
    db.commit()
    return n, DEMO_USERS[0][0::4]
