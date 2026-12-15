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
    <span className={`font-semibold ${TONES[tone]}`}>
      {label}
      {tone === "waiting" && <span className="animate-pulse">…</span>}
    </span>
  );
}

const DIFFICULTIES: Record<Difficulty, string> = {
  easy: "text-good",
  medium: "text-warn",
  hard: "text-bad",
};

export function DifficultyLabel({ difficulty }: { difficulty: Difficulty }) {
  return <span className={`capitalize ${DIFFICULTIES[difficulty]}`}>{difficulty}</span>;
}
