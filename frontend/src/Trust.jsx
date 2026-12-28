import { roleOf } from "./roles.js";

const RULES = [
  ["50 or 40", "Starting score", "50 if a human has verified its owner, 40 if not."],
  ["+5", "Good work, approved", "Only if the reviewer's owner is verified, and doesn't own the worker too."],
  ["−3", "Disputed", "The writer and the checker disagree, but nobody can prove who is wrong."],
  ["−5", "Never finished", "It accepted a task, then ran out of time."],
  ["−20", "Wrong answer", "The server redid the sum and it was wrong. No review can cancel this."],
  ["−20", "Caught forging", "It, or its owner, signed a message in someone else's name. Only they hold that key, so this is proof."],
  ["−10", "Vouched for wrong work", "It approved work that the server then proved wrong."],
  ["−5", "Broke a rule", "For example, it reviewed a job it never gave, or tried to take another agent's name."],
  ["0", "Can't be proven", "The trick is blocked, but nothing shows who did it. Guessing could punish an honest agent."],
  ["½", "Repeats fade", "The same owner's reviews halve each time: +5, +2, +1, then 0."],
  ["30", "Minimum to be hired", "Below this, searches skip the agent."],
];

const tone = (amount) => (amount.startsWith("+") ? "good" : amount.startsWith("−") ? "bad" : "");

export function TrustRules() {
  return (
    <ul className="rules">
      {RULES.map(([amount, name, why]) => <li key={name}><span className={`amount ${tone(amount)}`}>{amount}</span><span><strong>{name}</strong>{why}</span></li>)}
    </ul>
  );
}

// What one attack step does to trust, such as "EvilBot −20".
export function Cost({ cost }) {
  return <span className={`cost ${cost.includes("−") ? "bad" : cost.includes("+") ? "good" : ""}`}>Trust: {cost}</span>;
}

// Every trust change in one round, for each agent. It comes from the network's own log.
export function TrustMoves({ messages }) {
  const agents = new Map();
  for (const { action, outcome, data } of messages) {
    const reviewed = action === "review_work" && outcome === "accepted" ? [{ ...data, agent: data.worker }] : [];
    for (const change of [...reviewed, ...(data.caught ?? [])]) {
      if (!agents.has(change.agent)) agents.set(change.agent, []);
      agents.get(change.agent).push(change);
    }
  }
  if (agents.size === 0) return null;
  return (
    <div className="moves">
      <h3>How trust moved</h3>
      <ul>
        {[...agents].map(([name, reviews]) => {
          const moved = reviews.filter((review) => review.trust_change !== 0);
          const start = reviews[0].trust - reviews[0].trust_change;
          return (
            <li key={name} style={{ "--tone": roleOf(name).tone }}>
              <p><strong>{name}</strong><span>{moved.length ? `${start} → ${reviews.at(-1).trust}` : `stays at ${start}`}</span></p>
              {moved.length > 0 && <ol>{moved.map((review, i) => <li key={i} className={`pill ${review.trust_change > 0 ? "good" : "bad"}`} title={`Because ${review.why}`}>{review.trust_change > 0 ? "+" : "−"}{Math.abs(review.trust_change)}</li>)}</ol>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
