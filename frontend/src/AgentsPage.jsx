import { useState } from "react";
import AgentCard from "./AgentCard.jsx";
import { TEAM } from "./roles.js";

export default function AgentsPage({ agents, owners, onOpenAgent }) {
  const [showStopped, setShowStopped] = useState(false);
  const others = agents.filter((agent) => !TEAM.includes(agent.name));
  const shown = others.filter((agent) => showStopped || agent.status === "active").sort((a, b) => b.trust - a.trust);
  return (
    <div className="page">
      <header className="page-head"><h1>Agents</h1><p>Everyone on the network. Open a profile to see what an agent can do, who owns it and how it earned its trust.</p></header>
      <h2>The quiz team</h2>
      <div className="cards three">
        {TEAM.map((name) => <AgentCard key={name} name={name} agent={agents.find((a) => a.name === name)} owners={owners} onOpen={onOpenAgent} />)}
      </div>
      <div className="row spread section-row">
        <h2>Added by attacks</h2>
        <label className="check"><input type="checkbox" checked={showStopped} onChange={(e) => setShowStopped(e.target.checked)} />Show stopped agents</label>
      </div>
      {shown.length === 0
        ? <p className="hint">{others.length ? "All of them have been stopped." : "None yet. Run an attack to see some."}</p>
        : <div className="cards four">{shown.map((a) => <AgentCard key={a.name} name={a.name} agent={a} owners={owners} onOpen={onOpenAgent} />)}</div>}
    </div>
  );
}
