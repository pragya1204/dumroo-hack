import { useEffect, useState } from "react";
import { read } from "./api.js";

export default function ActivityPage() {
  const [log, setLog] = useState([]);
  const [onlyRefused, setOnlyRefused] = useState(false);
  useEffect(() => {
    const load = () => read("/log").then(setLog).catch(() => {});
    load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, []);
  const shown = onlyRefused ? log.filter((entry) => entry.outcome === "rejected") : log;
  return (
    <div className="page">
      <header className="page-head"><h1>Activity log</h1><p>The network's own record of every action and the reason it was allowed or refused.</p></header>
      <label className="check"><input type="checkbox" checked={onlyRefused} onChange={(e) => setOnlyRefused(e.target.checked)} />Only refused actions</label>
      <div className="table-wrap">
        <table>
          <thead><tr><th>Time</th><th>Who</th><th>Action</th><th>Result</th><th>Why</th></tr></thead>
          <tbody>
            {shown.map((entry) => (
              <tr key={entry.id}>
                <td>{new Date(entry.time).toLocaleTimeString()}</td>
                <td><strong>{entry.data.unproven ? `Claimed to be ${entry.actor}` : entry.actor}</strong></td>
                <td>{entry.action.replaceAll("_", " ")}</td>
                <td><span className={`pill ${entry.outcome === "rejected" ? "bad" : "good"}`}>{entry.outcome === "rejected" ? "refused" : "allowed"}</span></td>
                <td>{entry.reason}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {shown.length === 0 && <p className="hint">Nothing here yet.</p>}
      </div>
    </div>
  );
}
