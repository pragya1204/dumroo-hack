import { BadgeCheck } from "lucide-react";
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
export default function AgentCard({ name, agent, owners, onOpen }) {
  const role = roleOf(name);
  const stopped = agent?.status === "stopped";
  const verified = owners.find((owner) => owner.name === agent?.owner)?.verified;
  return (
    <button className="agent-card" style={{ "--tone": role.tone }} onClick={() => onOpen(name)} disabled={!agent}>
      <span className="card-top">
        <Avatar name={name} size={64} stopped={stopped} />
        {agent && <span className={`state ${agent.status}`}>{stopped ? "Stopped" : "Ready"}</span>}
      </span>
      <strong className="agent-name">{name}</strong>
      <span className="job">{role.job}</span>
      <span className="about">{role.about}</span>
      {agent ? (
        <span className="card-foot">
          <span className="trust-line"><span>Trust</span><TrustBar trust={agent.trust} /><strong>{agent.trust}</strong></span>
          <span className="owner">{verified && <BadgeCheck size={15} />}Owned by {agent.owner}{verified ? "" : ", not verified"}</span>
        </span>
      ) : <span className="card-foot">Joins when you start the first quiz</span>}
    </button>
  );
}
