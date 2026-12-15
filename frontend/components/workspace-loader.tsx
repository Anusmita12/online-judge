"use client";

import dynamic from "next/dynamic";

/** The editor needs a browser: it reads saved drafts and measures the screen. */
export const WorkspaceLoader = dynamic(() => import("./workspace"), {
  ssr: false,
  loading: () => <p className="p-4 text-sm text-muted">Loading the editor…</p>,
});
