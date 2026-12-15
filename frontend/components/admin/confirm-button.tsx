"use client";

import { useState } from "react";

type Props = { label: string; question: string; onConfirm: () => void; disabled?: boolean };

/** Deleting takes two clicks, so one slip can't do it. */
export function ConfirmButton({ label, question, onConfirm, disabled }: Props) {
  const [asking, setAsking] = useState(false);
  if (!asking) {
    return (
      <button
        type="button"
        onClick={() => setAsking(true)}
        disabled={disabled}
        className="text-sm text-bad underline disabled:opacity-60"
      >
        {label}
      </button>
    );
  }
  return (
    <span className="inline-flex flex-wrap items-center gap-3 text-sm">
      {question}
      <button
        type="button"
        onClick={() => {
          setAsking(false);
          onConfirm();
        }}
        className="font-semibold text-bad underline"
      >
        Yes, delete
      </button>
      <button type="button" onClick={() => setAsking(false)} className="underline">
        Keep it
      </button>
    </span>
  );
}
