/** The result of the last action, next to the button that caused it. */
export function Notice({ error, success }: { error: string | null; success?: string | null }) {
  if (error) {
    return (
      <p role="alert" className="text-sm text-bad">
        {error}
      </p>
    );
  }
  return (
    <p role="status" className="text-sm text-good">
      {success}
    </p>
  );
}
