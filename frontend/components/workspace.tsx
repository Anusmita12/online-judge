"use client";

import Editor, { loader, type BeforeMount, type OnMount } from "@monaco-editor/react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useRef, useState, useSyncExternalStore, type KeyboardEvent } from "react";

import { loadDraft, loadLanguage, saveDraft, saveLanguage } from "@/lib/drafts";
import { errorText } from "@/lib/errors";
import { LANGUAGE_NAMES } from "@/lib/format";
import type { Language, SubmissionDetail } from "@/lib/types";

import { ResultPanel } from "./result-panel";

loader.config({ paths: { vs: "/monaco/vs" } }); // our own copy; see scripts/copy-monaco.mjs

const DARK = "(prefers-color-scheme: dark)";

// Monaco's dark theme, on the same background as the rest of the page.
const addDarkTheme: BeforeMount = (monaco) =>
  monaco.editor.defineTheme("judge-dark", {
    base: "vs-dark",
    inherit: true,
    rules: [],
    colors: { "editor.background": "#171b22" },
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
  /** If set, submitting is off and this says why. */
  closed?: string;
};

export default function Workspace({ slug, loggedIn, path, closed }: WorkspaceProps) {
  const router = useRouter();
  const dark = useDarkMode();
  const [language, setLanguage] = useState(loadLanguage);
  // The editor owns the code, and we read it when submitting. A copy in React state updates
  // a moment later, so pasting and pressing ⌘Enter at once would send the old version.
  const editor = useRef<Parameters<OnMount>[0] | null>(null);
  const [ready, setReady] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submission, setSubmission] = useState<SubmissionDetail | null>(null);
  const loginUrl = `/login?next=${encodeURIComponent(path)}`;

  // The history below the statement comes from the server: reload it after each verdict.
  const refreshHistory = useCallback(() => router.refresh(), [router]);

  function changeLanguage(next: Language) {
    saveLanguage(next);
    setLanguage(next);
  }

  async function submit() {
    if (sending || !loggedIn || closed || !editor.current) return;
    const code = editor.current.getValue();
    setSending(true);
    setError(null);
    try {
      const response = await fetch(`/api${path}/submissions`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ language, code }),
      });
      const body = await response.json().catch(() => null);
      if (response.status === 401) router.push(loginUrl); // expired; the draft is saved
      else if (response.ok) setSubmission(body);
      else setError(errorText(body));
    } catch {
      setError("Couldn't reach the server. Your code is still here, so try again.");
    } finally {
      setSending(false);
    }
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
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-2">
        <select
          aria-label="Language"
          value={language}
          onChange={(event) => changeLanguage(event.target.value as Language)}
          className="field w-auto py-1.5"
        >
          {Object.entries(LANGUAGE_NAMES).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
        {closed ? (
          <span className="text-sm text-muted">{closed}</span>
        ) : loggedIn ? (
          <button
            onClick={submit}
            disabled={sending || !ready}
            title="⌘ Enter or Ctrl Enter"
            className="button py-1.5"
          >
            {sending ? "Sending…" : "Submit"}
          </button>
        ) : (
          <Link href={loginUrl} className="button py-1.5">
            Log in to submit
          </Link>
        )}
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
      {(error || submission) && (
        <div className="max-h-[45%] overflow-y-auto border-t border-line px-4 py-3">
          {error && (
            <p role="alert" className="text-sm text-bad">
              {error}
            </p>
          )}
          {submission && (
            <ResultPanel key={submission.id} initial={submission} onDone={refreshHistory} />
          )}
        </div>
      )}
    </div>
  );
}
