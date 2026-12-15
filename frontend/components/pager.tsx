import Link from "next/link";

export const PAGE_SIZE = 20;

/** Page number from the address, e.g. ?page=2. Anything odd becomes 1. */
export function pageNumber(value: string | string[] | undefined): number {
  const page = Number(value);
  return Number.isInteger(page) && page > 0 && page < 1_000_000 ? page : 1;
}

type Props = { path: string; params?: Record<string, string>; page: number; total: number };

export function Pager({ path, params = {}, page, total }: Props) {
  const pages = Math.ceil(total / PAGE_SIZE);
  if (pages <= 1) return null;
  const href = (p: number) => `${path}?${new URLSearchParams({ ...params, page: String(p) })}`;
  return (
    <nav aria-label="Pages" className="mt-4 flex items-center gap-4 text-sm">
      {page > 1 && (
        <Link href={href(page - 1)} className="text-accent underline">
          Previous
        </Link>
      )}
      <span className="text-muted">
        Page {page} of {pages}
      </span>
      {page < pages && (
        <Link href={href(page + 1)} className="text-accent underline">
          Next
        </Link>
      )}
    </nav>
  );
}
