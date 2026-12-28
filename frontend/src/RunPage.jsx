import { useCallback, useEffect, useState } from "react";
import { Check, Copy, Eye, EyeOff, FileText, PanelRightClose, PanelRightOpen, Square } from "lucide-react";
import { read } from "./api.js";
import Avatar from "./Avatar.jsx";
import Chat from "./Chat.jsx";
import Menu from "./Menu.jsx";
import Report from "./Report.jsx";
import StoppedNotice from "./StoppedNotice.jsx";
import { TrustMoves } from "./Trust.jsx";
import { ATTACKS, RESULT_MEANING, RESULT_TONE, RIVALS, TEAM, asMaths, useSaved } from "./roles.js";

const STATUS = { waiting: "Up next", running: "Live", finished: "Finished", stopped: "Stopped by a human", failed: "Didn't finish" };

function whyNoQuiz(round) {
  if (round.status !== "finished") return round.note ?? "";
  const stopped = round.messages.filter((m) => m.action === "stop_agent" && m.outcome === "accepted").map((m) => m.data.agent);
  if (stopped.length) return `A human stopped ${[...new Set(stopped)].join(" and ")} before the work was done.`;
  // The last thing that went wrong is the reason.
  const last = round.messages.findLast((m) => (m.action === "submit_work" && m.data.status === "declined") || (m.action === "review_work" && m.data.verdict !== "approved"));
  if (last?.action === "submit_work") return `${last.actor} couldn't finish its part. ${last.data.note}`;
  return last?.data.verdict === "disputed" ? `The writer and the checker still disagreed, so it was held back (${last.data.note}).` : "The agents couldn't make one they trusted. The chat shows why.";
}

function Steps({ round }) {
  const did = (action, skill) => round.messages.some((m) => m.action === action && m.outcome === "accepted" && m.data.skill === skill);
  const steps = [["Find writer", did("offer_task", "write_quiz")], ["Write", did("submit_work", "write_quiz")],
    ["Find checker", did("offer_task", "check_quiz")], ["Check", did("submit_work", "check_quiz")], ["Release", Boolean(round.report?.quiz)]];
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
      <p className="hint">Written by {quiz.writer} using {quiz.made_by === "offline sample" ? "saved questions" : quiz.made_by}. The server redoes every sum in Python, because AI often slips on arithmetic.</p>
    </div>
  );
}

