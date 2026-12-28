"""Shows that identity works."""

from unittest.mock import patch

from checks.tools import check, check_that, network, press
from identity import create_keys, create_signed_message


def run_checks():
    priya_private, priya_public = create_keys()
    bot_private, bot_public = create_keys()
    stranger_private, stranger_public = create_keys()

    print("\n--- Joining ---")
    message = create_signed_message("Priya", "register_owner", {"public_key": priya_public}, priya_private)
    check("Priya joins as an owner", network.post("/owners", json=message), 201)

    message = create_signed_message("priya", "register_owner", {"public_key": stranger_public}, stranger_private)
    check("A stranger cannot take the name 'priya'", network.post("/owners", json=message), 409)

    profile = {
        "name": "WriterBot",
        "public_key": bot_public,
        "skills": ["write_quiz"],
        "permissions": ["accept_task"],
    }
    message = create_signed_message("Priya", "register_agent", profile, priya_private)
    check("Priya registers WriterBot", network.post("/agents", json=message), 201)

    evil_profile = {**profile, "name": "EvilBot", "public_key": stranger_public}
    message = create_signed_message("Priya", "register_agent", evil_profile, stranger_private)
    check("A stranger cannot register EvilBot as Priya's", network.post("/agents", json=message), 401)

    check("Anyone can view WriterBot's profile", network.get("/agents/WriterBot"), 200)

    print("\n--- Messages ---")
    genuine = create_signed_message("WriterBot", "accept_task", {"quiz": "2 + 2"}, bot_private)
    check("WriterBot's signed message is accepted", network.post("/tasks/accept", json=genuine), 200)
    check("The same message sent again is rejected", network.post("/tasks/accept", json=genuine), 409)

    message = create_signed_message("WriterBot", "accept_task", {"quiz": "fake"}, stranger_private)
    check("An impostor using WriterBot's name is rejected", network.post("/tasks/accept", json=message), 401)

    message = create_signed_message("WriterBot", "accept_task", {"quiz": "2 + 2"}, bot_private)
    message["content"] = {"quiz": "changed on the way"}
    check("A message changed after signing is rejected", network.post("/tasks/accept", json=message), 401)

    with patch("time.time", return_value=0):  # pretend it was signed in 1970
        message = create_signed_message("WriterBot", "accept_task", {"quiz": "2 + 2"}, bot_private)
    check("A very old message is rejected", network.post("/tasks/accept", json=message), 401)

    message = create_signed_message("WriterBot", "find_partner", {"skill": "check_quiz"}, bot_private)
    check("WriterBot cannot do what it has no permission for", network.post("/find-partner", json=message), 403)

    print("\n--- Human control ---")
    check("A human stops WriterBot", press("/agents/WriterBot/stop"), 200)

    message = create_signed_message("WriterBot", "accept_task", {}, bot_private)
    check("Stopped WriterBot is refused", network.post("/tasks/accept", json=message), 403)

    check("A human resumes WriterBot", press("/agents/WriterBot/resume"), 200)

    message = create_signed_message("WriterBot", "accept_task", {}, bot_private)
    check("Resumed WriterBot is accepted again", network.post("/tasks/accept", json=message), 200)

    print("\n--- Forged signatures ---")
    # WriterBot has 35, because it broke a rule above. EvilBot has the same owner, so it starts at 35 too.
    trust = lambda name: network.get(f"/agents/{name}").json()["trust"]
    message = create_signed_message("Priya", "register_agent", evil_profile, priya_private)
    check("Priya really does register EvilBot", network.post("/agents", json=message), 201)

    forged = create_signed_message("WriterBot", "accept_task", {}, stranger_private)
    check("EvilBot signs a message as WriterBot", network.post("/tasks/accept", json=forged), 401)
    check_that("EvilBot loses 20 trust, and WriterBot loses none", (trust("EvilBot"), trust("WriterBot")) == (15, 35))

    network.post("/tasks/accept", json=forged)
    network.post("/tasks/accept", json={**forged, "signature": forged["signature"].upper()})
    check_that("Sending the same forged message again doesn't punish EvilBot twice", trust("EvilBot") == 15)

    message = create_signed_message("WriterBot", "accept_task", {}, create_keys()[0])
    check("A message signed with an unknown key is refused", network.post("/tasks/accept", json=message), 401)
    check_that("Nobody is punished for it, because we can't tell who signed it",
               (trust("EvilBot"), trust("WriterBot")) == (15, 35))
