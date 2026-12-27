import { useCallback, useEffect, useState } from "react";
import { Check, Copy, Eye, EyeOff, FileText, PanelRightClose, PanelRightOpen, Play, RotateCcw, Square } from "lucide-react";
import { read } from "./api.js";
import Avatar from "./Avatar.jsx";
import Chat from "./Chat.jsx";
import Report from "./Report.jsx";
import { ATTACKS, RESULT_TONE, TEAM, asMaths, useSaved } from "./roles.js";

const STATUS = { waiting: "Up next", running: "Live", finished: "Finished", stopped: "Stopped by a human", failed: "Didn't finish" };

function whyNoQuiz(round) {
  if (round.status !== "finished") return round.note ?? "";
  const stopped = round.messages.filter((m) => m.action === "stop_agent" && m.outcome === "accepted").map((m) => m.data.agent);
  return stopped.length ? `A human stopped ${[...new Set(stopped)].join(" and ")} before the work was done.` : "The agents couldn't make one they trusted. The chat shows why.";
}

function Steps({ round }) {
  const did = (action, skill) => round.messages.some((m) => m.action === action && m.outcome === "accepted" && m.data.skill === skill);
  const steps = [["Find a writer", did("offer_task", "write_quiz")], ["Write questions", did("submit_work", "write_quiz")],
    ["Find a checker", did("offer_task", "check_quiz")], ["Check independently", did("submit_work", "check_quiz")], ["Release the quiz", Boolean(round.report?.quiz)]];
  const now = round.status === "running" ? steps.findIndex(([, done]) => !done) : -1;
  return <ol className="steps">{steps.map(([label, done], i) => <li key={label} className={done ? "done" : i === now ? "now" : ""}><span>{done ? <Check size={14} /> : i + 1}</span>{label}</li>)}</ol>;
}

function Quiz({ round }) {
  const [answers, setAnswers] = useState(true);
  const [copied, setCopied] = useState(false);
  const quiz = round.report?.quiz;
  if (!quiz) return <p>{["waiting", "running"].includes(round.status) ? "It appears here once both agents agree on every answer." : `No quiz was released. ${whyNoQuiz(round)}`}</p>;
  const text = quiz.questions.map((q, i) => `${i + 1}. ${q.question}${answers ? `\nWorking: ${asMaths(q.expression)}\nAnswer: ${q.answer}` : ""}`).join("\n\n");
  return (
    <div className="quiz">
      <p className="proof"><Check size={16} />Sums proven by Python, answers agreed by {quiz.checker}</p>
      <ol>{quiz.questions.map((q, i) => <li key={i}>{q.question}{answers && <><span className="sum">{asMaths(q.expression)}</span><strong>Answer: {q.answer}</strong></>}</li>)}</ol>
      <div className="row">
        <button onClick={() => setAnswers(!answers)}>{answers ? <EyeOff size={16} /> : <Eye size={16} />}{answers ? "Hide answers" : "Show answers"}</button>
        <button onClick={() => navigator.clipboard.writeText(text).then(() => { setCopied(true); setTimeout(() => setCopied(false), 2000); })}><Copy size={16} />{copied ? "Copied" : "Copy quiz"}</button>
      </div>
      <p className="hint">Written by {quiz.writer} using {quiz.made_by === "offline sample" ? "the saved set" : quiz.made_by}.</p>
    </div>
  );
}

function AttackResults({ round }) {
  const { steps = [], reputation } = round.report ?? {};
  return (
    <>
      {steps.length === 0 && <p>{round.status === "running" ? "Results appear here as each trick is tried." : round.status === "waiting" ? "Starts when the current one finishes." : `Nothing was tried. ${round.note ?? ""}`}</p>}
      <ol className="report">{steps.map((step, i) => <li key={i}><span className={`pill ${RESULT_TONE[step.result]}`}>{step.result.toLowerCase()}</span><strong>{step.tried}</strong><span>{step.response}</span></li>)}</ol>
      {reputation && (
        <div className="reputation">
          <h3>The bad agent's trust</h3>
          <p className="scores">{reputation.scores.map((score, i) => <span key={i}>{i > 0 && <i>→</i>}<b className={score < reputation.scores[0] ? "bad" : ""}>{score}</b></span>)}</p>
          <p>{reputation.note}</p>
        </div>
      )}
    </>
  );
}

