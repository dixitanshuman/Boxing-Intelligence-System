import type { Metadata } from "next";
import Link from "next/link";
import { Shell } from "@/components/shell";
import { query } from "@/lib/db";
import { day, eventName, month, num } from "@/lib/format";

export const metadata: Metadata = { title: "How the data is counted" };

export default async function Data() {
  const [coverage, partial, [people], [load]] = await Promise.all([
    query<{ coverage: string; events: number; bouts: number }>("SELECT coverage, count(*) AS events, sum(bouts_loaded) AS bouts FROM boxing.competitions GROUP BY 1 ORDER BY 1"),
    query<{ competition_id: number; name: string; month: string; coverage: string }>("SELECT competition_id, name, month, coverage FROM boxing.competitions WHERE coverage <> 'complete' ORDER BY month DESC"),
    query<{ indian: number; unsure: number }>("SELECT count(*) FILTER (WHERE is_indian) AS indian, count(*) FILTER (WHERE identity_status = 'unsure') AS unsure FROM boxing.athletes"),
    query<{ loaded_at: string }>("SELECT to_char(loaded_at AT TIME ZONE 'Asia/Kolkata', 'YYYY-MM-DD') AS loaded_at FROM ops.load_runs ORDER BY run_id DESC LIMIT 1"),
  ]);
  return (
    <Shell>
      <div className="head"><h1>How the data is counted</h1><p className="lede">The results come from the official result books, cleaned and checked. Last loaded {day(load?.loaded_at ?? null)}.</p></div>
      <div className="two">
        <div className="panel"><h3>Events</h3><table><thead><tr><th>Results on file</th><th className="n">Events</th><th className="n">Bouts</th></tr></thead><tbody>
          {coverage.map((c) => <tr key={c.coverage}><td style={{ textTransform: "capitalize" }}>{c.coverage}</td><td className="n">{c.events}</td><td className="n">{num(c.bouts)}</td></tr>)}</tbody></table></div>
        <div className="panel" style={{ display: "grid", gap: ".8rem" }}><h3>Rules</h3>
          <p><strong>Win rates</strong> use contested bouts with a winner. Walkovers and no contests are shown but not counted.</p>
          <p><strong>Partial events</strong> stay out of every total, including medals.</p>
          <p><strong>Same name, different boxer:</strong> many result sheets print one word for a name. {num(people!.unsure)} of {num(people!.indian)} Indian boxers are marked unsure and kept separate until someone confirms who they are.</p>
          <p><strong>Age group and weight</strong> on a boxer&apos;s page are from their latest event.</p></div>
      </div>
      <section className="section"><header><h2>Events without complete results</h2></header><div className="panel"><table><tbody>
        {partial.map((e) => <tr key={e.competition_id}><td><Link href={`/events/${e.competition_id}`}>{eventName(e.name)}</Link></td><td>{month(e.month)}</td><td><span className="tag">{e.coverage}</span></td></tr>)}</tbody></table></div></section>
    </Shell>
  );
}
