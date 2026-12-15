"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { send } from "@/lib/client-api";
import type { AdminProblem } from "@/lib/types";

import { ConfirmButton } from "./confirm-button";
import { Notice } from "./notice";

const TEMPLATE = "Describe the task here.\n\n## Input\n\n\n\n## Output\n\n";

/** Creates a problem, or edits the one given. */
export function ProblemForm({ problem }: { problem?: AdminProblem }) {
  const router = useRouter();
  const [statement, setStatement] = useState(problem?.statement ?? TEMPLATE);
  const [preview, setPreview] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  async function run<T>(action: ReturnType<typeof send<T>>, message: string) {
    setBusy(true);
    setError(null);
    setSuccess(null);
    const result = await action;
    setBusy(false);
    if (result.error !== null) {
      setError(result.error);
      return null;
    }
    setSuccess(message);
    return result;
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = {
      title: form.get("title"),
      difficulty: form.get("difficulty"),
      time_limit_ms: Number(form.get("time_limit_ms")),
      memory_limit_mb: Number(form.get("memory_limit_mb")),
      statement,
      tags: String(form.get("tags"))
        .toLowerCase()
        .split(",")
        .map((tag) => tag.trim())
        .filter(Boolean),
    };
    if (problem) {
      if (await run(send("PATCH", `/admin/problems/${problem.id}`, body), "Saved")) router.refresh();
      return;
    }
    const slug = String(form.get("slug")).trim();
    const created = await run(
      send<AdminProblem>("POST", "/admin/problems", slug ? { ...body, slug } : body),
      "Created",
    );
    if (created) router.push(`/admin/problems/${created.data?.id}`);
  }

  async function setPublished(is_published: boolean) {
    const message = is_published ? "Published" : "Unpublished";
    if (await run(send("PATCH", `/admin/problems/${problem!.id}`, { is_published }), message)) {
      router.refresh();
    }
  }

  async function remove() {
    if (await run(send("DELETE", `/admin/problems/${problem!.id}`), "Deleted")) {
      router.push("/admin/problems");
      router.refresh();
    }
  }

  return (
    <form onSubmit={save} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block text-sm font-medium">
          Title
          <input
            name="title"
            required
            maxLength={120}
            defaultValue={problem?.title}
            className="field mt-1"
          />
        </label>
        <label className="block text-sm font-medium">
          Address
          <input
            name="slug"
            disabled={!!problem}
            defaultValue={problem?.slug}
            placeholder="Made from the title if left empty"
            pattern="[a-z0-9]+(-[a-z0-9]+)*"
            title="Small letters, numbers and single dashes, like two-sum"
            maxLength={120}
            className="field mt-1 disabled:opacity-70"
          />
        </label>
        <label className="block text-sm font-medium">
          Difficulty
          <select
            name="difficulty"
            defaultValue={problem?.difficulty ?? "easy"}
            className="field mt-1"
          >
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
        </label>
        <label className="block text-sm font-medium">
          Topics
          <input
            name="tags"
            defaultValue={problem?.tags.join(", ")}
            placeholder="sorting, graphs"
            maxLength={200}
            className="field mt-1"
          />
        </label>
        <div className="grid grid-cols-2 gap-4">
          <label className="block text-sm font-medium">
            Time limit (ms)
            <input
              name="time_limit_ms"
              type="number"
              required
              min={100}
              max={10000}
              defaultValue={problem?.time_limit_ms ?? 2000}
              className="field mt-1"
            />
          </label>
          <label className="block text-sm font-medium">
            Memory (MB)
            <input
              name="memory_limit_mb"
              type="number"
              required
              min={16}
              max={512}
              defaultValue={problem?.memory_limit_mb ?? 256}
              className="field mt-1"
            />
          </label>
        </div>
      </div>

      <div>
        <div className="flex items-baseline justify-between text-sm">
          <label htmlFor="statement" className="font-medium">
            Statement <span className="font-normal text-muted">(Markdown)</span>
          </label>
          <button type="button" onClick={() => setPreview(!preview)} className="text-accent underline">
            {preview ? "Edit" : "Preview"}
          </button>
        </div>
        {preview ? (
          <div className="prose panel mt-1 min-h-72 p-4 break-words">
            <Markdown remarkPlugins={[remarkGfm]}>{statement}</Markdown>
          </div>
        ) : (
          <textarea
            id="statement"
            required
            rows={14}
            maxLength={50000}
            value={statement}
            onChange={(event) => setStatement(event.target.value)}
            className="field mt-1 font-mono text-[13px] leading-relaxed"
          />
        )}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button disabled={busy} className="button">
          {problem ? "Save changes" : "Create problem"}
        </button>
        {problem && (
          <button
            type="button"
            disabled={busy}
            onClick={() => setPublished(!problem.is_published)}
            className="button-quiet"
          >
            {problem.is_published ? "Unpublish" : "Publish"}
          </button>
        )}
        <Notice error={error} success={success} />
        {problem && (
          <span className="ml-auto">
            <ConfirmButton
              label="Delete problem"
              question="Delete it and its test cases?"
              onConfirm={remove}
              disabled={busy}
            />
          </span>
        )}
      </div>
    </form>
  );
}
