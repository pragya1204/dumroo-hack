import Avatar from "./Avatar.jsx";
import { roleOf } from "./roles.js";

export function TrustBar({ trust }) {
  return (
    <span className="trust-bar" role="img" aria-label={`Trust ${trust} out of 100`}>
      <span style={{ width: `${trust}%` }} className={trust < 30 ? "low" : ""} />
    </span>
  );
}

// `agent` is missing until the agent has joined the network for the first time.
export default function AgentCard({ name, agent, onOpen }) {
  const role = roleOf(name);
  const stopped = agent?.status === "stopped";
  return (
    <button className="agent-card" style={{ "--tone": role.tone }} onClick={() => onOpen(name)} disabled={!agent}>
      <Avatar name={name} size={60} stopped={stopped} />
      <strong className="agent-name">{name}</strong>
      <span className="about">{role.short}</span>
      <span className="card-foot">
        {!agent ? "Joins with your first quiz" : stopped ? <span className="pill">Stopped</span>
          : <><span>Trust</span><TrustBar trust={agent.trust} /><strong>{agent.trust}</strong></>}
      </span>
    </button>
  );
}
