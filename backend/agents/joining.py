"""Helps owners and agents join the network, and remembers their private keys."""

from pathlib import Path

from agents.agent import Agent
from human import press_button
from identity import create_keys

KEY_FOLDER = Path(__file__).parent.parent / "keys"  # Git ignores this folder

COORDINATOR_PERMISSIONS = ["find_partner", "offer_task", "read_result", "review_work"]
WORKER_PERMISSIONS = ["accept_task", "submit_work"]


def add_owner(network, name, verified=False, keys=None):
    """Join as an owner and return the private key. New keys are made if none are given."""
    private_key, public_key = keys or create_keys()
    Agent(name, private_key, network).send("/owners", "register_owner", {"public_key": public_key})
    if verified:
        press_button(network, f"/owners/{name}/verify", "Made-up owner, checked by hand").raise_for_status()
    return private_key


def add_agent(network, name, owner, owner_key, skills, permissions, keys=None):
    """Register an agent, signed by its owner, and return the agent's private key."""
    private_key, public_key = keys or create_keys()
    profile = {"name": name, "public_key": public_key, "skills": skills, "permissions": permissions}
    Agent(owner, owner_key, network).send("/agents", "register_agent", profile)
    return private_key


def load_keys(name):
    """Return this name's saved (private_key, public_key), creating them the first time."""
    KEY_FOLDER.mkdir(exist_ok=True)
    file = KEY_FOLDER / f"{name}.key"
    if not file.exists():
        file.write_text("\n".join(create_keys()))
    return tuple(file.read_text().split("\n"))


def join_or_return(network, name, owner, skills, permissions):
    """Join with a verified owner, unless both joined earlier. Return the agent's key."""
    owner_keys, agent_keys = load_keys(owner), load_keys(name)
    if owner_keys[1] not in [o["public_key"] for o in network.get("/owners").json()]:
        add_owner(network, owner, verified=True, keys=owner_keys)
    if agent_keys[1] not in [a["public_key"] for a in network.get("/agents").json()]:
        add_agent(network, name, owner, owner_keys[0], skills, permissions, keys=agent_keys)
    return agent_keys[0]
