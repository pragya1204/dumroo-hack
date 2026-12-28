"""Lets the website start a quiz or an attack with one click.

A conversation is made of rounds: one round is a quiz or an attack. You can add an attack
while a conversation is live. It closes when its last round ends.

An attack added to a running quiz interrupts it: the Coordinator lets it in while a worker is
in the middle of a task, and carries on with the quiz afterwards. Everything else takes turns,
because all rounds use the same three agents.

Each round uses the same code as the scripts. The agents still sign every message and
send it to the network over HTTP, exactly as they would from another computer.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

import httpx2
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from agents.agent import Refused, working
from agents.team import TEAM, create_rivals, create_team
from attacks import ATTACKS
from attacks.tools import Report
from database import add_log, open_database, read_log, time_now
from human import require_human
from llm import has_key
from tasks import read_tasks

READING_PAUSE = 3  # seconds between steps, so a person can follow and step in
MOST_WAITING = 5

router = APIRouter(prefix="/runs")
queue = ThreadPoolExecutor(max_workers=1)  # one worker, so rounds start one at a time, in order
waiting = []  # the arguments of do_round() for each round that hasn't started


class RunRequest(BaseModel):
    kind: Literal["quiz", "impersonation", "fake_reviews", "bad_work"]
    topic: str = Field("a school picnic", min_length=1, max_length=60)
    count: int = Field(3, ge=1, le=5)
    level: Literal["class 6", "class 8", "class 10"] = "class 8"
    offline: bool = False
    conversation: int | None = None  # leave empty to start a new conversation


def connect(request):
    """Return an HTTP client that points back at this network."""
    return httpx2.Client(base_url=f"http://127.0.0.1:{request.scope['server'][1]}", timeout=30)


def update_round(round_id, **values):
    columns = ", ".join(f"{column} = ?" for column in values)
    with open_database() as db:
        db.execute(f"UPDATE rounds SET {columns} WHERE id = ?", (*values.values(), round_id))


def last_log_id():
    with open_database() as db:
        return db.execute("SELECT MAX(id) FROM activity_log").fetchone()[0]


def check_team_is_active():
    """Raise Refused if a human has stopped any of the three agents."""
    with open_database() as db:
        stopped = [row["name"] for row in db.execute("SELECT name FROM agents WHERE status = 'stopped'")]
    needed = [name for name in TEAM if name in stopped]
    if needed:
        raise Refused(f"{', '.join(needed)} must be resumed first")


def make_quiz(network, round_id, run):
    offline = run.offline or not has_key()
    coordinator, writer, checker = create_team(network, offline, READING_PAUSE)
    rivals = create_rivals(network, offline, READING_PAUSE)
    workers = [writer, checker, *rivals]
    coordinator.let_attacks_in = lambda: interrupt(run.conversation or round_id, workers)
    with working(*workers):
        quiz = coordinator.make_quiz(run.topic, run.count, run.level)
    update_round(round_id, report=json.dumps({"quiz": quiz}))


def interrupt(conversation, workers):
    """Run the attacks waiting in this conversation, in the middle of its quiz. Return True if there were any.

    The quiz's workers finish the task they have, but take nothing new until the attack is over.
    """
    attacks = [item for item in list(waiting) if item[2].conversation == conversation and item[2].kind != "quiz"]
    for worker in workers:
        worker.resting = bool(attacks)
    for item in attacks:
        waiting.remove(item)
        do_round(*item)
    for worker in workers:
        worker.resting = False
    return bool(attacks)


def make_attack(network, round_id, run):
    def save(report):
        for step in report.steps:  # so the chat can show each trick where it happened
            step.setdefault("last_log_id", last_log_id())
        update_round(round_id, report=json.dumps({"steps": report.steps, "reputation": report.reputation}))

    title, attack = ATTACKS[run.kind]
    attack(network, Report(title, READING_PAUSE, save))


def do_next_round():
    """Runs in the background. There is nothing to do if the round already ran as an interruption."""
    if waiting:
        do_round(*waiting.pop(0))


def do_round(network, round_id, run, title):
    """Do one round, and always record how it ended."""
    first_log_id = (last_log_id() or 0) + 1
    with open_database() as db:
        add_log(db, "human", "start_run", "accepted", title)
    update_round(round_id, status="running", first_log_id=first_log_id)
    status, note = "finished", None
    try:
        check_team_is_active()  # again, because it may have waited for a while
        (make_quiz if run.kind == "quiz" else make_attack)(network, round_id, run)
    except Refused as error:
        status, note = "stopped", str(error)
    except Exception as error:
        status, note = "failed", f"{type(error).__name__}: {error}"
    update_round(round_id, status=status, note=note, last_log_id=last_log_id())


def end_unfinished_rounds():
    """Called when the network starts, because a restart ends every round."""
    with open_database() as db:
        db.execute("UPDATE rounds SET status = 'failed', note = 'The network was restarted'"
                   " WHERE status IN ('waiting', 'running')")


@router.post("", status_code=201, dependencies=[Depends(require_human)])
def start_run(run: RunRequest, request: Request):
    """Add a round to the queue. Return the id of its conversation."""
    try:
        check_team_is_active()
    except Refused as error:
        raise HTTPException(409, str(error)) from error

    title = f"Maths quiz: {run.topic}" if run.kind == "quiz" else ATTACKS[run.kind][0]
    with open_database() as db:
        if len(waiting) >= MOST_WAITING:
            raise HTTPException(409, "Enough is waiting already. Let some of it finish first")
        if run.conversation and not is_busy(get_rounds(db, run.conversation)):
            raise HTTPException(409, "This conversation is closed. Start a new one")
        round_id = db.execute(
            "INSERT INTO rounds (conversation_id, kind, title, count, level, status, started_at)"
            " VALUES (?, ?, ?, ?, ?, 'waiting', ?)",
            (run.conversation or 0, run.kind, title, run.count, run.level, time_now()),
        ).lastrowid
        conversation = run.conversation or round_id
        db.execute("UPDATE rounds SET conversation_id = ? WHERE id = ?", (conversation, round_id))
    waiting.append((connect(request), round_id, run, title))
    queue.submit(do_next_round)
    return {"id": conversation}


def get_rounds(db, conversation):
    """Return every round of a conversation, oldest first."""
    rows = db.execute("SELECT * FROM rounds WHERE conversation_id = ? ORDER BY id", (conversation,)).fetchall()
    if not rows:
        raise HTTPException(404, "There is no such conversation")
    return [dict(row) for row in rows]


def separate_interruptions(rounds):
    """An attack that interrupts a quiz shares its part of the log. Give each message to the round it belongs to."""
    for quiz in (item for item in rounds if item["kind"] == "quiz" and item["messages"]):
        first, last = quiz["messages"][0]["id"], quiz["messages"][-1]["id"]
        for attack in rounds:
            if attack["kind"] == "quiz" or not attack["messages"] or not first < attack["first_log_id"] <= last:
                continue
            attack["interrupted"] = True
            start, end = attack["first_log_id"], attack["last_log_id"] or float("inf")
            quiz_tasks = {m["data"].get("task_id") for m in quiz["messages"] if m["id"] < start} - {None}
            quiz["messages"] = [m for m in quiz["messages"]
                                if not start <= m["id"] <= end or m["data"].get("task_id") in quiz_tasks]
            attack["messages"] = [m for m in attack["messages"] if m["data"].get("task_id") not in quiz_tasks]


def is_busy(rounds):
    return any(item["status"] in ("waiting", "running") for item in rounds)


@router.get("")
def list_conversations():
    """Return the latest conversations, newest first."""
    conversations = {}
    with open_database() as db:
        for row in db.execute("SELECT * FROM rounds ORDER BY id"):
            conversations.setdefault(row["conversation_id"], []).append(row)
    runs = [{"id": number, "kind": rounds[0]["kind"], "title": rounds[0]["title"], "started_at": rounds[0]["started_at"],
             "kinds": [item["kind"] for item in rounds],
             "status": "running" if is_busy(rounds) else rounds[-1]["status"]}
            for number, rounds in conversations.items()]
    return {"runs": runs[::-1][:50], "gemini": has_key()}


@router.get("/{conversation}")
def view_conversation(conversation: int):
    """Return every round of a conversation, with its messages, and the tasks they mention."""
    with open_database() as db:
        rounds = get_rounds(db, conversation)
        task_ids = set()
        for item in rounds:
            started = item["first_log_id"] is not None
            # The log is newest first, but a chat is oldest first.
            item["messages"] = read_log(db, item["first_log_id"], item["last_log_id"])[::-1] if started else []
            item["report"] = json.loads(item["report"]) if item["report"] else None
            item["interrupted"] = False
            task_ids |= {m["data"]["task_id"] for m in item["messages"] if m["data"].get("task_id")}
        separate_interruptions(rounds)
        return {"id": conversation, "busy": is_busy(rounds), "rounds": rounds, "tasks": read_tasks(db, task_ids)}
