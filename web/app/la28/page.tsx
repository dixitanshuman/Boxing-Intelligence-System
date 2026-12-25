import type { Metadata } from "next";
import Link from "next/link";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Boxer } from "@/components/ui";
import { query } from "@/lib/db";
import { pct } from "@/lib/format";
import { LA28, NOT_AT_LA28, QUALIFIERS } from "@/lib/la28";

export const metadata: Metadata = { title: "LA 2028" };

interface Leader { athlete_id: number; display_name: string; gender: string; weight_class: string; rating: number; identity_status: string | null }

export default async function Road() {
  const [records, leaders] = await Promise.all([
    query<{ gender: string; weight_class: string; bouts: number; wins: number }>(
      `SELECT gender, weight_class, count(*) AS bouts, count(*) FILTER (WHERE result = 'W') AS wins FROM boxing.v_corners
       WHERE scope = 'international' AND team = 'IND' AND counted AND age_group = 'Elite' AND month >= '2025' GROUP BY 1, 2`),
    query<Leader>(
      `SELECT * FROM (SELECT a.athlete_id, a.display_name, a.gender, a.identity_status, s.weight_class, r.rating,
         row_number() OVER (PARTITION BY a.gender, s.weight_class ORDER BY r.rating DESC, a.athlete_id) AS n
       FROM boxing.athletes a JOIN boxing.athlete_summary s USING (athlete_id) JOIN boxing.athlete_rating r USING (athlete_id)
       WHERE a.is_indian AND s.age_group IN ('Elite', 'U22/U23', 'Youth U19') AND r.rated_bouts >= 2 AND a.last_seen > (SELECT max(bout_date) - 365 FROM boxing.bouts)) x
       WHERE n <= 3 ORDER BY n`),
  ]);
  const record = (g: string, w: string) => records.find((r) => r.gender === g && r.weight_class === w);
  const top = (g: string, w: string) => leaders.filter((l) => l.gender === g && l.weight_class === w);
  const names = (list: Leader[]) => list.length === 0 ? <span className="muted">None in the last 12 months</span> :
    <ol className="names">{list.map((l) => <li key={l.athlete_id}><Boxer id={l.athlete_id} name={l.display_name} /> <span className="muted">{Math.round(l.rating)}</span>{l.identity_status === "unsure" && <> <span className="tag">identity unsure</span></>}</li>)}</ol>;

  return (
    <Shell>
      <div className="head"><h1>Road to LA 2028</h1><p className="lede">Fourteen Olympic weight classes, seven for women and seven for men, and where India stands in each.</p></div>
      {(["F", "M"] as const).map((g) => (
        <section className={g === "M" ? "section" : undefined} key={g}><header><h2>{g === "F" ? "Women" : "Men"} <Info topic="la28" /></h2></header>
          <ul className="classes">{LA28.filter((c) => c.gender === g).map((c) => {
            const r = record(g, c.weight);
            return <li className="panel" key={c.weight}>
              <h3>{c.weight}</h3><p className="sub">{c.weight.includes("+") ? `Over ${c.from}kg` : `Over ${c.from}kg, up to ${c.weight}`}. {c.places} places</p>
              <p className="rate"><b>{r ? pct(r.wins, r.bouts) : "–"}</b> {r ? `won, ${r.wins} of ${r.bouts}` : "no bouts on file"}</p>
              <h4>Highest-rated Indians</h4>{names(top(g, c.weight))}
            </li>; })}</ul></section>))}
      <p className="note" style={{ marginTop: "1rem" }}>Win rates are elite international bouts since January 2025. Names are boxers whose latest class this is, seen in the last 12 months, ranked by <Link href="/data#rating">strength rating</Link>. This is not a selection order.</p>

      <section className="section"><header><h2>Not at LA 2028 <Info topic="la28" /></h2><p>World Boxing has ten classes per gender and LA28 has seven. Boxers in these six must enter another class to reach the Games.</p></header>
        <div className="panel scroll"><table><thead><tr><th>Class</th><th>LA28 class to enter</th><th>India&apos;s win rate</th><th>Highest-rated Indians</th></tr></thead>
          <tbody>{NOT_AT_LA28.map((c) => { const r = record(c.gender, c.weight); return <tr key={c.gender + c.weight}><td className="nowrap"><strong>{c.gender === "F" ? "Women" : "Men"} {c.weight}</strong></td><td>{c.move}</td>
            <td className="nowrap">{r ? <>{pct(r.wins, r.bouts)} <span className="muted">of {r.bouts}</span></> : "–"}</td><td>{names(top(c.gender, c.weight))}</td></tr>; })}</tbody></table></div></section>

      <section className="section"><header><h2>How India can qualify <Info topic="qualifying" /></h2><p>One boxer per class for each country. A country stops entering a class once it holds that place.</p></header>
        <ol className="route">{QUALIFIERS.map((q) => <li key={q.name}><strong>{q.name}</strong><span>{q.where}, {q.when}</span><span>{q.places}</span></li>)}</ol>
        <div className="two" style={{ marginTop: "1.5rem" }}>{(["F", "M"] as const).map((g) => <div className="panel scroll" key={g}><h3>{g === "F" ? "Women" : "Men"}: places per event</h3><table>
          <thead><tr><th>Class</th><th className="n">Worlds</th><th className="n">Asia</th><th className="n">Rome</th><th className="n">Budapest</th></tr></thead>
          <tbody>{LA28.filter((c) => c.gender === g).map((c) => <tr key={c.weight}><td>{c.weight}</td><td className="n">{c.worlds}</td><td className="n">{c.asia}</td><td className="n">{c.first}</td><td className="n">{c.last}</td></tr>)}</tbody></table></div>)}</div>
        <p className="note" style={{ marginTop: "1rem" }}>Boxers must be born from 1 January 1988 to 31 December 2009. Other continents&apos; qualifiers, host places and universality places make up the rest of each class. Source: <a href="https://stillmed.olympics.com/media/Documents/Olympic-Games/LA28/BOX-LA28-Qualification-System.pdf" rel="noreferrer" target="_blank">LA28 qualification system, 6 November 2026 (PDF)</a>. Dates can still change.</p></section>
    </Shell>
  );
}
