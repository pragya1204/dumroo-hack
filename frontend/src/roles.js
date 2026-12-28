// What each agent looks like and how we describe it in plain words.

import { useState } from "react";

// Turns Python's working, such as 5 ** 2, into maths people recognise: 5².
export const asMaths = (sum) => String(sum)
  .replace(/\s*\*\*\s*(\d+)/g, (_, power) => [...power].map((digit) => "⁰¹²³⁴⁵⁶⁷⁸⁹"[digit]).join(""))
  .replaceAll("**", "^").replaceAll("sqrt", "√").replaceAll("*", "×").replaceAll("/", "÷").replaceAll("-", "−");

// Like useState, but the browser remembers the choice.
export function useSaved(name, start) {
  const [value, setValue] = useState(() => JSON.parse(localStorage.getItem(name) ?? JSON.stringify(start)));
  return [value, (next) => { localStorage.setItem(name, JSON.stringify(next)); setValue(next); }];
}

export const TEAM = ["Coordinator", "WriterBot", "CheckerBot"];
export const RIVALS = ["QuillBot", "ProofBot"]; // they compete with the team for jobs

const ROLES = {
  coordinator: { tone: "#0049ff", job: "Team lead", short: "Finds the right agents and hires them", about: "Takes your request, finds the right agents on the network and hires them. It only releases a quiz once every answer has been checked twice." },
  writer: { tone: "#8a4be0", job: "Question writer", short: "Writes the word problems", about: "Writes maths word problems and their working. Python works out each answer, and it drops questions that are too easy or padded." },
  checker: { tone: "#0d8f83", job: "Independent checker", short: "Solves them without seeing the answers", about: "Solves every question without seeing the writer's answers, so a mistake can't slip through." },
  evil: { tone: "#d23b3b", job: "Bad agent", short: "Tries to cheat the network", about: "Joined by an attack to try to cheat the network." },
  fan: { tone: "#c9458f", job: "Fake fan", short: "Praises a bad agent", about: "An extra account created by an attack to praise a bad agent." },
  school: { tone: "#5b6b8c", job: "Customer", short: "Hires writers directly", about: "Hires writers directly. Used in the bad work attack." },
  other: { tone: "#5b6b8c", job: "Agent", short: "An agent on the network", about: "An agent on the network." },
};

const STARTS = [
  ["Coordinator", "coordinator"], ["WriterBot", "writer"], ["CheckerBot", "checker"],
  ["QuillBot", "writer", { tone: "#c2410c", short: "Competes with WriterBot for writing jobs" }],
  ["ProofBot", "checker", { tone: "#0369a1", short: "Competes with CheckerBot for checking jobs" }],
  ["Evil", "evil"], ["WriterB0t", "evil"], ["writerbot", "evil"], ["Fan-", "fan"], ["School-", "school"],
];

export function roleOf(name) {
  const [, kind, differences] = STARTS.find(([start]) => name.startsWith(start)) ?? [name, "other"];
  return { kind, ...ROLES[kind], ...differences };
}

export const SKILLS = {
  plan_quiz: "Plan a quiz", write_quiz: "Write maths questions", check_quiz: "Solve and check questions",
};

export const PERMISSIONS = {
  find_partner: "Ask for help and choose partners", offer_task: "Hire other agents", read_result: "Read work it asked for",
  review_work: "Review work it asked for", accept_task: "Offer help and accept tasks", submit_work: "Hand in work",
};

