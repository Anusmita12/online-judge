// At university programming contests, every problem has a colour, and a team gets a balloon of
// that colour for solving it. Here each problem keeps its colour across the whole site.

export const BALLOON_COLORS = [
  "#e0403a", // red
  "#2f6fd8", // blue
  "#f0b429", // yellow
  "#2d9a5f", // green
  "#8a52c7", // purple
  "#ee7f2d", // orange
  "#e26aa5", // pink
  "#23a3ad", // teal
];

/** Outside contests: worked out from the address, so it never changes. */
export function colorForSlug(slug: string): string {
  let hash = 0;
  for (const char of slug) hash = (hash * 31 + char.codePointAt(0)!) % 1_000_003;
  return BALLOON_COLORS[hash % BALLOON_COLORS.length];
}

/** In a contest: by position, so problems A to H all look different. */
export function colorForPosition(position: number): string {
  return BALLOON_COLORS[position % BALLOON_COLORS.length];
}

type Point = { x: number; y: number };

/** Places balloons in a round bunch, like the seeds of a sunflower: each one a fixed angle
 * further and a little further out. That fills a circle evenly for any number of them. */
export function bunch(count: number, gap: number): Point[] {
  const angle = Math.PI * (3 - Math.sqrt(5));
  return Array.from({ length: count }, (_, i) => {
    const distance = gap * Math.sqrt(i + 0.5);
    return {
      // Rounded, so the server and the browser draw exactly the same numbers.
      x: Math.round(distance * Math.cos(i * angle) * 10) / 10,
      y: Math.round(distance * Math.sin(i * angle) * 10) / 10,
    };
  });
}

export function acceptance(accepted: number, submissions: number): string {
  return submissions === 0 ? "–" : `${Math.round((100 * accepted) / submissions)}%`;
}
