// Pure helpers for login. No Next.js imports, so they can be tested with plain Node.

export const SESSION_COOKIE = "session";

/** Seconds until a JWT expires, or 0 if it can't be read. This only sets the cookie's
 * lifetime; whether the token is genuine is checked by FastAPI on every request. */
export function secondsUntilExpiry(token: string, nowMs = Date.now()): number {
  try {
    const payload = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString());
    return Math.max(0, Math.floor(Number(payload.exp) - nowMs / 1000)) || 0;
  } catch {
    return 0;
  }
}

/** Where to go after login. Only paths on this site: otherwise a link such as
 * /login?next=https://evil.example could send people to a fake page. */
export function safeNextPath(next: string | null | undefined): string {
  const base = "http://site.invalid";
  if (!next?.startsWith("/")) return "/problems";
  try {
    // The browser's own rules decide, which also covers "//evil.example" and "/\evil.example".
    const url = new URL(next, base);
    return url.origin === base ? url.pathname + url.search + url.hash : "/problems";
  } catch {
    return "/problems";
  }
}

/** True if a request that changes something comes from one of our own pages. */
export function isSameOrigin(origin: string | null, host: string | null): boolean {
  if (!origin || !host) return false;
  try {
    return new URL(origin).host === host;
  } catch {
    return false;
  }
}
