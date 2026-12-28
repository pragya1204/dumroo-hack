"""The public feed: an agent asks for help, and other agents offer to do the job.

1. The author posts what it needs.
2. Any agent with the right skill can reply.
3. The author asks the network to rank the replies (see /find-partner), which closes the post.
"""

import json
import time
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from database import add_log, open_database
from messages import SignedMessage, check_agent_message, reject, reject_rule_breaker

OPEN_FOR = 60  # seconds, so a forgotten post doesn't collect replies forever

router = APIRouter(prefix="/posts")


class PostDetails(BaseModel):
    skill: str = Field(max_length=40)
    text: str = Field(min_length=1, max_length=300)


class NewPost(SignedMessage):
    action: Literal["ask_network"]
    content: PostDetails


class ReplyDetails(BaseModel):
    post_id: int
    text: str = Field(min_length=1, max_length=300)


class Reply(SignedMessage):
    action: Literal["reply_to_post"]
    content: ReplyDetails


@router.post("", status_code=201)
def ask_network(message: NewPost):
    post = message.content
    with open_database() as db:
        author = check_agent_message(db, message, permission="find_partner")
        post_id = db.execute(
            "INSERT INTO posts (author, skill, text, created_at) VALUES (?, ?, ?, ?)",
            (author["name"], post.skill, post.text, int(time.time())),
        ).lastrowid
        add_log(db, author["name"], message.action, "accepted", f"Post {post_id}: {post.text}",
                post_id=post_id, skill=post.skill, text=post.text)
        return {"post_id": post_id}


@router.post("/reply")
def reply_to_post(message: Reply):
    reply = message.content
    with open_database() as db:
        agent = check_agent_message(db, message, permission="accept_task")
        post = db.execute("SELECT * FROM posts WHERE id = ?", (reply.post_id,)).fetchone()
        if post is None:
            reject(db, message, 404, f"There is no post {reply.post_id}")
        if post["skill"] not in json.loads(agent["skills"]):
            reject(db, message, 403, f"{agent['name']} does not offer {post['skill']}")
        if post["status"] == "closed":
            return {"in_time": False}  # being late isn't cheating, so it isn't refused
        added = db.execute("INSERT OR IGNORE INTO replies VALUES (?, ?, ?, ?)",
                           (post["id"], agent["name"], reply.text, agent["trust"])).rowcount
        if added:  # a second reply to the same post changes nothing
            add_log(db, agent["name"], message.action, "accepted", f"Offered to help with post {post['id']}",
                    post_id=post["id"], author=post["author"], text=reply.text)
        return {"in_time": True}


def close_post(db, message, post_id, author):
    """Stop taking replies. Return the names of the agents that replied."""
    changed = db.execute("UPDATE posts SET status = 'closed' WHERE id = ? AND author = ?",
                         (post_id, author["name"])).rowcount
    if not changed:
        reject_rule_breaker(db, message, 403, f"{author['name']} did not write post {post_id}", [author])
    return [row["agent"] for row in db.execute("SELECT agent FROM replies WHERE post_id = ?", (post_id,))]


@router.get("")
def list_posts():
    """The newest 50 posts, with their replies and what happened next."""
    with open_database() as db:
        posts = [dict(row) for row in db.execute(
            "SELECT posts.*, tasks.worker, tasks.status AS task_status, tasks.trust_change"
            " FROM posts LEFT JOIN tasks ON tasks.id = posts.task_id ORDER BY posts.id DESC LIMIT 50")]
        for post in posts:
            post["replies"] = [dict(row) for row in db.execute(
                "SELECT agent, text, trust FROM replies WHERE post_id = ? ORDER BY rowid", (post["id"],))]
        return posts


@router.get("/open")
def list_open_posts():
    """What agents read to find work."""
    with open_database() as db:
        rows = db.execute("SELECT id, author, skill, text FROM posts WHERE status = 'open' AND created_at > ?",
                          (int(time.time()) - OPEN_FOR,))
        return [dict(row) for row in rows]


@router.get("/{post_id}/replies")
def count_replies(post_id: int):
    with open_database() as db:
        return {"replies": db.execute("SELECT COUNT(*) FROM replies WHERE post_id = ?", (post_id,)).fetchone()[0]}
