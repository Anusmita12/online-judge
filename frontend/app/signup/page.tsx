import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AuthForm } from "@/components/auth-form";
import { getUser } from "@/lib/server-api";
import { safeNextPath } from "@/lib/session";

export const metadata: Metadata = { title: "Sign up" };

export default async function SignupPage({ searchParams }: PageProps<"/signup">) {
  const { next } = await searchParams;
  const target = safeNextPath(typeof next === "string" ? next : null);
  if (await getUser()) redirect(target);
  return <AuthForm mode="signup" next={target} />;
}
