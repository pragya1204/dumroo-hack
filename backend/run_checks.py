"""Runs our automatic tests, to prove that every rule still works.

    python backend/run_checks.py              runs them all
    python backend/run_checks.py identity     runs one, with full details

They use a temporary database, so they need neither the network nor a key.
"""

import importlib
import subprocess
import sys

CHECKS = ["identity", "discovery", "teamwork", "trust", "attack"]


def run_all():
    """Run every group at the same time. Return True if they all passed."""
    groups = {name: subprocess.Popen([sys.executable, __file__, name], stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True) for name in CHECKS}
    all_passed = True
    for name, process in groups.items():
        output = process.communicate()[0]
        print(f"{name:<10} {output.strip().splitlines()[-1]}")
        if process.returncode != 0:
            all_passed = False
            print("\n".join(line for line in output.splitlines() if line.startswith("FAIL")))
    return all_passed


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.exit(0 if run_all() else 1)
    if sys.argv[1] not in CHECKS:
        sys.exit(f"Choose one of: {', '.join(CHECKS)}")
    from checks.tools import run

    run(importlib.import_module(f"checks.{sys.argv[1]}_checks").run_checks)