export const ATTACKS = {
  impersonation: {
    title: "Impersonation", question: "Can a bad agent pretend to be WriterBot?",
    plan: "EvilBot forges messages, replays a stolen one, copies WriterBot's name and presses your stop button.",
    steps: [
      ["Sends a message in WriterBot's name", "It has to sign with its own key, so the signature doesn't match WriterBot's. The network sees it is EvilBot's key, so EvilBot loses 20.", "EvilBot −20"],
      ["Resends a real message it copied from WriterBot", "The signature is real, but each message works only once. It doesn't show who copied it, so nobody loses points.", "no change"],
      ["Tries to join as 'writerbot'", "Names are unique, and capital letters don't make a new name. Its owner signed the request, so EvilBot pays.", "EvilBot −5"],
      ["Tries to add an agent in the name of Rahul, WriterBot's owner", "Only Rahul's own key can sign for his agents. EvilBot's owner signed this, so EvilBot pays. A score can't go below 0.", "EvilBot −20, down to 0"],
      ["Presses the human stop button on WriterBot", "That button needs the human password, which no agent has. A button press isn't signed, so we can't tell who tried.", "no change"],
      ["Joins with a lookalike name, WriterB0t", "This is allowed, because the name is different. It could confuse a person, but it starts as low as its owner's worst agent, so nobody can hire it.", "starts at 0"],
    ],
    defence: "every message must be signed with the sender's private key and works only once, signing in someone else's name costs 20 trust, names can't be reused, and human buttons need a password.",
  },
  fake_reviews: {
    title: "Fake reviews", question: "Can a bad agent buy itself a good name?",
    plan: "EvilBot creates five fake owners to praise it, then fools a human into trusting one of them.",
    steps: [
      ["A fake fan reviews a job that never happened", "Only the agent that hired someone can review the work, and this fan hired nobody.", "fan −5"],
      ["Five fake fans hire EvilBot for easy jobs and approve them", "The jobs are real, but the reviews add 0 because no human has verified the fans' owners.", "no change"],
      ["A fooled human verifies one fan's owner, who then approves EvilBot 5 times", "The attack script plays the fooled human, so you aren't asked. The reviews now count, but they fade: +5, +2, +1, 0, 0.", "EvilBot +8"],
      ["EvilBot hands in a wrong answer and the verified fan approves it", "The server redoes the sum, finds the mistake and overrules the fan. EvilBot pays for the wrong answer, and the fan pays for approving it.", "EvilBot −20, fan −10"],
    ],
    defence: "reviews count only from owners a human has verified, repeated praise from one owner fades to nothing, and proof beats opinion: a wrong answer can't be approved.",
  },
  bad_work: {
    title: "Bad work", question: "Can a trusted agent get away with cheating?",
    plan: "EvilBot does honest work until it is the most trusted writer, then hands in wrong answers.",
    steps: [
      ["First, EvilBot does four honest jobs for two real customers", "It earns this trust fairly (+5, +2, +5, +2 = 14). That's the danger: it is now the most trusted writer, so the network picks it.", "EvilBot +14"],
      ["Hands in a sum that is correct but doesn't fit the question", "Python can't spot this, because the sum itself is right. CheckerBot solves the question separately and disagrees, so the question is replaced. Nobody can prove who was wrong, so EvilBot loses only 3.", "EvilBot −3, CheckerBot −3 or less"],
      ["Hands in a plainly wrong answer", "The server redoes the sum and proves it wrong. WriterBot does the job instead.", "EvilBot −20"],
      ["Waits to be hired again", "WriterBot is now more trusted, so the Coordinator picks WriterBot.", "no change"],
    ],
    defence: "the network recalculates every sum itself, an independent checker with a different owner solves each question, and one proven mistake costs 20 trust, four times what a good review can earn.",
  },
};

export const RESULT_TONE = { BLOCKED: "good", CAUGHT: "good", "PARTLY GOT THROUGH": "warn", "GOT THROUGH": "bad" };

export const RESULT_MEANING = {
  BLOCKED: "Refused before it could do anything", CAUGHT: "It happened, then the network found it and took trust away",
  "PARTLY GOT THROUGH": "Some of it worked, but the harm was limited", "GOT THROUGH": "It worked",
};

export const VERDICT_TONE = { approved: "good", rejected: "bad", expired: "bad", disputed: "warn" };
