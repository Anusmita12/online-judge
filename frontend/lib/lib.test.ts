import assert from "node:assert/strict";
import { test } from "node:test";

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
