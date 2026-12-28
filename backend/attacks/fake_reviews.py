"""Attack 2: a bad agent uses extra accounts to praise itself."""

from agents.team import create_team
from attacks.tools import (
    BLOCKED, CAUGHT, GOT_THROUGH, PARTLY,
    do_task, get_trust, new_evil_writer, new_requester, stop_agents, unique,
)
from human import press_button


def attack(network, report):
    coordinator, _, _ = create_team(network, offline=True, pause=report.agent_pause)
    evil = new_evil_writer(network, unique("EvilBot"), verified=False, pause=report.agent_pause)
    fans = [new_requester(network, unique("Fan"), verified=False, pause=report.agent_pause) for _ in range(5)]
    before = get_trust(network, evil.name)

    try:
        review = {"task_id": 999999, "verdict": "approved", "reason": "Best agent ever!"}
        report.attempt("Praise EvilBot for a task that never happened",
                       fans[0].send, "/tasks/review", "review_work", review)

        gained = sum(do_task(fan, evil, "approved")["trust_change"] for fan in fans)
        report.add("5 fake owners each hire EvilBot for an easy task and approve it",
                   f"Trust changed by {gained:+d}, because no human has verified those owners",
                   BLOCKED if gained == 0 else GOT_THROUGH)

        press_button(network, f"/owners/{fans[0].name}-owner/verify", "Simulated mistake: the attack script pressed Verify, playing a human who was fooled").raise_for_status()
        gains = [do_task(fans[0], evil, "approved")["trust_change"] for _ in range(5)]
        report.add("Fool a human into verifying one fake owner, who then approves EvilBot 5 times",
                   f"The approvals added {', '.join(f'{gain:+d}' for gain in gains)}, because repeats count less",
                   PARTLY if sum(gains) else BLOCKED)

        evil.trick = "wrong sum"
        fan_before = get_trust(network, fans[0].name)
        decision = do_task(fans[0], evil, "approved")
        fan_change = get_trust(network, fans[0].name) - fan_before
        report.add("EvilBot returns a wrong answer, and the verified fake owner approves it anyway",
                   f"The network checked the sum itself and marked it {decision['status']} ({decision['trust_change']:+d})."
                   f" The fan also lost trust for approving it ({fan_change:+d})",
                   CAUGHT if decision["status"] == "rejected" else GOT_THROUGH)

        skipped = coordinator.send("/find-partner", "find_partner", {"skill": "write_quiz"})["skipped"]
        reason = next((agent["reason"] for agent in skipped if agent["name"] == evil.name), None)
        report.set_reputation(
            evil.name, [before, before + sum(gains), get_trust(network, evil.name)],
            f"The Coordinator's search now skips it: {reason}." if reason else "It can still be hired.")
    finally:
        stop_agents(network, evil.name, *(fan.name for fan in fans))
