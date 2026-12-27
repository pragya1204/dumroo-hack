import { useEffect, useRef, useState } from "react";
import { BadgeCheck, Play, Square, X } from "lucide-react";
import { read } from "./api.js";
import Avatar from "./Avatar.jsx";
import { TrustBar } from "./AgentCard.jsx";
import { PERMISSIONS, SKILLS, VERDICT_TONE, roleOf } from "./roles.js";

export default function AgentPanel({ agent, owner, pressAgent, verifyOwner, onClose }) {
  const [history, setHistory] = useState([]);
  const [work, setWork] = useState([]);
  const dialog = useRef(null);
  const role = roleOf(agent.name);
  const stopped = agent.status === "stopped";

  useEffect(() => { dialog.current.showModal(); }, []);
  useEffect(() => {
    read(`/agents/${agent.name}/trust-history`).then(setHistory).catch(() => {});
    read("/tasks").then((tasks) => setWork(tasks.filter((t) => t.worker === agent.name || t.requester === agent.name).slice(0, 6))).catch(() => {});
  }, [agent]);

  return (
    <dialog ref={dialog} className="panel" onClose={onClose} style={{ "--tone": role.tone }}
      onClick={(event) => event.target === dialog.current && dialog.current.close()} aria-label={`${agent.name} profile`}>
      <div className="panel-body">
        <button className="icon-button close" onClick={() => dialog.current.close()} aria-label="Close profile"><X size={20} /></button>
        <div className="panel-head">
          <Avatar name={agent.name} size={84} stopped={stopped} />
          <div><h2>{agent.name}</h2><p className="job">{role.job}</p><span className={`state ${agent.status}`}>{stopped ? "Stopped" : "Ready"}</span></div>
        </div>
        <p>{role.about}</p>

        <div className="row">
          {stopped
            ? <button className="primary" onClick={() => pressAgent(agent.name, "resume", "Resumed from its profile")}><Play size={16} />Resume agent</button>
            : <button className="danger" onClick={() => pressAgent(agent.name, "stop", "Stopped from its profile")}><Square size={15} />Stop agent</button>}
          {owner && !owner.verified && <button onClick={() => verifyOwner(owner.name, "Checked by hand")}>Verify {owner.name}</button>}
        </div>

        <dl>
          <dt>Owner</dt><dd className="owner">{agent.owner}{owner?.verified ? <><BadgeCheck size={16} />verified by a human</> : ", not verified"}</dd>
          <dt>Can do</dt><dd>{agent.skills.map((s) => SKILLS[s] ?? s).join(", ") || "Nothing"}</dd>
          <dt>Allowed to</dt><dd>{agent.permissions.map((p) => PERMISSIONS[p] ?? p).join(", ") || "Nothing"}</dd>
        </dl>

        <h3>Why this score?</h3>
        <div className="trust-line big"><TrustBar trust={agent.trust} /><strong>{agent.trust}</strong></div>
        <ol className="history">
          {history.map((entry) => (
            <li key={entry.id}>
              <span className={`change ${entry.change > 0 ? "good" : entry.change < 0 ? "bad" : ""}`}>
                {entry.change === null ? "Start" : entry.change > 0 ? `+${entry.change}` : entry.change}
              </span>
              <span>{entry.reason}</span><strong>{entry.trust}</strong>
            </li>
          ))}
        </ol>

        <h3>Recent work</h3>
        {work.length === 0 && <p className="hint">Nothing yet.</p>}
        <ul className="work">
          {work.map((task) => (
            <li key={task.id}><span>{task.worker === agent.name ? `${SKILLS[task.skill] ?? task.skill} for ${task.requester}` : `Hired ${task.worker}`}</span>
              <span className={`pill ${VERDICT_TONE[task.status] ?? ""}`}>{task.status}</span></li>
          ))}
        </ul>
      </div>
    </dialog>
  );
}
