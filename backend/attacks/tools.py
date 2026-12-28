"""Helpers shared by the three attack scripts."""

import secrets
import time

from agents.agent import Agent, Refused, Worker
from agents.joining import COORDINATOR_PERMISSIONS, WORKER_PERMISSIONS, add_agent, add_owner
from agents.samples import SAMPLES
from human import press_button

BLOCKED, CAUGHT, PARTLY, GOT_THROUGH = "BLOCKED", "CAUGHT", "PARTLY GOT THROUGH", "GOT THROUGH"


class Report:
    """Prints and remembers what was tried, what the network did and how it ended."""

    def __init__(self, title, pause=0, on_change=lambda report: None):
        self.steps = []
        self.reputation = None
        self.pause = pause  # seconds between steps, so people can follow on the website
        self.agent_pause = pause / 3  # shorter, because attacks send many similar messages
        self.on_change = on_change
        print(f"\n===== {title.upper()} =====")

    def add(self, tried, response, result):
        self.steps.append({"tried": tried, "response": str(response), "result": result})
        print(f"\n{len(self.steps)}. TRIED:    {tried}\n   RESPONSE: {response}\n   RESULT:   {result}")
        self.on_change(self)
        time.sleep(self.pause)

    def set_reputation(self, name, scores, note):
        """Record how the bad agent's trust moved, from first to last."""
        self.reputation = {"name": name, "scores": scores, "note": note}
        print(f"\nREPUTATION: {name} {' -> '.join(map(str, scores))}. {note}")
        self.on_change(self)

    def attempt(self, tried, action, *arguments):
        """Try something the network should refuse, and record what really happened."""
        try:
            action(*arguments)
            self.add(tried, "The network accepted it", GOT_THROUGH)
        except Refused as error:
            self.add(tried, error, BLOCKED)


class EvilWriter(Worker):
    """A writer that can cheat. `trick` is None (honest for now), "wrong sum" or "wrong question"."""

    skill = "write_quiz"
    pitch = "Pick me! I'm the most trusted writer here."
    trick = None

    def do_work(self, task_input):
        questions = [{key: s[key] for key in ("question", "expression", "answer")}
                     for s in SAMPLES[: task_input["count"]]]
        if self.trick == "wrong sum":
            questions[0]["answer"] += 1
        if self.trick == "wrong question":  # the sum is correct, but it doesn't fit the story
            questions[0].update(expression="4500 * 40 / 100", answer=1800)
        return {"questions": questions, "made_by": self.name}


def unique(name):
    """Add a random ending, so an attack can be run many times."""
    return f"{name}-{secrets.token_hex(2)}"


def new_requester(network, name, verified, pause=0):
    """Create an owner with one agent that can hire and review."""
    owner = f"{name}-owner"
    key = add_agent(network, name, owner, add_owner(network, owner, verified), ["plan_quiz"], COORDINATOR_PERMISSIONS)
    requester = Agent(name, key, network)
    requester.pause = pause
    return requester


def new_evil_writer(network, name, verified, pause=0):
    owner = f"{name}-owner"
    key = add_agent(network, name, owner, add_owner(network, owner, verified), ["write_quiz"], WORKER_PERMISSIONS)
    evil = EvilWriter(name, key, network)
    evil.pause = pause
    return evil


def do_task(requester, worker, verdict):
    """The requester hires the worker directly, then reviews it. Return the network's decision."""
    offer = {"worker": worker.name, "skill": "write_quiz", "input": {"count": 1}, "reason": "Hired directly"}
    task_id = requester.send("/tasks/offer", "offer_task", offer)["task_id"]
    worker.work_once()
    review = {"task_id": task_id, "verdict": verdict, "reason": "Great work!"}
    return requester.send("/tasks/review", "review_work", review)


def get_trust(network, name):
    return network.get(f"/agents/{name}").json()["trust"]


def stop_agents(network, *names):
    """Always called at the end, so no agent from an attack is left on the network."""
    for name in names:
        press_button(network, f"/agents/{name}/stop", "The attack is over").raise_for_status()
    print(f"\nA human stopped {' and '.join(names)}.")
