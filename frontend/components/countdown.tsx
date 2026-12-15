"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { formatCountdown, phaseAt } from "@/lib/contest";

type Props = { starts_at: string; ends_at: string; serverTime: string };

/** Time until the contest starts or ends. Counts on from the server's time, because the
 * clock on this computer may be wrong. */
export function Countdown({ starts_at, ends_at, serverTime }: Props) {
  const router = useRouter();
  const [now, setNow] = useState(() => Date.parse(serverTime));
  const phase = phaseAt({ starts_at, ends_at }, now);

  useEffect(() => {
    const serverStart = Date.parse(serverTime);
    const localStart = performance.now();
    const before = phaseAt({ starts_at, ends_at }, serverStart);
    if (before === "ended") return;
    const timer = setInterval(() => {
      const current = serverStart + performance.now() - localStart;
      setNow(current);
      if (phaseAt({ starts_at, ends_at }, current) !== before) {
        // It just started or ended: get the page again, now with or without problems. That
        // also brings a new serverTime, which starts this effect again.
        clearInterval(timer);
        router.refresh();
      }
    }, 500);
    return () => clearInterval(timer);
  }, [starts_at, ends_at, serverTime, router]);

  if (phase === "ended") return <span className="text-muted">Ended</span>;
  const target = Date.parse(phase === "upcoming" ? starts_at : ends_at);
  return (
    // The server and browser may draw a different second; that's expected.
    <span suppressHydrationWarning>
      <span className="text-muted">{phase === "upcoming" ? "Starts in " : "Ends in "}</span>
      <span
        role="timer"
        suppressHydrationWarning
        className={`font-mono font-medium tabular-nums ${phase === "running" ? "text-good" : ""}`}
      >
        {formatCountdown(target - now)}
      </span>
    </span>
  );
}
