"use client";

import dynamic from "next/dynamic";

export const ContestFormLoader = dynamic(() => import("./contest-form"), {
  ssr: false,
  loading: () => <p className="text-sm text-muted">Loading…</p>,
});
