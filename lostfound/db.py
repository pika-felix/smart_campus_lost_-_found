import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    student_number TEXT NOT NULL UNIQUE,
    name           TEXT NOT NULL,
    department     TEXT NOT NULL DEFAULT '',
    contact        TEXT NOT NULL DEFAULT '',  -- default contact for forms
    password_hash  TEXT NOT NULL,
    is_admin       INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS reports (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER REFERENCES users(id) ON DELETE SET NULL,
    kind          TEXT NOT NULL CHECK (kind IN ('lost', 'found')),
    title         TEXT NOT NULL,
    category      TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    color         TEXT NOT NULL DEFAULT '',
    place         TEXT NOT NULL DEFAULT '',
    event_time    TEXT,              -- when it was lost / found (local time)
    photo         TEXT,              -- filename in UPLOAD_FOLDER
    status        TEXT NOT NULL DEFAULT 'open'
                  CHECK (status IN ('open', 'claimed', 'returned')),
    contact       TEXT NOT NULL,     -- private: never rendered publicly
    hidden_detail TEXT,              -- private: found reports only
    manage_token  TEXT NOT NULL UNIQUE,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS claims (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    found_id        INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    lost_id         INTEGER REFERENCES reports(id) ON DELETE SET NULL,
    claimant_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    answer          TEXT NOT NULL,   -- owner's answer to the hidden detail
    contact         TEXT NOT NULL,   -- claimant contact, shared on approval
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'approved', 'rejected')),
    claim_token     TEXT NOT NULL UNIQUE,
    created_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_reports_kind_status ON reports(kind, status);
CREATE INDEX IF NOT EXISTS idx_claims_found ON claims(found_id);
"""

# Columns added after the first version; added in place on old databases.
_MIGRATIONS = [
    ("reports", "user_id", "INTEGER REFERENCES users(id) ON DELETE SET NULL"),
    ("claims", "claimant_id", "INTEGER REFERENCES users(id) ON DELETE SET NULL"),
    ("users", "is_admin", "INTEGER NOT NULL DEFAULT 0"),
]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def ensure_admin(username, password):
    """Create the built-in admin account if it doesn't exist yet.

    An existing account keeps its password (so a changed password isn't
    reset on every restart); it only makes sure the account is an admin.
    """
    from werkzeug.security import generate_password_hash
    db = get_db()
    row = db.execute("SELECT id FROM users WHERE student_number = ?", (username,)).fetchone()
    if row is None:
        db.execute("INSERT INTO users (student_number, name, department, password_hash, is_admin)"
                   " VALUES (?, 'Administrator', 'Campus office', ?, 1)",
                   (username, generate_password_hash(password)))
    else:
        db.execute("UPDATE users SET is_admin = 1 WHERE id = ?", (row["id"],))
    db.commit()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    for table, col, decl in _MIGRATIONS:
        cols = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
        if col not in cols:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
    db.commit()
