"use client";
export default function Failed({ reset }: { reset: () => void }) {
  return <main className="wrap"><div className="head"><h1>This page didn&apos;t load</h1><p className="lede">The results database didn&apos;t answer. Your data is safe; try again in a moment.</p></div><button onClick={reset}>Try again</button></main>;
}
