import assert from "node:assert/strict";
import { test } from "node:test";

import {
  formatCountdown,
  formatLength,
  fromLocalInput,
  phaseAt,
  submissionProblemPath,
  toLocalInput,
} from "./contest.ts";
import { acceptance, BALLOON_COLORS, bunch, colorForPosition, colorForSlug } from "./balloon.ts";
import { errorText } from "./errors.ts";
import { describe, formatMemory, formatRuntime, pollDelayMs } from "./format.ts";
import { isSameOrigin, safeNextPath, secondsUntilExpiry } from "./session.ts";

const token = (payload: object) =>
  `x.${Buffer.from(JSON.stringify(payload)).toString("base64url")}.x`;

test("cookie lifetime follows the token's expiry", () => {
  assert.equal(secondsUntilExpiry(token({ exp: 1060 }), 1_000_000), 60);
  assert.equal(secondsUntilExpiry(token({ exp: 900 }), 1_000_000), 0);
  for (const bad of ["", "a.b.c", token({}), token({ exp: "soon" })]) {
    assert.equal(secondsUntilExpiry(bad), 0);
  }
});

test("after login, only paths on this site are followed", () => {
  assert.equal(safeNextPath("/problems/two-sum?a=1#b"), "/problems/two-sum?a=1#b");
  for (const bad of [
    null, "", "problems", "https://evil.example", "//evil.example", "/\\evil.example",
    "/\t/evil.example", "javascript:alert(1)",
  ]) {
    assert.equal(safeNextPath(bad), "/problems", String(bad));
  }
});

test("requests from other sites are recognised", () => {
  assert.equal(isSameOrigin("http://localhost:3000", "localhost:3000"), true);
  assert.equal(isSameOrigin("http://localhost:4000", "localhost:3000"), false);
  assert.equal(isSameOrigin("https://evil.example", "localhost:3000"), false);
  assert.equal(isSameOrigin("null", "localhost:3000"), false);
  assert.equal(isSameOrigin(null, "localhost:3000"), false);
});

test("API errors become one sentence", () => {
  assert.equal(errorText({ detail: "Nope" }), "Nope");
  assert.equal(
    errorText({ detail: [{ loc: ["body", "password"], msg: "Too short" }] }),
    "Password: Too short",
  );
  assert.equal(errorText(null, "Fallback"), "Fallback");
  assert.equal(errorText({ detail: [] }, "Fallback"), "Fallback");
});

test("verdicts are described without blaming the user for judge errors", () => {
  assert.deepEqual(describe("queued", null), { label: "In queue", tone: "waiting" });
  assert.deepEqual(describe("running", null), { label: "Judging", tone: "waiting" });
  assert.deepEqual(describe("done", "accepted"), { label: "Accepted", tone: "good" });
  assert.equal(describe("done", "wrong_answer").tone, "bad");
  assert.equal(describe("done", "internal_error").tone, "neutral");
});

test("numbers are formatted, and missing ones get a dash", () => {
  assert.equal(formatMemory(2048), "2.0 MB");
  assert.equal(formatMemory(null), "–");
  assert.equal(formatRuntime(0), "0 ms");
  assert.ok(pollDelayMs(0) < pollDelayMs(100));
});

test("contest phases include the start and exclude the end", () => {
  const contest = { starts_at: "2030-01-01T12:00:00Z", ends_at: "2030-01-01T14:00:00Z" };
  const start = Date.parse(contest.starts_at);
  const end = Date.parse(contest.ends_at);
  assert.deepEqual(
    [start - 1, start, end - 1, end].map((now) => phaseAt(contest, now)),
    ["upcoming", "running", "running", "ended"],
  );
  assert.equal(formatLength(contest), "2 h");
});

test("countdowns round up and show days", () => {
  assert.equal(formatCountdown(93_784_000), "1d 02:03:04");
  assert.equal(formatCountdown(1), "00:00:01");
  assert.equal(formatCountdown(-5), "00:00:00");
});

test("a contest submission links to the problem inside its contest", () => {
  const problem = { slug: "sum" };
  assert.equal(submissionProblemPath({ contest_id: null, problem }), "/problems/sum");
  assert.equal(submissionProblemPath({ contest_id: 4, problem }), "/contests/4/problems/sum");
});

test("times survive the trip through a date input, in any time zone", () => {
  const original = process.env.TZ;
  try {
    for (const [zone, shown] of [
      ["Asia/Kolkata", "2030-06-01T17:30"],
      ["America/New_York", "2030-06-01T08:00"],
      ["UTC", "2030-06-01T12:00"],
    ]) {
      process.env.TZ = zone;
      assert.equal(toLocalInput("2030-06-01T12:00:00Z"), shown);
      assert.equal(fromLocalInput(shown), "2030-06-01T12:00:00.000Z");
    }
  } finally {
    if (original === undefined) delete process.env.TZ;
    else process.env.TZ = original;
  }
});

test("a problem keeps its balloon colour, and contest problems differ", () => {
  assert.equal(colorForSlug("two-sum"), colorForSlug("two-sum"));
  assert.ok(BALLOON_COLORS.includes(colorForSlug("")));
  const contest = BALLOON_COLORS.map((_, i) => colorForPosition(i));
  assert.equal(new Set(contest).size, BALLOON_COLORS.length);
  assert.equal(colorForPosition(BALLOON_COLORS.length), colorForPosition(0));
});

test("balloons in a bunch never sit on top of each other", () => {
  for (const count of [1, 2, 11, 40]) {
    const spots = bunch(count, 35);
    for (const [i, a] of spots.entries()) {
      for (const b of spots.slice(i + 1)) {
        assert.ok(Math.hypot(a.x - b.x, a.y - b.y) > 45, `${count} balloons`);
      }
    }
  }
});

test("acceptance needs at least one submission", () => {
  assert.equal(acceptance(0, 0), "–");
  assert.equal(acceptance(1, 3), "33%");
});
