"""Makes sure only a person, not an agent, can press the human buttons."""

import os
import secrets
from pathlib import Path

from fastapi import Header, HTTPException, Request

from database import add_log, open_database

PORT = int(os.getenv("PORT", "8000"))  # a web host chooses its own port
NETWORK_URL = f"http://127.0.0.1:{PORT}"
PUBLIC_DEMO = os.getenv("PUBLIC_DEMO") == "1"  # only the live demo sets this: every visitor may press the human buttons
PASSWORD_FILE = Path(__file__).parent / "keys" / "human.key"  # Git ignores this folder


def get_password():
    """Return the password, creating a random one the first time."""
    if not PASSWORD_FILE.exists():
        PASSWORD_FILE.parent.mkdir(exist_ok=True)
        PASSWORD_FILE.write_text(secrets.token_hex(16))
    return PASSWORD_FILE.read_text()


def get_sign_in_link():
    """Return a link that opens the website already signed in as the human.

    Browsers never send the part after # to a server, so it can't end up in any log.
    """
    return f"{NETWORK_URL}/#password={get_password()}"


def require_human(request: Request, x_human_password: str = Header("")):
    """Refuse and log the request unless it carries the right password."""
    # compare_digest takes the same time for any wrong guess, so it gives no hints.
    if secrets.compare_digest(x_human_password.encode(), get_password().encode()):
        return
    with open_database() as db:
        add_log(db, "unknown", "human_button", "rejected", f"Wrong human password for {request.url.path}")
    raise HTTPException(401, "Only a human with the password can do this")


def press_button(network, path, reason):
    """Press a human button from a script. It stands in for a person at this computer."""
    return network.post(path, json={"reason": reason}, headers={"X-Human-Password": get_password()})
