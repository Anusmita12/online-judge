import "server-only"; // a build error if a browser component ever imports this

import { cookies } from "next/headers";
import { cache } from "react";

import { SESSION_COOKIE } from "./session";
import type { User } from "./types";

export const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(public status: number) {
    super(`The API answered ${status}`);
  }
}

/** Call FastAPI from a server component, as the logged-in user. */
export async function apiGet<T>(path: string): Promise<T> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  const response = await fetch(API_URL + path, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    cache: "no-store",
  });
  if (!response.ok) throw new ApiError(response.status);
  return response.json();
}

/** The logged-in user, or null. cache() means the layout and page share one request. */
export const getUser = cache(async (): Promise<User | null> => {
  if (!(await cookies()).has(SESSION_COOKIE)) return null;
  try {
    return await apiGet<User>("/auth/me");
  } catch {
    // Expired login, or the API is down. The page's own request shows the latter.
    return null;
  }
});
