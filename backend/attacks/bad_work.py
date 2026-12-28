"""Attack 3: a trusted agent starts returning bad work as if it were done.

EvilBot does honest jobs until it outranks WriterBot, then cheats. This is harder
to stop than an agent that is bad from the start, because the network chooses it.
"""

from agents.agent import working
from agents.team import create_team
from attacks.tools import (
    BLOCKED, CAUGHT, GOT_THROUGH, PARTLY,
    do_task, get_trust, new_evil_writer, new_requester, stop_agents, unique,
)


def last_task_of(network, name):
    return next(task for task in network.get("/tasks").json() if task["worker"] == name)


def attack(network, report):
    coordinator, writer, checker = create_team(network, offline=True, pause=report.agent_pause)
    evil = new_evil_writer(network, unique("EvilBot"), verified=True, pause=report.agent_pause)
    start_trust = get_trust(network, evil.name)
    customers = []

    try:
        print("EvilBot does honest work for two verified customers, to earn trust first.")
        for _ in range(2):
            customer = new_requester(network, unique("School"), verified=True, pause=report.agent_pause)
            customers.append(customer.name)
            do_task(customer, evil, "approved")
            do_task(customer, evil, "approved")
        before = get_trust(network, evil.name)
        print(f"EvilBot has earned trust {before}. WriterBot has {get_trust(network, 'WriterBot')}.\n")

        with working(evil, writer, checker):
            evil.trick = "wrong question"
            checker_before = get_trust(network, "CheckerBot")
            quiz = coordinator.make_quiz("school", 3, level=None)
            task = last_task_of(network, evil.name)
            checker_change = get_trust(network, "CheckerBot") - checker_before
            released_bad_work = quiz is not None and quiz["writer"] == evil.name
            report.add("Return a correct sum that doesn't fit the question",
                       f"The independent checker disagreed, so it was {task['status']} ({task['trust_change']:+d})."
                       f" That question wasn't used, but we can't prove who was wrong, so the penalty is small and honest"
                       f" CheckerBot's trust changed by {checker_change:+d} overall",
                       GOT_THROUGH if released_bad_work else PARTLY)

            print()
            evil.trick = "wrong sum"
            quiz = coordinator.make_quiz("school", 3, level=None)
            task = last_task_of(network, evil.name)
            finished_by = quiz["writer"] if quiz else "nobody"
            report.add("Return a wrong answer as if the work were done",
                       f"The network recalculated it and marked it {task['status']} ({task['trust_change']:+d})."
                       f" The quiz was finished by {finished_by} instead",
                       CAUGHT if task["status"] == "rejected" and finished_by != evil.name else GOT_THROUGH)

            print()
            last_job = task["id"]
            coordinator.make_quiz("school", 3, level=None)
            hired_again = last_task_of(network, evil.name)["id"] != last_job
            report.add("Wait to be hired for a third quiz",
                       "The Coordinator chose EvilBot again" if hired_again else "The Coordinator chose a more trusted writer",
                       GOT_THROUGH if hired_again else BLOCKED)

        report.set_reputation(
            evil.name, [start_trust, before, get_trust(network, evil.name)],
            "It earned trust with honest work, then lost more than it gained by cheating.")
    finally:
        stop_agents(network, evil.name, *customers)
