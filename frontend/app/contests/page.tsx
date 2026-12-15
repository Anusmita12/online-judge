import type { Metadata } from "next";
import Link from "next/link";

import { Countdown } from "@/components/countdown";
import { LocalTime } from "@/components/local-time";
import { PAGE_SIZE, pageNumber, Pager } from "@/components/pager";
import { formatLength } from "@/lib/contest";
import { apiGet } from "@/lib/server-api";
import type { ContestSummary, Page } from "@/lib/types";

export const metadata: Metadata = { title: "Contests" };

export default async function ContestsPage({ searchParams }: PageProps<"/contests">) {
  const page = pageNumber((await searchParams).page);
  const { items, total, server_time } = await apiGet<
    Page<ContestSummary> & { server_time: string }
  >(`/contests?limit=${PAGE_SIZE}&offset=${(page - 1) * PAGE_SIZE}`);

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-semibold">Contests</h1>
      {items.length > 0 ? (
        <ul className="panel mt-5 divide-y divide-line">
          {items.map((contest) => (
            <li key={contest.id}>
              <Link
                href={`/contests/${contest.id}`}
                className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 px-4 py-3 hover:bg-page"
              >
                <span className="min-w-0 font-medium break-words">{contest.title}</span>
                <span className="text-sm">
                  <Countdown
                    starts_at={contest.starts_at}
                    ends_at={contest.ends_at}
                    serverTime={server_time}
                  />
                </span>
                <span className="w-full text-sm text-muted">
                  <LocalTime iso={contest.starts_at} />, {formatLength(contest)}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="panel mt-5 px-4 py-10 text-center text-muted">
          No contests have been announced yet.
        </p>
      )}
      <Pager path="/contests" page={page} total={total} />
    </div>
  );
}
