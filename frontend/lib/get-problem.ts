import "server-only";

import { notFound } from "next/navigation";
import { cache } from "react";

import { ApiError, apiGet } from "./server-api";
import type { ProblemDetail } from "./types";

/** Loads a problem by its page address. cache(): the title and the page share one request. */
export const getProblem = cache(async (path: string): Promise<ProblemDetail> => {
  try {
    return await apiGet(path);
  } catch (error) {
    if (error instanceof ApiError && [404, 422].includes(error.status)) notFound();
    throw error;
  }
});
