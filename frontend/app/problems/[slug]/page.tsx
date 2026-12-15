import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { CopyButton } from "@/components/copy-button";
import { DifficultyLabel } from "@/components/labels";
import { SubmissionTable } from "@/components/submission-table";
import { WorkspaceLoader } from "@/components/workspace-loader";
import { formatLimit } from "@/lib/format";
import { ApiError, apiGet, getUser } from "@/lib/server-api";
import type { Page, ProblemDetail, SubmissionSummary } from "@/lib/types";

// Used by both the title and the page; cache() makes that one request.
const getProblem = cache(async (slug: string): Promise<ProblemDetail> => {
  try {
    return await apiGet(`/problems/${encodeURIComponent(slug)}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
});

export async function generateMetadata({
  params,
}: PageProps<"/problems/[slug]">): Promise<Metadata> {
  return { title: (await getProblem((await params).slug)).title };
}

export default async function ProblemPage({ params }: PageProps<"/problems/[slug]">) {
  const { slug } = await params;
  const [problem, user] = await Promise.all([getProblem(slug), getUser()]);
  const history = user
    ? await apiGet<Page<SubmissionSummary>>(`/submissions?problem=${slug}&limit=5`)
    : null;

  return (
    <div className="grid flex-1 lg:h-[calc(100dvh-3.5rem-1px)] lg:flex-none lg:grid-cols-2">
      <article className="min-w-0 px-4 py-6 sm:px-6 lg:overflow-y-auto">
        <h1 className="text-2xl font-semibold break-words">{problem.title}</h1>
        <p className="mt-1 flex flex-wrap gap-x-4 text-sm text-muted">
          <DifficultyLabel difficulty={problem.difficulty} />
          <span>Time limit {formatLimit(problem.time_limit_ms)}</span>
          <span>Memory limit {problem.memory_limit_mb} MB</span>
        </p>
        {/* react-markdown never renders raw HTML, so a statement can't run scripts. */}
        <div className="prose mt-5 break-words">
          <Markdown remarkPlugins={[remarkGfm]}>{problem.statement}</Markdown>
        </div>

        {problem.samples.map((sample, index) => (
          <section key={index} className="mt-6">
            <h2 className="font-semibold">Sample {index + 1}</h2>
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
              <h2 className="font-semibold">Your latest submissions</h2>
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
        className="h-[80dvh] min-w-0 border-t border-line bg-panel lg:h-auto lg:min-h-0 lg:border-t-0 lg:border-l"
      >
        {/* A new key per problem, so one problem's code never appears in another. */}
        <WorkspaceLoader key={slug} slug={slug} loggedIn={user !== null} />
      </section>
    </div>
  );
}
