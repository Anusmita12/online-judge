"use client";

import Editor, { loader, type BeforeMount, type OnMount } from "@monaco-editor/react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useRef, useState, useSyncExternalStore, type KeyboardEvent } from "react";

import {
  loadDraft,
  loadInput,
  loadLanguage,
  saveDraft,
  saveInput,
  saveLanguage,
} from "@/lib/drafts";
import { errorText } from "@/lib/errors";
import { LANGUAGE_NAMES } from "@/lib/format";
import type { Language, SubmissionDetail } from "@/lib/types";

import { ResultPanel } from "./result-panel";
import { RunPanel } from "./run-panel";

loader.config({ paths: { vs: "/monaco/vs" } }); // our own copy; see scripts/copy-monaco.mjs

const DARK = "(prefers-color-scheme: dark)";

// Monaco's dark theme, on the same background as the rest of the page.
const addDarkTheme: BeforeMount = (monaco) =>
  monaco.editor.defineTheme("judge-dark", {
    base: "vs-dark",
    inherit: true,
    rules: [],
    colors: { "editor.background": "#16181b" },
  });

function useDarkMode() {
  return useSyncExternalStore(
    (changed) => {
      const media = matchMedia(DARK);
      media.addEventListener("change", changed);
      return () => media.removeEventListener("change", changed);
    },
    () => matchMedia(DARK).matches,
    () => false,
  );
}

/** Editor, submit button and live result. Browser only: loaded by workspace-loader.tsx. */
export type WorkspaceProps = {
  slug: string;
  loggedIn: boolean;
  /** The page this is on, e.g. /problems/sum. The API uses the same address. */
  path: string;
  /** The colour of this problem's balloon. */
  color: string;
  hasSamples: boolean;
  /** If set, submitting is off and this says why. */
  closed?: string;
};

export default function Workspace({ slug, loggedIn, path, color, hasSamples, closed }: WorkspaceProps) {
  const router = useRouter();
  const dark = useDarkMode();
  const [language, setLanguage] = useState(loadLanguage);
  // The editor owns the code, and we read it when submitting. A copy in React state updates
  // a moment later, so pasting and pressing ⌘Enter at once would send the old version.
  const editor = useRef<Parameters<OnMount>[0] | null>(null);
  const [ready, setReady] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // What the panel below the editor shows: whichever button was pressed last.
  const [shown, setShown] = useState<
    { kind: "submission"; submission: SubmissionDetail } | { kind: "run"; id: string } | null
  >(null);
  const [ownInput, setOwnInput] = useState(() => loadInput(slug));
  const [useOwn, setUseOwn] = useState(!hasSamples);
  const loginUrl = `/login?next=${encodeURIComponent(path)}`;

  // The history below the statement comes from the server: reload it after each verdict.
  const refreshHistory = useCallback(() => router.refresh(), [router]);

  function changeLanguage(next: Language) {
    saveLanguage(next);
    setLanguage(next);
  }

  /** Sends the code to one of the two endpoints, and gives back the answer. */
  async function post(what: "submissions" | "runs", extra?: { input: string }) {
    if (sending || !loggedIn || !editor.current) return null;
    const code = editor.current.getValue();
    setSending(true);
    setError(null);
    try {
      const response = await fetch(`/api${path}/${what}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ language, code, ...extra }),
      });
      const body = await response.json().catch(() => null);
      if (response.ok) return body;
      if (response.status === 401) router.push(loginUrl); // expired; the draft is saved
      else setError(errorText(body));
    } catch {
      setError("Couldn't reach the server. Your code is still here, so try again.");
    } finally {
      setSending(false);
    }
    return null;
  }

  async function submit() {
    if (closed) return;
    const submission = await post("submissions");
    if (submission) setShown({ kind: "submission", submission });
  }

  async function run() {
    const started = await post("runs", useOwn ? { input: ownInput } : undefined);
    if (started) setShown({ kind: "run", id: started.id });
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
      // Caught on the way down, before the editor would add a line.
      event.preventDefault();
      event.stopPropagation();
      void submit();
    }
  }

  return (
    <div className="flex h-full flex-col" onKeyDownCapture={onKeyDown}>
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-2">
        <select
          aria-label="Language"
          value={language}
          onChange={(event) => changeLanguage(event.target.value as Language)}
          className="field w-auto"
        >
          {Object.entries(LANGUAGE_NAMES).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
        <div className="ml-auto flex items-center gap-3">
          {loggedIn ? (
            <>
              <button onClick={run} disabled={sending || !ready} className="button-quiet">
                Run
              </button>
              {closed ? (
                <span className="text-sm text-muted">{closed}</span>
              ) : (
                <button
                  onClick={submit}
                  disabled={sending || !ready}
                  title="⌘ Enter or Ctrl Enter"
                  className="button"
                >
                  Submit
                </button>
              )}
            </>
          ) : (
            <Link href={loginUrl} className="button">
              Log in to run and submit
            </Link>
          )}
        </div>
      </div>
      <div className="min-h-72 flex-1">
        <Editor
          path={`${slug}.${language}`}
          language={language}
          defaultValue={loadDraft(slug, language)} // used once per language, then kept
          theme={dark ? "judge-dark" : "light"}
          loading={<span className="text-sm text-muted">Loading the editor…</span>}
          beforeMount={addDarkTheme}
          onMount={(mounted) => {
            editor.current = mounted;
            setReady(true);
          }}
          onChange={(value = "") => saveDraft(slug, language, value)}
          options={{
            ariaLabel: "Code editor",
            fontSize: 14,
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            automaticLayout: true,
            padding: { top: 12 },
          }}
        />
      </div>
      {loggedIn && (
        <div className="max-h-[50%] overflow-y-auto border-t-2 border-ink px-4 py-3">
          {error && (
            <p role="alert" className="mb-3 text-sm text-bad">
              {error}
            </p>
          )}
          {shown?.kind === "submission" && (
            <ResultPanel
              key={shown.submission.id}
              initial={shown.submission}
              color={color}
              onDone={refreshHistory}
            />
          )}
          {shown?.kind === "run" && <RunPanel key={shown.id} id={shown.id} />}
          <fieldset className={`flex flex-wrap gap-x-5 text-sm ${shown ? "mt-4" : ""}`}>
            <legend className="sr-only">What Run uses as input</legend>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="run-input"
                checked={!useOwn}
                disabled={!hasSamples}
                onChange={() => setUseOwn(false)}
              />
              Run on the samples
            </label>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="run-input"
                checked={useOwn}
                onChange={() => setUseOwn(true)}
              />
              Run on my own input
            </label>
          </fieldset>
          {useOwn && (
            <textarea
              aria-label="Your own input"
              rows={3}
              maxLength={20000}
              value={ownInput}
              onChange={(event) => {
                setOwnInput(event.target.value);
                saveInput(slug, event.target.value);
              }}
              className="field mt-2 font-mono text-[13px]"
            />
          )}
        </div>
      )}
    </div>
  );
}
