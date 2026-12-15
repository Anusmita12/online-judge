import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { CopyButton } from "@/components/copy-button";
import { LocalTime } from "@/components/local-time";
import { ResultPanel } from "@/components/result-panel";
import { colorForSlug } from "@/lib/balloon";
import { submissionProblemPath } from "@/lib/contest";
import { LANGUAGE_NAMES } from "@/lib/format";
import { ApiError, apiGet, getUser } from "@/lib/server-api";
import type { SubmissionDetail } from "@/lib/types";

export const metadata: Metadata = { title: "Submission" };

async function getSubmission(id: string): Promise<SubmissionDetail> {
  if (!/^\d+$/.test(id)) notFound();
  try {
    return await apiGet(`/submissions/${id}`);
  } catch (error) {
    if (error instanceof ApiError && [404, 422].includes(error.status)) notFound();
    throw error;
  }
}

export default async function SubmissionPage({ params }: PageProps<"/submissions/[id]">) {
  const { id } = await params;
  if (!(await getUser())) redirect(`/login?next=${encodeURIComponent(`/submissions/${id}`)}`);
  const submission = await getSubmission(id);
  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-6">
      <h1 className="text-3xl">
        <Link href={submissionProblemPath(submission)} className="hover:underline">
          {submission.problem.title}
        </Link>
      </h1>
      <p className="mt-1 text-sm text-muted">
        Submission {submission.id} in {LANGUAGE_NAMES[submission.language]},{" "}
        <LocalTime iso={submission.created_at} />
      </p>
      <div className="panel mt-5 py-4">
        <ResultPanel
          key={submission.id}
          initial={submission}
          color={colorForSlug(submission.problem.slug)}
        />
      </div>
      <div className="mt-6 flex items-baseline justify-between text-sm">
        <h2 className="text-base font-bold">Code</h2>
        <CopyButton text={submission.code} label="code" />
      </div>
      <pre className="code-block mt-2">{submission.code}</pre>
    </div>
  );
}
