import type { Metadata } from "next";
import Link from "next/link";
import { Filters, Select } from "@/components/filters";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { query } from "@/lib/db";
import { eventName, month, num, pick, type Params } from "@/lib/format";

export const metadata: Metadata = { title: "Competitions" };

export default async function Events({ searchParams }: { searchParams: Promise<Params> }) {
  const p = await searchParams;
  const scope = pick(p.scope, ["", "international", "national"], "");
  const india = pick(p.india, ["", "yes"], "");
  const rows = await query<{ competition_id: number; name: string; scope: string; age_level: string; gender: string; month: string; coverage: string; bouts_loaded: number; india_bouts: number }>(
    `SELECT * FROM boxing.competitions WHERE ($1 = '' OR scope = $1) AND ($2 = '' OR india_bouts > 0) ORDER BY month DESC, date_from DESC NULLS LAST, competition_id DESC`, [scope, india]);
  const years = Object.entries(Object.groupBy(rows, (r) => r.month.slice(0, 4))).sort(([a], [b]) => b.localeCompare(a));
  return (
    <Shell>
      <div className="head"><h1>Competitions</h1><p className="lede">Medallists, brackets and bouts for each competition. Those marked partial have gaps in the published results and stay out of every total. <Info topic="coverage" /></p></div>
      <Filters>
        <Select name="scope" label="Type" value={scope} options={[["", "All competitions"], ["international", "International"], ["national", "National"]]} />
        <Select name="india" label="India" value={india} options={[["", "With or without India"], ["yes", "India boxed"]]} />
      </Filters>
      {years.map(([year, list]) => <section key={year} style={{ marginTop: "2rem" }}><h2 style={{ marginBottom: ".7rem" }}>{year}</h2>
        <div className="events">{list!.map((e) => <Link key={e.competition_id} href={`/events/${e.competition_id}`}>
          <span><strong>{eventName(e.name)}</strong> {e.coverage !== "complete" && <span className="tag">{e.coverage}</span>}<span className="sub">{month(e.month)}, {e.age_level === "Unknown" ? "mixed ages" : e.age_level}, {e.gender.toLowerCase()}</span></span>
          <span className="muted">{e.scope === "national" ? "National" : e.india_bouts ? `India: ${e.india_bouts}` : "No India"}</span>
          <span className="n">{num(e.bouts_loaded)} bouts</span></Link>)}</div></section>)}
    </Shell>
  );
}
