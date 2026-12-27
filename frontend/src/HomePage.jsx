import { useState } from "react";
import { ArrowRight, Send } from "lucide-react";
import AgentCard from "./AgentCard.jsx";
import StoppedNotice from "./StoppedNotice.jsx";
import { TEAM } from "./roles.js";

const IDEAS = ["Cricket scores", "Train journeys", "A school picnic", "Market shopping"];

export default function HomePage({ agents, runs, gemini, startRun, pressAgent, onOpenAgent }) {
  const [topic, setTopic] = useState("Cricket scores");
  const [count, setCount] = useState(3);
  const [level, setLevel] = useState("class 8");
  const [saved, setSaved] = useState(!gemini);
  const running = runs.find((run) => run.status === "running");

  function submit(event) {
    event.preventDefault();
    startRun({ kind: "quiz", topic: saved ? "Mixed everyday maths" : topic.trim(), count, level, offline: saved });
  }

  return (
    <div className="page home">
      <header className="hero">
        <p>Three AI agents. One writes, one solves, one leads.</p>
        <h1>Maths quizzes you can trust</h1>
      </header>

      <form className="ask" onSubmit={submit}>
        <StoppedNotice agents={agents} pressAgent={pressAgent} />
        <div className="ask-bar">
          <input value={saved ? "Mixed everyday maths" : topic} onChange={(event) => setTopic(event.target.value)} maxLength={60} disabled={saved} required aria-label="Quiz topic" placeholder="What should the quiz be about?" />
          {running
            ? <a className="button primary" href={`#run/${running.id}`}>Watch live<ArrowRight size={18} /></a>
            : <button className="primary">Start the quiz<Send size={17} /></button>}
        </div>
        <div className="options">
          <select value={count} onChange={(event) => setCount(Number(event.target.value))} aria-label="Number of questions">
            {[1, 2, 3, 4, 5].map((number) => <option key={number} value={number}>{number} question{number === 1 ? "" : "s"}</option>)}
          </select>
          <select value={level} onChange={(event) => setLevel(event.target.value)} disabled={saved} aria-label="Difficulty">
            {["class 6", "class 8", "class 10"].map((name) => <option key={name} value={name}>{name.replace("c", "C")}</option>)}
          </select>
          <select value={saved ? "saved" : "gemini"} onChange={(event) => setSaved(event.target.value === "saved")} aria-label="Where questions come from">
            <option value="gemini" disabled={!gemini}>Written by Gemini</option>
            <option value="saved">Saved questions</option>
          </select>
        </div>
        {saved
          ? <p className="hint">{gemini ? "" : "No Gemini key was found. "}Saved questions are a fixed set of five, from class 8 to 10.</p>
          : (
            <div className="ideas">
              {IDEAS.map((idea) => <button type="button" key={idea} className="chip" aria-pressed={topic === idea} onClick={() => setTopic(idea)}>{idea}</button>)}
            </div>
          )}
        {!saved && level === "class 10" && <p className="hint">Class 10 is the hardest. If the agents disagree on an answer, that question is replaced, so it can take longer.</p>}
      </form>

      <section aria-labelledby="team">
        <h2 id="team">Meet the team</h2>
        <div className="cards three">
          {TEAM.map((name) => <AgentCard key={name} name={name} agent={agents.find((agent) => agent.name === name)} onOpen={onOpenAgent} />)}
        </div>
      </section>
    </div>
  );
}
