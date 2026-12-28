"""Shows that trust is hard to cheat."""

import time
from unittest.mock import patch

from agents.agent import Agent, Refused
from agents.joining import COORDINATOR_PERMISSIONS, WORKER_PERMISSIONS
from checks.tools import add_agent, add_owner, check, check_that, network

GOOD = {"questions": [{"question": "What is one plus one?", "expression": "1 + 1", "answer": 2}]}
WRONG = {"questions": [{"question": "What is one plus one?", "expression": "1 + 1", "answer": 3}]}


def trust(agent):
    return network.get(f"/agents/{agent.name}").json()["trust"]


def new_requester(name, owner, key):
    return Agent(name, add_agent(name, owner, key, ["plan_quiz"], COORDINATOR_PERMISSIONS), network)


def new_worker(name, owner, key):
    return Agent(name, add_agent(name, owner, key, ["write_quiz", "be_nice"], WORKER_PERMISSIONS), network)


def offer(requester, worker, skill="write_quiz", task_input=None):
    content = {"worker": worker.name, "skill": skill, "input": task_input or {"count": 1}, "reason": "Testing"}
    return requester.send("/tasks/offer", "offer_task", content)["task_id"]


def review(requester, task_id, verdict):
    content = {"task_id": task_id, "verdict": verdict, "reason": "Testing"}
    return requester.send("/tasks/review", "review_work", content)


def do_task(requester, worker, result, verdict, skill="write_quiz"):
    """Run one whole task. Return (final verdict, trust change)."""
    task_id = offer(requester, worker, skill)
    worker.send("/tasks/accept", "accept_task", {})
    worker.send("/tasks/submit", "submit_work", {"task_id": task_id, "result": result, "note": "Done"})
    outcome = review(requester, task_id, verdict)
    return outcome["status"], outcome["trust_change"]


def refused(function, *arguments):
    try:
        function(*arguments)
        return False
    except Refused:
        return True


def add_agent_as(name, owner, key):
    add_agent(name, owner, key, ["write_quiz"], WORKER_PERMISSIONS)


