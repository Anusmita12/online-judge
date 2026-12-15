import type { Metadata } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans } from "next/font/google";
import Link from "next/link";

import { LogoutButton } from "@/components/logout-button";
import { getUser } from "@/lib/server-api";

import "./globals.css";

const sans = IBM_Plex_Sans({
  variable: "--font-plex-sans",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});
const mono = IBM_Plex_Mono({
  variable: "--font-plex-mono",
  subsets: ["latin"],
  weight: ["400", "500"],
});

export const metadata: Metadata = {
  title: { default: "Online Judge", template: "%s · Online Judge" },
  description: "Solve programming problems and get a verdict in seconds.",
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  const user = await getUser();
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable} antialiased`}>
      <body className="flex min-h-dvh flex-col font-sans">
        <header className="border-b border-line bg-panel">
          <nav
            aria-label="Main"
            className="flex min-h-14 flex-wrap items-center gap-x-5 gap-y-1 px-4 py-2 text-sm sm:px-6"
          >
            <Link href="/problems" className="text-base font-semibold">
              Online Judge
            </Link>
            <Link href="/problems" className="text-muted hover:text-ink">
              Problems
            </Link>
            <Link href="/contests" className="text-muted hover:text-ink">
              Contests
            </Link>
            {user && (
              <Link href="/submissions" className="text-muted hover:text-ink">
                My submissions
              </Link>
            )}
            {user?.role === "admin" && (
              <Link href="/admin/problems" className="text-muted hover:text-ink">
                Admin
              </Link>
            )}
            <div className="ml-auto flex items-center gap-4">
              {user ? (
                <>
                  <span className="font-medium">{user.username}</span>
                  <LogoutButton />
                </>
              ) : (
                <>
                  <Link href="/login" className="text-muted hover:text-ink">
                    Log in
                  </Link>
                  <Link href="/signup" className="button py-1.5">
                    Sign up
                  </Link>
                </>
              )}
            </div>
          </nav>
        </header>
        <main className="flex flex-1 flex-col">{children}</main>
      </body>
    </html>
  );
}
