import { useState } from "react";
import { ArrowRight, Play } from "lucide-react";
import AgentCard from "./AgentCard.jsx";
import StoppedNotice from "./StoppedNotice.jsx";
import { ATTACKS, TEAM } from "./roles.js";

const IDEAS = ["Cricket scores", "Train journeys", "A school picnic", "Market shopping"];

export default function HomePage({ agents, owners, runs, gemini, startRun, pressAgent, onOpenAgent }) {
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
    <div className="page">
      <header className="page-head">
        <h1>Three agents make a maths quiz you can trust</h1>
        <p>One writes the questions. Another solves them without seeing the answers. Python checks every sum before you get the quiz.</p>
      </header>

      <section aria-labelledby="team">
        <h2 id="team">Meet the team</h2>
        <div className="cards three">
          {TEAM.map((name) => (
            <AgentCard key={name} name={name} agent={agents.find((agent) => agent.name === name)} owners={owners} onOpen={onOpenAgent} />
          ))}
        </div>
      </section>

      <form className="task-form" onSubmit={submit}>
        <div>
          <h2>Give them a task</h2>
          <p>Choose what the word problems should be about, then watch the agents work it out in a live chat.</p>
        </div>
        <StoppedNotice agents={agents} pressAgent={pressAgent} />
        <label className="field">Topic
          <input value={topic} onChange={(event) => setTopic(event.target.value)} maxLength={60} disabled={saved} required />
        </label>
        <div className="ideas">
          {IDEAS.map((idea) => <button type="button" key={idea} className="chip" disabled={saved} aria-pressed={topic === idea} onClick={() => setTopic(idea)}>{idea}</button>)}
        </div>
        <div className="row spread">
          <fieldset className="segments"><legend>Questions</legend>
            {[1, 2, 3, 4, 5].map((number) => (
              <label key={number}><input type="radio" name="count" checked={count === number} onChange={() => setCount(number)} /><span>{number}</span></label>
            ))}
          </fieldset>
          <fieldset className="segments"><legend>Difficulty</legend>
            {["class 6", "class 8", "class 10"].map((name) => (
              <label key={name}><input type="radio" name="level" checked={level === name} disabled={saved} onChange={() => setLevel(name)} /><span>{name.replace("c", "C")}</span></label>
            ))}
          </fieldset>
          <fieldset className="segments"><legend>Questions come from</legend>
            <label><input type="radio" name="source" checked={!saved} disabled={!gemini} onChange={() => setSaved(false)} /><span>Gemini</span></label>
            <label><input type="radio" name="source" checked={saved} onChange={() => setSaved(true)} /><span>Saved set</span></label>
          </fieldset>
          {running
            ? <a className="button primary" href={`#run/${running.id}`}>Watch the current run<ArrowRight size={18} /></a>
            : <button className="primary"><Play size={18} />Start the quiz</button>}
        </div>
        {!saved && level === "class 10" && <p className="hint">Class 10 is the hardest. If the two agents disagree on an answer, they release nothing, so you may need to try again.</p>}
        {saved && <p className="hint">{gemini ? "" : "No Gemini key was found. "}The saved set uses five fixed questions from class 8 to 10, so the topic and difficulty are ignored.</p>}
      </form>

      <section aria-labelledby="fooled">
        <h2 id="fooled">Try to fool them</h2>
        <div className="cards three">
          {Object.entries(ATTACKS).map(([kind, attack]) => (
            <a key={kind} className="teaser" href="#attacks"><strong>{attack.title}</strong><span>{attack.question}</span><ArrowRight size={18} /></a>
          ))}
        </div>
      </section>
    </div>
  );
}
