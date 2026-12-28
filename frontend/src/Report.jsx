import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { Printer, X } from "lucide-react";
import Avatar from "./Avatar.jsx";
import { TrustMoves } from "./Trust.jsx";
import { ATTACKS, RESULT_TONE, SKILLS, VERDICT_TONE, asMaths } from "./roles.js";

const count = (number, word) => `${number} ${word}${number === 1 ? "" : "s"}`;

// One line for each time the work changed hands. Everything comes from the network's log.
function handover(message) {
  const { actor, action, outcome, data, reason } = message;
  const blocked = outcome === "rejected";
  if (blocked) return { who: data.unproven || actor === "unknown" ? "EvilBot" : actor, text: `${data.unproven ? `A message in ${actor}'s name` : "Its message"} was blocked: ${reason}.`, tone: "bad" };
  const skill = (SKILLS[data.skill] ?? "").toLowerCase();
  if (action === "ask_network") return { who: actor, text: `Posted on the feed: “${data.text}”` };
  if (action === "reply_to_post") return { who: actor, text: "Offered to help." };
  if (action === "find_partner") {
    const best = data.matches[0];
    return { who: actor, text: `${data.post_id ? "Compared the offers." : `Asked the network who can ${skill}.`} ${best ? `Best match: ${best.name}, trust ${best.trust}, owned by ${best.owner}.` : "Nobody suitable was available."}` };
  }
  if (action === "offer_task") return { who: actor, text: `Passed the task to ${data.worker}, because it was ${data.why}.` };
  if (action === "accept_task") return { who: actor, text: "Accepted the task." };
  if (action === "submit_work") return { who: actor, text: data.status === "declined" ? `Declined. ${data.note}` : "Handed the work back. It stayed sealed until it was reviewed." };
  if (action === "review_work") {
    return { who: actor, tone: VERDICT_TONE[data.verdict], text: `Marked ${data.worker}'s work ${data.verdict}: ${data.note}. Trust ${data.trust_change >= 0 ? "+" : ""}${data.trust_change}, now ${data.trust}.` };
  }
  if (action === "stop_agent" || action === "resume_agent") return { who: "Human", text: `A human ${action === "stop_agent" ? "stopped" : "resumed"} ${data.agent}. ${data.note}` };
  return null;
}

function QuizRound({ round }) {
  const quiz = round.report?.quiz;
  const steps = round.messages.map(handover).filter(Boolean);
  return (
    <section>
      <h2>{round.title}</h2>
      <p>{quiz ? `${count(quiz.questions.length, "question")} released for ${round.level}. ${quiz.writer} wrote them, ${quiz.checker} solved them without seeing the answers, and Python checked every sum.` : "No quiz was released."}</p>
      <h3>How the work moved between agents</h3>
      <ol className="handovers">
        {steps.map((step, i) => <li key={i} className={step.tone === "bad" ? "was-blocked" : ""}>{step.who === "Human" ? <span className="human-dot">You</span> : <Avatar name={step.who} size={34} />}<span><strong>{step.who === "EvilBot" ? "Unknown sender" : step.who}</strong>{step.text}</span></li>)}
      </ol>
      <TrustMoves messages={round.messages} />
      {quiz && <><h3>The questions</h3><ol className="questions">{quiz.questions.map((q, i) => <li key={i}>{q.question}<span>{asMaths(q.expression)} = <strong>{q.answer}</strong></span></li>)}</ol></>}
    </section>
  );
}

function AttackRound({ round }) {
  const { steps = [], reputation } = round.report ?? {};
  const attack = ATTACKS[round.kind];
  return (
    <section>
      <h2>{attack.title} attack</h2>
      <p>{attack.plan}</p>
      {steps.length > 0 && (
        <table>
          <thead><tr><th>What the bad agent tried</th><th>How the network responded</th><th>Result</th></tr></thead>
          <tbody>{steps.map((step, i) => <tr key={i}><td>{step.tried}</td><td>{step.response}</td><td><span className={`pill ${RESULT_TONE[step.result]}`}>{step.result.toLowerCase()}</span></td></tr>)}</tbody>
        </table>
      )}
      <TrustMoves messages={round.messages} />
      {steps.length > 0 && <p><strong>What protected us:</strong> {attack.defence}</p>}
      {reputation && <p><strong>Bad agent's trust: {reputation.scores.join(" → ")}.</strong> {reputation.note}</p>}
      {round.status !== "finished" && <p>This attack didn't finish. {round.note}</p>}
    </section>
  );
}

export default function Report({ rounds, onClose }) {
  const dialog = useRef(null);
  useEffect(() => { dialog.current.showModal(); }, []);
  const done = rounds.filter((round) => !["waiting", "running"].includes(round.status));
  const quizzes = done.filter((round) => round.kind === "quiz");
  const attacks = done.filter((round) => round.kind !== "quiz");
  const results = attacks.flatMap((round) => round.report?.steps ?? []).map((step) => step.result);
  const total = (...names) => results.filter((result) => names.includes(result)).length;

  return createPortal(
    <dialog ref={dialog} className="report-dialog" onClose={onClose} aria-label="Conversation report">
      <header>
        <div><h1>Conversation report</h1><p>{new Date(rounds[0].started_at).toLocaleString([], { dateStyle: "long", timeStyle: "short" })}</p></div>
        <div className="row no-print">
          <button className="primary" onClick={() => window.print()}><Printer size={17} />Print or save as PDF</button>
          <button className="icon-button" onClick={() => dialog.current.close()} aria-label="Close report"><X size={20} /></button>
        </div>
      </header>
      <ul className="totals">
        {quizzes.length > 0 && <li><strong>{quizzes.filter((round) => round.report?.quiz).length} of {quizzes.length}</strong>quizzes released</li>}
        {attacks.length > 0 && <><li><strong>{total("BLOCKED", "CAUGHT")} of {results.length}</strong>tricks blocked or caught</li>
          <li><strong>{total("PARTLY GOT THROUGH")}</strong>partly got through</li><li><strong>{total("GOT THROUGH")}</strong>got through</li></>}
      </ul>
      {done.map((round) => round.kind === "quiz" ? <QuizRound key={round.id} round={round} /> : <AttackRound key={round.id} round={round} />)}
    </dialog>, document.body);
}
