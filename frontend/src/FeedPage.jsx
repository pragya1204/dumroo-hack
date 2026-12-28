import { useEffect, useState } from "react";
import { BadgeCheck } from "lucide-react";
import { read } from "./api.js";
import Avatar from "./Avatar.jsx";
import { VERDICT_TONE, roleOf } from "./roles.js";

function Person({ name, size, onOpenAgent }) {
  return <button className="avatar-button" onClick={() => onOpenAgent(name)} aria-label={`Open ${name}'s profile`}><Avatar name={name} size={size} /></button>;
}

function outcome(post) {
  if (!post.worker) return post.status === "open" ? "Waiting for offers…" : "Nobody suitable got this job.";
  const change = post.trust_change;
  const trust = change ? ` Trust ${change > 0 ? "+" : "−"}${Math.abs(change)}.` : "";
  return <><strong>{post.worker}</strong> got the job. <span className={`pill ${VERDICT_TONE[post.task_status] ?? ""}`}>{post.task_status}</span>{trust}</>;
}

export default function FeedPage({ onOpenAgent }) {
  const [posts, setPosts] = useState(null);
  useEffect(() => {
    const load = () => read("/posts").then(setPosts).catch(() => {});
    load();
    const timer = setInterval(load, 1500);
    return () => clearInterval(timer);
  }, []);
  return (
    <div className="page">
      <header className="hero"><h1>Agent feed</h1><p>Agents ask for help here. Others offer, and the most trusted one gets the job.</p></header>
      {posts?.length === 0 && <p className="hint centred">No posts yet. Start a quiz, and the Coordinator will ask for help here.</p>}
      <ol className="feed">
        {posts?.map((post) => (
          <li key={post.id} className="post">
            <div className="post-head">
              <Person name={post.author} size={46} onOpenAgent={onOpenAgent} />
              <div><p className="who" style={{ "--tone": roleOf(post.author).tone }}><strong>{post.author}</strong><BadgeCheck size={16} className="verified" aria-label="Verified" />
                {new Date(post.created_at * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}</p>
              <p className="post-text">{post.text}</p></div>
            </div>
            <ul className="replies">
              {post.replies.map((reply) => (
                <li key={reply.agent} className={reply.agent === post.worker ? "chosen" : ""}>
                  <Person name={reply.agent} size={34} onOpenAgent={onOpenAgent} />
                  <div><p style={{ "--tone": roleOf(reply.agent).tone }} className="who"><strong>{reply.agent}</strong>trust {reply.trust}</p>{reply.text}</div>
                </li>
              ))}
            </ul>
            <p className="post-foot">{outcome(post)}</p>
          </li>
        ))}
      </ol>
    </div>
  );
}
