import { Play } from "lucide-react";
import { TEAM } from "./roles.js";

// A new run needs the whole team, so offer to resume anyone who was stopped.
export default function StoppedNotice({ agents, pressAgent }) {
  const stopped = agents.filter((agent) => TEAM.includes(agent.name) && agent.status === "stopped");
  if (stopped.length === 0) return null;
  const resumeAll = async () => { for (const agent of stopped) await pressAgent(agent.name, "resume", "Resumed to start a new run"); };
  return (
    <div className="stopped-notice" role="status">
      <span><strong>{stopped.map((agent) => agent.name).join(" and ")} {stopped.length === 1 ? "is" : "are"} stopped.</strong> The whole team has to be running before you can start something new.</span>
      <button onClick={resumeAll}><Play size={16} />Resume {stopped.length === 1 ? stopped[0].name : "the team"}</button>
    </div>
  );
}
