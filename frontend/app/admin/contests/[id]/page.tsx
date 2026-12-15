import Link from "next/link";

import { ContestFormLoader } from "@/components/admin/contest-form-loader";
import { PublishedLabel } from "@/components/admin/published-label";
import { getAdmin } from "@/lib/get-admin";
import type { AdminContest } from "@/lib/types";

export default async function EditContestPage({ params }: PageProps<"/admin/contests/[id]">) {
  const contest = await getAdmin<AdminContest>(
    `/admin/contests/${encodeURIComponent((await params).id)}`,
  );
  return (
    <>
      <div className="mb-5 flex flex-wrap items-baseline gap-x-4">
        <h1 className="min-w-0 text-2xl font-semibold break-words">{contest.title}</h1>
        <PublishedLabel published={contest.is_published} />
        <Link href={`/contests/${contest.id}`} className="text-sm text-accent underline">
          View page
        </Link>
      </div>
      <ContestFormLoader key={contest.id} contest={contest} />
    </>
  );
}
