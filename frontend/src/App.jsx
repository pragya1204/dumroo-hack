import { useCallback, useEffect, useRef, useState } from "react";
import { Bot, House, ListChecks, PanelLeftClose, PanelLeftOpen, ShieldAlert } from "lucide-react";
import { read, send } from "./api.js";
import ActivityPage from "./ActivityPage.jsx";
import AgentPanel from "./AgentPanel.jsx";
import AgentsPage from "./AgentsPage.jsx";
import AttackPage from "./AttackPage.jsx";
import HomePage from "./HomePage.jsx";
import RunPage from "./RunPage.jsx";
import SignIn from "./SignIn.jsx";
import { ATTACKS, useSaved } from "./roles.js";

const PAGES = [["home", "Home", House], ["attacks", "Attack lab", ShieldAlert], ["agents", "Agents", Bot], ["activity", "Activity log", ListChecks]];

function describe({ kinds }) {
  const attacks = kinds.filter((kind) => kind !== "quiz").length;
  const words = attacks === 1 ? "attack" : `${attacks} attacks`;
  return kinds.includes("quiz") ? `Quiz${attacks ? ` + ${words}` : ""}` : attacks === 1 ? "Attack" : words;
}

// The start link looks like /#password=..., so nobody has to type the password.
function takePasswordFromLink() {
  const match = window.location.hash.match(/^#password=(\w+)$/);
  if (match) {
    sessionStorage.setItem("password", match[1]);
    window.history.replaceState(null, "", "/#home");
  }
  return sessionStorage.getItem("password") ?? "";
}

export default function App() {
  const [password, setPassword] = useState(takePasswordFromLink);
  const [page, setPage] = useState(window.location.hash.slice(1) || "home");
  const [data, setData] = useState(null);
  const [connected, setConnected] = useState(true);
  const [openAgent, setOpenAgent] = useState(null);
  const [waiting, setWaiting] = useState(null); // what to do once the human has signed in
  const [notice, setNotice] = useState("");
  const [menuOpen, setMenuOpen] = useSaved("menu", true);
  const main = useRef(null);

  const refresh = useCallback(async () => {
    try {
      const [agents, owners, { runs, gemini }] = await Promise.all(["/agents", "/owners", "/runs"].map(read));
      setData({ agents, owners, runs, gemini });
      setConnected(true);
    } catch {
      setConnected(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 2000);
    const changePage = () => { setPage(window.location.hash.slice(1) || "home"); main.current?.scrollTo(0, 0); };
    window.addEventListener("hashchange", changePage);
    return () => { clearInterval(timer); window.removeEventListener("hashchange", changePage); };
  }, [refresh]);

  useEffect(() => {
    if (!notice) return undefined;
    const timer = setTimeout(() => setNotice(""), 6000);
    return () => clearTimeout(timer);
  }, [notice]);

  // Every human action goes through here. It asks for the password only when needed.
  async function act(path, body, then) {
    if (!password) return setWaiting({ path, body, then });
    try {
      const reply = await send(path, body, password);
      await refresh();
      then?.(reply);
    } catch (error) {
      if (error.status === 401) {
        sessionStorage.removeItem("password");
        setPassword("");
        setWaiting({ path, body, then });
      } else {
        setNotice(error.message);
      }
    }
    return undefined;
  }

  async function signIn(typed) {
    await send("/human/check", {}, typed);
    sessionStorage.setItem("password", typed);
    setPassword(typed);
    const { path, body, then } = waiting;
    setWaiting(null);
    const reply = await send(path, body, typed).catch((error) => setNotice(error.message));
    await refresh();
    if (reply) then?.(reply);
  }

  const startRun = (details) => act("/runs", details, ({ id }) => { window.location.hash = `run/${id}`; });
  const pressAgent = (name, button, reason) => act(`/agents/${name}/${button}`, { reason });

  if (!data) return <p className="loading">{connected ? "Opening the network…" : "Can't reach the network. Start it with: python start.py"}</p>;

  const shared = { ...data, startRun, pressAgent, onOpenAgent: setOpenAgent };
  const runId = page.startsWith("run/") ? Number(page.slice(4)) : null;
  const agent = data.agents.find((item) => item.name === openAgent);

  return (
    <div className={`app ${menuOpen ? "" : "menu-closed"}`}>
      <nav className="sidebar" aria-label="Main">
        <a className="brand" href="#home"><span className="brand-mark">∑</span><span>Agent Network<small>Maths quizzes, proven right</small></span></a>
        <button className="menu-toggle" onClick={() => setMenuOpen(!menuOpen)} aria-expanded={menuOpen} title={menuOpen ? "Hide menu" : "Show menu"}>
          {menuOpen ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}<span>Hide menu</span>
        </button>
        <ul className="nav">
          {PAGES.map(([id, label, Icon]) => (
            <li key={id}><a href={`#${id}`} title={label} aria-current={page === id ? "page" : undefined}><Icon size={18} /><span>{label}</span></a></li>
          ))}
        </ul>
        <h2>Conversations</h2>
        <ul className="nav runs">
          {data.runs.length === 0 && <li className="empty">Quizzes and attacks you run will be listed here.</li>}
          {data.runs.map((run) => (
            <li key={run.id}>
              <a href={`#run/${run.id}`} aria-current={runId === run.id ? "page" : undefined}>
                <span className={`dot ${run.status} ${run.kind === "quiz" ? "" : "attack"}`} />
                <span className="run-name">{run.kind === "quiz" ? run.title.replace("Maths quiz: ", "") : ATTACKS[run.kind].title}
                  <small>{describe(run)}, {new Date(run.started_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}</small>
                </span>
              </a>
            </li>
          ))}
        </ul>
        <p className={`connection ${connected ? "" : "off"}`} role="status">{connected ? "Network running" : "Network not reachable"}</p>
      </nav>

      <main ref={main}>
        {runId ? <RunPage key={runId} runId={runId} {...shared} />
          : page === "attacks" ? <AttackPage {...shared} />
          : page === "agents" ? <AgentsPage {...shared} />
          : page === "activity" ? <ActivityPage {...shared} />
          : <HomePage {...shared} />}
      </main>

      {agent && (
        <AgentPanel key={agent.name} agent={agent} owner={data.owners.find((owner) => owner.name === agent.owner)}
          pressAgent={pressAgent} verifyOwner={(name, reason) => act(`/owners/${name}/verify`, { reason })}
          onClose={() => setOpenAgent(null)} />
      )}
      {waiting && <SignIn onSignIn={signIn} onClose={() => setWaiting(null)} />}
      {notice && <p className="notice" role="alert">{notice}</p>}
    </div>
  );
}
