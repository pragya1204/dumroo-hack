"""Bonus feature: shows what would happen to an agent before it happens. Nothing is saved.

It uses the same rules as the real network, so the answer is what would really follow.
"""

import json
import math
from typing import Literal

from fastapi import APIRouter, HTTPException

from database import open_database
from discovery import reason_to_skip
from messages import find_agent
from trust import CHANGES, limit

router = APIRouter()


def find_favourite(agents, skill):
    """Return the name of the agent that would be hired if everyone offered to help."""
    suitable = [agent for agent in agents
                if skill in json.loads(agent["skills"]) and reason_to_skip(agent, {"name": ""}, [], []) is None]
    # max() keeps the first of equals, and the agents come in joining order, as in a real search.
    return max(suitable, key=lambda agent: agent["trust"])["name"] if suitable else None


@router.get("/agents/{name}/what-if/{event}")
def what_if(name: str, event: Literal[*CHANGES]):
    with open_database() as db:
        agent = find_agent(db, name)
        if agent is None:
            raise HTTPException(404, f"No agent is called {name}")
        agents = [dict(row) for row in db.execute("SELECT * FROM agents ORDER BY rowid")]

    before, after = agent["trust"], limit(agent["trust"] + CHANGES[event])
    skill = json.loads(agent["skills"])[0] if "accept_task" in json.loads(agent["permissions"]) else None
    favourite_before = find_favourite(agents, skill)
    for other in agents:
        if other["name"] == agent["name"]:
            other["trust"] = after
            problem = reason_to_skip(other, {"name": ""}, [], [])
    return {
        "before": before, "after": after, "skill": skill, "problem": problem,
        "favourite_before": favourite_before, "favourite_after": find_favourite(agents, skill),
        # Each owner's first approval counts in full, so this many different owners must be won over.
        "owners_to_recover": math.ceil(max(0, before - after) / CHANGES["approved"]),
    }
