import { bunch, colorForSlug } from "@/lib/balloon";
import type { ProblemSummary, Progress } from "@/lib/types";

import { BalloonShape } from "./balloon";

type Props = { problems: (ProblemSummary & { progress: Progress | null })[] };

const SIZE = 62; // width of one balloon
const GAP = 35;

/** Every problem as a balloon on a string, all held together at the bottom. Each links to its
 * problem. */
export function BalloonBunch({ problems }: Props) {
  if (problems.length === 0) return null;
  const spots = bunch(problems.length, GAP);
  const reach = GAP * Math.sqrt(problems.length) + SIZE / 2 + 6;
  const hand = { x: 0, y: reach + 120 };
  return (
    <svg
      viewBox={`${-reach} ${-reach} ${2 * reach} ${2 * reach + 130}`}
      className="mx-auto block h-auto w-full max-w-md"
    >
      <title>All problems, as a bunch of balloons</title>
      {spots.map(({ x, y }, i) => (
        <path
          key={problems[i].slug}
          d={`M${x} ${y + SIZE / 2}Q${x * 0.5} ${hand.y * 0.62} ${hand.x} ${hand.y}`}
          fill="none"
          stroke="var(--muted)"
          strokeOpacity="0.55"
          strokeWidth="1.2"
        />
      ))}
      {/* From the outside in, so the middle of the bunch is in front. */}
      {spots
        .map((spot, i) => ({ ...spot, problem: problems[i] }))
        .reverse()
        .map(({ x, y, problem }) => (
          <a
            key={problem.slug}
            href={`/problems/${problem.slug}`}
            aria-label={`${problem.title}${problem.progress === "solved" ? ", solved" : ""}`}
            className="transition-opacity hover:opacity-80"
          >
            <title>{problem.title}</title>
            <svg
              x={x - SIZE / 2}
              y={y - SIZE / 2}
              width={SIZE}
              height={SIZE * 1.5}
              viewBox="0 0 20 30"
            >
              <BalloonShape color={colorForSlug(problem.slug)} progress={problem.progress} />
            </svg>
          </a>
        ))}
    </svg>
  );
}
