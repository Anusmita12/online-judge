"use client";

import { formatMemory, formatRuntime } from "@/lib/format";
import type { SubmissionDetail } from "@/lib/types";
import { useSubmission } from "@/lib/use-submission";

import { VerdictLabel } from "./labels";

const HINTS: Partial<Record<NonNullable<SubmissionDetail["verdict"]>, string>> = {
  wrong_answer: "The program ran, but its output didn't match.",
  time_limit_exceeded: "The program was stopped because it ran for too long.",
  memory_limit_exceeded: "The program needed more memory than this problem allows.",
  internal_error: "Something went wrong on our side, not in your code. Please submit again.",
};

/** The live verdict. Give it key={submission.id}, so a new submission starts fresh. */
export function ResultPanel({
  initial,
  onDone,
}: {
  initial: SubmissionDetail;
  onDone?: () => void;
}) {
  const { submission, lost } = useSubmission(initial, onDone);
  const { status, verdict, failed_test, message, runtime_ms, memory_kb } = submission;
  return (
    <div>
      {/* Screen readers announce changes inside a status region. */}
      <div role="status" className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
        <span className="text-lg">
          <VerdictLabel status={status} verdict={verdict} />
        </span>
        {failed_test !== null && (
          <span className="text-sm text-muted">Failed on test {failed_test}</span>
        )}
        {runtime_ms !== null && (
          <span className="text-sm text-muted tabular-nums">
            {formatRuntime(runtime_ms)}, {formatMemory(memory_kb)}
          </span>
        )}
      </div>
      {lost && (
        <p className="mt-2 text-sm text-warn">Can&apos;t reach the server. Still trying…</p>
      )}
      {verdict && HINTS[verdict] && <p className="mt-1 text-sm text-muted">{HINTS[verdict]}</p>}
      {message && <pre className="code-block mt-3 max-h-60 overflow-y-auto">{message}</pre>}
    </div>
  );
}
