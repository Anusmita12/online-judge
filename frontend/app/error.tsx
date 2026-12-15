"use client";

/** Shown when a page can't load its data, most often because the API isn't running. */
export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  return (
    <div className="mx-auto w-full max-w-lg px-4 py-20">
      <h1 className="text-xl font-semibold">This page couldn&apos;t load</h1>
      <p className="mt-2 text-muted">
        The server may be starting up or not running. Wait a moment, then try again.
      </p>
      <button onClick={retry} className="button mt-6">
        Try again
      </button>
    </div>
  );
}
