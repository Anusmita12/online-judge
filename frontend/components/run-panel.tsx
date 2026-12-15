"use client";

import { describe, formatRuntime } from "@/lib/format";
import type { RunResult } from "@/lib/types";
import { useRun } from "@/lib/use-run";

/** The result of pressing Run. Give it key={id}, so a new run starts fresh. */
export function RunPanel({ id }: { id: string }) {
  const { result, error } = useRun(id);
  if (error) {
    return (
      <p role="alert" className="text-bad">
        {error}
      </p>
    );
  }
  if (!result) {
    return (
      <p role="status" className="font-bold text-muted">
        Running<span className="animate-pulse">…</span>
      </p>
    );
  }
  if (result.failed) {
    return (
      <p role="alert" className="text-warn">
        Something went wrong on our side, not in your code. Press Run again.
      </p>
    );
  }
  if (result.compile_error) {
    return (
      <div role="status">
        <p className="font-bold text-bad">Compilation error</p>
        <pre className="code-block mt-2">{result.compile_error}</pre>
      </div>
    );
  }
  return (
    <div role="status" className="space-y-3">
      {result.cases.map((testCase, index) => (
        <Case key={index} testCase={testCase} number={index + 1} />
      ))}
    </div>
  );
}

function Case({ testCase, number }: { testCase: RunResult["cases"][number]; number: number }) {
  const { verdict, expected, output, input, error, runtime_ms } = testCase;
  const ownInput = expected === null;
  const good = verdict === "accepted";
  const label = !good ? describe("done", verdict).label : ownInput ? "Finished" : "Correct";
  const columns: [string, string][] = [["Input", input], ["Your output", output]];
  if (!ownInput) columns.push(["Expected", expected]);
  return (
    // Correct samples are closed: what needs attention is what went wrong.
    <details open={!good || ownInput}>
      <summary className="cursor-pointer">
        {ownInput ? "Your input: " : `Sample ${number}: `}
        <strong className={!good ? "text-bad" : ownInput ? "" : "text-good"}>{label}</strong>{" "}
        <span className="text-sm text-muted tabular-nums">{formatRuntime(runtime_ms)}</span>
      </summary>
      <div className={`mt-2 grid gap-3 ${ownInput ? "sm:grid-cols-2" : "sm:grid-cols-3"}`}>
        {columns.map(([name, text]) => (
          <div key={name} className="min-w-0">
            <p className="text-sm text-muted">{name}</p>
            <pre className="code-block max-h-40 overflow-y-auto">{text || "(empty)"}</pre>
          </div>
        ))}
      </div>
      {error && (
        <>
          <p className="mt-2 text-sm text-muted">Error output</p>
          <pre className="code-block max-h-40 overflow-y-auto">{error}</pre>
        </>
      )}
    </details>
  );
}
