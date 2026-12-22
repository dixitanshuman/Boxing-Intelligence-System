"use client";
import { useActionState } from "react";
import { Glove } from "@/components/ring";
import { signIn } from "./actions";

export function LoginForm({ next }: { next: string }) {
  const [message, action, pending] = useActionState(signIn, "");
  return (
    <form action={action}>
      <div className="touch"><Glove className="left" /><Glove className="right" /></div>
      <h1>Boxing Intelligence</h1>
      <p>Indian boxing results, for coaches and high-performance staff.</p>
      {message && <p role="alert">{message}</p>}
      <input type="hidden" name="next" value={next} />
      <label className="field">Site password<input name="password" type="password" autoComplete="current-password" required autoFocus maxLength={200} /></label>
      <button type="submit" disabled={pending}>{pending ? "Signing in" : "Sign in"}</button>
    </form>
  );
}
