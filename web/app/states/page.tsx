import type { Metadata } from "next";
import { Filters, Select } from "@/components/filters";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Medals } from "@/components/ui";
import { query } from "@/lib/db";
import { AGE_GROUPS, pick, teamName, type Params } from "@/lib/format";

export const metadata: Metadata = { title: "States" };

export default async function States({ searchParams }: { searchParams: Promise<Params> }) {
  const p = await searchParams;
  const age = pick(p.age, ["All", ...AGE_GROUPS], "All");
  const gender = pick(p.gender, ["All", "F", "M"], "All");
  const year = pick(p.year, ["All", "2026", "2025", "2024", "2023"], "All");
  const rows = await query<{ team: string; g: number; s: number; b: number; boxers: number; events: number }>(
    `SELECT CASE p.team WHEN 'BEN' THEN 'WB' ELSE p.team END AS team, count(*) FILTER (WHERE place = 1) AS g, count(*) FILTER (WHERE place = 2) AS s, count(*) FILTER (WHERE place = 3) AS b,
       count(DISTINCT athlete_id) FILTER (WHERE place <= 3) AS boxers
     FROM boxing.placings p JOIN boxing.competitions c USING (competition_id)
     WHERE c.scope = 'national' AND p.coverage <> 'partial' AND p.team IS NOT NULL AND ($1 = 'All' OR p.age_group = $1) AND ($2 = 'All' OR p.gender = $2) AND ($3 = 'All' OR left(c.month, 4) = $3)
     GROUP BY 1 HAVING count(*) FILTER (WHERE place <= 3) > 0 ORDER BY g DESC, s DESC, b DESC, team`, [age, gender, year]);
  const top = Math.max(1, ...rows.map((r) => r.g + r.s + r.b));
  return (
    <Shell>
      <div className="head"><h1>States and units</h1><p className="lede">Medals at national events, ranked by gold. Services, Railways and All India Police enter their own teams, so their boxers&apos; home states get no credit here.</p></div>
      <Filters>
        <Select name="age" label="Age group" value={age} options={[["All", "All age groups"], ...AGE_GROUPS.map((a) => [a, a] as [string, string])]} />
        <Select name="gender" label="Boxers" value={gender} options={[["All", "Women and men"], ["F", "Women"], ["M", "Men"]]} />
        <Select name="year" label="Year" value={year} options={[["All", "All years"], ...["2026", "2025", "2024", "2023"].map((y) => [y, y] as [string, string])]} />
      </Filters>
      {rows.length === 0 ? <p className="empty">No national medals on file for these choices.</p> : <div className="panel scroll"><table>
        <thead><tr><th className="n">Rank</th><th>State or unit</th><th>Medals <Info topic="states" /></th><th className="hide-s" style={{ width: "34%" }}>Share of colours <Info topic="states" /></th><th className="n">Medallists</th></tr></thead>
        <tbody>{rows.map((r, i) => <tr key={r.team}><td className="n">{i + 1}</td><td><strong>{teamName(r.team)}</strong></td><td><Medals g={r.g} s={r.s} b={r.b} /></td>
          <td className="hide-s"><span style={{ display: "flex", gap: 2, height: 12, width: `${(100 * (r.g + r.s + r.b)) / top}%` }} aria-hidden>{([["g", r.g], ["s", r.s], ["z", r.b]] as const).map(([k, n]) => n > 0 && <span key={k} className={k} style={{ flex: `${n} 0 0`, borderRadius: 2 }} />)}</span></td>
          <td className="n">{r.boxers}</td></tr>)}</tbody></table></div>}
    </Shell>
  );
}
