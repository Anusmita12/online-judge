import Link from "next/link";

import { ProblemForm } from "@/components/admin/problem-form";
import { PublishedLabel } from "@/components/admin/published-label";
import { TestCases } from "@/components/admin/test-cases";
import { getAdmin } from "@/lib/get-admin";
import type { AdminProblem, TestCaseSummary } from "@/lib/types";

export default async function EditProblemPage({ params }: PageProps<"/admin/problems/[id]">) {
  const path = `/admin/problems/${encodeURIComponent((await params).id)}`;
  const problem = await getAdmin<AdminProblem>(path);
  const tests = await getAdmin<TestCaseSummary[]>(`${path}/test-cases`);
  return (
    <>
      <div className="mb-5 flex flex-wrap items-baseline gap-x-4">
        <h1 className="min-w-0 text-2xl font-semibold break-words">{problem.title}</h1>
        <PublishedLabel published={problem.is_published} />
        {problem.is_published && (
          <Link href={`/problems/${problem.slug}`} className="text-sm text-accent underline">
            View page
          </Link>
        )}
      </div>
      <ProblemForm key={problem.id} problem={problem} />
      <TestCases problemId={problem.id} tests={tests} />
    </>
  );
}
