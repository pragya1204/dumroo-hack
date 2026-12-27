"""Checks every signed message before the network acts on it."""

import json
import sqlite3
import time

from fastapi import HTTPException
from pydantic import BaseModel, Field

from database import add_log
from identity import signature_is_valid

MAX_MESSAGE_AGE = 300  # seconds
NAME_RULE = "^[A-Za-z0-9_-]{1,40}$"  # plain letters only, so no lookalike symbols


class SignedMessage(BaseModel):
    message_id: str = Field(max_length=100)
    timestamp: int
    sender: str = Field(pattern=NAME_RULE)
    action: str = Field(max_length=40)
    content: dict
    signature: str


def reject(db, message, status_code, reason, unproven=False):
    """Log a refused message, then send the reason back to the sender.

    unproven means we can't be sure the named sender really sent it.
    """
    add_log(db, message.sender, message.action, "rejected", reason, unproven=unproven)
    db.commit()  # save now, because raising an error skips the normal save
    raise HTTPException(status_code, reason)


def check_message(db, message, public_key):
    """Reject the message unless it is genuine, recent and never used before."""
    # exclude_unset: check only what was sent, not the defaults we filled in ourselves.
    signed_part = message.model_dump(exclude={"signature"}, exclude_unset=True)
    if not signature_is_valid(signed_part, message.signature, public_key):
        reject(db, message, 401, f"Signature does not match the key of {message.sender}", unproven=True)

    if abs(time.time() - message.timestamp) > MAX_MESSAGE_AGE:
        reject(db, message, 401, "Message is too old, or its clock is wrong", unproven=True)

    try:
        db.execute("INSERT INTO used_messages VALUES (?)", (message.message_id,))
    except sqlite3.IntegrityError:
        reject(db, message, 409, "This message was already used, so it may be a stolen copy", unproven=True)


def find_agent(db, name):
    return db.execute("SELECT * FROM agents WHERE name = ?", (name,)).fetchone()


def check_agent_message(db, message):
    """Reject the message unless its agent is genuine, active and has permission."""
    agent = find_agent(db, message.sender)
    if agent is None:
        reject(db, message, 404, f"No agent is called {message.sender}")
    check_message(db, message, agent["public_key"])
    if agent["status"] == "stopped":
        reject(db, message, 403, f"{agent['name']} was stopped by a human")
    if message.action not in json.loads(agent["permissions"]):
        reject(db, message, 403, f"{agent['name']} is not allowed to {message.action}")
    return agent
