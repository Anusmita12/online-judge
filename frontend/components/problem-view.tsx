import Link from "next/link";
import type { ReactNode } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { colorForSlug } from "@/lib/balloon";
import { formatLimit } from "@/lib/format";
import { apiGet, getUser } from "@/lib/server-api";
import type { Page, ProblemDetail, SubmissionSummary } from "@/lib/types";

import { CopyButton } from "./copy-button";
import { DifficultyLabel } from "./labels";
import { SubmissionTable } from "./submission-table";
import { WorkspaceLoader } from "./workspace-loader";

type Props = {
  problem: ProblemDetail;
  /** This page's address: /problems/... or /contests/.../problems/... */
  path: string;
  /** Shown above the title, e.g. a link back to the contest. */
  header?: ReactNode;
  closed?: string;
  /** Its balloon. Contests colour problems by position instead. */
  color?: string;
};

/** Statement on one side, editor on the other. Used for practice and for contests. */
export async function ProblemView({ problem, path, header, closed, color }: Props) {
  const balloon = color ?? colorForSlug(problem.slug);
  const user = await getUser();
  const history = user
    ? await apiGet<Page<SubmissionSummary>>(`/submissions?problem=${problem.slug}&limit=5`)
    : null;

  return (
    <div className="grid flex-1 lg:h-[calc(100dvh-3.5rem-2px)] lg:flex-none lg:grid-cols-2">
      <article className="min-w-0 px-4 py-6 sm:px-6 lg:overflow-y-auto">
        {header}
        <h1 className="text-3xl break-words">{problem.title}</h1>
        <p className="mt-1 flex flex-wrap gap-x-4 text-sm text-muted">
          <DifficultyLabel difficulty={problem.difficulty} />
          <span>Time limit {formatLimit(problem.time_limit_ms)}</span>
          <span>Memory limit {problem.memory_limit_mb} MB</span>
        </p>
        {/* react-markdown never renders raw HTML, so a statement can't run scripts. */}
        <div className="prose mt-5 break-words">
          <Markdown remarkPlugins={[remarkGfm]}>{problem.statement}</Markdown>
        </div>

        {problem.tags.length > 0 && (
          // Closed at first, because the topic can give away the idea.
          <details className="mt-5 text-sm">
            <summary className="cursor-pointer text-muted">Show topics</summary>
            <p className="mt-1">
              {problem.tags.map((tag, index) => (
                <span key={tag}>
                  {index > 0 && ", "}
                  <Link
                    href={`/problems?tag=${encodeURIComponent(tag)}`}
                    className="text-accent underline"
                  >
                    {tag}
                  </Link>
                </span>
              ))}
            </p>
          </details>
        )}

        {problem.samples.map((sample, index) => (
          <section key={index} className="mt-6">
            <h2 className="font-bold">Sample {index + 1}</h2>
            <div className="mt-2 grid gap-3 sm:grid-cols-2">
              {(
                [
                  ["Input", sample.input],
                  ["Output", sample.expected_output],
                ] as const
              ).map(([name, text]) => (
                <div key={name} className="min-w-0">
                  <div className="mb-1 flex justify-between text-sm">
                    <span className="text-muted">{name}</span>
                    <CopyButton text={text} label={`sample ${index + 1} ${name.toLowerCase()}`} />
                  </div>
                  <pre className="code-block max-h-72 overflow-y-auto">{text || "(empty)"}</pre>
                </div>
              ))}
            </div>
          </section>
        ))}

        {history && history.items.length > 0 && (
          <section className="mt-8">
            <div className="flex items-baseline justify-between">
              <h2 className="font-bold">Your latest submissions</h2>
              <Link href="/submissions" className="text-sm text-accent underline">
                See all
              </Link>
            </div>
            <div className="panel mt-2">
              <SubmissionTable items={history.items} showProblem={false} />
            </div>
          </section>
        )}
      </article>
      <section
        aria-label="Your solution"
        className="h-[80dvh] min-w-0 border-t-2 border-ink lg:h-auto lg:min-h-0 lg:border-t-0 lg:border-l lg:border-line"
      >
        {/* A new key per problem, so one problem's code never appears in another. */}
        <WorkspaceLoader
          key={problem.slug}
          slug={problem.slug}
          loggedIn={user !== null}
          path={path}
          closed={closed}
          color={balloon}
          hasSamples={problem.samples.length > 0}
        />
      </section>
    </div>
  );
}
