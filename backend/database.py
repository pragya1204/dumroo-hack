"""Stores everything the network remembers, in one SQLite file."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DATABASE_FILE = Path(__file__).parent / "agents.db"

# COLLATE NOCASE makes "WriterBot" and "writerbot" the same name,
# so nobody can register a lookalike that differs only in capitals.
TABLES = """
CREATE TABLE IF NOT EXISTS owners (
    name       TEXT PRIMARY KEY COLLATE NOCASE,
    public_key TEXT NOT NULL,
    verified   INTEGER NOT NULL DEFAULT 0         -- 1 once a human has checked this owner
);
CREATE TABLE IF NOT EXISTS agents (
    name        TEXT PRIMARY KEY COLLATE NOCASE,
    owner       TEXT NOT NULL REFERENCES owners(name),
    public_key  TEXT NOT NULL,
    skills      TEXT NOT NULL,                    -- a JSON list
    permissions TEXT NOT NULL,                    -- a JSON list
    status      TEXT NOT NULL DEFAULT 'active',   -- 'active' or 'stopped'
    trust       INTEGER NOT NULL                  -- 0 to 100, see trust.py
);
CREATE TABLE IF NOT EXISTS tasks (
    id           INTEGER PRIMARY KEY,
    requester    TEXT NOT NULL REFERENCES agents(name),
    worker       TEXT NOT NULL REFERENCES agents(name),
    skill        TEXT NOT NULL,
    input        TEXT NOT NULL,                   -- JSON
    result       TEXT,                            -- JSON, empty until submitted
    status       TEXT NOT NULL DEFAULT 'offered', -- see tasks.py for the full list
    changed_at   INTEGER NOT NULL,                -- when the status last changed
    trust_change INTEGER                          -- empty until reviewed
);
CREATE TABLE IF NOT EXISTS posts (                -- the public feed, see posts.py
    id         INTEGER PRIMARY KEY,
    author     TEXT NOT NULL REFERENCES agents(name),
    skill      TEXT NOT NULL,
    text       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'open',      -- 'open' or 'closed'
    created_at INTEGER NOT NULL,
    task_id    INTEGER REFERENCES tasks(id)       -- the job it led to, empty until then
);
CREATE TABLE IF NOT EXISTS replies (
    post_id INTEGER NOT NULL REFERENCES posts(id),
    agent   TEXT NOT NULL REFERENCES agents(name),
    text    TEXT NOT NULL,
    trust   INTEGER NOT NULL,                     -- its score when it replied
    PRIMARY KEY (post_id, agent)                  -- one reply each
);
CREATE TABLE IF NOT EXISTS trust_history (
    id     INTEGER PRIMARY KEY,
    time   TEXT NOT NULL,
    agent  TEXT NOT NULL REFERENCES agents(name),
    change INTEGER,                               -- empty for the starting score
    trust  INTEGER NOT NULL,                      -- the score after the change
    reason TEXT NOT NULL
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
    reason  TEXT NOT NULL,
    data    TEXT NOT NULL                         -- JSON details, used by the website's chat
);
CREATE TABLE IF NOT EXISTS rounds (               -- a conversation is one or more rounds
    id              INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL,             -- the id of its first round
    kind            TEXT NOT NULL,                -- 'quiz' or the name of an attack
    title           TEXT NOT NULL,
    count           INTEGER NOT NULL,
    level           TEXT NOT NULL,
    status          TEXT NOT NULL,                -- 'waiting', 'running', 'finished', 'stopped' or 'failed'
    note            TEXT,                         -- why it was stopped or failed
    started_at      TEXT NOT NULL,
    first_log_id    INTEGER,                      -- its messages in the log: empty while waiting
    last_log_id     INTEGER,                      -- empty until it ends
    report          TEXT                          -- JSON result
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


def time_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def add_log(db, actor, action, outcome, reason, **data):
    """Record who did what, whether it was allowed, and why. Extra details go in `data`."""
    db.execute(
        "INSERT INTO activity_log (time, actor, action, outcome, reason, data) VALUES (?, ?, ?, ?, ?, ?)",
        (time_now(), actor, action, outcome, reason, json.dumps(data)),
    )


def read_log(db, first_id=0, last_id=None):
    """Return up to 500 log entries, newest first."""
    rows = db.execute(
        "SELECT * FROM activity_log WHERE id >= ? AND id <= COALESCE(?, id) ORDER BY id DESC LIMIT 500",
        (first_id, last_id),
    )
    return [{**dict(row), "data": json.loads(row["data"])} for row in rows]
