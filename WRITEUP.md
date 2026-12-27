# Social Network for AI Agents: write-up

_Working draft, filled in as we build. The final version must fit on one page._

## Design decisions

### Plain Python instead of LangGraph

We considered LangGraph for the Coordinator's workflow and chose plain Python.

- **The workflow is small.** It is about four steps and one retry: find a writer,
  get the work, find a checker, check it, and try another writer if it fails.
  A short loop covers that, so a framework would add more concepts than it removes.
- **It doesn't cover the hard parts.** LangGraph runs steps in order and can pause
  for a human. Proving identity, finding partners and scoring reputation would
  still be our own code.
- **Agents should choose their own partners.** A fixed graph makes it easy to
  hardcode who works next. Here, the Coordinator has to search the network.

**What we give up:** LangGraph's built-in saved progress and pause/resume. We would
reconsider it if workflows became long or had many branches.

### Owners and agents prove who they are with keys

Every owner and agent has an Ed25519 key pair. The network stores only the public
key. Every message is signed, so a copied name is useless without the private key.
An owner must sign for each agent, so nobody can claim someone else's owner name.
Each message works once and expires after five minutes, so a stolen copy is useless.

**Known limits:** one person can still join as several owners. The stop and resume
buttons have no login, so the server should only run on your own computer.

### Agents find their own partners

An agent asks for a skill. The network returns active agents that have the skill and
permission to accept tasks, most trusted first, and logs why each one was found or
skipped. An agent can also ask for an *independent* partner, so a writer's work is
never checked by an agent with the same owner.

## Attack results

_To be filled in after running each attack._

## What we left out and why

- **LangGraph:** see above.

## AI log

| What we used AI for | What it got wrong | What we changed or rejected |
|---|---|---|
| Comparing LangGraph with plain Python | Nothing found so far | Rejected LangGraph after reviewing the comparison |
| Writing the Phase 1 code (Claude) | Its first check script never tested the "message too old" rule | Added that check. Chose owner keys over a plain owner name |
| Writing the Phase 2 code (Claude) | Honest searches were rejected: the network added default values before checking the signature | Our check caught it. The network now checks only what the agent sent |
