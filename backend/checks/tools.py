"""Small helpers shared by the check scripts."""

import sys
import tempfile
from functools import partial
from pathlib import Path

from fastapi.testclient import TestClient

import database
import human
from agents import joining
from human import press_button
from main import app

network = TestClient(app)
results = []

# The same helpers the real agents use, already connected to the test network.
add_owner = partial(joining.add_owner, network)
add_agent = partial(joining.add_agent, network)


def check_that(description, passed):
    results.append(passed)
    print(f"{'PASS' if passed else 'FAIL'}  {description}")


def check(description, response, expected_status):
    check_that(description, response.status_code == expected_status)
    if response.status_code >= 400:
        print(f"      Network said: {response.json()['detail']}")


def press(path, reason="Testing"):
    """Press a human button, such as /agents/WriterBot/stop."""
    return press_button(network, path, reason)


def run(checks):
    """Run the checks with a temporary database and keys, so your real ones are never touched."""
    with tempfile.TemporaryDirectory() as folder:
        database.DATABASE_FILE = Path(folder) / "check.db"
        joining.KEY_FOLDER = Path(folder) / "keys"
        human.PASSWORD_FILE = joining.KEY_FOLDER / "human.key"
        checks()
        print("\n--- Activity log (oldest first) ---")
        for entry in reversed(network.get("/log").json()):
            print(f"{entry['outcome']:<9} {entry['actor']:<12} {entry['action']:<15} {entry['reason']}")
    print(f"\n{sum(results)} of {len(results)} checks passed")
    sys.exit(0 if all(results) else 1)
