import { ArrowRight, Drama, Megaphone, Play, TriangleAlert } from "lucide-react";
import StoppedNotice from "./StoppedNotice.jsx";
import { ATTACKS } from "./roles.js";

const ICONS = { impersonation: Drama, fake_reviews: Megaphone, bad_work: TriangleAlert };

export default function AttackPage({ agents, runs, startRun, pressAgent }) {
  const running = runs.find((run) => run.status === "running");
  return (
    <div className="page">
      <header className="hero">
        <h1>Try to fool them</h1>
        <p>Send a bad agent into the network and watch what happens.</p>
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
              <div className="row">
                <button className="primary" onClick={() => startRun({ kind })}><Play size={16} />Run attack</button>
                {last && <a className="text-link" href={`#run/${last.id}`}>{last.status === "running" ? "Watch live" : "Last result"}<ArrowRight size={16} /></a>}
              </div>
            </article>
          );
        })}
      </div>
      {running && <p className="hint centred">Something is running now, so a new attack will wait its turn.</p>}
    </div>
  );
}
