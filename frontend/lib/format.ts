import type { Language, Status, Verdict } from "./types";

export const LANGUAGE_NAMES: Record<Language, string> = {
  python: "Python",
  cpp: "C++",
  java: "Java",
};

const VERDICT_NAMES: Record<Verdict, string> = {
  accepted: "Accepted",
  wrong_answer: "Wrong answer",
  runtime_error: "Runtime error",
  time_limit_exceeded: "Time limit exceeded",
  memory_limit_exceeded: "Memory limit exceeded",
  compilation_error: "Compilation error",
  internal_error: "Judge error",
};

export type Tone = "waiting" | "good" | "bad" | "neutral";

export function describe(status: Status, verdict: Verdict | null): { label: string; tone: Tone } {
  if (status !== "done" || verdict === null) {
    return { label: status === "running" ? "Judging" : "In queue", tone: "waiting" };
  }
  // Our own failure isn't shown in red: the user's code did nothing wrong.
  const tone = verdict === "accepted" ? "good" : verdict === "internal_error" ? "neutral" : "bad";
  return { label: VERDICT_NAMES[verdict], tone };
}

export function formatMemory(kb: number | null): string {
  return kb === null ? "–" : `${(kb / 1024).toFixed(1)} MB`;
}

export function formatRuntime(ms: number | null): string {
  return ms === null ? "–" : `${ms} ms`;
}

export function formatLimit(ms: number): string {
  return `${ms / 1000} s`;
}

/** Wait before asking again for a verdict: quick at first, then slower if the queue is long. */
export function pollDelayMs(attempt: number): number {
  return attempt < 20 ? 700 : 3000;
}
