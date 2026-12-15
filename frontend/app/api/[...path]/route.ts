import type { NextRequest } from "next/server";

import { API_URL } from "@/lib/server-api";
import { isSameOrigin, SESSION_COOKIE } from "@/lib/session";

/** Passes /api/... on to FastAPI, adding the token from the cookie. The browser talks to
 * one address only, so no CORS setup is needed. */
async function forward(request: NextRequest, { params }: RouteContext<"/api/[...path]">) {
  const changesSomething = !["GET", "HEAD"].includes(request.method);
  // The cookie is sent automatically, so another site could try to act as the user (CSRF).
  if (
    changesSomething &&
    !isSameOrigin(request.headers.get("origin"), request.headers.get("host"))
  ) {
    return Response.json({ detail: "Request from another site" }, { status: 403 });
  }

  const path = (await params).path.map(encodeURIComponent).join("/");
  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  const token = request.cookies.get(SESSION_COOKIE)?.value;
  if (token) headers.set("authorization", `Bearer ${token}`);

  try {
    const response = await fetch(`${API_URL}/${path}${request.nextUrl.search}`, {
      method: request.method,
      headers,
      body: changesSomething ? await request.arrayBuffer() : undefined,
      cache: "no-store",
    });
    return new Response(response.status === 204 ? null : response.body, {
      status: response.status,
      headers: { "content-type": response.headers.get("content-type") ?? "application/json" },
    });
  } catch {
    return Response.json({ detail: "The server isn't responding" }, { status: 502 });
  }
}

export {
  forward as DELETE,
  forward as GET,
  forward as PATCH,
  forward as POST,
  forward as PUT,
};
