import { cookies } from "next/headers";
import type { NextRequest } from "next/server";

import { API_URL } from "@/lib/server-api";
import { isSameOrigin, secondsUntilExpiry, SESSION_COOKIE } from "@/lib/session";

function rejectOtherSites(request: NextRequest): Response | null {
  return isSameOrigin(request.headers.get("origin"), request.headers.get("host"))
    ? null
    : Response.json({ detail: "Request from another site" }, { status: 403 });
}

/** Log in: swap the username and password for a token, and keep it in a cookie that
 * JavaScript can't read. The token itself is never sent to the page. */
export async function POST(request: NextRequest) {
  const rejected = rejectOtherSites(request);
  if (rejected) return rejected;

  const { username, password } = await request.json().catch(() => ({}));
  let response: Response;
  try {
    response = await fetch(`${API_URL}/auth/login`, {
      method: "POST",
      body: new URLSearchParams({ username: String(username), password: String(password) }),
    });
  } catch {
    return Response.json({ detail: "The server isn't responding" }, { status: 502 });
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) return Response.json(body, { status: response.status });

  (await cookies()).set(SESSION_COOKIE, body.access_token, {
    httpOnly: true,
    sameSite: "lax",
    secure: request.nextUrl.protocol === "https:",
    maxAge: secondsUntilExpiry(body.access_token),
  });
  return new Response(null, { status: 204 });
}

/** Log out. */
export async function DELETE(request: NextRequest) {
  const rejected = rejectOtherSites(request);
  if (rejected) return rejected;
  (await cookies()).delete(SESSION_COOKIE);
  return new Response(null, { status: 204 });
}
