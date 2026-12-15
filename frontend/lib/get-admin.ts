import "server-only";

import { notFound } from "next/navigation";
import { cache } from "react";

import { ApiError, apiGet, getUser } from "./server-api";

/** Load something only admins may see. Every admin page goes through this: a layout alone
 * isn't enough, because Next.js doesn't run it again when moving between its pages. FastAPI
 * checks as well, and that is the check that really protects the data. */
export const getAdmin = cache(async <T>(path: string): Promise<T> => {
  if ((await getUser())?.role !== "admin") notFound();
  try {
    return await apiGet<T>(path);
  } catch (error) {
    if (error instanceof ApiError && [403, 404, 422].includes(error.status)) notFound();
    throw error;
  }
}) as <T>(path: string) => Promise<T>;
