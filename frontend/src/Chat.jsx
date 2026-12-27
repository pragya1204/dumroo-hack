import { Fragment, useEffect, useRef } from "react";
import { BadgeCheck, Check, Clock, Hand, Lock, ShieldCheck, ShieldX, UserRound } from "lucide-react";
import Avatar from "./Avatar.jsx";
import { ATTACKS, SKILLS, TEAM, VERDICT_TONE, asMaths, roleOf } from "./roles.js";

const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

function WorkCard({ task }) {
  if (!task?.result) return <p className="sealed"><Lock size={15} />Sealed until it's reviewed, so nobody can peek at the answers.</p>;
  const { questions, answers, workings } = task.result;
  if (Array.isArray(questions)) {
    return <ol className="work-card">{questions.map((q, i) => <li key={i}>{q.question}<span className="sum">{asMaths(q.expression)} = <strong>{String(q.answer)}</strong></span></li>)}</ol>;
  }
  if (Array.isArray(answers)) {
    return <ol className="work-card">{answers.map((answer, i) => <li key={i}><span className="sum">{asMaths(workings?.[i])} = <strong>{String(answer)}</strong></span></li>)}</ol>;
  }
  return null;
}

function Bubble({ name, label = name, to, time, mine, tone, children, onOpenAgent }) {
  return (
    <li className={`message ${mine ? "mine" : ""} ${tone ?? ""}`} style={{ "--tone": roleOf(name).tone }}>
      <button className="avatar-button" onClick={() => onOpenAgent(name)} aria-label={`Open ${name}'s profile`}><Avatar name={name} size={42} /></button>
      <div className="bubble-wrap">
        <p className="who"><strong>{label}</strong>{to && <> to <strong>{to}</strong></>}<time>{time}</time></p>
        <div className="bubble">{children}</div>
      </div>
    </li>
  );
}

const NetworkNote = ({ tone = "", icon: Icon = ShieldCheck, children }) => (
  <li className={`note ${tone}`}><Icon size={18} /><div>{children}</div></li>
);

// Shows how the network picked a partner, and why the others were passed over.
function Choice({ data, onOpenAgent }) {
  const [best, ...others] = data.matches;
  const skipped = data.skipped.filter((agent) => agent.reason !== "stopped by a human" || TEAM.includes(agent.name));
  const passedOver = [...others.map((agent) => `${agent.name}: suitable, but trust is ${agent.trust}`), ...skipped.map((agent) => `${agent.name}: ${agent.reason}`)];
  const reasons = best && [
    `Its skill matches: ${(SKILLS[data.skill] ?? data.skill).toLowerCase()}`,
    `Trust ${best.trust}, above the minimum of 30`,
    others.length ? `The most trusted of ${data.matches.length} suitable agents` : "The only suitable agent on the network right now",
    data.skill === "check_quiz" && `Owned by ${best.owner}, who doesn't own the writer, so it's independent`,
  ].filter(Boolean);
  return (
    <li className="choice">
      {best ? <button className="avatar-button" onClick={() => onOpenAgent(best.name)} aria-label={`Open ${best.name}'s profile`}><Avatar name={best.name} size={46} /></button> : <ShieldX size={26} />}
      <div>
        <h3>{best ? `Why ${best.name}?` : "Nobody suitable is available"}</h3>
        {best && <ul>{reasons.map((reason) => <li key={reason}><Check size={15} />{reason}</li>)}</ul>}
        {passedOver.length > 0 && <p><strong>Not chosen:</strong> {passedOver.join("; ")}.</p>}
      </div>
    </li>
  );
}

const TRIES = {
  human_button: "press a human-only button", accept_task: "accept a task", submit_work: "hand in work", offer_task: "hire an agent",
  register_agent: "register an agent", register_owner: "register an owner", find_partner: "search for a partner", read_result: "read a result", review_work: "review work",
};

function request(task) {
  if (task?.skill === "check_quiz") return `Please solve ${plural(task.input.questions.length, "question")}. I've left out the answers, so you work alone.`;
  const topic = task?.input.topic ? ` about ${task.input.topic.toLowerCase()}` : "";
  return `Please write ${plural(task?.input.count ?? 1, `${task?.input.level ? `${task.input.level} ` : ""}maths question`)}${topic}.`;
}

