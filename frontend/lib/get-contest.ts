import "server-only";

import { notFound } from "next/navigation";
import { cache } from "react";

import { ApiError, apiGet } from "./server-api";
import type { ContestDetail } from "./types";

export const getContest = cache(async (id: string): Promise<ContestDetail> => {
  if (!/^\d+$/.test(id)) notFound();
  try {
    return await apiGet(`/contests/${id}`);
  } catch (error) {
    if (error instanceof ApiError && [404, 422].includes(error.status)) notFound();
    throw error;
  }
});
