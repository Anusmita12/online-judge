type ValidationIssue = { loc?: (string | number)[]; msg?: string };

/** Turns a FastAPI error body into one readable sentence. */
export function errorText(body: unknown, fallback = "Something went wrong. Please try again."): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  // Validation errors are a list: [{ loc: ["body", "password"], msg: "..." }]
  if (Array.isArray(detail) && detail.length > 0) {
    const { loc, msg } = detail[0] as ValidationIssue;
    const field = String(loc?.at(-1) ?? "");
    const name = field.charAt(0).toUpperCase() + field.slice(1).replaceAll("_", " ");
    return name ? `${name}: ${msg}` : (msg ?? fallback);
  }
  return fallback;
}
