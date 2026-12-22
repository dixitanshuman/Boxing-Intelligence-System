"use client";
import { useState } from "react";

/** Rings the bell and changes the lights. The first theme is set before paint by the script in the layout. */
export function ThemeBell() {
  const [rings, setRings] = useState(0);
  const ring = () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    const change = () => { document.documentElement.dataset.theme = next; };
    setRings(rings + 1);
    try { localStorage.setItem("theme", next); } catch { /* private window: the choice lasts for this page */ }
    if (document.startViewTransition && !matchMedia("(prefers-reduced-motion: reduce)").matches) document.startViewTransition(change); else change();
  };
  return (
    <button type="button" className="bell" onClick={ring}>
      <svg key={rings} className={rings ? "swing" : undefined} viewBox="0 0 48 48" aria-hidden>
        <path d="M24 3v7" stroke="currentColor" strokeWidth="4" /><path d="M8 34C8 18 13 9 24 9s16 9 16 25z" fill="#e0ac2b" /><rect x="4" y="33" width="40" height="5" rx="2.500" fill="#b5850f" /><circle className="clapper" cx="24" cy="42" r="4" fill="currentColor" />
      </svg>
      <span className="to-dark">Fight night</span><span className="to-light">Daylight</span>
      <span className="sr"> theme</span>
    </button>
  );
}
