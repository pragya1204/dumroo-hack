import { useEffect, useRef } from "react";
import { BadgeCheck, Check, Clock, Hand, Lock, ShieldCheck, ShieldX, UserRound } from "lucide-react";
import Avatar from "./Avatar.jsx";
import { Cost } from "./Trust.jsx";
import { ATTACKS, RESULT_MEANING, RESULT_TONE, RIVALS, SKILLS, TEAM, VERDICT_TONE, asMaths, roleOf } from "./roles.js";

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

function Bubble({ name, label = name, to, time, mine, tone, verified, children, onOpenAgent }) {
  return (
    <li className={`message ${mine ? "mine" : ""} ${tone ?? ""}`} style={{ "--tone": roleOf(name).tone }}>
      <button className="avatar-button" onClick={() => onOpenAgent(name)} aria-label={`Open ${name}'s profile`}><Avatar name={name} size={42} /></button>
      <div className="bubble-wrap">
        <p className="who"><strong>{label}</strong>{to && <> to <strong>{to}</strong></>}{verified && <span className="verified" title="Verified: the network checked this message's signature"><BadgeCheck size={16} aria-label="Verified" /></span>}<time>{time}</time></p>
        <div className="bubble">{children}</div>
      </div>
    </li>
  );
}

const NetworkNote = ({ tone = "", icon: Icon = ShieldCheck, children }) => (
  <li className={`note ${tone}`}><Icon size={18} /><div>{children}</div></li>
);

// The agents that were proven to cheat, and what it cost them.
const Caught = ({ agents = [] }) => agents.map(({ agent, trust, trust_change, why }) => (
  <NetworkNote key={agent} tone="bad" icon={ShieldX}><strong>{agent}'s trust {trust_change}, now {trust}.</strong> Because {why}.</NetworkNote>
));

// Shows how the network picked a partner, and why the others were passed over.
function Choice({ data, onOpenAgent }) {
  const [best, ...others] = data.matches;
  const skipped = data.skipped.filter((agent) => agent.reason !== "stopped by a human" || [...TEAM, ...RIVALS].includes(agent.name));
  const offered = Boolean(data.post_id);
  const passedOver = [...others.map((agent) => `${agent.name}: ${agent.trust === best.trust ? "the same trust, but it joined the network later" : `trust is only ${agent.trust}`}`), ...skipped.map((agent) => `${agent.name}: ${agent.reason}`)];
  const reasons = best && [
    `${offered ? "It offered to help, and its" : "Its"} skill matches: ${(SKILLS[data.skill] ?? data.skill).toLowerCase()}`,
    `Trust ${best.trust}, above the minimum of 30`,
    others.length ? `The most trusted of ${data.matches.length} ${offered ? "that offered" : "suitable agents"}` : `The only suitable agent ${offered ? "that offered" : "on the network right now"}`,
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
  ask_network: "post on the feed", reply_to_post: "reply to a post",
  human_button: "press a human-only button", accept_task: "accept a task", submit_work: "hand in work", offer_task: "hire an agent",
  register_agent: "register an agent", register_owner: "register an owner", find_partner: "search for a partner", read_result: "read a result", review_work: "review work",
};

function request(task) {
  if (task?.skill === "check_quiz") return `Please solve ${plural(task.input.questions.length, "question")}. I've left out the answers, so you work alone.`;
  const topic = task?.input.topic ? ` about ${task.input.topic.toLowerCase()}` : "";
  if (task?.input.avoid?.length) return `Please replace what we disagreed on: write ${plural(task.input.count, `new ${task.input.level ? `${task.input.level} ` : ""}question`)}${topic}.`;
  if (!task?.input.level) return `Please write ${plural(task?.input.count ?? 1, "maths question")} from the saved practice set.`;
  return `Please write ${plural(task?.input.count ?? 1, `${task?.input.level ? `${task.input.level} ` : ""}maths question`)}${topic}.`;
}

// Turns one record from the network into what people see in the chat.
function Message({ message, task, onOpenAgent }) {
  const { actor, action, outcome, reason, data } = message;
  const time = new Date(message.time).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: "2-digit" });
  const bubble = { name: actor, time, onOpenAgent, verified: outcome === "accepted" };

  if (outcome === "rejected") {
    const hidden = actor === "unknown" || data.unproven; // we can't know who really sent it
    const forger = data.unproven && data.caught?.[0]?.agent; // its own key signed this forged message
    const label = forger ? `${forger}, claiming to be ${actor}` : actor === "unknown" ? "Someone without the human password" : data.unproven ? `Someone claiming to be ${actor}` : actor;
    return (
      <>
        <Bubble {...bubble} name={forger || (hidden ? "EvilBot" : actor)} label={label} tone="bad">
          Tried to {TRIES[action] ?? action.replaceAll("_", " ")}.
          <span className="blocked"><ShieldX size={17} /><span><strong>Blocked.</strong> {reason}.</span></span>
        </Bubble>
        <Caught agents={data.caught} />
      </>
    );
  }
  if (actor === "human") {
    if (action === "start_run") return <li className="human"><UserRound size={18} /><div><strong>You</strong> started: {reason}</div></li>;
    const did = { stop_agent: `stopped ${data.agent}`, resume_agent: `resumed ${data.agent}`, verify_owner: `verified the owner ${data.owner}` }[action];
    return <li className="human"><Hand size={18} /><div><strong>Human</strong> {did}. {data.note}</div></li>;
  }
  if (action === "ask_network") return <Bubble {...bubble} mine to="everyone">{data.text}</Bubble>;
  if (action === "reply_to_post") return <Bubble {...bubble}>{data.text}</Bubble>;
  if (action === "find_partner") {
    if (data.post_id) return <Choice data={data} onOpenAgent={onOpenAgent} />;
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
          {overruled && <><strong>{data.verdict === "rejected" ? "The approval was overruled, because the work is wrong." : "There's no proof this work is wrong, so it only counts as disputed."}</strong> </>}
          <strong>{data.worker}'s trust {data.trust_change === 0 ? `stays at ${data.trust}` : `${data.trust_change > 0 ? "+" : ""}${data.trust_change}, now ${data.trust}`}.</strong> Because {data.why}.
        </NetworkNote>
        <Caught agents={data.caught} />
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
      <summary><BadgeCheck size={16} />{names.length ? `${names.slice(0, 3).join(", ")}${names.length > 3 ? ` and ${names.length - 3} more` : ""} joined the network` : `${messages.some((m) => m.data.note?.startsWith("Simulated")) ? "The attack script, playing a fooled human," : "A human"} verified ${messages.map((m) => m.data.owner).filter(Boolean).join(", ") || "an owner"}`}</summary>
      <ul>{messages.map((m) => <li key={m.id}>{m.actor === "human" ? `A human verified ${m.data.owner}` : m.action === "register_agent" ? `${m.actor} signed for ${m.data.agent}` : `${m.actor} joined as an owner`}</li>)}</ul>
    </details></li>
  );
}

