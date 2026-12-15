import Link from "next/link";

import { submissionProblemPath } from "@/lib/contest";
import { formatMemory, formatRuntime, LANGUAGE_NAMES } from "@/lib/format";
import type { SubmissionSummary } from "@/lib/types";

import { VerdictLabel } from "./labels";
import { LocalTime } from "./local-time";

type Props = { items: SubmissionSummary[]; showProblem?: boolean };

export function SubmissionTable({ items, showProblem = true }: Props) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm whitespace-nowrap">
        <thead className="text-muted">
          <tr className="border-b border-line [&>th]:px-4 [&>th]:py-2 [&>th]:font-medium">
            <th>Verdict</th>
            {showProblem && <th>Problem</th>}
            <th>Language</th>
            <th className="text-right">Time</th>
            <th className="text-right">Memory</th>
            <th>Submitted</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {items.map((s) => (
            <tr key={s.id} className="[&>td]:px-4 [&>td]:py-2.5">
              <td>
                <Link href={`/submissions/${s.id}`} className="underline-offset-2 hover:underline">
                  <VerdictLabel status={s.status} verdict={s.verdict} />
                </Link>
              </td>
              {showProblem && (
                <td>
                  <Link href={submissionProblemPath(s)} className="hover:underline">
                    {s.problem.title}
                  </Link>
                </td>
              )}
              <td>{LANGUAGE_NAMES[s.language]}</td>
              <td className="text-right tabular-nums">{formatRuntime(s.runtime_ms)}</td>
              <td className="text-right tabular-nums">{formatMemory(s.memory_kb)}</td>
              <td className="text-muted">
                <LocalTime iso={s.created_at} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
