import { useState } from "react";
import { ArrowRight, Send } from "lucide-react";
import AgentCard from "./AgentCard.jsx";
import StoppedNotice from "./StoppedNotice.jsx";
import { TEAM } from "./roles.js";

// Example tasks. Clicking one fills in the topic and the class.
const EXAMPLES = [
  ["Sharing pizza", "class 6"],
  ["Profit and discounts", "class 8"],
  ["Train speeds", "class 8"],
  ["Compound interest", "class 10"],
];
const LEVELS = ["class 6", "class 8", "class 10"];
const CLASS = /\b(?:for\s+)?(?:class|grade)\s*(\d+)\b/i;

/** Why the agents can't do this topic, or null if they can. */
function findProblem(topic) {
  const typed = topic.match(CLASS)?.[1];
  if (typed && !LEVELS.includes(`class ${typed}`)) return `Class ${typed} isn't available. Choose class 6, 8 or 10.`;
  if (/trig|calculus|matrix|matrices/i.test(topic)) return "The agents can't do this kind of maths yet, because Python couldn't check the answers. Try an example below.";
  if (!topic.replace(CLASS, "").trim()) return "Add a topic too, such as profit and discounts.";
  return null;
}

export default function HomePage({ agents, runs, gemini, startRun, pressAgent, onOpenAgent }) {
  const [topic, setTopic] = useState("Profit and discounts");
  const [count, setCount] = useState(3);
  const [level, setLevel] = useState("class 8");
  const [saved, setSaved] = useState(!gemini);
  const running = runs.find((run) => run.status === "running");

  const problem = saved ? null : findProblem(topic);

  function changeTopic(text) {
    setTopic(text);
    const typed = `class ${text.match(CLASS)?.[1]}`;
    if (LEVELS.includes(typed)) setLevel(typed); // "discounts for class 10" also sets the class
  }

  function submit(event) {
    event.preventDefault();
    startRun({ kind: "quiz", topic: saved ? "Mixed everyday maths" : topic.replace(CLASS, "").trim(), count, level, offline: saved });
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
          <input value={saved ? "Mixed everyday maths" : topic} onChange={(event) => changeTopic(event.target.value)} maxLength={60} disabled={saved} required aria-label="Maths quiz topic" placeholder="A maths skill or a story, such as profit and discounts" />
          {running
            ? <a className="button primary" href={`#run/${running.id}`}>Watch live<ArrowRight size={18} /></a>
            : <button className="primary" disabled={Boolean(problem)}>Start the quiz<Send size={17} /></button>}
        </div>
        <div className="options">
          <select value={count} onChange={(event) => setCount(Number(event.target.value))} aria-label="Number of questions">
            {[1, 2, 3, 4, 5].map((number) => <option key={number} value={number}>{number} question{number === 1 ? "" : "s"}</option>)}
          </select>
          <select value={level} onChange={(event) => setLevel(event.target.value)} disabled={saved} aria-label="Difficulty">
            {LEVELS.map((name) => <option key={name} value={name}>{name.replace("c", "C")}</option>)}
          </select>
          <select value={saved ? "saved" : "gemini"} onChange={(event) => setSaved(event.target.value === "saved")} aria-label="Where questions come from">
            <option value="gemini" disabled={!gemini}>Written by Gemini</option>
            <option value="saved">Saved questions</option>
          </select>
        </div>
        {saved
          ? <p className="hint">{gemini ? "" : "No Gemini key was found. "}Saved questions are a fixed set of five, from class 8 to 10.</p>
          : (
            <>
              {problem && topic && <p className="hint problem" role="alert">{problem}</p>}
              <div className="ideas">
                {EXAMPLES.map(([idea, itsLevel]) => <button type="button" key={idea} className="chip" aria-pressed={topic === idea && level === itsLevel} onClick={() => { setTopic(idea); setLevel(itsLevel); }}>{idea} · {itsLevel.replace("c", "C")}</button>)}
              </div>
              <p className="hint">These agents only make maths word problems, because Python can check every answer.</p>
            </>
          )}
        {!saved && !problem && level === "class 10" && <p className="hint">Class 10 is the hardest. If the agents disagree on an answer, that question is replaced, so it can take longer.</p>}
      </form>

      <section aria-labelledby="team">
        <h2 id="team">Meet the team</h2>
        <p className="hint centred">Two rivals compete for their jobs. <a href="#feed">Watch them on the feed</a></p>
        <div className="cards three">
          {TEAM.map((name) => <AgentCard key={name} name={name} agent={agents.find((agent) => agent.name === name)} onOpen={onOpenAgent} />)}
        </div>
      </section>
    </div>
  );
}
