"use client";

import { useEffect, useState } from "react";

import { pollDelayMs } from "./format";
import type { SubmissionDetail } from "./types";

/** Follows a submission until it has a verdict, by asking the API again and again. */
export function useSubmission(initial: SubmissionDetail, onDone?: () => void) {
  const [submission, setSubmission] = useState(initial);
  const [lost, setLost] = useState(false); // can't reach the server at the moment
  const { id } = initial;
  const done = submission.status === "done";

  useEffect(() => {
    if (done) return;
    let attempt = 0;
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;

    async function ask() {
      try {
        const response = await fetch(`/api/submissions/${id}`);
        if (!response.ok) throw new Error(String(response.status));
        const latest: SubmissionDetail = await response.json();
        if (stopped) return;
        setLost(false);
        setSubmission(latest);
        if (latest.status === "done") {
          onDone?.();
          return;
        }
      } catch {
        if (stopped) return;
        setLost(true); // keep trying: judging goes on without us
      }
      // Wait for each answer before asking again, so slow answers can't pile up.
      timer = setTimeout(ask, pollDelayMs(attempt++));
    }

    timer = setTimeout(ask, pollDelayMs(attempt++));
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id, done, onDone]);

  return { submission, lost };
}
