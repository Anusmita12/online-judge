"use client";

import { useSyncExternalStore } from "react";

const never = () => () => {};

/** A time in the reader's own time zone. The server doesn't know that zone, so it sends UTC,
 * and the browser replaces it. */
export function LocalTime({ iso }: { iso: string }) {
  const text = useSyncExternalStore(
    never,
    () => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }),
    () => `${iso.slice(0, 16).replace("T", " ")} UTC`,
  );
  return <time dateTime={iso}>{text}</time>;
}
