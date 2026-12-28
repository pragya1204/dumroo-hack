"""What every agent can do: sign messages and send them to the network."""

import os
import threading
import time
from contextlib import contextmanager

from identity import create_signed_message


# Seconds between looking for news. The live demo waits longer, because its free server is slow.
CHECK_EVERY = float(os.getenv("CHECK_EVERY", "0.5"))


class Refused(Exception):
    """The network said no."""


def post(network, path, message):
    """Send a message to the network. Return its reply, or raise Refused."""
    response = network.post(path, json=message)
    if response.status_code >= 400:
        raise Refused(str(response.json()["detail"]))
    return response.json()


# Messages that people watch in the chat. Checking for new tasks or results isn't shown.
SHOWN_ACTIONS = ("ask_network", "reply_to_post", "offer_task", "submit_work", "review_work")


class Agent:
    pause = 0  # seconds to wait before each shown message, so people can follow the chat

    def __init__(self, name, private_key, network):
        self.name = name
        self.private_key = private_key
        self.network = network  # an HTTP client pointed at the network

    def say(self, text):
        print(f"[{self.name}] {text}")

    def send(self, path, action, content):
        """Sign a message, send it and return the reply."""
        if action in SHOWN_ACTIONS:
            time.sleep(self.pause)
        message = create_signed_message(self.name, action, content, self.private_key)
        return post(self.network, path, message)


class Worker(Agent):
    """An agent that offers to help and does tasks. Each kind of worker writes its own do_work()."""

    skill = None  # which posts it replies to
    pitch = "I can do this."
    resting = False  # True while an attack interrupts: it finishes its task, but takes nothing new

    def __init__(self, name, private_key, network):
        super().__init__(name, private_key, network)
        self.answered = set()  # posts it has already replied to

    def do_work(self, task_input):
        raise NotImplementedError

    def offer_help(self):
        """Read the feed and reply to any new post that needs this agent's skill."""
        for item in self.network.get("/posts/open").json():
            if item["skill"] == self.skill and item["id"] not in self.answered:
                self.answered.add(item["id"])
                self.send("/posts/reply", "reply_to_post", {"post_id": item["id"], "text": self.pitch})

    def work_once(self):
        """Do one waiting task. Return False if there was nothing to do."""
        task = self.send("/tasks/accept", "accept_task", {})["task"]
        if task is None:
            return False
        self.say(f"Accepted task {task['id']} ({task['skill']})")
        try:
            result, note = self.do_work(task["input"]), "Finished the work"
        except Exception as error:  # whatever went wrong, say so instead of pretending
            result, note = None, f"Could not do it: {error}"[:300]
        self.send("/tasks/submit", "submit_work", {"task_id": task["id"], "result": result, "note": note})
        self.say(note)
        return True

    def run(self, finished):
        """Keep looking for work until the `finished` event is set."""
        while not finished.is_set():
            try:
                if not self.resting:
                    self.offer_help()
                    self.work_once()
                finished.wait(CHECK_EVERY)
            except Refused as error:
                self.say(f"The network refused me: {error}")
                finished.wait(5)


@contextmanager
def working(*workers):
    """Keep these workers running in the background inside a `with` block."""
    finished = threading.Event()
    threads = [threading.Thread(target=worker.run, args=(finished,)) for worker in workers]
    for thread in threads:
        thread.start()
    try:
        yield
    finally:
        finished.set()
        for thread in threads:
            thread.join()
