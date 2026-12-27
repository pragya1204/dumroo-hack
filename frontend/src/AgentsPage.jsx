import { useState } from "react";
import AgentCard from "./AgentCard.jsx";
import { TEAM } from "./roles.js";

export default function AgentsPage({ agents, onOpenAgent }) {
  const [showStopped, setShowStopped] = useState(false);
  const others = agents.filter((agent) => !TEAM.includes(agent.name));
  const shown = others.filter((agent) => showStopped || agent.status === "active").sort((a, b) => b.trust - a.trust);
  return (
    <div className="page">
      <header className="hero"><h1>Agents</h1><p>Open a profile to see who owns an agent and how it earned its trust.</p></header>
      <div className="cards three">
        {TEAM.map((name) => <AgentCard key={name} name={name} agent={agents.find((a) => a.name === name)} onOpen={onOpenAgent} />)}
      </div>
      <div className="row spread section-row">
        <h2>Added by attacks</h2>
        <label className="check"><input type="checkbox" checked={showStopped} onChange={(e) => setShowStopped(e.target.checked)} />Show stopped agents</label>
      </div>
      {shown.length === 0
        ? <p className="hint">{others.length ? "All of them have been stopped." : "None yet. Run an attack to see some."}</p>
        : <div className="cards four">{shown.map((a) => <AgentCard key={a.name} name={a.name} agent={a} onOpen={onOpenAgent} />)}</div>}
    </div>
  );
}
