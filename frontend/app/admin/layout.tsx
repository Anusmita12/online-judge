import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Admin" };

export default function AdminLayout({ children }: LayoutProps<"/admin">) {
  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <nav aria-label="Admin" className="mb-6 flex gap-5 border-b border-line pb-3 text-sm">
        <Link href="/admin/problems" className="text-accent underline">
          Manage problems
        </Link>
        <Link href="/admin/contests" className="text-accent underline">
          Manage contests
        </Link>
      </nav>
      {children}
    </div>
  );
}
