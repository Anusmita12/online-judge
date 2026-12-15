import { notFound } from "next/navigation";

import { ContestFormLoader } from "@/components/admin/contest-form-loader";
import { getUser } from "@/lib/server-api";

export default async function NewContestPage() {
  if ((await getUser())?.role !== "admin") notFound();
  return (
    <>
      <h1 className="mb-5 text-2xl font-semibold">New contest</h1>
      <ContestFormLoader />
      <p className="mt-4 text-sm text-muted">
        It starts as a draft that only admins can see. Choose its problems next, then publish it.
      </p>
    </>
  );
}
