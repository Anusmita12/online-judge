// The shapes FastAPI returns. Keep in step with backend/app/schemas.py.

export type Difficulty = "easy" | "medium" | "hard";
export type Language = "python" | "cpp" | "java";
export type Status = "queued" | "running" | "done";
export type Verdict =
  | "accepted"
  | "wrong_answer"
  | "runtime_error"
  | "time_limit_exceeded"
  | "memory_limit_exceeded"
  | "compilation_error"
  | "internal_error";

export type User = {
  id: number;
  username: string;
  email: string;
  role: "user" | "admin";
};

export type ProblemSummary = { slug: string; title: string; difficulty: Difficulty };

export type ProblemDetail = ProblemSummary & {
  statement: string;
  time_limit_ms: number;
  memory_limit_mb: number;
  samples: { input: string; expected_output: string }[];
};

export type SubmissionSummary = {
  id: number;
  problem: ProblemSummary;
  language: Language;
  status: Status;
  verdict: Verdict | null;
  runtime_ms: number | null;
  memory_kb: number | null;
  created_at: string;
};

export type SubmissionDetail = SubmissionSummary & {
  code: string;
  failed_test: number | null;
  message: string | null;
};

export type Page<T> = { items: T[]; total: number };
