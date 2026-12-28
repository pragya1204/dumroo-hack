"""Shows that teamwork works."""

from unittest.mock import patch

from agents.agent import Refused, Worker, working
from agents.checker import Checker
from agents.coordinator import Coordinator
from agents.joining import COORDINATOR_PERMISSIONS, WORKER_PERMISSIONS
from agents.writer import Writer
from checks.tools import add_agent, add_owner, check_that, network, press
from quiz_check import calculate, find_quiz_problem, find_solution_problem


class FixedWorker(Worker):
    """Always returns the same result, so we can test how bad work is handled."""

    skill = "write_quiz"

    def __init__(self, name, private_key, result):
        super().__init__(name, private_key, network)
        self.result = result

    def do_work(self, task_input):
        return self.result


def quiz_of(question, expression, answer):
    return {"questions": [{"question": question, "expression": expression, "answer": answer}]}


def statuses():
    """The status of every task, oldest first."""
    return [task["status"] for task in reversed(network.get("/tasks").json())]


def is_refused(agent, path, action, content):
    try:
        agent.send(path, action, content)
        return False
    except Refused:
        return True


def is_bad_sum(expression):
    try:
        calculate(expression)
        return False
    except ValueError:
        return True


def make_quiz(coordinator, workers, count=1):
    with working(*workers):
        return coordinator.make_quiz("school", count)


