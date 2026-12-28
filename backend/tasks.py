"""Moves a task between agents: offer, accept, submit, review.

A task's status goes:
    offered -> accepted -> submitted -> approved, rejected or disputed
It can also end early:
    declined   the worker said it could not do it
    expired    the worker took too long
    cancelled  a human stopped the worker or the requester
"""

import json
import time
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from database import add_log, open_database
from discovery import reason_to_skip
from messages import SignedMessage, check_agent_message, find_agent, reject, reject_rule_breaker
from quiz_check import find_input_problem
from trust import TIME_LIMIT, apply_change, judge, punish

REVIEWED = ("approved", "rejected", "disputed")

router = APIRouter(prefix="/tasks")


# ---------- What requests must look like ----------

class OfferDetails(BaseModel):
    worker: str
    skill: str = Field(max_length=40)
    input: dict
    reason: str = Field(max_length=300)  # why this worker was chosen
    post_id: int | None = None  # the post it replied to, if there was one


class Offer(SignedMessage):
    action: Literal["offer_task"]
    content: OfferDetails


class Accept(SignedMessage):
    action: Literal["accept_task"]


class SubmitDetails(BaseModel):
    task_id: int
    result: dict | None  # None means "I could not do this"
    note: str = Field(max_length=300)


class Submit(SignedMessage):
    action: Literal["submit_work"]
    content: SubmitDetails


class ReadDetails(BaseModel):
    task_id: int


class Read(SignedMessage):
    action: Literal["read_result"]
    content: ReadDetails


class ReviewDetails(BaseModel):
    task_id: int
    verdict: Literal["approved", "rejected", "disputed", "expired"]
    reason: str = Field(min_length=1, max_length=300)


class Review(SignedMessage):
    action: Literal["review_work"]
    content: ReviewDetails


# ---------- Helpers ----------

def find_own_task(db, message, role, agent):
    """Find the task, rejecting agents that are not its worker or requester."""
    task_id = message.content.task_id
    task = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if task is None or task[role] != agent["name"]:
        claim = "did not ask for" if role == "requester" else "was not given"
        reject_rule_breaker(db, message, 403, f"{agent['name']} {claim} task {task_id}", [agent])
    return task


def change_status(db, message, task, allowed_now, new_status, result=None):
    """Move a task to a new status, but only from one of the allowed ones."""
    marks = ",".join("?" * len(allowed_now))
    changed = db.execute(
        f"UPDATE tasks SET status = ?, result = COALESCE(?, result), changed_at = ?"
        f" WHERE id = ? AND status IN ({marks})",
        (new_status, result, int(time.time()), task["id"], *allowed_now),
    ).rowcount
    if not changed:
        reject(db, message, 409, f"Task {task['id']} cannot become {new_status} now")


def read_tasks(db, task_ids):
    """Return these tasks. Work stays hidden until it is reviewed, so a checker can't peek."""
    marks = ",".join("?" * len(task_ids))
    tasks = [dict(row) for row in db.execute(f"SELECT * FROM tasks WHERE id IN ({marks}) ORDER BY id DESC", [*task_ids])]
    for task in tasks:
        task["input"] = json.loads(task["input"])
        shown = task["result"] and task["status"] in REVIEWED
        task["result"] = json.loads(task["result"]) if shown else None
    return tasks


def cancel_open_tasks(db, agent_name):
    """Called when a human stops an agent, so nobody waits for it."""
    db.execute(
        "UPDATE tasks SET status = 'cancelled' WHERE status IN ('offered', 'accepted')"
        " AND (worker = ? OR requester = ?)",
        (agent_name, agent_name),
    )


# ---------- The steps of a task ----------

