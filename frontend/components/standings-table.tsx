"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { colorForPosition } from "@/lib/balloon";
import type { Standings } from "@/lib/types";

import { Balloon } from "./balloon";

const REFRESH_MS = 5000;

type Props = {
  contestId: number;
  initial: Standings;
  /** The contest has started, so results can change until they are final. */
  started: boolean;
  username?: string;
};

export function StandingsTable({ contestId, initial, started, username }: Props) {
  const [standings, setStandings] = useState(initial);
  const [lost, setLost] = useState(false);
  const live = started && !standings.is_final;

  useEffect(() => {
    if (!live) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      // A tab nobody is looking at doesn't need fresh results.
      if (!document.hidden) {
        try {
          const response = await fetch(`/api/contests/${contestId}/standings`);
          if (!response.ok) throw new Error(String(response.status));
          const latest: Standings = await response.json();
          if (stopped) return;
          setStandings(latest);
          setLost(false);
        } catch {
          if (stopped) return;
          setLost(true);
        }
      }
      timer = setTimeout(refresh, REFRESH_MS);
    }
    timer = setTimeout(refresh, REFRESH_MS);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [contestId, live]);

  return (
    <section className="mt-8">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="text-xl font-extrabold">Standings</h2>
        <span className={`text-sm ${lost ? "text-warn" : "text-muted"}`}>
          {lost
            ? "Can't reach the server. Still trying…"
            : live
              ? "Updates every few seconds"
              : started && "Final"}
        </span>
      </div>
      {standings.rows.length === 0 ? (
        <p className="panel mt-3 px-4 py-8 text-center text-muted">Nobody has joined yet.</p>
      ) : (
        <div className="panel mt-3 overflow-x-auto">
          <table className="w-full text-sm whitespace-nowrap tabular-nums">
            <thead className="text-muted">
              <tr className="border-b border-line [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium">
                <th className="text-right">Rank</th>
                <th className="w-full text-left">Name</th>
                <th className="text-right">Solved</th>
                <th className="text-right">Penalty</th>
                {standings.labels.map((label) => (
                  <th key={label} className="min-w-14 text-center">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {standings.rows.map((row) => (
                <tr
                  key={row.username}
                  className={`[&>td]:px-3 [&>td]:py-2 ${row.username === username ? "bg-sunken font-bold" : ""}`}
                >
                  <td className="text-right">{row.rank}</td>
                  <td>
                    <Link href={`/users/${row.username}`} className="hover:underline">
                      {row.username}
                    </Link>
                    {row.username === username && <span className="text-muted"> (you)</span>}
                  </td>
                  <td className="text-right">{row.solved}</td>
                  <td className="text-right">{row.penalty}</td>
                  {row.cells.map((cell, index) => (
                    <td key={standings.labels[index]} className="text-center font-normal">
                      <Cell cell={cell} color={colorForPosition(index)} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="mt-2 text-sm text-muted">
        More problems solved ranks higher, then lower penalty. Penalty is the minute you solved
        each problem, plus 20 for every wrong try before it.
      </p>
    </section>
  );
}

/** Solved: the minute, with wrong tries below. Not solved: the number of wrong tries. */
function Cell({
  cell,
  color,
}: {
  cell: Standings["rows"][number]["cells"][number];
  color: string;
}) {
  if (!cell) return <span className="text-muted">–</span>;
  const { solved_minute, wrong_tries, pending } = cell;
  const tries = `${wrong_tries} wrong ${wrong_tries === 1 ? "try" : "tries"}`;
  if (solved_minute !== null) {
    return (
      <span
        className="inline-flex items-center gap-1.5"
        title={`Solved at minute ${solved_minute}, ${tries}`}
      >
        <Balloon color={color} progress="solved" label="Solved" />
        <span className="text-left leading-tight">
          <span className="block font-bold">{solved_minute}′</span>
          {wrong_tries > 0 && <span className="block text-xs text-muted">+{wrong_tries}</span>}
        </span>
      </span>
    );
  }
  if (pending > 0) return <span className="animate-pulse text-muted">judging</span>;
  if (wrong_tries > 0) {
    return (
      <span className="text-bad" title={tries}>
        −{wrong_tries}
      </span>
    );
  }
  return <span className="text-muted">–</span>;
}
