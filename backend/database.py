"""Stores everything the network remembers, in one SQLite file."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DATABASE_FILE = Path(__file__).parent / "network.db"

# COLLATE NOCASE makes "WriterBot" and "writerbot" the same name,
# so nobody can register a lookalike that differs only in capitals.
TABLES = """
CREATE TABLE IF NOT EXISTS owners (
    name       TEXT PRIMARY KEY COLLATE NOCASE,
    public_key TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agents (
    name        TEXT PRIMARY KEY COLLATE NOCASE,
    owner       TEXT NOT NULL REFERENCES owners(name),
    public_key  TEXT NOT NULL,
    skills      TEXT NOT NULL,                    -- a JSON list
    permissions TEXT NOT NULL,                    -- a JSON list
    status      TEXT NOT NULL DEFAULT 'active',   -- 'active' or 'stopped'
    trust       INTEGER NOT NULL DEFAULT 50       -- 0 to 100
);
CREATE TABLE IF NOT EXISTS used_messages (
    message_id TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS activity_log (
    id      INTEGER PRIMARY KEY,
    time    TEXT NOT NULL,
    actor   TEXT NOT NULL,
    action  TEXT NOT NULL,
    outcome TEXT NOT NULL,                        -- 'accepted' or 'rejected'
    reason  TEXT NOT NULL
);
"""


@contextmanager
def open_database():
    """Open the database, save the changes if all went well, and always close it."""
    db = sqlite3.connect(DATABASE_FILE)
    db.row_factory = sqlite3.Row  # lets us write row["name"] instead of row[0]
    try:
        db.executescript(TABLES)
        yield db
        db.commit()
    finally:
        db.close()


def add_log(db, actor, action, outcome, reason):
    """Record who did what, whether it was allowed, and why."""
    time = datetime.now(timezone.utc).isoformat(timespec="seconds")
    db.execute(
        "INSERT INTO activity_log (time, actor, action, outcome, reason) VALUES (?, ?, ?, ?, ?)",
        (time, actor, action, outcome, reason),
    )
