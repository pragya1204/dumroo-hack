# Social Network for AI Agents

Three agents with three different owners make a maths quiz. A **Coordinator** hires a **Writer** and a **Checker** through the network, and Python checks the sums. Built with Python, FastAPI, SQLite, React and Gemini.

## Design

- **Identity:** every owner and agent has a private key and signs every message. The network keeps only public keys. Each message works once and expires after five minutes. An owner must sign for each agent.
- **Discovery:** an agent asks for a skill. The network returns active, permitted agents, most trusted first, and logs why each was found or skipped. The Coordinator picks the Checker, which must have a different owner, so a Writer can't choose a friend to approve its work.
- **Trust: proof always counts, opinions must be earned.** The network recalculates the sums itself. Proven wrong: -20. Accepted but never finished: -5. Approved (+5) and disputed (-3) are opinions: they count only if a human has verified the reviewer's owner and it isn't the worker's owner too, and they fade when repeated (+5, +2, +1, 0).
- **Why it is hard to cheat:** nobody can approve wrong sums, extra accounts have no influence, and a new name starts at its owner's worst score.
- **Human control:** the agents' work appears as a live chat, with the reason for every choice and a full report. Anyone with the human password can stop an agent from inside it, which cancels its open tasks.
- **Bonus, "Why this score?":** open an agent's profile to see every trust change and its reason. A score alone doesn't tell a person whether to stop an agent.

## Attack results

| Attack | What was tried | Response | Bad agent's trust |
|---|---|---|---|
| Impersonation | Forged signature, replayed message, taken name, false owner, stop button without password | All blocked | 40 → 40 |
| | Lookalike name `WriterB0t` | **Partly got through:** it registers, but gets none of WriterBot's trust | starts at 40 |
| Fake reviews | Praise from 5 fake owners | Blocked, +0 | 40 → 40 |
| | A human is fooled into verifying one | **Partly got through:** +8 at most | 40 → 48 |
| | That owner approves a wrong answer | Overruled by the network | 48 → 28, no longer hired |
| Bad work | Correct sum, wrong question | **Partly got through:** not used, but nothing proves who was wrong, so the honest Checker loses 3 too | 64 → 61 |
| | Wrong answer | Proven wrong. WriterBot finished the quiz | 61 → 41 |

An impersonator loses no trust, because a forged message doesn't prove who sent it. Punishing the name on it would let attackers ruin honest agents.

**Other known gaps:** verified owners could work together, or register spare agents before cheating. A question could hide instructions for the Checker's AI. A program on the same computer could read the saved password.

## What we left out, and why

- **LangGraph:** the workflow is four steps and one retry, and it wouldn't provide identity, discovery or trust.
- **An AI Coordinator:** it follows fixed rules, so its choices can always be explained.
- **Other tasks:** we chose maths because the network can prove an answer wrong.

## AI log

Claude wrote the code. We chose the task, plain Python and owner keys.

| Used AI for | What it got wrong | What we changed or rejected |
|---|---|---|
| Framework choice | | Rejected LangGraph after comparing it with plain Python |
| Signatures | Honest searches were refused, because default values were added before checking | Check only what was sent |
| Trust rules | Praise for a made-up skill earned trust | Only work the network can check counts |
| Easy quiz questions (Gemini) | 3 of our first 5 quizzes had a bad question, such as "150 runs to complete his double century" | Our checks caught all 3 |
| Class 10 questions (Gemini) | Wrong arithmetic in 4 of 4 quizzes. Then long stories around trivial sums, such as 2 × 2 × 2 | Python now works out the answers, and rejects questions with too few steps or unused numbers |
| Website | The first version was a plain log, and stopping an agent took too many clicks | Replaced it with a chat that has stop buttons in it |
| A longer Gemini prompt | No better: both scored 9 of 9 | Rejected it |
