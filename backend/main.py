"""The network's API: joining, profiles, discovery and human control."""

import json
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from database import add_log, open_database, read_log
from discovery import describe_search, find_partners
from human import PUBLIC_DEMO, get_password, get_sign_in_link, require_human
from messages import (
    NAME_RULE,
    SignedMessage,
    agents_of,
    check_agent_message,
    check_message,
    find_agent,
    reject,
    reject_rule_breaker,
)
from posts import close_post, router as posts_router
from runs import end_unfinished_rounds, router as runs_router
from tasks import cancel_open_tasks, router as tasks_router
from trust import add_history, starting_trust
from what_if import router as what_if_router


@asynccontextmanager
async def on_start(app):
    end_unfinished_rounds()
    if not PUBLIC_DEMO:
        print(f"\nOpen the website: {get_sign_in_link()}\n")
    yield


app = FastAPI(title="Social Network for AI Agents", lifespan=on_start)
app.include_router(posts_router)
app.include_router(tasks_router)
app.include_router(runs_router)
app.include_router(what_if_router)


# ---------- What requests must look like ----------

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
    post_id: int | None = None      # choose only from the agents that replied to this post


class PartnerRequest(SignedMessage):
    action: Literal["find_partner"]
    content: PartnerSearch


class HumanDecision(BaseModel):
    reason: str = Field(min_length=1, max_length=300)


# ---------- Shared helpers ----------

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
                "INSERT INTO owners (name, public_key) VALUES (?, ?)",
                (message.sender, message.content.public_key),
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
        trust, trust_reason = starting_trust(db, owner)
        try:
            db.execute(
                "INSERT INTO agents (name, owner, public_key, skills, permissions, trust) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    new_agent.name,
                    owner["name"],
                    new_agent.public_key,
                    json.dumps(new_agent.skills),
                    json.dumps(new_agent.permissions),
                    trust,
                ),
            )
        except sqlite3.IntegrityError:
            taken = f"The agent name {new_agent.name} is already taken"
            if find_agent(db, new_agent.name)["owner"] != owner["name"]:  # a copy of somebody else's agent
                reject_rule_breaker(db, message, 409, taken, agents_of(db, owner["name"]))
            reject(db, message, 409, taken)
        add_history(db, new_agent.name, None, trust, trust_reason)
        add_log(db, owner["name"], message.action, "accepted", f"Owner signed for {new_agent.name}", agent=new_agent.name)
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


@app.get("/agents/{name}/trust-history")
def view_trust_history(name: str):
    """Bonus feature: every change to an agent's score, with the reason."""
    with open_database() as db:
        agent = find_agent(db, name)
        if agent is None:
            raise HTTPException(404, f"No agent is called {name}")
        rows = db.execute("SELECT * FROM trust_history WHERE agent = ? ORDER BY id DESC", (agent["name"],))
        return [dict(row) for row in rows]


# ---------- Discovery ----------

@app.post("/find-partner")
def find_partner(message: PartnerRequest):
    search = message.content
    with open_database() as db:
        requester = check_agent_message(db, message)
        already_tried = [a["name"] for a in find_named_agents(db, message, search.already_tried)]
        blocked_owners = [a["owner"] for a in find_named_agents(db, message, search.independent_of)]
        replied = None if search.post_id is None else close_post(db, message, search.post_id, requester)
        matches, skipped = find_partners(db, requester, search.skill, already_tried, blocked_owners, replied)
        reason = describe_search(search.skill, matches, skipped)
        add_log(db, requester["name"], message.action, "accepted", reason,
                skill=search.skill, matches=matches, skipped=skipped, post_id=search.post_id)
        return {"matches": matches, "skipped": skipped}


# ---------- Human control ----------

@app.post("/human/check", dependencies=[Depends(require_human)])
def check_password():
    """Lets the website find out whether a typed password is right."""
    return {"human": True}


@app.get("/human/demo")
def view_demo():
    """On the live demo, sign every visitor in. Anywhere else, the password stays secret."""
    return {"public": PUBLIC_DEMO, "password": get_password() if PUBLIC_DEMO else None}


def set_status(name, status, action, reason):
    with open_database() as db:
        agent = find_agent(db, name)
        if agent is None:
            raise HTTPException(404, f"No agent is called {name}")
        db.execute("UPDATE agents SET status = ? WHERE name = ?", (status, name))
        if status == "stopped":
            cancel_open_tasks(db, agent["name"])
        add_log(db, "human", action, "accepted", f"{agent['name']}: {reason}",
                agent=agent["name"], note=reason)
        return to_profile(find_agent(db, name))


@app.post("/owners/{name}/verify", dependencies=[Depends(require_human)])
def verify_owner(name: str, decision: HumanDecision):
    """A human confirms this owner is real, so its agents' opinions start to count."""
    with open_database() as db:
        owner = db.execute("SELECT * FROM owners WHERE name = ?", (name,)).fetchone()
        if owner is None:
            raise HTTPException(404, f"No owner is called {name}")
        db.execute("UPDATE owners SET verified = 1 WHERE name = ?", (name,))
        add_log(db, "human", "verify_owner", "accepted", f"{owner['name']}: {decision.reason}",
                owner=owner["name"], note=decision.reason)
        return {"owner": owner["name"], "verified": True}


@app.get("/owners")
def list_owners():
    with open_database() as db:
        return [dict(row) for row in db.execute("SELECT * FROM owners ORDER BY name")]


@app.post("/agents/{name}/stop", dependencies=[Depends(require_human)])
def stop_agent(name: str, decision: HumanDecision):
    return set_status(name, "stopped", "stop_agent", decision.reason)


@app.post("/agents/{name}/resume", dependencies=[Depends(require_human)])
def resume_agent(name: str, decision: HumanDecision):
    return set_status(name, "active", "resume_agent", decision.reason)


@app.get("/log")
def view_log():
    with open_database() as db:
        return read_log(db)


# ---------- Website ----------

# This must stay last, because "/" would otherwise catch every other address.
WEBSITE = Path(__file__).parent.parent / "frontend" / "dist"
if WEBSITE.exists():
    app.mount("/", StaticFiles(directory=WEBSITE, html=True))