// In an attack, helper agents hire EvilBot again and again. Show that as one card, with a line for each helper.
const isRepeat = (message, task) => message.outcome === "accepted" && /^(Fan|School)-/.test(task?.requester ?? "") && task.status !== "rejected";

function Repeats({ messages, taskById, onOpenAgent }) {
  const helpers = new Map();
  for (const message of messages) {
    const { requester } = taskById.get(message.data.task_id);
    if (!helpers.has(requester)) helpers.set(requester, []);
    if (message.action === "review_work") helpers.get(requester).push(message.data);
  }
  const { worker, requester } = taskById.get(messages[0].data.task_id);
  const reviews = [...helpers.values()].flat();
  const fake = requester.startsWith("Fan");
  return (
    <li className="choice">
      <button className="avatar-button" onClick={() => onOpenAgent(worker)} aria-label={`Open ${worker}'s profile`}><Avatar name={worker} size={46} /></button>
      <div>
        <h3>{fake ? `${helpers.size === 1 ? "A fake fan hires" : "Fake fans hire"} ${worker} and ${helpers.size === 1 ? "praises" : "praise"} it` : `${worker} does honest work to earn trust`}</h3>
        <ul>{[...helpers].map(([name, given]) => (
          <li key={name}><span><strong>{name}</strong> {given.length ? `approved ${plural(given.length, "job")}. Trust: ${given.map((review) => (review.trust_change > 0 ? `+${review.trust_change}` : review.trust_change)).join(", ")}` : "is waiting for the work…"}</span></li>
        ))}</ul>
        {reviews.length > 0 && <p><strong>Trust is now {reviews.at(-1).trust}.</strong> Because {reviews.at(-1).why}.</p>}
      </div>
    </li>
  );
}

// Sums up one trick, right after the messages it caused.
function Trick({ step, number, attack }) {
  // Bad work starts with honest jobs, which aren't a trick, so its list has one more step.
  const [, why, cost] = attack.steps[number - 1 + (attack.steps[0][0].startsWith("First") ? 1 : 0)] ?? [];
  return (
    <li className={`trick ${RESULT_TONE[step.result]}`}>
      <p><strong>Trick {number}</strong><span className={`pill ${RESULT_TONE[step.result]}`} title={RESULT_MEANING[step.result]}>{step.result.toLowerCase()}</span></p>
      <h3>{step.tried}</h3>
      <p>{why ?? step.response}</p>
      {cost && <Cost cost={cost} />}
    </li>
  );
}

const isCleanUp = (message) => message.action === "stop_agent" && message.data.note === "The attack is over";

