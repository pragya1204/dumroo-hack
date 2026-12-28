"""Shows that discovery works."""

from checks.tools import add_agent, add_owner, check, check_that, network, press
from database import open_database
from identity import create_keys, create_signed_message


def set_trust(name, trust):
    """Pretend an agent has earned this score. Phase 4 makes scores real."""
    with open_database() as db:
        db.execute("UPDATE agents SET trust = ? WHERE name = ?", (trust, name))


def search(sender, key, skill, **filters):
    message = create_signed_message(sender, "find_partner", {"skill": skill, **filters}, key)
    return network.post("/find-partner", json=message)


def send(sender, key, path, action, content):
    return network.post(path, json=create_signed_message(sender, action, content, key))


def names(response):
    return [match["name"] for match in response.json()["matches"]]


def run_checks():
    priya, rahul = add_owner("Priya"), add_owner("Rahul")
    boss = add_agent("Coordinator", "Priya", priya, ["plan_quiz"], ["find_partner"])
    writer = add_agent("WriterA", "Priya", priya, ["write_quiz"], ["accept_task"])
    writer_b = add_agent("WriterB", "Rahul", rahul, ["write_quiz"], ["accept_task"])
    add_agent("CheckerP", "Priya", priya, ["check_quiz"], ["accept_task"])
    checker = add_agent("CheckerR", "Rahul", rahul, ["check_quiz"], ["accept_task"])
    add_agent("ReadOnlyBot", "Rahul", rahul, ["write_quiz"], [])

    print("\n--- Finding a partner ---")
    response = search("Coordinator", boss, "write_quiz")
    check("Coordinator can search", response, 200)
    check_that("Only allowed writers are found; equal trust, so first to join leads",
               names(response) == ["WriterA", "WriterB"])

    set_trust("WriterB", 80)
    check_that("The more trusted writer now comes first",
               names(search("Coordinator", boss, "write_quiz")) == ["WriterB", "WriterA"])

    set_trust("WriterA", 10)
    check_that("A writer with very low trust is not suggested",
               names(search("Coordinator", boss, "write_quiz")) == ["WriterB"])
    set_trust("WriterA", 50)

    check_that("After WriterB fails, the search moves on to WriterA",
               names(search("Coordinator", boss, "write_quiz", already_tried=["writerb"])) == ["WriterA"])

    press("/agents/WriterB/stop")
    check_that("A stopped writer is not suggested",
               names(search("Coordinator", boss, "write_quiz")) == ["WriterA"])

    check_that("WriterA's work goes to a checker with a different owner",
               names(search("Coordinator", boss, "check_quiz", independent_of=["WriterA"])) == ["CheckerR"])

    check_that("An unknown skill finds nobody",
               names(search("Coordinator", boss, "fly_plane")) == [])

    print("\n--- Misuse ---")
    check("An impostor cannot search as Coordinator", search("Coordinator", create_keys()[0], "write_quiz"), 401)
    check("WriterA has no permission to search", search("WriterA", writer, "check_quiz"), 403)
    check("A misspelled agent name is refused, not ignored",
          search("Coordinator", boss, "check_quiz", independent_of=["WriterX"]), 404)

    print("\n--- The feed ---")
    press("/agents/WriterB/resume")
    ask = {"skill": "write_quiz", "text": "I need a writer"}
    post_id = send("Coordinator", boss, "/posts", "ask_network", ask).json()["post_id"]
    reply = {"post_id": post_id, "text": "I can help"}
    check("A worker can't post a request", send("WriterA", writer, "/posts", "ask_network", ask), 403)
    check("An impostor can't reply as WriterB", send("WriterB", create_keys()[0], "/posts/reply", "reply_to_post", reply), 401)
    check("An agent without the skill can't reply", send("CheckerR", checker, "/posts/reply", "reply_to_post", reply), 403)
    check("WriterA can offer to help", send("WriterA", writer, "/posts/reply", "reply_to_post", reply), 200)
    check_that("Only an agent that offered is chosen, even if another has more trust",
               names(search("Coordinator", boss, "write_quiz", post_id=post_id)) == ["WriterA"])
    check_that("An offer that comes too late doesn't count",
               not send("WriterB", writer_b, "/posts/reply", "reply_to_post", reply).json()["in_time"]
               and len(network.get("/posts").json()[0]["replies"]) == 1)
    check("Nobody can choose for a post they didn't write",
          search("Coordinator", boss, "write_quiz", post_id=999), 403)
