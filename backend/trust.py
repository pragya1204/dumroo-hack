"""Decides how much trust an agent gains or loses, for its work and for cheating.

The main idea: proof always counts, but opinions must be earned.
- Proof is something the network checks itself, such as a wrong sum or a forged signature.
- An opinion is what another agent says. It counts only if that agent's owner was
  verified by a human and is not also the worker's owner, and it fades when repeated.
"""

from database import time_now
from quiz_check import CHECKABLE_SKILLS, find_work_problem

TIME_LIMIT = 90  # seconds a worker has before its task can expire
VERIFIED_START = 50
UNVERIFIED_START = 40

CHANGES = {
    # When work is reviewed, the worker's trust changes:
    "approved": 5, "disputed": -3, "expired": -5, "rejected": -20,
    # When the network can prove who cheated, the cheat loses trust:
    "forged": -20,     # signed a message in someone else's name
    "vouched": -10,    # approved work that was proven wrong
    "broke_rule": -5,  # tried something it isn't allowed to do
}


def starting_trust(db, owner):
    """Return (score, reason) for a new agent. It starts no higher than its owner's worst agent.

    Otherwise an owner could wipe out a bad record by registering a new name.
    """
    worst = db.execute("SELECT MIN(trust) FROM agents WHERE owner = ?", (owner["name"],)).fetchone()[0]
    if owner["verified"]:
        start, reason = VERIFIED_START, f"Starting score: a human verified {owner['name']}"
    else:
        start, reason = UNVERIFIED_START, f"Starting score: no human has verified {owner['name']}"
    if worst is not None and worst < start:
        return worst, f"Starting score: the same as {owner['name']}'s least trusted agent"
    return start, reason


def add_history(db, agent_name, change, trust, reason):
    """Remember a score and why it changed, so people can see how it was earned."""
    db.execute(
        "INSERT INTO trust_history (time, agent, change, trust, reason) VALUES (?, ?, ?, ?, ?)",
        (time_now(), agent_name, change, trust, reason),
    )


def correct_verdict(verdict, proof):
    """Overrule a reviewer who goes against the proof, or who claims proof without any."""
    if verdict == "expired":
        return "expired"
    if proof:
        return "rejected"
    if verdict == "rejected":
        return "disputed"
    return verdict


def judge(db, task, worker, reviewer, verdict):
    """Return (final verdict, trust change, reason) for a reviewed task."""
    proof = find_work_problem(task["skill"], task["input"], task["result"])
    verdict = correct_verdict(verdict, proof)

    if verdict == "rejected":
        return verdict, CHANGES["rejected"], f"the network redid the sums in Python and found a mistake: {proof}"
    if verdict == "expired":
        if task["status"] == "accepted":
            return verdict, CHANGES["expired"], "it accepted the task but never finished"
        return verdict, 0, "it never accepted the task"

    # From here on, the verdict is only an opinion.
    if task["skill"] not in CHECKABLE_SKILLS:
        return verdict, 0, f"the network has no way to check {task['skill']}"
    if reviewer["owner"] == worker["owner"]:
        return verdict, 0, f"both agents belong to {worker['owner']}"
    owner = db.execute("SELECT * FROM owners WHERE name = ?", (reviewer["owner"],)).fetchone()
    if not owner["verified"]:
        return verdict, 0, f"{owner['name']} has not been verified by a human"

    earlier = db.execute(
        "SELECT COUNT(*) FROM tasks JOIN agents ON agents.name = tasks.requester"
        " WHERE tasks.worker = ? AND tasks.status = ? AND agents.owner = ? AND trust_change != 0",
        (worker["name"], verdict, owner["name"]),
    ).fetchone()[0]
    change = int(CHANGES[verdict] / 2**earlier)  # halves each time: 5, 2, 1, 0
    if earlier == 0:
        return verdict, change, f"this is the first '{verdict}' from {owner['name']}, who owns {reviewer['name']}, so it counts in full"
    return verdict, change, f"{owner['name']}, who owns {reviewer['name']}, has said '{verdict}' before, so it counts less each time"


def limit(trust):
    """Keep a score between 0 and 100."""
    return max(0, min(100, trust))


def apply_change(db, agent, change, reason):
    """Update the score and return the new one."""
    trust = limit(agent["trust"] + change)
    db.execute("UPDATE agents SET trust = ? WHERE name = ?", (trust, agent["name"]))
    add_history(db, agent["name"], change, trust, reason)
    return trust


def punish(db, agents, offence, why):
    """Take trust from agents that were proven to cheat. Return what each one lost."""
    caught = []
    for agent in agents:
        change = max(CHANGES[offence], -agent["trust"])  # a score can't go below 0
        if change:
            trust = apply_change(db, agent, change, f"Caught: {why}")
            caught.append({"agent": agent["name"], "trust_change": change, "trust": trust, "why": why})
    return caught
