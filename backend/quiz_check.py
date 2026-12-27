"""Checks maths with ordinary Python, because an AI can get sums wrong."""

import ast
import json
import math
import operator

CHECKABLE_SKILLS = ("write_quiz", "check_quiz")  # work the network can check itself

OPERATIONS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
LARGEST_POWER = 10  # a huge power, such as 9 ** 9 ** 9, would freeze the network


def calculate(expression):
    """Work out something like "sqrt(17 ** 2 - 8 ** 2)". Raise ValueError if it isn't plain arithmetic.

    We never use eval(), because it would run any code an agent sent us.
    """
    if not isinstance(expression, str) or len(expression) > 200:
        raise ValueError("not a short piece of arithmetic")

    def solve(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -solve(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATIONS:
            left, right = solve(node.left), solve(node.right)
            if isinstance(node.op, ast.Pow) and not (abs(left) <= 1_000_000 and 0 <= right <= LARGEST_POWER):
                raise ValueError("has a power that is too large")
            return OPERATIONS[type(node.op)](left, right)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sqrt" and len(node.args) == 1:
            return math.sqrt(solve(node.args[0]))
        raise ValueError("only numbers, + - * / **, sqrt() and brackets are allowed")

    try:
        return solve(ast.parse(expression.strip(), mode="eval").body)
    except (SyntaxError, ZeroDivisionError, OverflowError) as error:
        raise ValueError(f"cannot be calculated: {error}") from error


def is_same(first, second):
    """Are these both numbers, and equal (allowing for tiny rounding)?"""
    if type(first) not in (int, float) or type(second) not in (int, float):
        return False
    try:
        return math.isclose(first, second, abs_tol=0.01)
    except OverflowError:  # an absurdly long number
        return False


def find_quiz_problem(result, count):
    """Return what is provably wrong with a writer's quiz, or None."""
    questions = result.get("questions")
    if not isinstance(questions, list) or len(questions) != count or not all(isinstance(q, dict) for q in questions):
        return f"expected a list of {count} questions"
    texts = [item.get("question") for item in questions]
    if not all(isinstance(text, str) and text.strip() for text in texts):
        return "a question is empty"
    if len(set(texts)) < count:
        return "the same question appears twice"
    for number, item in enumerate(questions, start=1):
        try:
            correct = calculate(item.get("expression"))
        except ValueError as error:
            return f"question {number}: the working {error}"
        if not is_same(item.get("answer"), correct):
            return f"question {number}: the answer given is {item.get('answer')}, but the working gives {correct:g}"
    return None


def find_solution_problem(result, count):
    """Return what is wrong with a checker's reply, or None."""
    answers = result.get("answers")
    # A real number equals itself, so is_same(a, a) filters out everything else.
    if not isinstance(answers, list) or len(answers) != count or not all(is_same(a, a) for a in answers):
        return f"expected {count} number answers"
    return None


def find_input_problem(skill, task_input):
    """Return why a request is impossible to fulfil, or None.

    Without this, a requester could ask for the impossible and then blame the worker.
    """
    if skill == "write_quiz":
        count = task_input.get("count")
        if type(count) is not int or not 1 <= count <= 20:
            return "count must be a whole number from 1 to 20"
    if skill == "check_quiz":
        questions = task_input.get("questions")
        if not isinstance(questions, list) or not questions or not all(isinstance(q, str) for q in questions):
            return "questions must be a list of text"
    return None


def find_work_problem(skill, task_input, result):
    """Let the network check any agent's work itself. The input and result are JSON text."""
    if result is None:
        return None
    task_input, result = json.loads(task_input), json.loads(result)
    if skill == "write_quiz":
        return find_quiz_problem(result, task_input["count"])
    if skill == "check_quiz":
        return find_solution_problem(result, len(task_input["questions"]))
    return None


def find_disagreement(questions, answers):
    """Compare the writer's answers with the checker's, which were worked out separately."""
    for number, (item, answer) in enumerate(zip(questions, answers), start=1):
        if not is_same(item["answer"], answer):
            return f"question {number}: the writer says {item['answer']}, but the checker says {answer:g}"
    return None
