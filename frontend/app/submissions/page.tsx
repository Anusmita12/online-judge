import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { PAGE_SIZE, pageNumber, Pager } from "@/components/pager";
import { SubmissionTable } from "@/components/submission-table";
import { apiGet, getUser } from "@/lib/server-api";
import type { Page, SubmissionSummary } from "@/lib/types";

export const metadata: Metadata = { title: "My submissions" };

export default async function SubmissionsPage({ searchParams }: PageProps<"/submissions">) {
  if (!(await getUser())) redirect("/login?next=/submissions");
  const page = pageNumber((await searchParams).page);
  const { items, total } = await apiGet<Page<SubmissionSummary>>(
    `/submissions?limit=${PAGE_SIZE}&offset=${(page - 1) * PAGE_SIZE}`,
  );
  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-semibold">My submissions</h1>
      {items.length > 0 ? (
        <div className="panel mt-5">
          <SubmissionTable items={items} />
        </div>
      ) : (
        <p className="panel mt-5 px-4 py-10 text-center text-muted">
          Nothing here yet.{" "}
          <Link href="/problems" className="text-accent underline">
            Pick a problem to solve
          </Link>
        </p>
      )}
      <Pager path="/submissions" page={page} total={total} />
    </div>
  );
}
