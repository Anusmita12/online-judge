"use client";

import { useEffect, useState } from "react";

import type { RunResult } from "./types";

const EVERY_MS = 500;
const GIVE_UP_MS = 90_000;

type State = { result: RunResult | null; error: string | null };

/** Waits for a trial run to finish. Unlike a submission, a run can get lost (nothing stores
 * it for long), so this gives up after a while. */
export function useRun(id: string): State {
  const [state, setState] = useState<State>({ result: null, error: null });
  useEffect(() => {
    const started = performance.now();
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function ask() {
      try {
        const response = await fetch(`/api/runs/${id}`);
        if (stopped) return;
        if (response.status === 404) {
          setState({ result: null, error: "This run has expired. Press Run again." });
          return;
        }
        const body = response.ok ? await response.json() : null;
        if (stopped) return;
        if (body?.result) {
          setState({ result: body.result, error: null });
          return;
        }
      } catch {
        // Offline for a moment: keep asking until the time is up.
        if (stopped) return;
      }
      if (performance.now() - started > GIVE_UP_MS) {
        setState({ result: null, error: "No answer from the judge. Press Run again." });
        return;
      }
      timer = setTimeout(ask, EVERY_MS);
    }
    timer = setTimeout(ask, EVERY_MS);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id]);
  return state;
}
