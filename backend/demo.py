"""Three agents make a maths quiz together. Start the network first, then run:

    python backend/demo.py                 uses Gemini if there is a key
    python backend/demo.py --offline       uses saved questions, no key needed
"""

import argparse

import httpx2

from agents.agent import Refused, working
from agents.team import create_rivals, create_team
from agents.writer import LEVELS
from human import NETWORK_URL
from llm import has_key


def main():
    options = argparse.ArgumentParser()
    options.add_argument("--topic", default="a school picnic")
    options.add_argument("--count", type=int, default=3)
    options.add_argument("--level", default="class 8", choices=LEVELS)
    options.add_argument("--offline", action="store_true")
    options = options.parse_args()
    offline = options.offline or not has_key()
    print("Mode: OFFLINE, using saved questions\n" if offline else "Mode: Gemini\n")

    network = httpx2.Client(base_url=NETWORK_URL, timeout=30)
    try:
        coordinator, writer, checker = create_team(network, offline)
        with working(writer, checker, *create_rivals(network, offline)):
            quiz = coordinator.make_quiz(options.topic, options.count, options.level)
    except Refused as error:
        print(f"\nStopped, because the network said: {error}")
        return

    if quiz is None:
        print("\nNo quiz was released, because no trustworthy one could be made.")
        return
    print(f"\nQUIZ by {quiz['writer']}, checked by {quiz['checker']} (source: {quiz['made_by']})")
    for number, item in enumerate(quiz["questions"], start=1):
        print(f"\n{number}. {item['question']}\n   Answer: {item['answer']}   Working: {item['expression']}")


if __name__ == "__main__":
    try:
        main()
    except httpx2.ConnectError:
        print("The network is not running. Start it first (see README).")
