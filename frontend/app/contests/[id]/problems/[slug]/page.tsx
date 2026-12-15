import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { Countdown } from "@/components/countdown";
import { ProblemView } from "@/components/problem-view";
import { phaseAt } from "@/lib/contest";
import { getContest } from "@/lib/get-contest";
import { getProblem } from "@/lib/get-problem";

type Props = PageProps<"/contests/[id]/problems/[slug]">;

async function load({ params }: Props) {
  const { id, slug } = await params;
  const contest = await getContest(id);
  // Not visible to this person yet: the contest page explains why, and lets them join.
  if (!contest.problems) redirect(`/contests/${contest.id}`);
  const path = `/contests/${contest.id}/problems/${encodeURIComponent(slug)}`;
  const problem = await getProblem(path);
  const label = contest.problems.find((p) => p.slug === problem.slug)?.label;
  return { contest, path, problem: { ...problem, title: `${label}. ${problem.title}` } };
}

export async function generateMetadata(props: Props): Promise<Metadata> {
  return { title: (await load(props)).problem.title };
}

export default async function ContestProblemPage(props: Props) {
  const { contest, path, problem } = await load(props);
  const phase = phaseAt(contest, Date.parse(contest.server_time));
  const closed =
    phase === "ended"
      ? "This contest is over"
      : phase === "upcoming"
        ? "Not started yet"
        : contest.joined
          ? undefined
          : "Join the contest to submit";
  return (
    <ProblemView
      problem={problem}
      path={path}
      closed={closed}
      header={
        <div className="mb-3 flex flex-wrap justify-between gap-x-4 text-sm">
          <Link href={`/contests/${contest.id}`} className="text-accent underline">
            {contest.title}
          </Link>
          <Countdown
            starts_at={contest.starts_at}
            ends_at={contest.ends_at}
            serverTime={contest.server_time}
          />
        </div>
      }
    />
  );
}
