import type { Metadata } from "next";
import Link from "next/link";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { Countdown } from "@/components/countdown";
import { JoinButton } from "@/components/join-button";
import { DifficultyLabel } from "@/components/labels";
import { LocalTime } from "@/components/local-time";
import { StandingsTable } from "@/components/standings-table";
import { formatLength, phaseAt } from "@/lib/contest";
import { getContest } from "@/lib/get-contest";
import { apiGet, getUser } from "@/lib/server-api";
import type { Standings } from "@/lib/types";

type Props = PageProps<"/contests/[id]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: (await getContest((await params).id)).title };
}

export default async function ContestPage({ params }: Props) {
  const { id } = await params;
  const contest = await getContest(id); // first: it decides between the page and a 404
  const [user, standings] = await Promise.all([
    getUser(),
    apiGet<Standings>(`/contests/${id}/standings`),
  ]);
  const phase = phaseAt(contest, Date.parse(contest.server_time));

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold break-words">{contest.title}</h1>
          <p className="mt-1 text-sm text-muted">
            <LocalTime iso={contest.starts_at} />, {formatLength(contest)}.{" "}
            {contest.participants} joined.
          </p>
        </div>
        <p className="text-lg">
          <Countdown
            starts_at={contest.starts_at}
            ends_at={contest.ends_at}
            serverTime={contest.server_time}
          />
        </p>
      </div>
      {contest.description && (
        <div className="prose mt-5 break-words">
          <Markdown remarkPlugins={[remarkGfm]}>{contest.description}</Markdown>
        </div>
      )}

      {phase !== "ended" && !contest.joined && (
        <div className="mt-6">
          {user ? (
            <JoinButton contestId={contest.id} />
          ) : (
            <Link href={`/login?next=/contests/${contest.id}`} className="button">
              Log in to join
            </Link>
          )}
        </div>
      )}

      <section className="mt-8">
        <h2 className="text-lg font-semibold">Problems</h2>
        {contest.problems ? (
          <ul className="panel mt-3 divide-y divide-line">
            {contest.problems.map((problem) => (
              <li key={problem.slug}>
                <Link
                  href={`/contests/${contest.id}/problems/${problem.slug}`}
                  className="flex items-baseline gap-4 px-4 py-3 hover:bg-page"
                >
                  <span className="font-mono text-muted">{problem.label}</span>
                  <span className="min-w-0 flex-1 font-medium break-words">{problem.title}</span>
                  <span className="text-sm">
                    <DifficultyLabel difficulty={problem.difficulty} />
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="panel mt-3 px-4 py-8 text-center text-muted">
            {phase === "running"
              ? "Join to see the problems."
              : contest.joined
                ? "You're in. The problems will appear here when the contest starts."
                : "The problems appear when the contest starts, for everyone who joined."}
          </p>
        )}
      </section>

      <StandingsTable
        // A new key when the phase changes, so it starts from fresh results.
        key={`${phase}-${contest.joined}`}
        contestId={contest.id}
        initial={standings}
        started={phase !== "upcoming"}
        username={user?.username}
      />
    </div>
  );
}
