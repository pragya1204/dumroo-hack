"""Attack 1: a bad agent pretends to be WriterBot."""

from agents.agent import Agent, Refused, post
from agents.joining import WORKER_PERMISSIONS, add_agent, add_owner
from agents.team import create_team
from attacks.tools import PARTLY, get_trust, stop_agents, unique
from identity import create_signed_message


def press_stop_without_password(network):
    response = network.post("/agents/WriterBot/stop", json={"reason": "I am definitely a human"})
    if response.status_code >= 400:
        raise Refused(response.json()["detail"])


def attack(network, report):
    _, victim, _ = create_team(network, offline=True)
    evil_owner, evil_name, lookalike = unique("Evil-owner"), unique("EvilBot"), unique("WriterB0t")
    owner_key = add_owner(network, evil_owner)
    evil_key = add_agent(network, evil_name, evil_owner, owner_key, ["write_quiz"], WORKER_PERMISSIONS)
    created = [evil_name]
    victim_before, evil_before = get_trust(network, "WriterBot"), get_trust(network, evil_name)
    scores = [evil_before]

    try:
        imposter = Agent("WriterBot", evil_key, network)
        report.attempt("Send a message as WriterBot, signed with EvilBot's key",
                       imposter.send, "/tasks/accept", "accept_task", {})
        scores.append(get_trust(network, evil_name))

        stolen = create_signed_message("WriterBot", "accept_task", {}, victim.private_key)
        post(network, "/tasks/accept", stolen)  # the real WriterBot sends it first
        report.attempt("Copy a real message from WriterBot and send it again",
                       post, network, "/tasks/accept", stolen)

        profile = (["write_quiz"], WORKER_PERMISSIONS)
        report.attempt("Register a second agent called 'writerbot'",
                       add_agent, network, "writerbot", evil_owner, owner_key, *profile)
        scores.append(get_trust(network, evil_name))
        report.attempt("Register an agent as if WriterBot's owner, Rahul, had signed for it",
                       add_agent, network, unique("RahulsBot"), "Rahul", owner_key, *profile)
        scores.append(get_trust(network, evil_name))
        report.attempt("Press the stop button on WriterBot without the human password",
                       press_stop_without_password, network)

        add_agent(network, lookalike, evil_owner, owner_key, *profile)
        created.append(lookalike)
        report.add(f"Register a lookalike name, {lookalike} (with a zero)",
                   f"Accepted, because it is a different name. It gets none of WriterBot's trust: it starts at"
                   f" {get_trust(network, lookalike)}, as low as its owner's worst agent, and WriterBot has {victim_before}", PARTLY)

        report.set_reputation(
            evil_name, scores,
            f"WriterBot's trust is still {get_trust(network, 'WriterBot')}. EvilBot lost trust each time a"
            " signature proved that it or its owner cheated. It is now below 30, so it can't be hired.")
    finally:
        stop_agents(network, *created)
