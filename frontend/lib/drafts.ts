import type { Language } from "./types";

// Unsent code is kept in this browser, so a refresh or an expired login doesn't lose it.

const STARTERS: Record<Language, string> = {
  python: "import sys\n\n\ndef main():\n    data = sys.stdin.read().split()\n    \n\n\nmain()\n",
  cpp: "#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {\n    ios::sync_with_stdio(false);\n    cin.tie(nullptr);\n\n    \n    return 0;\n}\n",
  java: "import java.util.*;\n\n// Keep the class name Main.\npublic class Main {\n    public static void main(String[] args) {\n        Scanner in = new Scanner(System.in);\n        \n    }\n}\n",
};

// Storage can be unavailable, for example in some private windows. Then drafts just aren't kept.
function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {}
}

export function loadDraft(slug: string, language: Language): string {
  return read(`draft:${slug}:${language}`) ?? STARTERS[language];
}

export function saveDraft(slug: string, language: Language, code: string) {
  write(`draft:${slug}:${language}`, code);
}

export function loadLanguage(): Language {
  const saved = read("language");
  return saved === "cpp" || saved === "java" ? saved : "python";
}

export function saveLanguage(language: Language) {
  write("language", language);
}

export function loadInput(slug: string): string {
  return read(`input:${slug}`) ?? "";
}

export function saveInput(slug: string, input: string) {
  write(`input:${slug}`, input);
}
