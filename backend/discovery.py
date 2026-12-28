"""Finds the right partner for a job, and explains every choice."""

import json

MINIMUM_TRUST = 30  # agents below this are never suggested


def reason_to_skip(agent, requester, already_tried, blocked_owners):
    """Return why this agent cannot take the job, or None if it can."""
    if agent["name"] == requester["name"]:
        return "cannot hire itself"
    if agent["status"] == "stopped":
        return "stopped by a human"
    if "accept_task" not in json.loads(agent["permissions"]):
        return "not allowed to accept tasks"
    if agent["trust"] < MINIMUM_TRUST:
        return f"trust {agent['trust']} is below {MINIMUM_TRUST}"
    if agent["name"] in already_tried:
        return "already tried for this task"
    if agent["owner"] in blocked_owners:
        return f"not independent: also owned by {agent['owner']}"
    return None


def find_partners(db, requester, skill, already_tried, blocked_owners, replied=None):
    """Return (matches, skipped) for a skill, with the most trusted match first.

    replied: only consider these agents, because they offered to help. None means everyone.
    """
    matches, skipped = [], []
    # Equal trust: the agent that joined first wins (rowid is the joining order).
    for agent in db.execute("SELECT * FROM agents ORDER BY trust DESC, rowid"):
        if skill not in json.loads(agent["skills"]):
            continue
        reason = reason_to_skip(agent, requester, already_tried, blocked_owners)
        if reason is None and replied is not None and agent["name"] not in replied:
            reason = "didn't offer to help"
        if reason:
            skipped.append({"name": agent["name"], "reason": reason})
        else:
            matches.append({"name": agent["name"], "owner": agent["owner"], "trust": agent["trust"]})
    return matches, skipped


def describe_search(skill, matches, skipped):
    """Turn a search into one sentence for the activity log."""
    found = ", ".join(f"{m['name']} (trust {m['trust']})" for m in matches) or "nobody"
    text = f"Searched for {skill}. Found: {found}."
    if skipped:
        text += " Skipped: " + ", ".join(f"{s['name']} ({s['reason']})" for s in skipped) + "."
    return text
