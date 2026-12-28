import { ArrowRight, Drama, Megaphone, Play, TriangleAlert } from "lucide-react";
import StoppedNotice from "./StoppedNotice.jsx";
import { Cost, TrustRules } from "./Trust.jsx";
import { ATTACKS, RESULT_MEANING, RESULT_TONE } from "./roles.js";

const ICONS = { impersonation: Drama, fake_reviews: Megaphone, bad_work: TriangleAlert };

export default function AttackPage({ agents, runs, startRun, pressAgent }) {
  const running = runs.find((run) => run.status === "running");
  return (
    <div className="page">
      <header className="hero">
        <h1>Try to fool them</h1>
        <p>Each attack tries the same steps every time, so anyone can repeat it. The network's answers are live.</p>
      </header>
      <StoppedNotice agents={agents} pressAgent={pressAgent} />
      <div className="cards three">
        {Object.entries(ATTACKS).map(([kind, attack]) => {
          const Icon = ICONS[kind];
          const last = runs.find((run) => run.kinds.includes(kind));
          return (
            <article key={kind} className="attack-card">
              <span className="attack-icon"><Icon size={24} /></span>
              <h2>{attack.title}</h2>
              <p>{attack.plan}</p>
              <details className="plan">
                <summary>See its {attack.steps.length} steps and what each costs</summary>
                <ol className="flow">{attack.steps.map(([tries, why, cost]) => <li key={tries}><strong>{tries}</strong><span>{why}</span><Cost cost={cost} /></li>)}</ol>
              </details>
              <div className="row">
                <button className="primary" onClick={() => startRun({ kind })}><Play size={16} />Run attack</button>
                {last && <a className="text-link" href={`#run/${last.id}`}>{last.status === "running" ? "Watch live" : "Last result"}<ArrowRight size={16} /></a>}
              </div>
            </article>
          );
        })}
      </div>
      <ul className="legend">
        {["BLOCKED", "CAUGHT", "PARTLY GOT THROUGH"].map((result) => <li key={result}><span className={`pill ${RESULT_TONE[result]}`}>{result.toLowerCase()}</span>{RESULT_MEANING[result]}</li>)}
      </ul>
      <section>
        <h2>When trust points change</h2>
        <p className="hint">Cheating costs points when the network can prove who did it.</p>
        <TrustRules />
      </section>
      {running && <p className="hint centred">Something is running now, so an attack started here waits its turn. To interrupt a quiz, use the attack buttons in its chat.</p>}
    </div>
  );
}
