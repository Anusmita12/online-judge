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

export type Progress = "solved" | "tried";

export type ProblemListItem = ProblemSummary & {
  tags: string[];
  submissions: number;
  accepted: number;
  progress: Progress | null;
};

export type ProblemDetail = ProblemSummary & {
  tags: string[];
  statement: string;
  time_limit_ms: number;
  memory_limit_mb: number;
  samples: { input: string; expected_output: string }[];
};

export type SubmissionSummary = {
  id: number;
  problem: ProblemSummary;
  contest_id: number | null;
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

export type ContestSummary = { id: number; title: string; starts_at: string; ends_at: string };

export type ContestDetail = ContestSummary & {
  description: string;
  joined: boolean;
  participants: number;
  problems: (ProblemSummary & { label: string })[] | null;
  server_time: string;
};

export type Standings = {
  labels: string[];
  rows: {
    rank: number;
    username: string;
    solved: number;
    penalty: number;
    cells: ({ wrong_tries: number; solved_minute: number | null; pending: number } | null)[];
  }[];
  is_final: boolean;
};

export type AdminProblem = ProblemSummary & {
  id: number;
  tags: string[];
  statement: string;
  time_limit_ms: number;
  memory_limit_mb: number;
  is_published: boolean;
};

export type TestCaseSummary = {
  id: number;
  is_sample: boolean;
  input_preview: string;
  input_length: number;
  expected_output_preview: string;
  expected_output_length: number;
};

export type TestCase = { id: number; input: string; expected_output: string; is_sample: boolean };

export type AdminContest = ContestSummary & {
  description: string;
  is_published: boolean;
  problems: { id: number; label: string; title: string }[];
};

export type RunResult = {
  compile_error: string | null;
  failed: boolean;
  cases: {
    input: string;
    output: string;
    expected: string | null;
    verdict: Verdict;
    error: string;
    runtime_ms: number;
    memory_kb: number;
  }[];
};

export type Profile = {
  username: string;
  joined_at: string;
  submissions: number;
  contests: number;
  by_difficulty: { difficulty: Difficulty; solved: number; total: number }[];
  solved: (ProblemSummary & { solved_at: string })[];
};
