"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { errorText } from "@/lib/errors";

export function JoinButton({ contestId }: { contestId: number }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function join() {
    setBusy(true);
    setError(null);
    try {
      const response = await fetch(`/api/contests/${contestId}/join`, { method: "POST" });
      if (response.status === 401) router.push(`/login?next=/contests/${contestId}`);
      else if (response.ok) router.refresh();
      else setError(errorText(await response.json().catch(() => null)));
    } catch {
      setError("Couldn't reach the server. Please try again.");
    }
    setBusy(false);
  }

  return (
    <div>
      <button onClick={join} disabled={busy} className="button">
        {busy ? "Joining…" : "Join contest"}
      </button>
      {error && (
        <p role="alert" className="mt-2 text-sm text-bad">
          {error}
        </p>
      )}
    </div>
  );
}
