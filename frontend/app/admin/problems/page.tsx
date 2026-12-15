import Form from "next/form";
import Link from "next/link";

import { PublishedLabel } from "@/components/admin/published-label";
import { PAGE_SIZE, pageNumber, Pager } from "@/components/pager";
import { getAdmin } from "@/lib/get-admin";
import type { AdminProblem, Page } from "@/lib/types";

export default async function AdminProblemsPage({ searchParams }: PageProps<"/admin/problems">) {
  const query = await searchParams;
  const page = pageNumber(query.page);
  const filters: Record<string, string> = {};
  if (typeof query.search === "string" && query.search.trim()) {
    filters.search = query.search.trim().slice(0, 100);
  }
  const { items, total } = await getAdmin<Page<AdminProblem>>(
    `/admin/problems?${new URLSearchParams({
      ...filters,
      limit: String(PAGE_SIZE),
      offset: String((page - 1) * PAGE_SIZE),
    })}`,
  );
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Problems</h1>
        <Link href="/admin/problems/new" className="button">
          New problem
        </Link>
      </div>
      <Form action="/admin/problems" className="mt-5 flex gap-2">
        <input
          key={filters.search}
          type="search"
          name="search"
          aria-label="Search by title"
          placeholder="Search by title"
          defaultValue={filters.search}
          maxLength={100}
          className="field"
        />
        <button className="button-quiet">Search</button>
      </Form>
      {items.length > 0 ? (
        <ul className="panel mt-5 divide-y divide-line">
          {items.map((problem) => (
            <li key={problem.id}>
              <Link
                href={`/admin/problems/${problem.id}`}
                className="flex items-baseline justify-between gap-4 px-4 py-3 hover:bg-page"
              >
                <span className="min-w-0 font-medium break-words">{problem.title}</span>
                <PublishedLabel published={problem.is_published} />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="panel mt-5 px-4 py-10 text-center text-muted">
          {filters.search ? "No problems match." : "No problems yet. Create the first one."}
        </p>
      )}
      <Pager path="/admin/problems" params={filters} page={page} total={total} />
    </>
  );
}