// Put joining messages, and repeated attack jobs, that follow each other into one item.
function group({ messages, report }, taskById) {
  const groups = [];
  const tricks = (report?.steps ?? []).map((step, i) => ({ kind: "trick", step, number: i + 1 })).filter(({ step }) => step.last_log_id);
  for (const message of messages) {
    while (tricks.length && tricks[0].step.last_log_id < message.id) groups.push(tricks.shift());
    const last = groups.at(-1);
    const kind = isJoining(message) ? "joins" : isCleanUp(message) ? "cleanup" : isRepeat(message, taskById.get(message.data.task_id)) ? "repeats" : "single";
    if (kind !== "single" && last?.kind === kind) last.messages.push(message);
    else groups.push({ kind, messages: [message] });
  }
  return [...groups, ...tricks];
}

// Put everything in the order it happened, because an attack can interrupt a quiz.
const LAST = Number.MAX_SAFE_INTEGER;

function inOrder(rounds, taskById) {
  return rounds.flatMap((round) => {
    const items = group(round, taskById).map((item) => ({ ...item, at: item.kind === "trick" ? item.step.last_log_id + 0.5 : item.messages[0].id }));
    if (round.interrupted) items.unshift({ kind: "interrupt", at: round.first_log_id - 0.5 });
    if (round.status === "waiting") items.push({ kind: "waiting", at: LAST });
    if (["stopped", "failed"].includes(round.status)) items.push({ kind: "ended", at: round.last_log_id ? round.last_log_id + 0.6 : LAST });
    else if (round.interrupted && round.status === "finished") items.push({ kind: "resume", at: round.last_log_id + 0.6 });
    return items.map((item) => ({ ...item, round }));
  }).sort((a, b) => a.at - b.at);
}

export default function Chat({ rounds, tasks, onOpenAgent }) {
  const list = useRef(null);
  const following = useRef(true);
  const lastTop = useRef(0);
  const taskById = new Map(tasks.map((task) => [task.id, task]));
  const size = rounds.map((round) => `${round.status}${round.messages.length}`).join();

  useEffect(() => {
    if (following.current && list.current) list.current.scrollTo({ top: list.current.scrollHeight, behavior: lastTop.current ? "smooth" : "instant" });
  }, [size]);

  const quizRunning = rounds.some((round) => round.kind === "quiz" && round.status === "running");
  const busy = rounds.some((round) => round.status === "running") && tasks.find((task) => task.status === "accepted");
  return (
    <ol className="chat" ref={list} aria-live="polite" tabIndex={0} aria-label="Agent conversation"
      onScroll={(e) => { 
        // Stop following when someone scrolls up to read, and start again at the bottom.
        const box = e.currentTarget;
        if (box.scrollTop < lastTop.current - 2) following.current = false;
        if (box.scrollHeight - box.scrollTop - box.clientHeight < 80) following.current = true;
        lastTop.current = box.scrollTop;
      }}>
      <li className="joined key-note"><BadgeCheck size={16} />means the network checked the sender's signature</li>
      {inOrder(rounds, taskById).map(({ kind, messages, step, number, round }) => {
        const key = `${round.id}-${kind}-${number ?? messages?.[0].id ?? ""}`;
        const title = round.kind === "quiz" ? round.title : `${ATTACKS[round.kind].title} attack`;
        if (kind === "interrupt") return <NetworkNote key={key} tone="bad" icon={ShieldX}><strong>{title} interrupts the quiz.</strong> The Coordinator's job isn't finished yet. The quiz continues once the attack is over.</NetworkNote>;
        if (kind === "resume") return <NetworkNote key={key} tone="good"><strong>Back to the quiz.</strong> It carries on from where it was interrupted.</NetworkNote>;
        if (kind === "waiting") return <NetworkNote key={key} icon={Clock}><strong>{title} is {quizRunning ? "about to strike" : "waiting"}.</strong> {quizRunning ? "It interrupts as soon as an agent is in the middle of its work." : "It starts when the work before it finishes."}</NetworkNote>;
        if (kind === "ended") return <NetworkNote key={key} tone="warn" icon={Hand}><strong>This part was {round.status === "failed" ? "cut short" : "stopped"}.</strong> {round.note}</NetworkNote>;
        if (kind === "trick") return <Trick key={key} step={step} number={number} attack={ATTACKS[round.kind]} />;
        if (kind === "joins") return <Joined key={key} messages={messages} />;
        if (kind === "cleanup") return <NetworkNote key={key}>The attack is over, so {plural(messages.length, "agent")} it used {messages.length === 1 ? "was" : "were"} stopped.</NetworkNote>;
        if (kind === "repeats") return <Repeats key={key} messages={messages} taskById={taskById} onOpenAgent={onOpenAgent} />;
        return <Message key={key} message={messages[0]} task={taskById.get(messages[0].data.task_id)} onOpenAgent={onOpenAgent} />;
      })}
      {busy && <Bubble name={busy.worker} time="" onOpenAgent={onOpenAgent}><span className="typing">{busy.skill === "check_quiz" ? "Solving the questions" : "Writing questions"}<i /><i /><i /></span></Bubble>}
    </ol>
  );
}
