"use client";
import { useRouter, usePathname } from "next/navigation";
import { useTransition, type FormEvent, type ReactNode } from "react";

/** A plain GET form that also applies itself as soon as a choice changes. */
export function Filters({ children }: { children: ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const [pending, start] = useTransition();
  const apply = (form: HTMLFormElement) => {
    const chosen = new URLSearchParams();
    for (const [key, value] of new FormData(form)) if (typeof value === "string" && value) chosen.set(key, value);
    start(() => router.replace(`${path}?${chosen}`, { scroll: false }));
  };
  return (
    <form className="filters" aria-busy={pending} onSubmit={(e: FormEvent<HTMLFormElement>) => { e.preventDefault(); apply(e.currentTarget); }}
      onChange={(e) => { if (e.target instanceof HTMLSelectElement) apply(e.currentTarget); }}>
      {children}
      <button type="submit">{pending ? "Loading" : "Show"}</button>
    </form>
  );
}

export function Select({ name, label, value, options }: { name: string; label: string; value: string; options: [string, string][] }) {
  return (
    <label>{label}
      <select name={name} defaultValue={value} key={value}>{options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}</select>
    </label>
  );
}
