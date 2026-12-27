"""Small helpers shared by the check scripts."""

import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

import database
from identity import create_keys, create_signed_message
from main import app

network = TestClient(app)
results = []


def check_that(description, passed):
    results.append(passed)
    print(f"{'PASS' if passed else 'FAIL'}  {description}")


def check(description, response, expected_status):
    check_that(description, response.status_code == expected_status)
    if response.status_code >= 400:
        print(f"      Network said: {response.json()['detail']}")


def add_owner(name):
    """Join as an owner and return the private key."""
    private_key, public_key = create_keys()
    message = create_signed_message(name, "register_owner", {"public_key": public_key}, private_key)
    network.post("/owners", json=message).raise_for_status()
    return private_key


def add_agent(name, owner, owner_key, skills, permissions):
    """Register an agent and return its private key."""
    private_key, public_key = create_keys()
    profile = {"name": name, "public_key": public_key, "skills": skills, "permissions": permissions}
    message = create_signed_message(owner, "register_agent", profile, owner_key)
    network.post("/agents", json=message).raise_for_status()
    return private_key


def run(checks):
    """Run the checks on a temporary database, so your real one is never touched."""
    with tempfile.TemporaryDirectory() as folder:
        database.DATABASE_FILE = Path(folder) / "check.db"
        checks()
        print("\n--- Activity log (oldest first) ---")
        for entry in reversed(network.get("/log").json()):
            print(f"{entry['outcome']:<9} {entry['actor']:<12} {entry['action']:<15} {entry['reason']}")
    print(f"\n{sum(results)} of {len(results)} checks passed")
    sys.exit(0 if all(results) else 1)
