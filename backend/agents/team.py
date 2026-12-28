"""The three agents that make a quiz, and two rivals that compete for the same jobs."""

from agents.checker import Checker
from agents.coordinator import Coordinator
from agents.joining import COORDINATOR_PERMISSIONS, WORKER_PERMISSIONS, join_or_return
from agents.writer import Writer


TEAM = ("Coordinator", "WriterBot", "CheckerBot")
RIVALS = (
    ("QuillBot", "Arjun", Writer, "Let me write these. I drop any question that is too easy."),
    ("ProofBot", "Sara", Checker, "I'll solve them from scratch, without seeing any answers."),
)


def create_team(network, offline, pause=0):
    """Return (coordinator, writer, checker), joining the network if needed."""
    coordinator_key = join_or_return(network, "Coordinator", "Priya", ["plan_quiz"], COORDINATOR_PERMISSIONS)
    writer_key = join_or_return(network, "WriterBot", "Rahul", ["write_quiz"], WORKER_PERMISSIONS)
    checker_key = join_or_return(network, "CheckerBot", "Meera", ["check_quiz"], WORKER_PERMISSIONS)
    writer = Writer("WriterBot", writer_key, network, offline)
    checker = Checker("CheckerBot", checker_key, network, offline)
    coordinator = Coordinator("Coordinator", coordinator_key, network)
    coordinator.pause = writer.pause = checker.pause = pause
    return coordinator, writer, checker


def create_rivals(network, offline, pause=0):
    """Return the rivals that a human hasn't stopped. They also reply to posts, and the most trusted wins."""
    rivals = []
    for name, owner, kind, pitch in RIVALS:
        key = join_or_return(network, name, owner, [kind.skill], WORKER_PERMISSIONS)
        if network.get(f"/agents/{name}").json()["status"] == "active":
            rival = kind(name, key, network, offline)
            rival.pause, rival.pitch = pause, pitch
            rivals.append(rival)
    return rivals
