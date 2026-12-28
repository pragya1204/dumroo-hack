import { useState } from "react";
import { read } from "./api.js";
import { SKILLS } from "./roles.js";

const EVENTS = [["approved", "Does good work"], ["disputed", "Gets disputed"], ["expired", "Never finishes"], ["rejected", "Gives a wrong answer"],
  ["forged", "Forges a signature"], ["vouched", "Approves wrong work"], ["broke_rule", "Breaks a rule"]];

function explain(name, result) {
  const { skill, problem, favourite_before: before, favourite_after: after, owners_to_recover: owners } = result;
  const job = (SKILLS[skill] ?? skill ?? "").toLowerCase();
  const lines = [];
  if (!skill) lines.push("It hires others and is never hired itself, so it could keep working. A person would have to stop it.");
  else if (problem) lines.push(`Nobody could hire it: ${problem}.`);
  else if (before !== after) lines.push(after === name ? `It would overtake ${before} and be picked first to ${job}.` : `${after} would be picked first to ${job} instead.`);
  else lines.push(after === name ? `It would still be picked first to ${job}.` : `${after} would still be picked before it.`);
  if (owners) lines.push(`To earn this back, it needs good work approved by ${owners} different verified owner${owners === 1 ? "" : "s"}.`);
  return lines;
}

// Shows what one event would do to an agent. The network works it out with its real rules and saves nothing.
export default function WhatIf({ agent }) {
  const [event, setEvent] = useState(null);
  const [result, setResult] = useState(null);
  const choose = (id) => { setEvent(id); read(`/agents/${agent.name}/what-if/${id}`).then(setResult).catch(() => setResult(null)); };
  const tone = result && (result.after > result.before ? "good" : result.after < result.before ? "bad" : "");
  return (
    <div className="what-if">
      <p className="hint">Pick something to see what would follow. Nothing really changes.</p>
      <div className="row">{EVENTS.map(([id, label]) => <button key={id} className="chip" aria-pressed={event === id} onClick={() => choose(id)}>{label}</button>)}</div>
      {result && (
        <div className={`what-if-result ${tone}`} aria-live="polite">
          <p className="scores"><span><b>{result.before}</b></span><span><i>→</i><b>{result.after}</b></span></p>
          {explain(agent.name, result).map((line) => <p key={line}>{line}</p>)}
        </div>
      )}
    </div>
  );
}
