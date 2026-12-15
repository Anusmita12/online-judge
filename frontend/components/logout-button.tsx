"use client";

import { useRouter } from "next/navigation";

export function LogoutButton() {
  const router = useRouter();

  async function logOut() {
    await fetch("/api/session", { method: "DELETE" });
    router.push("/problems");
    router.refresh(); // the header is rendered on the server, so ask for it again
  }

  return (
    <button onClick={logOut} className="text-muted hover:underline">
      Log out
    </button>
  );
}