@router.post("/offer", status_code=201)
def offer_task(message: Offer):
    offer = message.content
    with open_database() as db:
        requester = check_agent_message(db, message)
        worker = find_agent(db, offer.worker)
        if worker is None or offer.skill not in json.loads(worker["skills"]):
            reject(db, message, 400, f"{offer.worker} does not offer {offer.skill}")
        problem = reason_to_skip(worker, requester, already_tried=[], blocked_owners=[])
        if problem:
            reject(db, message, 400, f"{worker['name']} cannot take this task: {problem}")
        problem = find_input_problem(offer.skill, offer.input)
        if problem:
            reject(db, message, 400, f"This task is impossible: {problem}")
        task_id = db.execute(
            "INSERT INTO tasks (requester, worker, skill, input, changed_at) VALUES (?, ?, ?, ?, ?)",
            (requester["name"], worker["name"], offer.skill, json.dumps(offer.input), int(time.time())),
        ).lastrowid
        db.execute("UPDATE posts SET task_id = ? WHERE id = ? AND author = ?", (task_id, offer.post_id, requester["name"]))
        add_log(db, requester["name"], message.action, "accepted",
                f"Task {task_id} ({offer.skill}) offered to {worker['name']}. Why: {offer.reason}",
                task_id=task_id, worker=worker["name"], skill=offer.skill, why=offer.reason)
        return {"task_id": task_id}


@router.post("/accept")
def accept_task(message: Accept):
    """Give the worker its oldest waiting task, or None if there is nothing to do."""
    with open_database() as db:
        worker = check_agent_message(db, message)
        task = db.execute(
            "SELECT * FROM tasks WHERE worker = ? AND status = 'offered' ORDER BY id", (worker["name"],)
        ).fetchone()
        if task is None:
            return {"task": None}
        change_status(db, message, task, ["offered"], "accepted")
        add_log(db, worker["name"], message.action, "accepted",
                f"Task {task['id']}: {task['requester']} asked for {task['skill']}",
                task_id=task["id"], skill=task["skill"])
        return {"task": {"id": task["id"], "skill": task["skill"], "input": json.loads(task["input"])}}


@router.post("/submit")
def submit_work(message: Submit):
    work = message.content
    with open_database() as db:
        worker = check_agent_message(db, message)
        task = find_own_task(db, message, "worker", worker)
        new_status = "declined" if work.result is None else "submitted"
        result = None if work.result is None else json.dumps(work.result)
        change_status(db, message, task, ["accepted"], new_status, result)
        add_log(db, worker["name"], message.action, "accepted", f"Task {task['id']} {new_status}: {work.note}",
                task_id=task["id"], skill=task["skill"], status=new_status, note=work.note)
        return {"status": new_status}


@router.post("/result")
def read_result(message: Read):
    with open_database() as db:
        requester = check_agent_message(db, message)
        task = find_own_task(db, message, "requester", requester)
        result = json.loads(task["result"]) if task["result"] else None
        return {"status": task["status"], "result": result}


@router.post("/review")
def review_work(message: Review):
    review = message.content
    with open_database() as db:
        requester = check_agent_message(db, message)
        task = find_own_task(db, message, "requester", requester)
        if review.verdict == "expired" and time.time() - task["changed_at"] < TIME_LIMIT:
            reject(db, message, 409, f"{task['worker']} still has time to finish task {task['id']}")

        worker = find_agent(db, task["worker"])
        verdict, change, why = judge(db, task, worker, requester, review.verdict)
        # Only submitted work can be judged. Only unfinished work can expire.
        allowed_now = ["submitted"] if verdict in REVIEWED else ["offered", "accepted"]
        change_status(db, message, task, allowed_now, verdict)
        db.execute("UPDATE tasks SET trust_change = ? WHERE id = ?", (change, task["id"]))
        trust = apply_change(db, worker, change, f"Task {task['id']} was {verdict}: {why}")

        caught = []
        if verdict == "rejected" and review.verdict == "approved":  # it vouched for work that is wrong
            caught = punish(db, [requester], "vouched", f"it approved task {task['id']}, which the network proved wrong")

        overruled = f" (the reviewer said {review.verdict})" if verdict != review.verdict else ""
        add_log(db, requester["name"], message.action, "accepted",
                f"Task {task['id']} by {worker['name']} {verdict}{overruled}: {review.reason}."
                f" Trust {change:+d}, now {trust}, because {why}",
                task_id=task["id"], worker=worker["name"], verdict=verdict, reviewer_said=review.verdict,
                note=review.reason, trust_change=change, trust=trust, why=why, caught=caught)
        return {"status": verdict, "trust_change": change, "trust": trust}


@router.get("")
def list_tasks():
    """The newest 100 tasks."""
    with open_database() as db:
        return read_tasks(db, [row["id"] for row in db.execute("SELECT id FROM tasks ORDER BY id DESC LIMIT 100")])
