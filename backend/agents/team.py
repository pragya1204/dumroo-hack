"""The three agents used by the demo and the attacks, each with a different owner."""

from agents.checker import Checker
from agents.coordinator import Coordinator
from agents.joining import COORDINATOR_PERMISSIONS, WORKER_PERMISSIONS, join_or_return
from agents.writer import Writer


TEAM = ("Coordinator", "WriterBot", "CheckerBot")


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
