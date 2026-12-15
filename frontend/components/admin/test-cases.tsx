"use client";

import { useRouter } from "next/navigation";
import { useState, type ChangeEvent, type FormEvent } from "react";

import { send } from "@/lib/client-api";
import type { TestCase, TestCaseSummary } from "@/lib/types";

import { ConfirmButton } from "./confirm-button";
import { Notice } from "./notice";

const MAX_CHARS = 1_000_000;

type Props = { problemId: number; tests: TestCaseSummary[] };

export function TestCases({ problemId, tests }: Props) {
  const router = useRouter();
  const url = `/admin/problems/${problemId}/test-cases`;
  const [editing, setEditing] = useState<TestCase | "new" | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function open(id: number) {
    // The list only has the start of each text, so fetch the whole test before editing.
    const result = await send<TestCase>("GET", `${url}/${id}`);
    setError(result.error);
    if (result.data) setEditing(result.data);
  }

  async function remove(id: number) {
    const result = await send("DELETE", `${url}/${id}`);
    setError(result.error);
    if (result.error === null) {
      setEditing(null);
      router.refresh();
    }
  }

  return (
    <section className="mt-10">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Test cases</h2>
        {editing === null && (
          <button onClick={() => setEditing("new")} className="button-quiet">
            Add test case
          </button>
        )}
      </div>
      <p className="mt-1 text-sm text-muted">
        Samples are shown to everyone and run first. The others stay hidden. Judging stops at the
        first test that fails.
      </p>
      <div className="mt-2">
        <Notice error={error} />
      </div>

      {editing !== null && (
        <TestCaseForm
          key={editing === "new" ? "new" : editing.id}
          url={url}
          test={editing === "new" ? undefined : editing}
          onClose={() => setEditing(null)}
        />
      )}

      {tests.length > 0 ? (
        <ul className="panel mt-4 divide-y divide-line">
          {tests.map((test) => (
            <li key={test.id} className="grid gap-x-4 gap-y-2 p-4 sm:grid-cols-[6rem_1fr_1fr_auto]">
              <span className={`text-sm ${test.is_sample ? "text-good" : "text-muted"}`}>
                {test.is_sample ? "Sample" : "Hidden"}
              </span>
              <Preview name="Input" text={test.input_preview} length={test.input_length} />
              <Preview
                name="Output"
                text={test.expected_output_preview}
                length={test.expected_output_length}
              />
              <span className="flex flex-wrap items-start gap-4 text-sm">
                <button onClick={() => open(test.id)} className="text-accent underline">
                  Edit
                </button>
                <ConfirmButton
                  label="Delete"
                  question="Delete this test?"
                  onConfirm={() => remove(test.id)}
                />
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="panel mt-4 px-4 py-8 text-center text-muted">
          No test cases yet. A problem needs at least one before it can be published.
        </p>
      )}
    </section>
  );
}

function Preview({ name, text, length }: { name: string; text: string; length: number }) {
  return (
    <div className="min-w-0 text-sm">
      <span className="text-muted">
        {name}
        {length > text.length && `, first ${text.length} of ${length.toLocaleString("en")} characters`}
      </span>
      <pre className="max-h-24 overflow-auto font-mono text-[13px]">{text || "(empty)"}</pre>
    </div>
  );
}

function TestCaseForm({
  url,
  test,
  onClose,
}: {
  url: string;
  test?: TestCase;
  onClose: () => void;
}) {
  const router = useRouter();
  const [input, setInput] = useState(test?.input ?? "");
  const [output, setOutput] = useState(test?.expected_output ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = {
      input,
      expected_output: output,
      is_sample: new FormData(event.currentTarget).has("is_sample"),
    };
    setBusy(true);
    const result = test
      ? await send("PATCH", `${url}/${test.id}`, body)
      : await send("POST", url, body);
    setBusy(false);
    setError(result.error);
    if (result.error === null) {
      onClose();
      router.refresh();
    }
  }

  return (
    <form onSubmit={save} className="panel mt-4 space-y-4 p-4">
      <h3 className="font-semibold">{test ? "Edit test case" : "New test case"}</h3>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextOrFile name="Input" value={input} onChange={setInput} onError={setError} />
        <TextOrFile name="Expected output" value={output} onChange={setOutput} onError={setError} />
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" name="is_sample" defaultChecked={test?.is_sample} />
        Show this test to everyone as a sample
      </label>
      <div className="flex items-center gap-3">
        <button disabled={busy} className="button">
          {busy ? "Saving…" : "Save test case"}
        </button>
        <button type="button" onClick={onClose} className="button-quiet">
          Cancel
        </button>
        <Notice error={error} />
      </div>
    </form>
  );
}

type TextOrFileProps = {
  name: string;
  value: string;
  onChange: (text: string) => void;
  onError: (message: string | null) => void;
};

/** Type or paste small tests; load big ones from a file. */
function TextOrFile({ name, value, onChange, onError }: TextOrFileProps) {
  async function load(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // so choosing the same file again still works
    if (!file) return;
    // A character takes at most 4 bytes, so anything bigger can't fit.
    const text = file.size > 4 * MAX_CHARS ? null : await file.text();
    if (text === null || text.length > MAX_CHARS) {
      onError("That file is too big. A test can have up to 1,000,000 characters.");
      return;
    }
    onError(null);
    onChange(text);
  }

  return (
    <div>
      <div className="flex items-baseline justify-between text-sm">
        <span className="font-medium">{name}</span>
        <label className="cursor-pointer text-accent underline focus-within:outline-2">
          Load from file
          <input type="file" onChange={load} className="sr-only" />
        </label>
      </div>
      <textarea
        aria-label={name}
        rows={7}
        maxLength={MAX_CHARS}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="field mt-1 font-mono text-[13px]"
      />
    </div>
  );
}
