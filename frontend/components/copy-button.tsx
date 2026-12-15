"use client";

import { useState } from "react";

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {} // the browser refused; the text can still be selected by hand
  }

  return (
    <button onClick={copy} aria-label={`Copy ${label}`} className="text-muted hover:text-ink">
      {copied ? "Copied" : "Copy"}
    </button>
  );
}