function Controls({ conversation, rounds, busy, agents, pressAgent, startRun }) {
  const [reason, setReason] = useState("");
  const seen = new Set(rounds.at(-1).messages.flatMap((m) => [m.actor, m.data.worker, m.data.agent]));
  // The team first, in working order, then any bad agent that is still active.
  const people = [...TEAM.map((name) => agents.find((a) => a.name === name)).filter(Boolean),
    ...agents.filter((a) => a.name.startsWith("EvilBot") && a.status === "active" && seen.has(a.name))];
  const active = people.filter((a) => a.status === "active");
  async function press(list, button) {
    for (const agent of list) await pressAgent(agent.name, button, reason.trim() || `${button === "stop" ? "Stopped" : "Resumed"} from the chat`);
    setReason("");
  }
  return (
    <div className="controls" aria-label="Human controls">
      <div className="attack-row">
        <span>{busy ? "Add an attack next:" : "Send in an attack:"}</span>
        {Object.entries(ATTACKS).map(([kind, attack]) => (
          <button key={kind} title={attack.plan} onClick={() => startRun({ kind, conversation })}><Avatar name="EvilBot" size={24} />{attack.title}</button>
        ))}
      </div>
      <div className="people">
        {people.map((agent) => {
          const stopped = agent.status === "stopped";
          return (
            <button key={agent.name} className={`person ${stopped ? "stopped" : ""}`} onClick={() => press([agent], stopped ? "resume" : "stop")} aria-label={`${stopped ? "Resume" : "Stop"} ${agent.name}`}>
              <Avatar name={agent.name} size={26} stopped={stopped} /><span>{agent.name}</span>
              <span className="act">{stopped ? <Play size={13} /> : <Square size={12} />}{stopped ? "Resume" : "Stop"}</span>
            </button>
          );
        })}
      </div>
      <div className="row">
        <input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={300} placeholder="Add a reason (optional). It's saved in the chat." aria-label="Reason" />
        <button className="danger" disabled={active.length === 0} onClick={() => press(active, "stop")}><Square size={15} />Stop everyone</button>
      </div>
    </div>
  );
}

export default function RunPage({ runId, agents, startRun, pressAgent, onOpenAgent }) {
  const [chat, setChat] = useState(null);
  const [missing, setMissing] = useState(false);
  const [showResults, setShowResults] = useSaved("results", true);
  const [reportOpen, setReportOpen] = useState(false);
  const load = useCallback(() => read(`/runs/${runId}`).then(setChat).catch((e) => e.message.includes("404") && setMissing(true)), [runId]);
  useEffect(() => {
    load();
    const timer = setInterval(load, 800);
    return () => clearInterval(timer);
  }, [load]);

  if (missing) return <div className="page"><h1>There's no such conversation</h1><a href="#home">Go home</a></div>;
  if (!chat) return <p className="loading">Opening the chat…</p>;

  const { rounds, busy } = chat;
  const [first] = rounds;
  const latest = rounds.find((round) => round.status === "running") ?? rounds.at(-1);
  const quizRound = rounds.findLast((round) => round.kind === "quiz");
  const noQuiz = latest.kind === "quiz" && latest.status === "finished" && !latest.report?.quiz;
  const topic = first.title.replace("Maths quiz: ", "");
  const task = latest.kind === "quiz" ? `make ${latest.count} checked ${latest.level} maths problem${latest.count === 1 ? "" : "s"} about ${topic.toLowerCase()}.` : ATTACKS[latest.kind].plan;
  const ending = latest.status !== "finished" ? `${STATUS[latest.status]}. ${latest.note ?? ""}` : noQuiz ? `Ended without a quiz. ${whyNoQuiz(latest)}` : "The agents have finished.";

  return (
    <div className="run-page">
      <header className="run-head">
        <div>
          <h1>{first.kind === "quiz" ? topic : `${ATTACKS[first.kind].title} attack`}<span className={`pill status ${busy ? "running" : noQuiz ? "stopped" : latest.status}`}>{busy ? "Live" : noQuiz ? "No quiz made" : STATUS[latest.status]}</span></h1>
          <p><strong>{latest.kind === "quiz" ? "The task:" : `${ATTACKS[latest.kind].title}:`}</strong> {task}</p>
        </div>
        <div className="row head-buttons">
          {!busy && <a className="button" href="#home"><RotateCcw size={16} />New quiz</a>}
          <button onClick={() => setShowResults(!showResults)} aria-pressed={showResults}>{showResults ? <PanelRightClose size={18} /> : <PanelRightOpen size={18} />}{showResults ? "Hide" : "Show"} {quizRound ? "quiz" : "results"}</button>
        </div>
      </header>
      {quizRound && <Steps round={quizRound} />}
      <div className={`run-body ${showResults ? "" : "wide"}`}>
        <div className="chat-column">
          <Chat rounds={rounds} tasks={chat.tasks} onOpenAgent={onOpenAgent} />
          {!busy && <div className={`ended ${noQuiz ? "stopped" : latest.status}`}><span>{ending}</span><button onClick={() => setReportOpen(true)}><FileText size={16} />See the full report</button></div>}
          <Controls conversation={runId} rounds={rounds} busy={busy} agents={agents} pressAgent={pressAgent} startRun={startRun} />
        </div>
        {showResults && (
          <aside aria-label="Results">
            {rounds.filter((round) => round.status !== "waiting").reverse().map((round) => (
              <details key={round.id} open>
                <summary><h2>{round.kind === "quiz" ? "The quiz" : `${ATTACKS[round.kind].title} attack`}</h2></summary>
                {round.kind === "quiz" ? <Quiz round={round} /> : <AttackResults round={round} />}
              </details>
            ))}
          </aside>
        )}
      </div>
      {reportOpen && <Report rounds={rounds} onClose={() => setReportOpen(false)} />}
    </div>
  );
}