function AttackResults({ round }) {
  const { steps = [], reputation } = round.report ?? {};
  return (
    <>
      {steps.length === 0 && <p>{round.status === "running" ? "Results appear here as each trick is tried." : round.status === "waiting" ? "Starts when the current one finishes." : `Nothing was tried. ${round.note ?? ""}`}</p>}
      <ol className="flow report">{steps.map((step, i) => <li key={i}><span className={`pill ${RESULT_TONE[step.result]}`} title={RESULT_MEANING[step.result]}>{step.result.toLowerCase()}</span><strong>{step.tried}</strong><span>{step.response}</span></li>)}</ol>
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

function Controls({ conversation, rounds, agents, pressAgent, startRun }) {
  const [reason, setReason] = useState("");
  const seen = new Set(rounds.at(-1).messages.flatMap((m) => [m.actor, m.data.worker, m.data.agent]));
  // The team first, in working order, then any rival or bad agent that has joined in.
  const people = [...[...TEAM, ...RIVALS.filter((name) => seen.has(name))].map((name) => agents.find((a) => a.name === name)).filter(Boolean),
    ...agents.filter((a) => a.name.startsWith("EvilBot") && a.status === "active" && seen.has(a.name))];
  const active = people.filter((a) => a.status === "active");
  async function press(list, button) {
    for (const agent of list) await pressAgent(agent.name, button, reason.trim() || `${button === "stop" ? "Stopped" : "Resumed"} from the chat`);
    setReason("");
  }
  return (
    <div className="controls" aria-label="Human controls">
      <div className="attack-row">
        <span>Attack now</span>
        {Object.entries(ATTACKS).map(([kind, attack]) => (
          <button key={kind} className="chip" title={attack.plan} onClick={() => startRun({ kind, conversation })}>{attack.title}</button>
        ))}
      </div>
      <div className="row">
        <Menu label="Stop one agent" className="up">
          <input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={300} placeholder="Reason (optional)" aria-label="Reason" />
          {people.map((agent) => {
            const stopped = agent.status === "stopped";
            return (
              <button key={agent.name} className="person" onClick={() => press([agent], stopped ? "resume" : "stop")} aria-label={`${stopped ? "Resume" : "Stop"} ${agent.name}`}>
                <Avatar name={agent.name} size={30} stopped={stopped} /><span>{agent.name}</span>
                <span className={`act ${stopped ? "resume" : ""}`}>{stopped ? "Resume" : "Stop"}</span>
              </button>
            );
          })}
        </Menu>
        <button className="danger" disabled={active.length === 0} onClick={() => press(active, "stop")}><Square size={14} />Stop everyone</button>
      </div>
    </div>
  );
}

export default function RunPage({ runId, isPublic, agents, startRun, pressAgent, onOpenAgent }) {
  const [chat, setChat] = useState(null);
  const [missing, setMissing] = useState(false);
  const [showResults, setShowResults] = useSaved("results", true);
  const [reportOpen, setReportOpen] = useState(false);
  const load = useCallback(() => read(`/runs/${runId}`).then(setChat).catch((e) => e.message.includes("404") && setMissing(true)), [runId]);
  useEffect(() => {
    load();
    const timer = setInterval(load, isPublic ? 2000 : 800);
    return () => clearInterval(timer);
  }, [load, isPublic]);

  if (missing) return <div className="page"><h1>There's no such conversation</h1><a href="#home">Go home</a></div>;
  if (!chat) return <p className="loading">Opening the chat…</p>;

  const { rounds, busy } = chat;
  const [first] = rounds;
  const latest = rounds.findLast((round) => round.status === "running") ?? rounds.find((round) => round.status !== "finished") ?? rounds.at(-1);
  const quizRound = rounds.findLast((round) => round.kind === "quiz");
  const noQuiz = !busy && quizRound?.status === "finished" && !quizRound.report?.quiz;
  const topic = first.title.replace("Maths quiz: ", "");
  const shown = busy ? latest : first;
  const task = shown.kind === "quiz" ? `${shown.count} checked ${shown.level} maths problem${shown.count === 1 ? "" : "s"} about ${topic.toLowerCase()}.` : ATTACKS[shown.kind].plan;
  const ending = latest.status !== "finished" ? `${STATUS[latest.status]}. ${latest.note ?? ""}` : noQuiz ? `No quiz was released. ${whyNoQuiz(quizRound)}` : "The task is done.";

  return (
    <div className="run-page">
      <header className="run-head">
        <div>
          <h1>{first.kind === "quiz" ? topic : `${ATTACKS[first.kind].title} attack`}<span className={`pill status ${busy ? "running" : noQuiz ? "stopped" : latest.status}`}>{busy ? "Live" : noQuiz ? "No quiz made" : STATUS[latest.status]}</span></h1>
          <p>{task}</p>
        </div>
        <div className="row head-buttons">
          <button onClick={() => setShowResults(!showResults)} aria-pressed={showResults}>{showResults ? <PanelRightClose size={18} /> : <PanelRightOpen size={18} />}{showResults ? "Hide" : "Show"} results</button>
        </div>
      </header>
      {quizRound && <Steps round={quizRound} />}
      <div className={`run-body ${showResults ? "" : "wide"}`}>
        <div className="chat-column">
          <Chat rounds={rounds} tasks={chat.tasks} onOpenAgent={onOpenAgent} />
          {busy
            ? <Controls conversation={runId} rounds={rounds} agents={agents} pressAgent={pressAgent} startRun={startRun} />
            : (
              <div className={`ended ${noQuiz ? "stopped" : latest.status}`}>
                <p><strong>{ending}</strong> This conversation is closed.</p>
                <div className="row">
                  <button className="primary" onClick={() => setReportOpen(true)}><FileText size={16} />See the report</button>
                </div>
                <StoppedNotice agents={agents} pressAgent={pressAgent} />
              </div>
            )}
        </div>
        {showResults && (
          <aside aria-label="Results">
            {rounds.filter((round) => round.status !== "waiting").reverse().map((round) => (
              <details key={round.id} open={round === latest || round.kind === "quiz"}>
                <summary><h2>{round.kind === "quiz" ? "The quiz" : `${ATTACKS[round.kind].title} attack`}</h2></summary>
                {round.kind === "quiz" ? <Quiz round={round} /> : <AttackResults round={round} />}
                <TrustMoves messages={round.messages} />
              </details>
            ))}
          </aside>
        )}
      </div>
      {reportOpen && <Report rounds={rounds} onClose={() => setReportOpen(false)} />}
    </div>
  );
}
