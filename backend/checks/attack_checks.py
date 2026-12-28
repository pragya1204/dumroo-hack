"""Runs all three attacks and checks how they end."""

import time
from unittest.mock import patch

from agents.writer import Writer
from attacks import ATTACKS
from attacks.tools import BLOCKED, CAUGHT, PARTLY, Report
from checks.tools import add_agent, add_owner, check, check_that, network, press
from human import get_password


def run_attack(name):
    """Return (the result of every step, the bad agent's scores)."""
    title, attack = ATTACKS[name]
    report = Report(title)
    attack(network, report)
    return [step["result"] for step in report.steps], report.reputation["scores"]


def start_run(details):
    return network.post("/runs", json=details, headers={"X-Human-Password": get_password()})


def start_and_wait(details):
    run_id = start_run(details).json()["id"]
    while True:
        result = network.get(f"/runs/{run_id}").json()
        if not result["busy"]:
            return result
        time.sleep(0.2)


def run_checks():
    print("\n--- Human password ---")
    add_agent("AnyBot", "Priya2", add_owner("Priya2"), [], [])
    no_password = network.post("/agents/AnyBot/stop", json={"reason": "Testing"})
    check("The stop button needs a password", no_password, 401)
    guess = network.post("/owners/Priya2/verify", json={"reason": "Testing"}, headers={"X-Human-Password": "guess"})
    check("A wrong password cannot verify an owner", guess, 401)
    check("The right password works", press("/agents/AnyBot/stop"), 200)

    for run_number in (1, 2):  # twice, because judges may run an attack more than once
        impersonation = run_attack("impersonation")
        fake_reviews = run_attack("fake_reviews")
        bad_work = run_attack("bad_work")
        print(f"\n--- Attack results, run {run_number} ---")
        check_that("Impersonation: 5 blocked, a lookalike name partly gets through, and each proven trick costs trust",
                   impersonation == ([BLOCKED] * 5 + [PARTLY], [40, 20, 15, 0]))
        check_that("Fake reviews: only a fooled human helps, and EvilBot ends at 28",
                   fake_reviews == ([BLOCKED, BLOCKED, PARTLY, CAUGHT], [40, 48, 28]))
        check_that("Bad work: never released, and EvilBot ends at 41",
                   bad_work == ([PARTLY, CAUGHT, BLOCKED], [50, 64, 41]))
        active = [a["name"] for a in network.get("/agents").json() if a["status"] == "active"]
        check_that("No agent from an attack is left active", not any(name.startswith(("Evil", "WriterB0t", "Fan", "School")) for name in active))

    print("\n--- Starting runs from the website ---")
    check("Starting a run needs the password", network.post("/runs", json={"kind": "quiz"}), 401)
    # The test network has no real address, so connect the run straight to it, without pauses.
    # Writing takes a second, so there is a middle to interrupt.
    slow_work = lambda writer, task_input: time.sleep(1) or write(writer, task_input)
    write = Writer.do_work
    with (patch("runs.connect", return_value=network), patch("runs.READING_PAUSE", 0),
          patch.object(Writer, "do_work", slow_work)):
        first = start_run({"kind": "quiz", "offline": True}).json()["id"]
        for kind in ("impersonation", "fake_reviews"):
            start_run({"kind": kind, "conversation": first})
        chat = start_and_wait({"kind": "bad_work", "conversation": first})
        quiz, *attacks = chat["rounds"]
        check_that("A quiz still finishes with 3 checked questions after three attacks interrupt it",
                   quiz["status"] == "finished" and len(quiz["report"]["quiz"]["questions"]) == 3)
        steps = [m["action"] for m in quiz["messages"]]
        check_that("The attacks strike in the middle of the quiz, one after another",
                   all(quiz["messages"][0]["id"] < attack["first_log_id"] < quiz["messages"][-1]["id"] for attack in attacks)
                   and attacks[0]["last_log_id"] < attacks[1]["first_log_id"])
        check_that("The quiz's own messages stay complete and separate from the attacks",
                   steps[0] == "start_run" and all(steps.count(step) == 2 for step in ("offer_task", "accept_task", "submit_work", "review_work"))
                   and not any(m["actor"].startswith(("Evil", "Fan", "School")) for m in quiz["messages"]))
        check_that("Every attack ends with the same scores as when it runs alone",
                   [attack["report"]["reputation"]["scores"] for attack in attacks] == [[40, 20, 15, 0], [40, 48, 28], [50, 64, 41]])
        check("An attack can't join a conversation that doesn't exist",
              start_run({"kind": "bad_work", "conversation": 999}), 404)
        check("A finished conversation is closed to new attacks",
              start_run({"kind": "bad_work", "conversation": first}), 409)
        press("/agents/WriterBot/stop")
        check("A run needs all three agents", start_run({"kind": "quiz"}), 409)