// Turns one record from the network into what people see in the chat.
function Message({ message, task, onOpenAgent }) {
  const { actor, action, outcome, reason, data } = message;
  const time = new Date(message.time).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: "2-digit" });
  const bubble = { name: actor, time, onOpenAgent };

  if (outcome === "rejected") {
    const hidden = actor === "unknown" || data.unproven; // we can't know who really sent it
    const label = actor === "unknown" ? "Someone without the human password" : data.unproven ? `Someone claiming to be ${actor}` : actor;
    return (
      <Bubble {...bubble} name={hidden ? "EvilBot" : actor} label={label} tone="bad">
        Tried to {TRIES[action] ?? action.replaceAll("_", " ")}.
        <span className="blocked"><ShieldX size={17} /><span><strong>Blocked.</strong> {reason}.</span></span>
      </Bubble>
    );
  }
  if (action === "stop_agent" && data.note === "The attack is over") {
    return <NetworkNote>{data.agent} was stopped automatically, because the attack is over.</NetworkNote>;
  }
  if (actor === "human") {
    if (action === "start_run") return <li className="human"><UserRound size={18} /><div><strong>You</strong> started: {reason}</div></li>;
    const did = { stop_agent: `stopped ${data.agent}`, resume_agent: `resumed ${data.agent}`, verify_owner: `verified the owner ${data.owner}` }[action];
    return <li className="human"><Hand size={18} /><div><strong>Human</strong> {did}. {data.note}</div></li>;
  }
  if (action === "find_partner") {
    return (
      <>
        <Bubble {...bubble} mine>Who can {data.skill === "check_quiz" ? "solve and check" : "write"} a maths quiz?</Bubble>
        <Choice data={data} onOpenAgent={onOpenAgent} />
      </>
    );
  }
  if (action === "offer_task") return <Bubble {...bubble} mine to={data.worker}>{request(task)}</Bubble>;
  if (action === "accept_task") return <Bubble {...bubble}>I'll take it. Starting now.</Bubble>;
  if (action === "submit_work") {
    return data.status === "declined"
      ? <Bubble {...bubble} tone="warn">I can't do this one. {data.note}</Bubble>
      : <Bubble {...bubble}>{data.skill === "check_quiz" ? "Solved. These are my own answers." : "Done. Here are the questions."}<WorkCard task={task} /></Bubble>;
  }
  if (action === "review_work") {
    const overruled = data.verdict !== data.reviewer_said;
    return (
      <>
        <Bubble {...bubble} mine to={data.worker}><span className={`pill ${VERDICT_TONE[data.reviewer_said]}`}>{data.reviewer_said}</span> {data.note}</Bubble>
        <NetworkNote tone={VERDICT_TONE[data.verdict]} icon={overruled ? ShieldX : ShieldCheck}>
          {overruled && <><strong>Overruled: this work is {data.verdict}.</strong> </>}
          <strong>{data.worker}'s trust {data.trust_change === 0 ? `stays at ${data.trust}` : `${data.trust_change > 0 ? "+" : ""}${data.trust_change}, now ${data.trust}`}.</strong> Because {data.why}.
        </NetworkNote>
      </>
    );
  }
  return null;
}

const isJoining = (message) => message.outcome === "accepted" && ["register_owner", "register_agent", "verify_owner"].includes(message.action);

function Joined({ messages }) {
  const names = messages.filter((m) => m.action === "register_agent").map((m) => m.data.agent);
  return (
    <li className="joined"><details>
      <summary><BadgeCheck size={16} />{names.length ? `${names.slice(0, 3).join(", ")}${names.length > 3 ? ` and ${names.length - 3} more` : ""} joined the network` : `A human verified ${messages.map((m) => m.data.owner).filter(Boolean).join(", ") || "an owner"}`}</summary>
      <ul>{messages.map((m) => <li key={m.id}>{m.actor === "human" ? `A human verified ${m.data.owner}` : m.action === "register_agent" ? `${m.actor} signed for ${m.data.agent}` : `${m.actor} joined as an owner`}</li>)}</ul>
    </details></li>
  );
}

// Put joining messages that follow each other into one line.
function groupJoins(messages) {
  const groups = [];
  for (const message of messages) {
    const last = groups.at(-1);
    if (isJoining(message) && Array.isArray(last)) last.push(message);
    else groups.push(isJoining(message) ? [message] : message);
  }
  return groups;
}

export default function Chat({ rounds, tasks, onOpenAgent }) {
  const list = useRef(null);
  const following = useRef(true);
  const taskById = new Map(tasks.map((task) => [task.id, task]));
  const size = rounds.map((round) => `${round.status}${round.messages.length}`).join();

  useEffect(() => {
    if (following.current && list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [size]);

  const busy = rounds.some((round) => round.status === "running") && tasks.find((task) => task.status === "accepted");
  return (
    <ol className="chat" ref={list} aria-live="polite" tabIndex={0} aria-label="Agent conversation"
      onScroll={(e) => { const box = e.currentTarget; following.current = box.scrollHeight - box.scrollTop - box.clientHeight < 80; }}>
      {rounds.map((round) => (
        <Fragment key={round.id}>
          {groupJoins(round.messages).map((item) => Array.isArray(item)
            ? <Joined key={item[0].id} messages={item} />
            : <Message key={item.id} message={item} task={taskById.get(item.data.task_id)} onOpenAgent={onOpenAgent} />)}
          {round.status === "waiting" && <NetworkNote icon={Clock}><strong>{round.kind === "quiz" ? round.title : `${ATTACKS[round.kind].title} attack`} is next.</strong> It starts when the current one finishes.</NetworkNote>}
          {["stopped", "failed"].includes(round.status) && <NetworkNote tone="warn" icon={Hand}><strong>This part was {round.status === "failed" ? "cut short" : "stopped"}.</strong> {round.note}</NetworkNote>}
        </Fragment>
      ))}
      {busy && <Bubble name={busy.worker} time="" onOpenAgent={onOpenAgent}><span className="typing">{busy.skill === "check_quiz" ? "Solving the questions" : "Writing questions"}<i /><i /><i /></span></Bubble>}
    </ol>
  );
}
