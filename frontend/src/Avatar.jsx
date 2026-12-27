import { roleOf } from "./roles.js";

const INK = "#16224a";

// Each role keeps the same robot head but gets its own features.
const FEATURES = {
  coordinator: (
    <g fill="none" stroke={INK} strokeWidth="2.6" strokeLinecap="round">
      <path d="M8 26C8 6 40 6 40 26" /><path d="M40 32c0 6-4 8-9 8" />
      <circle cx="30" cy="40" r="1.6" fill={INK} />
    </g>
  ),
  writer: (
    <g transform="rotate(32 37 14)">
      <rect x="34.5" y="3" width="5" height="17" rx="1" fill="#f6b931" /><path d="M34.5 20h5L37 25z" fill={INK} />
      <rect x="34.5" y="3" width="5" height="3" rx="1" fill="#f28b82" />
    </g>
  ),
  checker: (
    <g fill="none" stroke={INK} strokeWidth="2">
      <circle cx="18.5" cy="26" r="5.4" /><circle cx="29.5" cy="26" r="5.4" />
    </g>
  ),
  evil: (
    <g fill={INK}>
      <path d="M12 17 8 6l11 9zM36 17l4-11-11 9z" />
      <path d="m15.5 20.5 7 3M32.5 20.5l-7 3" stroke={INK} strokeWidth="2.2" strokeLinecap="round" />
    </g>
  ),
  fan: <path d="M24 11c-3-4-8-1-5 3l5 4 5-4c3-4-2-7-5-3z" fill="#f6b931" />,
  school: (
    <g><path d="m24 4 18 7-18 7-18-7z" fill={INK} /><path d="M39 12v8" stroke="#f6b931" strokeWidth="2.4" strokeLinecap="round" /></g>
  ),
};

export default function Avatar({ name, size = 40, stopped = false }) {
  const { kind, tone } = roleOf(name);
  const plain = kind === "checker" || kind === "other";
  return (
    <span className={`avatar ${stopped ? "is-stopped" : ""}`} style={{ "--tone": tone, width: size, height: size }} aria-hidden="true">
      <svg viewBox="0 0 48 48">
        {plain && <g fill={tone}><rect x="23" y="8" width="2" height="8" /><circle cx="24" cy="7.5" r="2.8" /></g>}
        <rect x="6" y="23" width="36" height="8" rx="3" fill={tone} opacity="0.55" />
        <rect x="10" y="15" width="28" height="25" rx="8" fill={tone} />
        <rect x="13.5" y="20" width="21" height="12" rx="6" fill="#fff" />
        <circle cx="19" cy="26" r="2.1" fill={INK} /><circle cx="29" cy="26" r="2.1" fill={INK} />
        <path d={kind === "evil" ? "M20 36.5q4-2.5 8 0" : "M20 35q4 2.8 8 0"} stroke="#fff" strokeWidth="1.8" fill="none" strokeLinecap="round" />
        {FEATURES[kind]}
      </svg>
    </span>
  );
}
