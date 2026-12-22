import type { Metadata } from "next";
import Link from "next/link";
import { Filters, Select } from "@/components/filters";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Boxer, LA28Mark, Medals } from "@/components/ui";
import { query } from "@/lib/db";
import { AGE_GROUPS, id, num, one, pct, pick, teamName, type Params } from "@/lib/format";
import { LA28, inLA28 } from "@/lib/la28";
import { nameFilter } from "@/lib/search";

export const metadata: Metadata = { title: "Boxers" };
const PAGE = 50;
const SORTS = {
  international: "s.intl_gold DESC, s.intl_silver DESC, s.intl_bronze DESC, s.intl_wins DESC, s.wins DESC",
  national: "s.nat_gold DESC, s.nat_silver DESC, s.nat_bronze DESC, s.wins DESC",
  bouts: "s.bouts DESC, s.wins DESC",
  name: "a.display_name",
};

export default async function Boxers({ searchParams }: { searchParams: Promise<Params> }) {
  const p = await searchParams;
  const q = one(p.q) ?? "";
  const gender = pick(p.gender, ["", "F", "M"], "");
  const age = pick(p.age, ["", ...AGE_GROUPS], "");
  const weight = one(p.weight) ?? "";
  const from = pick(p.from, ["india", "others"], "india");
  const sort = pick(p.sort, Object.keys(SORTS) as (keyof typeof SORTS)[], "international");
  const page = Math.max(1, Math.min(id(p.page) ?? 1, 1000));

  const name = nameFilter(q, 8);
  const where = `a.is_indian = $1 AND ($2 = '' OR a.gender = $2) AND ($3 = '' OR s.age_group = $3) AND ($4 = '' OR s.weight_class = $4 OR ($4 = 'la28' AND a.gender || '|' || s.weight_class = ANY($7) AND s.age_group IN ('Elite', 'U22/U23', 'Youth U19')))${name ? ` AND ${name.sql}` : q ? " AND false" : ""}`;
  const [rows, weights] = await Promise.all([
    query<{ athlete_id: number; display_name: string; gender: string; home_team: string | null; nation: string | null; identity_status: string | null; total: number; weight_class: string | null; age_group: string | null; bouts: number; wins: number; intl_bouts: number; intl_gold: number; intl_silver: number; intl_bronze: number; nat_gold: number; nat_silver: number; nat_bronze: number }>(
      `SELECT a.athlete_id, a.display_name, a.gender, a.home_team, a.nation, a.identity_status, s.*, count(*) OVER () AS total
       FROM boxing.athletes a JOIN boxing.athlete_summary s USING (athlete_id) WHERE ${where} ORDER BY ${SORTS[sort]}, a.athlete_id LIMIT $5 OFFSET $6`,
      [from === "india", gender, age, weight, PAGE, (page - 1) * PAGE, LA28.map((c) => `${c.gender}|${c.weight}`), ...(name?.values ?? [])]),
    query<{ weight_class: string }>(`SELECT weight_class FROM boxing.bouts GROUP BY 1 ORDER BY bool_or(is_plus), min(weight_kg)`),
  ]);
  const total = rows[0]?.total ?? 0;
  const to = (n: number) => `/boxers?${new URLSearchParams({ q, gender, age, weight, from, sort, page: String(n) })}`;

  return (
    <Shell>
      <div className="head"><h1>Boxers</h1><p className="lede">Records count contested bouts at events with complete results. Walkovers are not counted as wins.</p></div>
      <Filters>
        <label>Name<input name="q" type="search" defaultValue={q} placeholder="Nikhat Zareen" maxLength={80} /></label>
        <Select name="from" label="From" value={from} options={[["india", "India"], ["others", "Other countries"]]} />
        <Select name="gender" label="Gender" value={gender} options={[["", "Women and men"], ["F", "Women"], ["M", "Men"]]} />
        <Select name="age" label="Latest age group" value={age} options={[["", "Any"], ...AGE_GROUPS.map((a) => [a, a] as [string, string])]} />
        <Select name="weight" label="Latest weight" value={weight} options={[["", "Any"], ["la28", "LA28 classes"], ...weights.map((w) => [w.weight_class, w.weight_class] as [string, string])]} />
        <Select name="sort" label="Sort by" value={sort} options={[["international", "International medals"], ["national", "National medals"], ["bouts", "Most bouts"], ["name", "Name"]]} />
      </Filters>
      {rows.length === 0 ? <p className="empty">No boxers match. Check the spelling, or try one word of the name; result sheets often print only a first name.</p> : <>
        <p className="note" style={{ marginBottom: ".8rem" }}>{num(total)} boxers <Info topic="names" /></p>
        <div className="panel scroll"><table>
          <thead><tr><th>Boxer</th><th>Weight</th><th>Age group</th><th className="n">Won</th><th className="n">Lost</th><th className="n">Win rate <Info topic="win-rate" /></th><th>International <Info topic="medals" /></th>{from === "india" && <th>National</th>}</tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.athlete_id}>
              <td><Boxer id={r.athlete_id} name={r.display_name} /> {r.identity_status === "unsure" && <span className="tag">identity unsure</span>}
                <span className="sub">{r.gender === "F" ? "Women" : "Men"}{", "}{from === "india" ? teamName(r.home_team) || "India" : teamName(r.nation, "international")}</span></td>
              <td className="nowrap">{r.weight_class}{inLA28(r.gender, r.weight_class, r.age_group) && <LA28Mark />}</td><td className="nowrap">{r.age_group}</td><td className="n">{r.wins}</td><td className="n">{r.bouts - r.wins}</td><td className="n">{pct(r.wins, r.bouts)}</td>
              <td><Medals g={r.intl_gold} s={r.intl_silver} b={r.intl_bronze} /></td>{from === "india" && <td><Medals g={r.nat_gold} s={r.nat_silver} b={r.nat_bronze} /></td>}
            </tr>))}</tbody>
        </table></div>
        {total > PAGE && <nav className="pager" aria-label="Pages">
          {page > 1 && <Link className="btn" href={to(page - 1)}>Previous</Link>}<span>Page {page} of {Math.ceil(total / PAGE)}</span>{page * PAGE < total && <Link className="btn" href={to(page + 1)}>Next</Link>}</nav>}
      </>}
    </Shell>
  );
}
