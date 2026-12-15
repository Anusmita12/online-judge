"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { send } from "@/lib/client-api";
import { fromLocalInput, toLocalInput } from "@/lib/contest";
import type { AdminContest } from "@/lib/types";

import { ConfirmButton } from "./confirm-button";
import { Notice } from "./notice";
import { ProblemPicker } from "./problem-picker";

/** Creates a contest, or edits the one given. Browser only (see contest-form-loader.tsx),
 * because the dates are shown in the admin's own time zone. */
export default function ContestForm({ contest }: { contest?: AdminContest }) {
  const router = useRouter();
  const [problems, setProblems] = useState(contest?.problems ?? []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const url = `/admin/contests/${contest?.id}`;

  function finish(result: { error: string | null }, message: string): boolean {
    setBusy(false);
    setError(result.error);
    setSuccess(result.error === null ? message : null);
    return result.error === null;
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const starts = String(form.get("starts_at"));
    const ends = String(form.get("ends_at"));
    // The input has no seconds. If a time wasn't edited, send back the exact original.
    const exact = (value: string, original?: string) =>
      original && toLocalInput(original) === value ? original : fromLocalInput(value);
    const body = {
      title: form.get("title"),
      description: form.get("description"),
      starts_at: exact(starts, contest?.starts_at),
      ends_at: exact(ends, contest?.ends_at),
    };
    setBusy(true);
    if (contest) {
      if (finish(await send("PATCH", url, body), "Saved")) router.refresh();
      return;
    }
    const result = await send<AdminContest>("POST", "/admin/contests", body);
    if (finish(result, "Created") && result.data) {
      router.push(`/admin/contests/${result.data.id}`);
    }
  }

  async function saveProblems() {
    setBusy(true);
    const problem_ids = problems.map((problem) => problem.id);
    if (finish(await send("PUT", `${url}/problems`, { problem_ids }), "Problems saved")) {
      router.refresh();
    }
  }

  async function setPublished(is_published: boolean) {
    setBusy(true);
    const result = await send("PATCH", url, { is_published });
    if (finish(result, is_published ? "Published" : "Unpublished")) router.refresh();
  }

  async function remove() {
    setBusy(true);
    if (finish(await send("DELETE", url), "Deleted")) {
      router.push("/admin/contests");
      router.refresh();
    }
  }

  const savedIds = contest?.problems.map((problem) => problem.id).join();
  const unsaved = problems.map((problem) => problem.id).join() !== savedIds;

  return (
    <>
      <form onSubmit={save} className="space-y-4">
        <label className="block text-sm font-medium">
          Title
          <input
            name="title"
            required
            maxLength={120}
            defaultValue={contest?.title}
            className="field mt-1"
          />
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          {(["starts_at", "ends_at"] as const).map((name) => (
            <label key={name} className="block text-sm font-medium">
              {name === "starts_at" ? "Starts" : "Ends"}{" "}
              <span className="font-normal text-muted">(your local time)</span>
              <input
                name={name}
                type="datetime-local"
                required
                defaultValue={contest && toLocalInput(contest[name])}
                className="field mt-1"
              />
            </label>
          ))}
        </div>
        <label className="block text-sm font-medium">
          Description <span className="font-normal text-muted">(Markdown, optional)</span>
          <textarea
            name="description"
            rows={5}
            maxLength={10000}
            defaultValue={contest?.description}
            className="field mt-1 font-mono text-[13px]"
          />
        </label>
        <div className="flex flex-wrap items-center gap-3">
          <button disabled={busy} className="button">
            {contest ? "Save changes" : "Create contest"}
          </button>
          {contest && (
            <button
              type="button"
              disabled={busy || (unsaved && !contest.is_published)}
              onClick={() => setPublished(!contest.is_published)}
              className="button-quiet"
            >
              {contest.is_published ? "Unpublish" : "Publish"}
            </button>
          )}
          <Notice error={error} success={success} />
          {contest && (
            <span className="ml-auto">
              <ConfirmButton
                label="Delete contest"
                question="Delete this contest?"
                onConfirm={remove}
                disabled={busy}
              />
            </span>
          )}
        </div>
      </form>

      {contest && (
        <section className="mt-10">
          <h2 className="text-xl font-extrabold">Problems</h2>
          <p className="mt-1 text-sm text-muted">
            In contest order. Drafts are fine: people who joined see them when the contest starts.
            The list can&apos;t change after that.
          </p>
          <ProblemPicker chosen={problems} onChange={setProblems} />
          <div className="mt-4 flex items-center gap-3">
            <button
              onClick={saveProblems}
              disabled={busy || !unsaved || problems.length === 0}
              className="button"
            >
              Save problem list
            </button>
            {unsaved && <span className="text-sm text-warn">Not saved yet</span>}
          </div>
        </section>
      )}
    </>
  );
}
