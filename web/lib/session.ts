import { createHmac, scryptSync, timingSafeEqual } from "node:crypto";

export const COOKIE = "boxing_session";
export const SESSION_SECONDS = 30 * 24 * 60 * 60;

function secret(): string {
  const value = process.env.SESSION_SECRET;
  if (!value || value.length < 32) throw new Error("SESSION_SECRET is missing or shorter than 32 characters");
  return value;
}

const sign = (expires: string) => createHmac("sha256", secret()).update(`session:${expires}`).digest("base64url");

/** `<expiry in seconds>.<signature>`. Changing SESSION_SECRET signs everybody out. */
export function newSession(now = Date.now()): string {
  const expires = String(Math.floor(now / 1000) + SESSION_SECONDS);
  return `${expires}.${sign(expires)}`;
}

export function validSession(value: string | undefined, now = Date.now()): boolean {
  const match = /^(\d{10})\.([\w-]{43})$/.exec(value ?? "");
  if (!match) return false;
  const given = Buffer.from(match[2]!);
  const expected = Buffer.from(sign(match[1]!));
  return given.length === expected.length && timingSafeEqual(given, expected) && Number(match[1]) > now / 1000;
}

/** Compares with SITE_PASSWORD_HASH, `<salt>:<32-byte scrypt key>` in hex. An unreadable hash lets nobody in. */
export function rightPassword(given: string, stored = process.env.SITE_PASSWORD_HASH ?? ""): boolean {
  const match = /^([0-9a-f]{32}):([0-9a-f]{64})$/.exec(stored);
  if (!match || given.length === 0 || given.length > 200) return false;
  return timingSafeEqual(scryptSync(given, match[1]!, 32), Buffer.from(match[2]!, "hex"));
}

/** Where to go after signing in. Only paths on this site. */
export function safeNext(value: unknown): string {
  return typeof value === "string" && /^\/(?![/\\])[^\\\s]*$/.test(value) && !value.startsWith("/login") ? value : "/";
}
