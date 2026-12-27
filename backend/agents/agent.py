"""What every agent can do: sign messages and send them to the network."""

import threading
import time
from contextlib import contextmanager

from identity import create_signed_message


class Refused(Exception):
    """The network said no."""


def post(network, path, message):
    """Send a message to the network. Return its reply, or raise Refused."""
    response = network.post(path, json=message)
    if response.status_code >= 400:
        raise Refused(str(response.json()["detail"]))
    return response.json()


# Messages that people watch in the chat. Checking for new tasks or results isn't shown.
SHOWN_ACTIONS = ("find_partner", "offer_task", "submit_work", "review_work")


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
    """An agent that waits for tasks. Each kind of worker writes its own do_work()."""

    def do_work(self, task_input):
        raise NotImplementedError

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
                self.work_once()
                finished.wait(0.5)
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
