"""Runs all three attacks and checks how they end."""

import time
from unittest.mock import patch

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
        check_that("Impersonation: 5 blocked, a lookalike name partly gets through",
                   impersonation == ([BLOCKED] * 5 + [PARTLY], [40, 40]))
        check_that("Fake reviews: only a fooled human helps, and EvilBot ends at 28",
                   fake_reviews == ([BLOCKED, BLOCKED, PARTLY, CAUGHT], [40, 48, 28]))
        check_that("Bad work: never released, and EvilBot ends at 41",
                   bad_work == ([PARTLY, CAUGHT, BLOCKED], [50, 64, 41]))
        active = [a["name"] for a in network.get("/agents").json() if a["status"] == "active"]
        check_that("No agent from an attack is left active", not any(name.startswith(("Evil", "WriterB0t", "Fan", "School")) for name in active))

    print("\n--- Starting runs from the website ---")
    check("Starting a run needs the password", network.post("/runs", json={"kind": "quiz"}), 401)
    # The test network has no real address, so connect the run straight to it, without pauses.
    with patch("runs.connect", return_value=network), patch("runs.READING_PAUSE", 0):
        first = start_run({"kind": "quiz", "offline": True}).json()["id"]
        chat = start_and_wait({"kind": "fake_reviews", "conversation": first})
        quiz, attack = chat["rounds"]
        check_that("A quiz run finishes with a checked quiz",
                   quiz["status"] == "finished" and len(quiz["report"]["quiz"]["questions"]) == 3)
        check_that("Its messages end before the attack starts",
                   quiz["messages"][0]["action"] == "start_run" and quiz["messages"][-1]["action"] == "review_work")
        check_that("An attack added to the same conversation waits its turn, then reports every step",
                   attack["status"] == "finished" and len(attack["report"]["steps"]) == 4)
        check("An attack can't join a conversation that doesn't exist",
              start_run({"kind": "bad_work", "conversation": 999}), 404)
        check("A finished conversation is closed to new attacks",
              start_run({"kind": "bad_work", "conversation": first}), 409)
        press("/agents/WriterBot/stop")
        check("A run needs all three agents", start_run({"kind": "quiz"}), 409)
