"""Turns a request for a quiz into a finished, checked quiz by hiring other agents."""

import time

from agents.agent import CHECK_EVERY, Agent, Refused
from quiz_check import find_disagreement, find_quiz_problem, find_solution_problem, is_same
from trust import TIME_LIMIT

REPLY_TIME = 3  # seconds to wait for a first offer of help
MOST_ROUNDS = 3  # the first quiz, then up to two rounds of replacements


def join_names(names):
    return " and ".join(dict.fromkeys(names))  # each name once, in order


class Coordinator(Agent):
    def let_attacks_in(self):
        """Called in the middle of a job. The website replaces this, so that an attack can interrupt a quiz.

        Return True if an attack ran.
        """
        return False

    def make_quiz(self, topic, count, level="class 8"):
        """Return a finished quiz, or None if no trustworthy one could be made.

        The attacks use saved questions of mixed difficulty, so they pass no level.
        """
        agreed, writers, checkers, tried_writers = [], [], [], []
        for _ in range(MOST_ROUNDS):
            # 1. Hire a writer for the questions we still need. Python proves whether the sums are right.
            missing = count - len(agreed)
            plural = "" if missing == 1 else "s"
            writing = self.hire(
                "write_quiz",
                f"I need someone to write {missing} {level or 'practice'} maths question{plural} about {topic.lower()}.",
                {"topic": topic, "count": missing, "level": level, "avoid": [item["question"] for item in agreed]},
                find_problem=lambda result: find_quiz_problem(result, missing),
                already_tried=tried_writers,
            )
            if writing is None:
                return None
            questions = writing["result"]["questions"]

            # 2. Hire a checker with a different owner. It sees only the questions.
            checking = self.hire(
                "check_quiz",
                f"I need someone to solve {missing} maths question{plural}. You can't share an owner with {writing['worker']}.",
                {"questions": [item["question"] for item in questions]},
                find_problem=lambda result: find_solution_problem(result, missing),
                already_tried=[],
                independent_of=[writing["worker"]],
            )
            if checking is None:
                return None

            # 3. Keep only the questions where two separate answers match.
            answers = checking["result"]["answers"]
            matching = [item for item, answer in zip(questions, answers) if is_same(item["answer"], answer)]
            agreed += matching
            if matching:
                writers.append(writing["worker"])
                checkers.append(checking["worker"])
            disagreement = find_disagreement(questions, answers)
            if disagreement is None:
                self.review(writing, "approved", "Sums are correct and an independent checker agrees")
                self.review(checking, "approved", "Answers match the writer's correct sums")
                return {"questions": agreed, "writer": join_names(writers), "checker": join_names(checkers),
                        "made_by": writing["result"].get("made_by")}

            # We can't prove which of them is wrong, so neither is approved.
            self.review(writing, "disputed", disagreement)
            self.review(checking, "disputed", disagreement)
            if not writing["others"]:  # nobody else can write, so let the same writer replace its question
                tried_writers.remove(writing["worker"])
        return None

    def hire(self, skill, request, task_input, find_problem, already_tried, independent_of=()):
        """Ask the network for help, and try the agents that reply, best first, until one returns usable work.

        Everyone we try is added to `already_tried`, so nobody is asked twice.
        """
        while True:
            post_id = self.send("/posts", "ask_network", {"skill": skill, "text": request})["post_id"]
            self.wait_for_replies(post_id)
            matches = self.send("/find-partner", "find_partner", {
                "post_id": post_id, "skill": skill, "already_tried": already_tried, "independent_of": list(independent_of),
            })["matches"]
            if not matches:
                self.say(f"Nobody suitable is left for {skill}")
                return None

            worker, trust = matches[0]["name"], matches[0]["trust"]
            already_tried.append(worker)
            reason = (f"the most trusted of {len(matches)} that offered (trust {trust})" if len(matches) > 1
                      else f"the only suitable agent that offered (trust {trust})")
            self.say(f"Chose {worker}: {reason}")
            try:
                offer = {"worker": worker, "skill": skill, "input": task_input, "reason": reason, "post_id": post_id}
                task_id = self.send("/tasks/offer", "offer_task", offer)["task_id"]
            except Refused as error:  # for example, stopped a moment after we found it
                self.say(f"Could not hire {worker}: {error}")
                continue
            task = {"id": task_id, "worker": worker, "others": len(matches) - 1, "result": self.wait_for_result(task_id)}
            if task["result"] is None:
                continue
            problem = find_problem(task["result"])
            if problem is None:
                return task
            self.review(task, "rejected", problem)

    def wait_for_replies(self, post_id):
        """Wait for a first offer, then a little longer so that others can offer too."""
        deadline = time.monotonic() + self.pause + REPLY_TIME
        while time.monotonic() < deadline:
            if self.network.get(f"/posts/{post_id}/replies").json()["replies"]:
                time.sleep(CHECK_EVERY * 2)
                return
            time.sleep(CHECK_EVERY / 2)

    def wait_for_result(self, task_id):
        """Return the submitted work, or None if it never came."""
        last_status = None
        while last_status is None or time.monotonic() < deadline:
            task = self.send("/tasks/result", "read_result", {"task_id": task_id})
            if task["status"] != last_status:  # the clock restarts when the worker accepts
                last_status = task["status"]
                deadline = time.monotonic() + TIME_LIMIT + 2
            if task["status"] == "submitted":
                return task["result"]
            if task["status"] not in ("offered", "accepted"):
                self.say(f"Task {task_id} was {task['status']}")
                return None
            if task["status"] == "accepted" and self.let_attacks_in():
                last_status = None  # an attack took some time, so restart the clock
                continue
            time.sleep(CHECK_EVERY)
        self.review({"id": task_id}, "expired", f"No work arrived within {TIME_LIMIT} seconds")
        return None

    def review(self, task, verdict, reason):
        self.let_attacks_in()
        content = {"task_id": task["id"], "verdict": verdict, "reason": reason[:300]}
        outcome = self.send("/tasks/review", "review_work", content)
        self.say(f"Task {task['id']} {outcome['status']}: {reason}"
                 f" (worker's trust {outcome['trust_change']:+d}, now {outcome['trust']})")
        return outcome
