import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto w-full max-w-lg px-4 py-20">
      <h1 className="text-xl font-semibold">Page not found</h1>
      <p className="mt-2 text-muted">It may have been removed, or the link may be wrong.</p>
      <Link href="/problems" className="button mt-6">
        Browse problems
      </Link>
    </div>
  );
}
