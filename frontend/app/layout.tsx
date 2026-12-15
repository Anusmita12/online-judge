import type { Metadata } from "next";
import { Overpass, Overpass_Mono } from "next/font/google";
import Link from "next/link";

import { Balloon } from "@/components/balloon";
import { LogoutButton } from "@/components/logout-button";
import { BALLOON_COLORS } from "@/lib/balloon";
import { getUser } from "@/lib/server-api";

import "./globals.css";

const sans = Overpass({ variable: "--font-overpass", subsets: ["latin"] });
const mono = Overpass_Mono({ variable: "--font-overpass-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "Online Judge", template: "%s · Online Judge" },
  description: "Solve programming problems and get a verdict in seconds.",
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  const user = await getUser();
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable} antialiased`}>
      <body className="flex min-h-dvh flex-col font-sans">
        <header className="border-b-2 border-ink">
          <nav
            aria-label="Main"
            className="flex min-h-14 flex-wrap items-center gap-x-6 gap-y-1 px-4 pt-3 pb-2 text-[15px] sm:px-6"
          >
            <Link href="/" className="flex items-center gap-2 text-lg leading-none font-extrabold">
              <Balloon color={BALLOON_COLORS[0]} progress="solved" size={28} label="" />
              Online Judge
            </Link>
            <Link href="/problems" className="hover:underline">
              Problems
            </Link>
            <Link href="/contests" className="hover:underline">
              Contests
            </Link>
            {user && (
              <Link href="/submissions" className="hover:underline">
                Submissions
              </Link>
            )}
            {user?.role === "admin" && (
              <Link href="/admin/problems" className="hover:underline">
                Admin
              </Link>
            )}
            <div className="ml-auto flex items-center gap-5">
              {user ? (
                <>
                  <Link href={`/users/${user.username}`} className="font-bold hover:underline">
                    {user.username}
                  </Link>
                  <LogoutButton />
                </>
              ) : (
                <>
                  <Link href="/login" className="hover:underline">
                    Log in
                  </Link>
                  <Link href="/signup" className="button">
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
