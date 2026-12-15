import type { Metadata } from "next";
import Form from "next/form";
import Link from "next/link";

import { DifficultyLabel } from "@/components/labels";
import { PAGE_SIZE, pageNumber, Pager } from "@/components/pager";
import { apiGet } from "@/lib/server-api";
import type { Page, ProblemSummary } from "@/lib/types";

export const metadata: Metadata = { title: "Problems" };

const DIFFICULTIES = ["easy", "medium", "hard"];

export default async function ProblemsPage({ searchParams }: PageProps<"/problems">) {
  // Filters live in the address, so a filtered list can be bookmarked and shared.
  const query = await searchParams;
  const page = pageNumber(query.page);
  const filters: Record<string, string> = {};
  if (typeof query.search === "string" && query.search.trim()) {
    filters.search = query.search.trim().slice(0, 100);
  }
  if (typeof query.difficulty === "string" && DIFFICULTIES.includes(query.difficulty)) {
    filters.difficulty = query.difficulty;
  }
  const filtered = Object.keys(filters).length > 0;

  const { items, total } = await apiGet<Page<ProblemSummary>>(
    `/problems?${new URLSearchParams({
      ...filters,
      limit: String(PAGE_SIZE),
      offset: String((page - 1) * PAGE_SIZE),
    })}`,
  );

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-semibold">Problems</h1>
      <Form action="/problems" className="mt-5 flex flex-wrap gap-2">
        <input
          // A new key when the address changes, so the box shows the current search.
          key={`search-${filters.search}`}
          type="search"
          name="search"
          aria-label="Search by title"
          placeholder="Search by title"
          defaultValue={filters.search}
          maxLength={100}
          className="field min-w-40 flex-1"
        />
        <select
          key={`difficulty-${filters.difficulty}`}
          name="difficulty"
          aria-label="Difficulty"
          defaultValue={filters.difficulty ?? ""}
          className="field w-auto"
        >
          <option value="">Any difficulty</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>
        <button className="button">Search</button>
      </Form>

      {items.length > 0 ? (
        <ul className="panel mt-5 divide-y divide-line">
          {items.map((problem) => (
            <li key={problem.slug}>
              <Link
                href={`/problems/${problem.slug}`}
                className="flex items-baseline justify-between gap-4 px-4 py-3 hover:bg-page"
              >
                <span className="min-w-0 font-medium break-words">{problem.title}</span>
                <span className="text-sm">
                  <DifficultyLabel difficulty={problem.difficulty} />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="panel mt-5 px-4 py-10 text-center text-muted">
          {filtered ? (
            <>
              No problems match.{" "}
              <Link href="/problems" className="text-accent underline">
                Show all
              </Link>
            </>
          ) : (
            "No problems have been published yet."
          )}
        </p>
      )}
      <Pager path="/problems" params={filters} page={page} total={total} />
    </div>
  );
}
