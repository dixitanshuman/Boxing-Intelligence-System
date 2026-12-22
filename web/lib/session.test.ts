import assert from "node:assert/strict";
import { scryptSync } from "node:crypto";
import { test } from "node:test";
import { SESSION_SECONDS, newSession, rightPassword, safeNext, validSession } from "./session.ts";

process.env.SESSION_SECRET = "x".repeat(40);

test("a session is valid until it expires", () => {
  const now = Date.UTC(2026, 11, 22);
  const value = newSession(now);
  assert.equal(validSession(value, now), true);
  assert.equal(validSession(value, now + (SESSION_SECONDS + 1) * 1000), false);
});

test("a changed expiry, a changed signature or a new secret is refused", () => {
  const value = newSession();
  const [expires, signature] = value.split(".") as [string, string];
  assert.equal(validSession(`${Number(expires) + 1}.${signature}`), false);
  assert.equal(validSession(`${expires}.${"A".repeat(43)}`), false);
  assert.equal(validSession(undefined), false);
  process.env.SESSION_SECRET = "y".repeat(40);
  assert.equal(validSession(value), false);
});

test("only the right password passes, and a broken hash lets nobody in", () => {
  const salt = "ab".repeat(16);
  const stored = `${salt}:${scryptSync("correct horse", salt, 32).toString("hex")}`;
  assert.equal(rightPassword("correct horse", stored), true);
  assert.equal(rightPassword("wrong", stored), false);
  assert.equal(rightPassword("", stored), false);
  assert.equal(rightPassword("correct horse", ""), false);
  assert.equal(rightPassword("correct horse", stored.slice(0, 40)), false);
});

test("sign-in only returns to pages on this site", () => {
  assert.equal(safeNext("/boxers?q=a"), "/boxers?q=a");
  for (const bad of ["//evil.com", "/\\evil.com", "https://evil.com", "/login", undefined]) assert.equal(safeNext(bad), "/");
});
