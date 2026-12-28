"""Writes maths quizzes."""

import re

from agents.agent import Worker
from agents.samples import SAMPLES
from llm import ask_ai
from quiz_check import calculate, find_quiz_problem

# For each level: the fewest sums a question may need, what to ask about, and an example.
LEVELS = {
    "class 6": (2, "whole numbers, fractions, percentages and averages",
                "(40 - 40 * 25 / 100) * 6"),
    "class 8": (3, "profit and discount, ratio, speed, area, volume and simple interest",
                "4500 * (1 + 40 / 100) * (1 - 15 / 100) - 4500"),
    "class 10": (4, "compound interest, work and time, relative speed, Pythagoras, volume and arithmetic progressions",
                 "1 / (1 / 12 + 1 / 18 - 1 / 36)"),
}
SPARES = 3  # extra questions to ask for, because some won't be good enough

PROMPT = """Write {count} different maths word problems for {level} students.
The topic is "{topic}", and every single problem must clearly be about it.
Give each problem a different situation. If the topic is a kind of maths, every problem must need that maths.
Only if it is an everyday topic, use some of these kinds of maths, where they fit it naturally: {ideas}.
The final answer must depend on every number and every step in the story, with at least {steps} sums in the working.
For example, this working has enough depth: {example}
Each problem must have only one possible reading, make sense in real life, and end by asking for one number with its unit.
Use rupees for money. Don't use pi. The answer must be exact, with at most 2 decimal places.
Reply with only a JSON list of objects with these keys:
"question": the word problem, with no hints, formulas or working
"expression": the full working as one sum, using only numbers, + - * / ** sqrt() and brackets.
Copy each number exactly as it is in the question, so write 15% as 15 / 100."""


def find_numbers(text):
    """Every number in some text, except ones like "10th"."""
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?(?!\d*(?:st|nd|rd|th))", text)}


def finish_question(item, fewest_sums):
    """Work out the answer with Python. Return None if the question isn't good enough."""
    try:
        question, expression = item["question"], item["expression"]
        if re.search(r"\bhint\b|sqrt|\*\*", question, re.IGNORECASE):  # it gives away the working
            return None
        answer = calculate(expression)
        neat = round(answer, 2)
        is_neat = answer > 0 and abs(answer - neat) < 1e-6
        is_deep = len(re.findall(r"\*\*|sqrt|[-+*/]", expression)) >= fewest_sums
        uses_everything = find_numbers(question) <= find_numbers(expression)
        if not (is_neat and is_deep and uses_everything):
            return None
        return {"question": question, "expression": expression, "answer": int(neat) if neat == int(neat) else neat}
    except (ValueError, KeyError, TypeError):  # the AI didn't follow the format
        return None


class Writer(Worker):
    skill = "write_quiz"
    pitch = "I can write these. Python works out my answers, so the sums will be right."

    def __init__(self, name, private_key, network, offline):
        super().__init__(name, private_key, network)
        self.offline = offline

    def do_work(self, task_input):
        count, level = task_input["count"], task_input.get("level", "class 8")
        avoid = task_input.get("avoid", [])  # questions the quiz already has
        if self.offline:
            return self.use_samples(count, avoid)

        steps, ideas, example = LEVELS[level]
        prompt = PROMPT.format(count=count + SPARES, topic=task_input["topic"], level=level,
                               steps=steps, ideas=ideas, example=example)
        usable = {}  # good questions so far, by their text, so none can appear twice
        for _ in range(3):
            drafts, model = ask_ai(prompt)
            for good in filter(None, (finish_question(draft, steps) for draft in drafts)):
                if good["question"] not in avoid:
                    usable[good["question"]] = good
            self.say(f"{len(usable)} questions are good enough so far")
            quiz = {"questions": list(usable.values())[:count], "made_by": model}
            if find_quiz_problem(quiz, count) is None:
                return quiz
        raise ValueError("I couldn't write enough questions that were good enough")

    def use_samples(self, count, avoid):
        unused = [sample for sample in SAMPLES if sample["question"] not in avoid]
        if count > len(unused):
            raise ValueError(f"offline mode only has {len(unused)} unused questions")
        questions = [{key: s[key] for key in ("question", "expression", "answer")} for s in unused[:count]]
        return {"questions": questions, "made_by": "offline sample"}
