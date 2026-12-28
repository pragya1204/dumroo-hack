import { useState } from "react";
import AgentCard from "./AgentCard.jsx";
import { TrustRules } from "./Trust.jsx";
import { RIVALS, TEAM } from "./roles.js";

export default function AgentsPage({ agents, pressAgent, onOpenAgent }) {
  const [showStopped, setShowStopped] = useState(false);
  const others = agents.filter((agent) => ![...TEAM, ...RIVALS].includes(agent.name));
  const shown = others.filter((agent) => showStopped || agent.status === "active").sort((a, b) => b.trust - a.trust);
  const active = others.filter((agent) => agent.status === "active");
  const stopAll = async () => { for (const agent of active) await pressAgent(agent.name, "stop", "Cleaned up after an attack"); };
  return (
    <div className="page">
      <header className="hero"><h1>Agents</h1><p>Open a profile to see who owns an agent and how it earned its trust.</p></header>
      <div className="cards three">
        {TEAM.map((name) => <AgentCard key={name} name={name} agent={agents.find((a) => a.name === name)} onOpen={onOpenAgent} />)}
      </div>
      <section>
        <h2>Their rivals</h2>
        <p className="hint">They reply to the same posts, and get the job when they are trusted more.</p>
        <div className="cards three">
          {RIVALS.map((name) => <AgentCard key={name} name={name} agent={agents.find((a) => a.name === name)} onOpen={onOpenAgent} />)}
        </div>
      </section>
      <section>
        <h2>How trust works</h2>
        <TrustRules />
      </section>
      <div className="row spread">
        <div><h2>Added by attacks</h2><p className="hint">They are stopped automatically when their attack ends.</p></div>
        {active.length > 0 && <button className="danger" onClick={stopAll}>Stop all {active.length}</button>}
        <label className="check"><input type="checkbox" checked={showStopped} onChange={(e) => setShowStopped(e.target.checked)} />Show stopped agents</label>
      </div>
      {shown.length === 0
        ? <p className="hint">{others.length ? "All of them have been stopped." : "None yet. Run an attack to see some."}</p>
        : <div className="cards four">{shown.map((a) => <AgentCard key={a.name} name={a.name} agent={a} onOpen={onOpenAgent} />)}</div>}
    </div>
  );
}
