"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { errorText } from "@/lib/errors";

async function postJson(url: string, body: unknown): Promise<string | null> {
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
    return response.ok ? null : errorText(await response.json().catch(() => null));
  } catch {
    return "Couldn't reach the server. Check your connection and try again.";
  }
}

/** Log in or sign up. "next" has already been checked by the page. */
export function AuthForm({ mode, next }: { mode: "login" | "signup"; next: string }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const signup = mode === "signup";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const { username, email, password } = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError(null);
    // After signing up, log in with the same details, so nobody has to type them twice.
    const problem =
      (signup && (await postJson("/api/auth/signup", { username, email, password }))) ||
      (await postJson("/api/session", { username, password }));
    if (problem) {
      setError(problem);
      setBusy(false);
      return;
    }
    router.push(next);
    router.refresh();
  }

  const other = signup ? "/login" : "/signup";
  return (
    <div className="mx-auto w-full max-w-sm px-4 py-16">
      <h1 className="text-2xl font-semibold">{signup ? "Create your account" : "Log in"}</h1>
      <form onSubmit={submit} className="mt-6 space-y-4">
        <label className="block text-sm font-medium">
          {signup ? "Username" : "Username or email"}
          <input
            name="username"
            required
            autoFocus
            autoComplete="username"
            autoCapitalize="none"
            {...(signup && {
              minLength: 3,
              maxLength: 30,
              pattern: "[A-Za-z0-9_\\-]+",
              title: "Letters, numbers, _ and - only",
            })}
            className="field mt-1"
          />
        </label>
        {signup && (
          <label className="block text-sm font-medium">
            Email
            <input name="email" type="email" required autoComplete="email" className="field mt-1" />
          </label>
        )}
        <label className="block text-sm font-medium">
          Password
          <input
            name="password"
            type="password"
            required
            minLength={signup ? 8 : undefined}
            maxLength={128}
            autoComplete={signup ? "new-password" : "current-password"}
            className="field mt-1"
          />
          {signup && <span className="mt-1 block font-normal text-muted">At least 8 characters</span>}
        </label>
        {error && (
          <p role="alert" className="text-sm text-bad">
            {error}
          </p>
        )}
        <button disabled={busy} className="button w-full">
          {busy ? "One moment…" : signup ? "Sign up" : "Log in"}
        </button>
      </form>
      <p className="mt-6 text-sm text-muted">
        {signup ? "Already have an account? " : "New here? "}
        <Link href={`${other}?next=${encodeURIComponent(next)}`} className="text-accent underline">
          {signup ? "Log in" : "Create an account"}
        </Link>
      </p>
    </div>
  );
}
