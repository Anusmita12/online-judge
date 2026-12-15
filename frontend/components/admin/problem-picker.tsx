"use client";

import { useState } from "react";

import { send } from "@/lib/client-api";
import type { AdminContest, AdminProblem, Page } from "@/lib/types";

type Chosen = AdminContest["problems"];
type Props = { chosen: Chosen; onChange: (problems: Chosen) => void };

const MAX_PROBLEMS = 26; // one letter each

const relabel = (problems: Chosen) =>
  problems.map((problem, index) => ({ ...problem, label: String.fromCharCode(65 + index) }));

/** Search for problems, add them, and put them in order. */
export function ProblemPicker({ chosen, onChange }: Props) {
  const [search, setSearch] = useState("");
  const [found, setFound] = useState<AdminProblem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function find() {
    const query = new URLSearchParams({ limit: "10", ...(search.trim() && { search: search.trim() }) });
    const result = await send<Page<AdminProblem>>("GET", `/admin/problems?${query}`);
    setError(result.error);
    if (result.data) setFound(result.data.items);
  }

  function move(index: number, by: number) {
    const next = [...chosen];
    [next[index], next[index + by]] = [next[index + by], next[index]];
    onChange(relabel(next));
  }

  const available = found?.filter((p) => !chosen.some((c) => c.id === p.id));
  return (
    <div className="mt-3 grid gap-6 sm:grid-cols-2">
      <div>
        {chosen.length > 0 ? (
          <ol className="panel divide-y divide-line">
            {chosen.map((problem, index) => (
              <li key={problem.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                <span className="font-mono text-muted">{problem.label}</span>
                <span className="min-w-0 flex-1 font-medium break-words">{problem.title}</span>
                <button
                  onClick={() => move(index, -1)}
                  disabled={index === 0}
                  aria-label={`Move ${problem.title} up`}
                  className="px-1 disabled:opacity-30"
                >
                  ↑
                </button>
                <button
                  onClick={() => move(index, 1)}
                  disabled={index === chosen.length - 1}
                  aria-label={`Move ${problem.title} down`}
                  className="px-1 disabled:opacity-30"
                >
                  ↓
                </button>
                <button
                  onClick={() => onChange(relabel(chosen.filter((p) => p.id !== problem.id)))}
                  aria-label={`Remove ${problem.title}`}
                  className="text-bad underline"
                >
                  Remove
                </button>
              </li>
            ))}
          </ol>
        ) : (
          <p className="panel px-4 py-8 text-center text-sm text-muted">
            No problems chosen yet.
          </p>
        )}
      </div>
      <div>
        <div className="flex gap-2">
          <input
            type="search"
            aria-label="Find a problem"
            placeholder="Find a problem"
            value={search}
            maxLength={100}
            onChange={(event) => setSearch(event.target.value)}
            onKeyDown={(event) => event.key === "Enter" && void find()}
            className="field"
          />
          <button onClick={find} className="button-quiet">
            Find
          </button>
        </div>
        {error && (
          <p role="alert" className="mt-2 text-sm text-bad">
            {error}
          </p>
        )}
        {available && (
          <ul className="mt-2 divide-y divide-line text-sm">
            {available.map((problem) => (
              <li key={problem.id} className="flex items-baseline justify-between gap-3 py-2">
                <span className="min-w-0 break-words">{problem.title}</span>
                <button
                  onClick={() =>
                    onChange(relabel([...chosen, { id: problem.id, title: problem.title, label: "" }]))
                  }
                  disabled={chosen.length >= MAX_PROBLEMS}
                  aria-label={`Add ${problem.title}`}
                  className="text-accent underline disabled:opacity-50"
                >
                  Add
                </button>
              </li>
            ))}
            {available.length === 0 && <li className="py-2 text-muted">Nothing to add.</li>}
          </ul>
        )}
      </div>
    </div>
  );
}
