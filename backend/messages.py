"""Checks every signed message before the network acts on it."""

import json
import sqlite3
import time

from fastapi import HTTPException
from pydantic import BaseModel, Field

from database import add_log
from identity import signature_is_valid
from trust import punish

MAX_MESSAGE_AGE = 300  # seconds
NAME_RULE = "^[A-Za-z0-9_-]{1,40}$"  # plain letters only, so no lookalike symbols


class SignedMessage(BaseModel):
    message_id: str = Field(max_length=100)
    timestamp: int
    sender: str = Field(pattern=NAME_RULE)
    action: str = Field(max_length=40)
    content: dict
    signature: str


def reject(db, message, status_code, reason, unproven=False, caught=()):
    """Log a refused message, then send the reason back to the sender.

    unproven means we can't be sure the named sender really sent it.
    caught lists the agents that lost trust for it, from punish().
    """
    for agent in caught:
        reason += f". {agent['agent']} loses {-agent['trust_change']} trust"
    add_log(db, message.sender, message.action, "rejected", reason, unproven=unproven, caught=list(caught))
    db.commit()  # save now, because raising an error skips the normal save
    raise HTTPException(status_code, reason)


def reject_rule_breaker(db, message, status_code, reason, agents):
    """Reject a genuine message that breaks a rule. Its signature proves who sent it, so that costs trust."""
    reject(db, message, status_code, reason, caught=punish(db, agents, "broke_rule", f"it broke a rule: {reason}"))


def agents_of(db, owner_name):
    return db.execute("SELECT * FROM agents WHERE owner = ?", (owner_name,)).fetchall()


def punish_forger(db, message, signed_part):
    """If we know the key that really signed this false message, take trust from its holder.

    Only the holder of a key can sign with it, so this is proof, and nobody can fake it to
    hurt an honest agent. Owners have no score, so an owner's forgery counts against its agents.
    """
    def signed_it(member):
        return signature_is_valid(signed_part, message.signature, member["public_key"])

    forgers = [agent for agent in db.execute("SELECT * FROM agents").fetchall() if signed_it(agent)]
    for owner in db.execute("SELECT * FROM owners").fetchall():
        if signed_it(owner):
            forgers += agents_of(db, owner["name"])
    if not forgers:
        return []
    # Resending the same forged message must not punish anyone twice.
    forgery_id = "forged " + bytes.fromhex(message.signature).hex()
    if db.execute("INSERT OR IGNORE INTO used_messages VALUES (?)", (forgery_id,)).rowcount == 0:
        return []
    return punish(db, forgers, "forged", f"its key, or its owner's key, signed a message that claimed to be from {message.sender}")


def check_message(db, message, public_key):
    """Reject the message unless it is genuine, recent and never used before."""
    # exclude_unset: check only what was sent, not the defaults we filled in ourselves.
    signed_part = message.model_dump(exclude={"signature"}, exclude_unset=True)
    if not signature_is_valid(signed_part, message.signature, public_key):
        caught = punish_forger(db, message, signed_part)
        reject(db, message, 401, f"Signature does not match the key of {message.sender}", unproven=True, caught=caught)

    if abs(time.time() - message.timestamp) > MAX_MESSAGE_AGE:
        reject(db, message, 401, "Message is too old, or its clock is wrong", unproven=True)

    try:
        db.execute("INSERT INTO used_messages VALUES (?)", (message.message_id,))
    except sqlite3.IntegrityError:
        reject(db, message, 409, "This message was already used, so it may be a stolen copy", unproven=True)


def find_agent(db, name):
    return db.execute("SELECT * FROM agents WHERE name = ?", (name,)).fetchone()


def check_agent_message(db, message, permission=None):
    """Reject the message unless its agent is genuine, active and has permission.

    The permission has the same name as the action, unless another is given.
    """
    agent = find_agent(db, message.sender)
    if agent is None:
        reject(db, message, 404, f"No agent is called {message.sender}")
    check_message(db, message, agent["public_key"])
    if agent["status"] == "stopped":
        reject(db, message, 403, f"{agent['name']} was stopped by a human")
    if (permission or message.action) not in json.loads(agent["permissions"]):
        reject_rule_breaker(db, message, 403, f"{agent['name']} is not allowed to {message.action}", [agent])
    return agent
