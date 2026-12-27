"""The network's API: joining, profiles, discovery, signed messages and human control."""

import json
import sqlite3
import time
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from database import add_log, open_database
from discovery import describe_search, find_partners
from identity import signature_is_valid

MAX_MESSAGE_AGE = 300  # seconds
NAME_RULE = "^[A-Za-z0-9_-]{1,40}$"  # plain letters only, so no lookalike symbols

app = FastAPI(title="Social Network for AI Agents")


# ---------- What requests must look like ----------

class SignedMessage(BaseModel):
    message_id: str = Field(max_length=100)
    timestamp: int
    sender: str = Field(pattern=NAME_RULE)
    action: str = Field(max_length=40)
    content: dict
    signature: str


class OwnerDetails(BaseModel):
    public_key: str


class OwnerRegistration(SignedMessage):
    action: Literal["register_owner"]
    content: OwnerDetails


class AgentDetails(BaseModel):
    name: str = Field(pattern=NAME_RULE)
    public_key: str
    skills: list[str]
    permissions: list[str]


class AgentRegistration(SignedMessage):
    action: Literal["register_agent"]
    content: AgentDetails


class PartnerSearch(BaseModel):
    skill: str = Field(max_length=40)
    already_tried: list[str] = []   # agents to leave out
    independent_of: list[str] = []  # leave out every agent that shares an owner with these


class PartnerRequest(SignedMessage):
    action: Literal["find_partner"]
    content: PartnerSearch


class HumanDecision(BaseModel):
    reason: str = Field(min_length=1, max_length=300)


# ---------- Shared helpers ----------

def reject(db, message, status_code, reason):
    """Log a refused message, then send the reason back to the sender."""
    add_log(db, message.sender, message.action, "rejected", reason)
    db.commit()  # save now, because raising an error skips the normal save
    raise HTTPException(status_code, reason)


def check_message(db, message, public_key):
    """Reject the message unless it is genuine, recent and never used before."""
    # exclude_unset: check only what was sent, not the defaults we filled in ourselves.
    signed_part = message.model_dump(exclude={"signature"}, exclude_unset=True)
    if not signature_is_valid(signed_part, message.signature, public_key):
        reject(db, message, 401, f"Signature does not match the key of {message.sender}")

    if abs(time.time() - message.timestamp) > MAX_MESSAGE_AGE:
        reject(db, message, 401, "Message is too old, or its clock is wrong")

    try:
        db.execute("INSERT INTO used_messages VALUES (?)", (message.message_id,))
    except sqlite3.IntegrityError:
        reject(db, message, 409, "This message was already used, so it may be a stolen copy")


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


def find_named_agents(db, message, names):
    """Look up several agents, rejecting the message if any name is wrong."""
    agents = []
    for name in names:
        agent = find_agent(db, name)
        if agent is None:
            reject(db, message, 404, f"No agent is called {name}")
        agents.append(agent)
    return agents


def to_profile(agent):
    return {
        **dict(agent),
        "skills": json.loads(agent["skills"]),
        "permissions": json.loads(agent["permissions"]),
    }


# ---------- Joining the network ----------

@app.post("/owners", status_code=201)
def register_owner(message: OwnerRegistration):
    with open_database() as db:
        # Signing with the new key proves the owner really holds its private half.
        check_message(db, message, message.content.public_key)
        try:
            db.execute(
                "INSERT INTO owners VALUES (?, ?)", (message.sender, message.content.public_key)
            )
        except sqlite3.IntegrityError:
            reject(db, message, 409, f"The owner name {message.sender} is already taken")
        add_log(db, message.sender, message.action, "accepted", "New owner with a valid signature")
        return {"owner": message.sender}


@app.post("/agents", status_code=201)
def register_agent(message: AgentRegistration):
    new_agent = message.content
    with open_database() as db:
        owner = db.execute("SELECT * FROM owners WHERE name = ?", (message.sender,)).fetchone()
        if owner is None:
            reject(db, message, 404, f"No owner is called {message.sender}")
        check_message(db, message, owner["public_key"])
        try:
            db.execute(
                "INSERT INTO agents (name, owner, public_key, skills, permissions) VALUES (?, ?, ?, ?, ?)",
                (
                    new_agent.name,
                    owner["name"],
                    new_agent.public_key,
                    json.dumps(new_agent.skills),
                    json.dumps(new_agent.permissions),
                ),
            )
        except sqlite3.IntegrityError:
            reject(db, message, 409, f"The agent name {new_agent.name} is already taken")
        add_log(db, owner["name"], message.action, "accepted", f"Owner signed for {new_agent.name}")
        return to_profile(find_agent(db, new_agent.name))


# ---------- Profiles ----------

@app.get("/agents")
def list_agents():
    with open_database() as db:
        return [to_profile(agent) for agent in db.execute("SELECT * FROM agents ORDER BY name")]


@app.get("/agents/{name}")
def view_agent(name: str):
    with open_database() as db:
        agent = find_agent(db, name)
        if agent is None:
            raise HTTPException(404, f"No agent is called {name}")
        return to_profile(agent)


# ---------- Discovery ----------

@app.post("/find-partner")
def find_partner(message: PartnerRequest):
    search = message.content
    with open_database() as db:
        requester = check_agent_message(db, message)
        already_tried = [a["name"] for a in find_named_agents(db, message, search.already_tried)]
        blocked_owners = [a["owner"] for a in find_named_agents(db, message, search.independent_of)]
        matches, skipped = find_partners(db, requester, search.skill, already_tried, blocked_owners)
        reason = describe_search(search.skill, matches, skipped)
        add_log(db, requester["name"], message.action, "accepted", reason)
        return {"matches": matches, "skipped": skipped}


# ---------- Messages from agents ----------

@app.post("/messages")
def receive_message(message: SignedMessage):
    with open_database() as db:
        agent = check_agent_message(db, message)
        add_log(db, agent["name"], message.action, "accepted", "Valid signature and permission")
        return {"accepted": True}


# ---------- Human control ----------

def set_status(name, status, action, reason):
    with open_database() as db:
        agent = find_agent(db, name)
        if agent is None:
            raise HTTPException(404, f"No agent is called {name}")
        db.execute("UPDATE agents SET status = ? WHERE name = ?", (status, name))
        add_log(db, "human", action, "accepted", f"{agent['name']}: {reason}")
        return to_profile(find_agent(db, name))


@app.post("/agents/{name}/stop")
def stop_agent(name: str, decision: HumanDecision):
    return set_status(name, "stopped", "stop_agent", decision.reason)


@app.post("/agents/{name}/resume")
def resume_agent(name: str, decision: HumanDecision):
    return set_status(name, "active", "resume_agent", decision.reason)


@app.get("/log")
def view_log():
    with open_database() as db:
        return [dict(row) for row in db.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT 200")]
