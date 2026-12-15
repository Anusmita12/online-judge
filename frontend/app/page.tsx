import Link from "next/link";

import { Balloon } from "@/components/balloon";
import { BalloonBunch } from "@/components/balloon-bunch";
import { Countdown } from "@/components/countdown";
import { DifficultyLabel } from "@/components/labels";
import { colorForSlug } from "@/lib/balloon";
import { phaseAt } from "@/lib/contest";
import { apiGet, getUser } from "@/lib/server-api";
import type { ContestSummary, Page, ProblemListItem } from "@/lib/types";

const MOST_BALLOONS = 40;

export default async function Home() {
  const [user, problems, contests] = await Promise.all([
    getUser(),
    apiGet<Page<ProblemListItem>>("/problems?limit=100"),
    apiGet<Page<ContestSummary> & { server_time: string }>("/contests?limit=20"),
  ]);
  const now = Date.parse(contests.server_time);
  // The list is latest start first, so the last one that isn't over is the nearest.
  const nextContest = contests.items.findLast((contest) => phaseAt(contest, now) !== "ended");
  const solved = problems.items.filter((problem) => problem.progress === "solved").length;
  const unfinished = problems.items.filter((problem) => problem.progress === "tried").slice(0, 4);
  // Visitors see every balloon in colour; members see the ones they have earned.
  const balloons = problems.items
    .slice(0, MOST_BALLOONS)
    .map((problem) => (user ? problem : { ...problem, progress: "solved" as const }));

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-10 sm:px-6 lg:py-14">
      <div className="grid items-center gap-x-12 gap-y-8 lg:grid-cols-[1.1fr_1fr]">
        <div>
          <h1 className="text-4xl leading-[1.05] sm:text-6xl">Solve a problem, get a balloon.</h1>
          <p className="mt-5 max-w-[34rem] text-lg leading-relaxed">
            That&apos;s the tradition at university programming contests, and it works here too.
            Write Python, C++ or Java in your browser, and your code is run against hidden tests
            within seconds.
          </p>
          {user && problems.total > 0 && (
            <p className="mt-4 text-lg">
              You have{" "}
              <strong>
                {solved} of {problems.items.length}
              </strong>{" "}
              balloons.
            </p>
          )}
          <div className="mt-7 flex flex-wrap gap-3">
            <Link href="/problems" className="button">
              Browse problems
            </Link>
            {!user && (
              <Link href="/signup" className="button-quiet">
                Create an account
              </Link>
            )}
          </div>
        </div>
        <BalloonBunch problems={balloons} />
      </div>

      {(nextContest || unfinished.length > 0) && (
        <div className="mt-14 grid gap-x-12 gap-y-10 lg:grid-cols-2">
          {nextContest && (
            <section>
              <h2 className="text-xl font-extrabold">
                {phaseAt(nextContest, now) === "running" ? "Contest on now" : "Next contest"}
              </h2>
              <Link
                href={`/contests/${nextContest.id}`}
                className="panel mt-3 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-4 hover:bg-sunken"
              >
                <span className="text-lg font-bold">{nextContest.title}</span>
                <Countdown
                  starts_at={nextContest.starts_at}
                  ends_at={nextContest.ends_at}
                  serverTime={contests.server_time}
                />
              </Link>
            </section>
          )}
          {unfinished.length > 0 && (
            <section>
              <h2 className="text-xl font-extrabold">Pick up where you left off</h2>
              <ul className="panel mt-3 divide-y divide-line">
                {unfinished.map((problem) => (
                  <li key={problem.slug}>
                    <Link
                      href={`/problems/${problem.slug}`}
                      className="flex items-center gap-3 py-3 hover:bg-sunken"
                    >
                      <Balloon color={colorForSlug(problem.slug)} progress="tried" />
                      <span className="flex-1 font-bold">{problem.title}</span>
                      <span className="text-sm">
                        <DifficultyLabel difficulty={problem.difficulty} />
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
