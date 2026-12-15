import { errorText } from "./errors";

type Result<T> = { data: T; error: null } | { data: null; error: string };

/** Call our API from the browser. Never throws: there is either data or a readable error. */
export async function send<T = unknown>(
  method: string,
  path: string,
  body?: unknown,
): Promise<Result<T>> {
  try {
    const response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? {} : { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const json = response.status === 204 ? null : await response.json().catch(() => null);
    if (response.ok) return { data: json as T, error: null };
    if (response.status === 401) {
      return { data: null, error: "Your login has expired. Log in again in another tab, then retry." };
    }
    return { data: null, error: errorText(json) };
  } catch {
    return { data: null, error: "Couldn't reach the server. Please try again." };
  }
}
