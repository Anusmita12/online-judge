import { notFound } from "next/navigation";

import { ProblemForm } from "@/components/admin/problem-form";
import { getUser } from "@/lib/server-api";

export default async function NewProblemPage() {
  if ((await getUser())?.role !== "admin") notFound();
  return (
    <>
      <h1 className="mb-5 text-2xl font-semibold">New problem</h1>
      <ProblemForm />
      <p className="mt-4 text-sm text-muted">
        It starts as a draft that only admins can see. Add test cases next, then publish it.
      </p>
    </>
  );
}
