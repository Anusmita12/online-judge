import type { Metadata } from "next";
import Form from "next/form";
import Link from "next/link";

import { Balloon } from "@/components/balloon";
import { DifficultyLabel } from "@/components/labels";
import { PAGE_SIZE, pageNumber, Pager } from "@/components/pager";
import { acceptance, colorForSlug } from "@/lib/balloon";
import { apiGet, getUser } from "@/lib/server-api";
import type { Page, ProblemListItem } from "@/lib/types";

export const metadata: Metadata = { title: "Problems" };

const DIFFICULTIES = ["easy", "medium", "hard"];

export default async function ProblemsPage({ searchParams }: PageProps<"/problems">) {
  // Filters live in the address, so a filtered list can be bookmarked and shared.
  const query = await searchParams;
  const text = (name: string) => (typeof query[name] === "string" ? query[name].trim() : "");
  const page = pageNumber(query.page);
  const [user, tags] = await Promise.all([getUser(), apiGet<string[]>("/problems/tags/all")]);

  const filters: Record<string, string> = {};
  if (text("search")) filters.search = text("search").slice(0, 100);
  if (DIFFICULTIES.includes(text("difficulty"))) filters.difficulty = text("difficulty");
  if (tags.includes(text("tag"))) filters.tag = text("tag");
  if (user && ["true", "false"].includes(text("solved"))) filters.solved = text("solved");
  const filtered = Object.keys(filters).length > 0;

  const { items, total } = await apiGet<Page<ProblemListItem>>(
    `/problems?${new URLSearchParams({
      ...filters,
      limit: String(PAGE_SIZE),
      offset: String((page - 1) * PAGE_SIZE),
    })}`,
  );

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <h1 className="text-3xl">Problems</h1>
      {/* A new key when the address changes, so the boxes show the current filters. */}
      <Form
        key={new URLSearchParams(filters).toString()}
        action="/problems"
        className="mt-5 flex flex-wrap gap-2"
      >
        <input
          type="search"
          name="search"
          aria-label="Search by title"
          placeholder="Search by title"
          defaultValue={filters.search}
          maxLength={100}
          className="field min-w-44 flex-1"
        />
        <Select name="difficulty" label="Difficulty" value={filters.difficulty} any="Any difficulty">
          {DIFFICULTIES.map((difficulty) => [difficulty, capital(difficulty)])}
        </Select>
        <Select name="tag" label="Topic" value={filters.tag} any="Any topic">
          {tags.map((tag) => [tag, capital(tag)])}
        </Select>
        {user && (
          <Select name="solved" label="Progress" value={filters.solved} any="Solved or not">
            {[
              ["false", "Not solved"],
              ["true", "Solved"],
            ]}
          </Select>
        )}
        <button className="button">Search</button>
      </Form>

      {items.length > 0 ? (
        <table className="panel mt-6 w-full text-left">
          <thead className="text-sm text-muted">
            <tr className="border-b border-line [&>th]:py-2 [&>th]:pr-4 [&>th]:font-normal">
              <th className="w-10">
                <span className="sr-only">Progress</span>
              </th>
              <th>Problem</th>
              <th>Difficulty</th>
              <th className="hidden pr-0! text-right sm:table-cell">Accepted</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {items.map((problem) => (
              // "relative" and the link's ::after make the whole row clickable.
              <tr key={problem.slug} className="relative hover:bg-sunken [&>td]:py-3 [&>td]:pr-4">
                <td>
                  <Balloon color={colorForSlug(problem.slug)} progress={problem.progress} />
                </td>
                <td className="w-full">
                  <Link
                    href={`/problems/${problem.slug}`}
                    className="font-bold break-words after:absolute after:inset-0"
                  >
                    {problem.title}
                  </Link>
                  {problem.tags.length > 0 && (
                    <span className="block text-sm text-muted">{problem.tags.join(", ")}</span>
                  )}
                </td>
                <td className="text-sm">
                  <DifficultyLabel difficulty={problem.difficulty} />
                </td>
                <td
                  className="hidden pr-0! text-right text-sm tabular-nums sm:table-cell"
                  title={`${problem.accepted} of ${problem.submissions} submissions`}
                >
                  {acceptance(problem.accepted, problem.submissions)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="panel mt-6 py-10 text-center text-muted">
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

const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

type SelectProps = {
  name: string;
  label: string;
  value?: string;
  any: string;
  children: string[][];
};

function Select({ name, label, value, any, children }: SelectProps) {
  return (
    <select name={name} aria-label={label} defaultValue={value ?? ""} className="field w-auto">
      <option value="">{any}</option>
      {children.map(([key, text]) => (
        <option key={key} value={key}>
          {text}
        </option>
      ))}
    </select>
  );
}