def run_checks():
    priya, rahul, meera = (add_owner(name, verified=True) for name in ("Priya", "Rahul", "Meera"))
    boss, other_boss = new_requester("BossP", "Priya", priya), new_requester("BossM", "Meera", meera)
    worker = new_worker("Worker", "Rahul", rahul)

    print("\n--- Earning and losing trust ---")
    check_that("A verified owner's agent starts at 50", trust(worker) == 50)
    changes = [do_task(boss, worker, GOOD, "approved")[1] for _ in range(5)]
    check_that("Approvals from one owner fade: +5, +2, +1, 0, 0", changes == [5, 2, 1, 0, 0])
    check_that("A different owner's approval counts in full", do_task(other_boss, worker, GOOD, "approved")[1] == 5)
    check_that("The score is now 63", trust(worker) == 63)
    check_that("Proven wrong work loses 20", do_task(boss, worker, WRONG, "rejected") == ("rejected", -20) and trust(worker) == 43)

    print("\n--- Dishonest reviewers ---")
    check_that("Approving a wrong sum is overruled",
               do_task(boss, new_worker("Friend", "Meera", meera), WRONG, "approved") == ("rejected", -20))
    check_that("Rejecting correct sums without proof only counts as a dispute",
               do_task(boss, worker, GOOD, "rejected") == ("disputed", -3))
    check_that("Repeated disputes from one owner fade too",
               [do_task(boss, worker, GOOD, "disputed")[1] for _ in range(3)] == [-1, 0, 0])
    check_that("An impossible task cannot be offered", refused(offer, boss, worker, "write_quiz", {"count": -1}))

    print("\n--- Fake accounts ---")
    evil_key = add_owner("Evil")
    evil = new_worker("EvilBot", "Evil", evil_key)
    check_that("An unverified owner's agent starts at 40", trust(evil) == 40)
    own_helper = new_requester("EvilHelper", "Evil", evil_key)
    check_that("Praise from the same owner earns nothing", do_task(own_helper, evil, GOOD, "approved")[1] == 0)
    fakes = [new_requester(f"Fan{i}", f"FakeOwner{i}", add_owner(f"FakeOwner{i}")) for i in range(5)]
    check_that("Praise from 5 fake owners earns nothing",
               [do_task(fan, evil, GOOD, "approved")[1] for fan in fakes] == [0] * 5 and trust(evil) == 40)
    before = trust(worker)
    for fan in fakes:
        do_task(fan, worker, GOOD, "rejected")
    check_that("5 fake owners cannot drag down a rival", trust(worker) == before)
    check_that("Bad work still costs trust when a fake owner asked for it", do_task(fakes[0], evil, WRONG, "approved")[1] == -20)
    check_that("A new name does not wipe the owner's bad record", trust(new_worker("EvilBot2", "Evil", evil_key)) == 20)

    print("\n--- Why this score? ---")
    history = network.get("/agents/EvilBot/trust-history").json()
    check_that("Every score can be traced back to its start",
               history[-1]["change"] is None
               and history[-1]["trust"] + sum(entry["change"] for entry in history[:-1]) == trust(evil))
    check_that("Every change has a reason", all(entry["reason"] for entry in history))

    print("\n--- Unfinished tasks ---")
    task_id = offer(boss, worker)
    check_that("A task cannot expire straight away", refused(review, boss, task_id, "expired"))
    later = time.time() + 100
    with patch("time.time", return_value=later):
        check_that("No trust is lost if the worker never accepted", review(boss, task_id, "expired")["trust_change"] == 0)
    task_id = offer(boss, worker)
    worker.send("/tasks/accept", "accept_task", {})
    with patch("time.time", return_value=later):
        check_that("Accepting and never finishing loses 5", review(boss, task_id, "expired")["trust_change"] == -5)

    print("\n--- Work that can't be checked ---")
    change = do_task(boss, new_worker("Vague", "Rahul", rahul), {"done": True}, "approved", skill="be_nice")[1]
    check_that("Praise for a made-up skill earns nothing", change == 0)

    print("\n--- The cost of cheating ---")
    cheat, honest = new_requester("Cheat", "Cheats", add_owner("Cheats")), new_worker("Honest", "Rahul", rahul)
    helper = new_worker("Helper", "Zoya", add_owner("Zoya", verified=True))
    check_that("Reviewing a job you never gave is refused", refused(review, cheat, 999999, "approved"))
    check_that("It costs 5", trust(cheat) == 35)
    do_task(cheat, helper, WRONG, "approved")
    check_that("Approving work that is proven wrong costs the reviewer 10", trust(cheat) == 25)
    before = trust(boss)
    do_task(boss, helper, WRONG, "rejected")
    check_that("Honestly rejecting wrong work costs the reviewer nothing", trust(boss) == before)
    before = trust(honest)
    cheat_key = add_owner("Copycats")
    copycat = new_worker("Copycat", "Copycats", cheat_key)
    check_that("Copying another owner's agent name costs that owner's agents 5",
               refused(add_agent_as, "honest", "Copycats", cheat_key) and trust(copycat) == 35)
    check_that("Signing as another owner costs that owner's agents 20",
               refused(add_agent_as, "New", "Rahul", cheat_key) and trust(copycat) == 15)
    check_that("The agent that was copied loses nothing", trust(honest) == before)

    print("\n--- What if? ---")
    what_if = lambda agent, event: network.get(f"/agents/{agent.name}/what-if/{event}").json()
    before = trust(honest)
    guess = what_if(honest, "forged")
    check_that("It uses the real rules: forging would cost 20", guess["after"] == before - 20 and guess["owners_to_recover"] == 4)
    check_that("Asking changes nothing", trust(honest) == before)
    check_that("It warns when an agent could no longer be hired", "below 30" in what_if(copycat, "broke_rule")["problem"])
    check("It refuses an event that doesn't exist", network.get(f"/agents/{honest.name}/what-if/magic"), 422)
