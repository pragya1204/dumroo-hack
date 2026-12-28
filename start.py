"""Starts the network and opens the website. Run it with: python start.py"""

import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "backend"))

import httpx2
import uvicorn

from agents.team import create_rivals, create_team
from human import NETWORK_URL, PORT, PUBLIC_DEMO, get_sign_in_link


def open_website():
    """Wait for the network, let the agents join, then open the browser."""
    network = httpx2.Client(base_url=NETWORK_URL, timeout=30)
    for _ in range(60):
        try:
            network.get("/agents")
            break
        except httpx2.TransportError:
            time.sleep(0.5)
    create_team(network, offline=True)
    create_rivals(network, offline=True)
    if not PUBLIC_DEMO:
        webbrowser.open(get_sign_in_link())


if __name__ == "__main__":
    with socket.socket() as test:
        if test.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit(f"Port {PORT} is already in use. Close the other network window (Ctrl+C), then try again.")
    threading.Thread(target=open_website, daemon=True).start()
    uvicorn.run("main:app", host="0.0.0.0" if PUBLIC_DEMO else "127.0.0.1", port=PORT, log_level="warning")
