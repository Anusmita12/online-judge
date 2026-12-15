import Link from "next/link";

import { PublishedLabel } from "@/components/admin/published-label";
import { LocalTime } from "@/components/local-time";
import { PAGE_SIZE, pageNumber, Pager } from "@/components/pager";
import { getAdmin } from "@/lib/get-admin";
import type { AdminContest, Page } from "@/lib/types";

export default async function AdminContestsPage({ searchParams }: PageProps<"/admin/contests">) {
  const page = pageNumber((await searchParams).page);
  const { items, total } = await getAdmin<Page<AdminContest>>(
    `/admin/contests?limit=${PAGE_SIZE}&offset=${(page - 1) * PAGE_SIZE}`,
  );
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Contests</h1>
        <Link href="/admin/contests/new" className="button">
          New contest
        </Link>
      </div>
      {items.length > 0 ? (
        <ul className="panel mt-5 divide-y divide-line">
          {items.map((contest) => (
            <li key={contest.id}>
              <Link
                href={`/admin/contests/${contest.id}`}
                className="flex flex-wrap items-baseline gap-x-4 gap-y-1 px-4 py-3 hover:bg-page"
              >
                <span className="min-w-0 flex-1 font-medium break-words">{contest.title}</span>
                <span className="text-sm text-muted">
                  <LocalTime iso={contest.starts_at} />
                </span>
                <PublishedLabel published={contest.is_published} />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="panel mt-5 px-4 py-10 text-center text-muted">
          No contests yet. Create the first one.
        </p>
      )}
      <Pager path="/admin/contests" page={page} total={total} />
    </>
  );
}
