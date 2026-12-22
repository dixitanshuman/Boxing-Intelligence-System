"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useId, useState } from "react";

interface Hit { id: number; name: string; detail: string }

export function BoxerPicker({ corner, label, current }: { corner: "a" | "b"; label: string; current: string }) {
  const router = useRouter();
  const params = useSearchParams();
  const listId = useId();
  const [text, setText] = useState(current);
  const [typed, setTyped] = useState(false);
  const [hits, setHits] = useState<Hit[]>([]);
  const [active, setActive] = useState(0);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!typed || text.trim().length < 2) { setHits([]); return; }
    const stop = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const answer = await fetch(`/api/search?q=${encodeURIComponent(text)}`, { signal: stop.signal });
        if (!answer.ok) throw new Error(String(answer.status));
        setHits(await answer.json()); setActive(0); setFailed(false);
      } catch { if (!stop.signal.aborted) setFailed(true); }
    }, 180);
    return () => { clearTimeout(timer); stop.abort(); };
  }, [text, typed]);

  const choose = (hit: Hit) => {
    const next = new URLSearchParams(params);
    next.set(corner, String(hit.id));
    setText(hit.name); setTyped(false); setHits([]);
    router.push(`/compare?${next}`, { scroll: false });
  };
  const open = typed && hits.length > 0;
  return (
    <div className={`combo field ${corner}`}>
      <label htmlFor={`${listId}-input`}>{label}</label>
      <input id={`${listId}-input`} role="combobox" aria-expanded={open} aria-controls={listId} aria-autocomplete="list" autoComplete="off"
        aria-activedescendant={open ? `${listId}-${active}` : undefined} value={text} placeholder="Type a boxer's name"
        onFocus={(e) => e.target.select()} onBlur={() => setTimeout(() => setHits([]), 150)}
        onChange={(e) => { setText(e.target.value); setTyped(true); }}
        onKeyDown={(e) => {
          if (!open) return;
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((active + 1) % hits.length); }
          if (e.key === "ArrowUp") { e.preventDefault(); setActive((active - 1 + hits.length) % hits.length); }
          if (e.key === "Enter") { e.preventDefault(); choose(hits[active]!); }
          if (e.key === "Escape") setHits([]);
        }} />
      {failed && <span role="alert">Search didn&apos;t answer. Reload the page and try again.</span>}
      <ul id={listId} role="listbox" hidden={!open} aria-label={label}>
        {hits.map((h, i) => (
          <li key={h.id} id={`${listId}-${i}`} role="option" aria-selected={i === active} onMouseDown={(e) => { e.preventDefault(); choose(h); }}>
            {h.name}<span className="sub">{h.detail}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
