"use server";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { openQuery } from "@/lib/db";
import { COOKIE, SESSION_SECONDS, newSession, rightPassword, safeNext } from "@/lib/session";

const MAX_WRONG_PER_HOUR = 10;
const MAX_WRONG_SITE_PER_HOUR = 300;

export async function signIn(_: string, form: FormData): Promise<string> {
  // Vercel sets this header itself, so a visitor cannot choose their own address.
  const ip = (await headers()).get("x-real-ip") ?? "unknown";
  // The try is written down before the password is checked, so parallel guesses all count.
  const [row] = await openQuery<{ mine: number; all: number; attempt_id: number }>(
    `WITH old AS (DELETE FROM webapp_auth.password_attempts WHERE at < now() - interval '1 day'),
          mine AS (INSERT INTO webapp_auth.password_attempts (ip) VALUES ($1) RETURNING attempt_id)
     SELECT count(*) FILTER (WHERE ip = $1) AS mine, count(*) AS "all", (SELECT attempt_id FROM mine) AS attempt_id
     FROM webapp_auth.password_attempts WHERE at > now() - interval '1 hour'`, [ip]);
  if (!row || row.mine >= MAX_WRONG_PER_HOUR || row.all >= MAX_WRONG_SITE_PER_HOUR) return "Too many wrong tries. Try again in an hour.";
  if (!rightPassword(String(form.get("password") ?? ""))) return "That password isn't right.";

  await openQuery("DELETE FROM webapp_auth.password_attempts WHERE attempt_id = $1", [row.attempt_id]);
  (await cookies()).set(COOKIE, newSession(), {
    httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge: SESSION_SECONDS,
  });
  redirect(safeNext(form.get("next")));
}

export async function signOut() {
  (await cookies()).delete(COOKIE);
  redirect("/login");
}
