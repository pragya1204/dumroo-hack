import { ArrowRight, Drama, Megaphone, Play, TriangleAlert } from "lucide-react";
import Avatar from "./Avatar.jsx";
import StoppedNotice from "./StoppedNotice.jsx";
import { ATTACKS } from "./roles.js";

const ICONS = { impersonation: Drama, fake_reviews: Megaphone, bad_work: TriangleAlert };

export default function AttackPage({ agents, runs, startRun, pressAgent }) {
  const running = runs.find((run) => run.status === "running");
  return (
    <div className="page">
      <header className="page-head with-art">
        <div>
          <h1>Attack lab</h1>
          <p>Send a bad agent into the live network and watch what happens. You'll see each trick, the network's response and what it did to the bad agent's trust, including anything that gets through.</p>
        </div>
        <Avatar name="EvilBot" size={92} />
      </header>
      <StoppedNotice agents={agents} pressAgent={pressAgent} />
      <div className="cards three">
        {Object.entries(ATTACKS).map(([kind, attack]) => {
          const Icon = ICONS[kind];
          const last = runs.find((run) => run.kinds.includes(kind));
          return (
            <article key={kind} className="attack-card">
              <Icon size={26} />
              <h2>{attack.title}</h2>
              <p className="question">{attack.question}</p>
              <p>{attack.plan}</p>
              <div className="row">
                <button className="danger" onClick={() => startRun({ kind })}><Play size={17} />Run this attack</button>
                {last && <a className="text-link" href={`#run/${last.id}`}>{last.status === "running" ? "Watch it live" : "Last result"}<ArrowRight size={16} /></a>}
              </div>
            </article>
          );
        })}
      </div>
      {running && <p className="hint">Something is running now. <a href={`#run/${running.id}`}>Watch it</a>. A new attack will start when it finishes.</p>}
      <p className="hint">Attacks use saved questions, so they don't need Gemini. Every bad agent is stopped when its attack ends.</p>
    </div>
  );
}
