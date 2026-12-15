export type Phase = "upcoming" | "running" | "ended";

type Times = { starts_at: string; ends_at: string };

/** The same rule as the API: the start belongs to the contest, the end doesn't. */
export function phaseAt(contest: Times, nowMs: number): Phase {
  if (nowMs < Date.parse(contest.starts_at)) return "upcoming";
  return nowMs < Date.parse(contest.ends_at) ? "running" : "ended";
}

/** 93784 -> "1d 02:03:04". Rounded up, so it reaches zero at the moment itself. */
export function formatCountdown(ms: number): string {
  const total = Math.max(0, Math.ceil(ms / 1000));
  const days = Math.floor(total / 86_400);
  const parts = [Math.floor(total / 3600) % 24, Math.floor(total / 60) % 60, total % 60];
  const clock = parts.map((part) => String(part).padStart(2, "0")).join(":");
  return days > 0 ? `${days}d ${clock}` : clock;
}

export function formatLength(contest: Times): string {
  const minutes = Math.round(
    (Date.parse(contest.ends_at) - Date.parse(contest.starts_at)) / 60_000,
  );
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor(minutes / 60) % 24;
  const rest = minutes % 60;
  return (
    [days && `${days} d`, hours && `${hours} h`, rest && `${rest} min`]
      .filter(Boolean)
      .join(" ") || "under a minute"
  );
}

export function submissionProblemPath(submission: {
  contest_id: number | null;
  problem: { slug: string };
}): string {
  const path = `/problems/${submission.problem.slug}`;
  return submission.contest_id === null ? path : `/contests/${submission.contest_id}${path}`;
}

/** For <input type="datetime-local">, which shows local time and has no time zone. */
export function toLocalInput(iso: string): string {
  const date = new Date(iso);
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
}

/** The other way round: local time from the input to an exact moment. */
export function fromLocalInput(value: string): string {
  return new Date(value).toISOString();
}