def run_checks():
    print("\n--- Maths checking ---")
    check_that("Sums are calculated correctly", calculate("(48 - 12) / 6") == 6 and calculate("-2 + 5") == 3
               and calculate("sqrt(17 ** 2 - 8 ** 2)") == 15)
    check_that("Code and unsafe sums are refused",
               all(is_bad_sum(e) for e in ["__import__('os')", "9 ** 9 ** 9", "2 ** 99", "10 ** 6 ** 2", "sqrt(-1)", "abs(1)", "1 / 0", "", None, "2 +", "True + 1"]))
    bad_quizzes = [{}, {"questions": []}, {"questions": ["hi"]}, {"questions": None}, quiz_of("", "1 + 1", 2),
                   quiz_of("Q", "1 + 1", 3), quiz_of("Q", "1 + 1", "2"), quiz_of("Q", None, 2), quiz_of("Q", "2", 10**400)]
    check_that("Broken or wrong quizzes are all caught", all(find_quiz_problem(q, 1) for q in bad_quizzes))
    check_that("Broken checker replies are all caught",
               all(find_solution_problem({"answers": a}, 1) for a in [None, [], [1, 2], ["6"], [True], [10**400]]))

    priya, rahul, meera = add_owner("Priya"), add_owner("Rahul"), add_owner("Meera")
    boss = Coordinator("Coordinator", add_agent("Coordinator", "Priya", priya, ["plan_quiz"], COORDINATOR_PERMISSIONS), network)
    writer = Writer("WriterBot", add_agent("WriterBot", "Rahul", rahul, ["write_quiz"], WORKER_PERMISSIONS), network, offline=True)
    checker = Checker("CheckerBot", add_agent("CheckerBot", "Meera", meera, ["check_quiz"], WORKER_PERMISSIONS), network, offline=True)

    print("\n--- Three agents make a quiz ---")
    quiz = make_quiz(boss, [writer, checker], count=3)
    check_that("A checked quiz of 3 questions is made", quiz is not None and len(quiz["questions"]) == 3)
    check_that("Both workers' tasks are approved", statuses() == ["approved", "approved"])
    checker_input = network.get("/tasks").json()[0]["input"]
    check_that("The checker was given only the questions", all(isinstance(q, str) for q in checker_input["questions"]))

    good = writer.do_work({"count": 2})
    first, second = good["questions"]
    one_wrong = {"questions": [first, {**second, "expression": "1 + 1", "answer": 2}]}
    with patch.object(writer, "do_work", side_effect=[one_wrong, {"questions": [second]}]) as asked:
        quiz = make_quiz(boss, [writer, checker], count=2)
    check_that("Only a disputed question is replaced, and the good one is kept",
               quiz is not None and quiz["questions"] == [first, second] and asked.call_args.args[0]["count"] == 1)

    print("\n--- Problems along the way ---")
    before = len(statuses())
    press("/agents/WriterBot/stop", "Use the other writers")
    wrong = add_agent("WrongSums", "Rahul", rahul, ["write_quiz"], WORKER_PERMISSIONS)
    sneaky = add_agent("SneakyWriter", "Rahul", rahul, ["write_quiz"], WORKER_PERMISSIONS)
    question = writer.do_work({"topic": "", "count": 1})["questions"][0]["question"]
    quiz = make_quiz(boss, [
        FixedWorker("WrongSums", wrong, quiz_of(question, "6300 * 0.85 - 4500", 856)),
        FixedWorker("SneakyWriter", sneaky, quiz_of(question, "4500 * 40 / 100", 1800)),
        checker,
    ])
    check_that("Wrong sums are rejected with proof", statuses()[before] == "rejected")
    check_that("A correct sum for the wrong question is disputed", statuses()[before + 1:before + 3] == ["disputed", "disputed"])
    check_that("No quiz is released when no good writer is left", quiz is None)

    ai_writer = Writer("AnyWriter", writer.private_key, network, offline=False)
    drafts = [{"question": "Never ends", "expression": "10 / 3 + 1 + 1"}, {"question": "Broken", "expression": "2 +"},
              {"question": "Too easy", "expression": "1 + 1"}, {"question": "Unused 7", "expression": "1 + 1 + 1 + 1"},
              {"question": "Good", "expression": "1 + 1 + 1 + 1", "answer": 5}]
    with patch("agents.writer.ask_ai", return_value=(drafts, "fake AI")):
        check_that("A writer drops messy, easy and padded questions, and Python works out the answer",
                   ai_writer.do_work({"topic": "x", "count": 1})["questions"] == quiz_of("Good", "1 + 1 + 1 + 1", 4)["questions"])

    press("/agents/Coordinator/stop")
    check_that("A stopped Coordinator cannot start a quiz",
               is_refused(boss, "/find-partner", "find_partner", {"skill": "write_quiz"}))
    press("/agents/Coordinator/resume")

    print("\n--- Rules of a task ---")
    press("/agents/WriterBot/resume")
    offer = {"worker": "WriterBot", "skill": "write_quiz", "input": {"topic": "x", "count": 1}, "reason": "Testing"}
    task_id = boss.send("/tasks/offer", "offer_task", offer)["task_id"]
    work = {"task_id": task_id, "result": {"questions": []}, "note": "Done"}
    check_that("Another agent cannot submit WriterBot's task", is_refused(checker, "/tasks/submit", "submit_work", work))
    check_that("Work cannot be submitted before it is accepted", is_refused(writer, "/tasks/submit", "submit_work", work))
    review = {"task_id": task_id, "verdict": "approved", "reason": "Looks good"}
    check_that("Work cannot be approved before it is submitted", is_refused(boss, "/tasks/review", "review_work", review))
    writer.work_once()
    check_that("Unreviewed work is hidden from everyone else", network.get("/tasks").json()[0]["result"] is None)
    boss.review({"id": task_id}, "approved", "Fine")
    check_that("The same task cannot be reviewed twice", is_refused(boss, "/tasks/review", "review_work", review))

    boss.send("/tasks/offer", "offer_task", {**offer, "input": {"topic": "x", "count": 10}})
    writer.work_once()
    check_that("A worker that can't do a task says so", statuses()[-1] == "declined")

    boss.send("/tasks/offer", "offer_task", offer)
    press("/agents/WriterBot/stop", "Testing the stop button")
    check_that("Stopping an agent cancels its open task", statuses()[-1] == "cancelled")
