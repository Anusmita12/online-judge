import type { Progress } from "@/lib/types";

type Props = {
  color: string;
  progress: Progress | null;
  /** Height in pixels, including the string. */
  size?: number;
  className?: string;
  label?: string;
};

const LABELS = { solved: "Solved", tried: "Tried, not solved yet" };

/** Solved: a full balloon. Tried: just its outline. Not tried: nothing but a faint trace. */
export function Balloon({ color, progress, size = 26, className, label }: Props) {
  const text = label ?? (progress ? LABELS[progress] : "Not tried yet");
  return (
    <svg
      viewBox="0 0 20 30"
      height={size}
      width={(size * 20) / 30}
      // An empty label means decoration: screen readers skip it.
      {...(text ? { role: "img", "aria-label": text } : { "aria-hidden": true })}
      className={`inline-block shrink-0 ${className ?? ""}`}
    >
      {text && <title>{text}</title>}
      <BalloonShape color={color} progress={progress} />
      <path
        d="M10 20.5q-2.2 2.5 0 4.6t0 4.6"
        fill="none"
        stroke="var(--muted)"
        strokeWidth="0.9"
        opacity={progress ? 1 : 0.35}
      />
    </svg>
  );
}

/** The balloon without its string, in a box 20 wide and about 21 high. */
export function BalloonShape({ color, progress }: { color: string; progress: Progress | null }) {
  const solved = progress === "solved";
  return (
    <>
      <path
        d="M10 1.2c4.9 0 8.2 3.6 8.2 8.2 0 4.8-4.2 8.2-7 9.2l1 1.9H7.8l1-1.9c-2.8-1-7-4.4-7-9.2 0-4.6 3.3-8.2 8.2-8.2Z"
        fill={solved ? color : "var(--page)"}
        stroke={solved || progress === "tried" ? color : "var(--line)"}
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      {solved && (
        <path
          d="M5.4 9.2c0-2.4 1.5-4.2 3.6-4.7"
          fill="none"
          stroke="#fff"
          strokeOpacity="0.75"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
      )}
    </>
  );
}
