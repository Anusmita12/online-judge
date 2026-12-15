import { describe, type Tone } from "@/lib/format";
import type { Difficulty, Status, Verdict } from "@/lib/types";

const TONES: Record<Tone, string> = {
  waiting: "text-muted",
  good: "text-good",
  bad: "text-bad",
  neutral: "text-warn",
};

export function VerdictLabel({ status, verdict }: { status: Status; verdict: Verdict | null }) {
  const { label, tone } = describe(status, verdict);
  return (
    <span className={`font-bold ${TONES[tone]}`}>
      {label}
      {tone === "waiting" && <span className="animate-pulse">…</span>}
    </span>
  );
}

/** No colour here on purpose: on this site colour means a balloon or a verdict. */
export function DifficultyLabel({ difficulty }: { difficulty: Difficulty }) {
  return <span className="capitalize">{difficulty}</span>;
}
