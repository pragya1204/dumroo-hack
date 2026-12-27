"""Runs one attack from the terminal. The website's Attack lab runs the same code.

Start the network, then run: python backend/run_attack.py impersonation
The others are fake_reviews and bad_work.
"""

import sys

import httpx2

from agents.agent import Refused
from attacks import ATTACKS
from attacks.tools import Report
from human import NETWORK_URL

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ATTACKS:
        sys.exit(f"Choose one of: {', '.join(ATTACKS)}")
    title, attack = ATTACKS[sys.argv[1]]
    try:
        attack(httpx2.Client(base_url=NETWORK_URL, timeout=30), Report(title))
    except httpx2.ConnectError:
        print("The network is not running. Start it first (see README).")
    except Refused as error:
        print(f"\nStopped, because the network said: {error}")
