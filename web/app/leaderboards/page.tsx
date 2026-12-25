import type { Metadata } from "next";
import Link from "next/link";
import { Board } from "@/components/board";
import { Filters, Select, WeightSelect } from "@/components/filters";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Boxer, LA28Mark, classKey } from "@/components/ui";
import { query } from "@/lib/db";
import { AGE_GROUPS, PLACES, eventName, id, month, num, one, personName, pick, points, teamName, type Params } from "@/lib/format";
import { inLA28 } from "@/lib/la28";
import { pickWeight, weightFilter } from "@/lib/weight";

export const metadata: Metadata = { title: "Leaderboards" };
const PAGE = 50;

interface Leader {
  athlete_id: number; display_name: string; gender: string; home_team: string | null; identity_status: string | null; weight_class: string; age_group: string;
  points: number; intl: number; national: number; events: number; rank: number; total: number;
}
interface Finish {
  athlete_id: number; competition_id: number; name: string; month: string; gender: string; age_group: string; weight_class: string; place: number; coverage: string;
  covers: string | null; first_points: number | null; share: number | null; points: number | null;
}

export default async function Leaderboards({ searchParams }: { searchParams: Promise<Params> }) {
  const p = await searchParams;
  const age = pick(p.age, ["All", ...AGE_GROUPS], "Elite");
  const gender = pick(p.gender, ["All", "F", "M"], "All");
  const seen = pick(p.seen, ["recent", "all"], "recent");
  const weight = pickWeight(one(p.weight), age);
  const page = Math.max(1, Math.min(id(p.page) ?? 1, 1000));

  const inWeight = weightFilter(weight, age, 6);
  const rows = await query<Leader>(
    `SELECT *, rank() OVER (ORDER BY points DESC) AS rank, count(*) OVER () AS total FROM (
       SELECT a.athlete_id, a.display_name, a.gender, a.home_team, a.identity_status, a.last_seen, s.weight_class, s.age_group, p.*
       FROM boxing.athletes a JOIN boxing.athlete_summary s USING (athlete_id)
       CROSS JOIN LATERAL (SELECT sum(v.points)::int AS points, coalesce(sum(v.points) FILTER (WHERE v.scope = 'international'), 0)::int AS intl,
           coalesce(sum(v.points) FILTER (WHERE v.scope = 'national'), 0)::int AS national, count(*) FILTER (WHERE v.points > 0) AS events
         FROM boxing.v_index_points v WHERE v.athlete_id = a.athlete_id) p
       WHERE a.is_indian AND p.points > 0) x
     WHERE ($1 = 'All' OR age_group = $1) AND ($2 = 'All' OR gender = $2) AND ($3 = 'all' OR last_seen > (SELECT max(bout_date) - 730 FROM boxing.bouts)) AND ${inWeight.sql}
     ORDER BY points DESC, athlete_id LIMIT $4 OFFSET $5`, [age, gender, seen, PAGE, (page - 1) * PAGE, ...inWeight.values]);
  const finishes = await query<Finish>(
    `SELECT p.athlete_id, c.competition_id, c.name, c.month, p.gender, p.age_group, p.weight_class, p.place, p.coverage, t.covers, t.first_points, s.share::float8 AS share, v.points
     FROM boxing.placings p JOIN boxing.competitions c USING (competition_id)
     LEFT JOIN boxing.v_index_points v ON p.coverage <> 'partial' AND v.athlete_id = p.athlete_id AND v.competition_id = p.competition_id AND v.age_group = p.age_group
     LEFT JOIN boxing.scoring_tiers t ON t.tier = v.tier LEFT JOIN boxing.scoring_places s ON s.kind = t.kind AND s.place = p.place
     WHERE p.athlete_id = ANY($1) ORDER BY v.points DESC NULLS LAST, c.month DESC, c.competition_id DESC`, [rows.map((r) => r.athlete_id)]);
  const of = Map.groupBy(finishes, (f) => f.athlete_id);
  const total = rows[0]?.total ?? 0;
  const to = (n: number) => `/leaderboards?${new URLSearchParams({ age, gender, weight, seen, page: String(n) })}`;

  return (
    <Shell>
      <div className="head"><h1>Leaderboards</h1><p className="lede">Indian boxers ranked by VBF&apos;s Boxing Scoring Index: what they won and how big the event was. Open a boxer to see every competition behind the total. For who to watch next, see <Link href="/talent">Talent ID</Link>.</p></div>
      <Filters>
        <Select name="age" label="Latest age group" value={age} options={[["All", "All age groups"], ...AGE_GROUPS.map((a) => [a, a] as [string, string])]} />
        <Select name="gender" label="Boxers" value={gender} options={[["All", "Women and men"], ["F", "Women"], ["M", "Men"]]} />
        <WeightSelect value={weight} age={age} />
        <Select name="seen" label="Last boxed" value={seen} options={[["recent", "In the last 24 months"], ["all", "Any time since Dec 2022"]]} />
      </Filters>
      <p className="explain"><span>Leaderboards <Info topic="leaderboards" /></span><span>Points system <Info topic="points" /></span><span>Weight ranges <Info topic="weights" /></span></p>
      {rows.length === 0 ? <p className="empty">No boxers with points match these choices. Try another weight or age group.</p> : <>
        <p className="note" style={{ marginBottom: ".8rem" }}>{num(total)} boxers with points</p>
        <Board key={to(page)} columns={8} head={<><th className="n">Rank</th><th>Boxer</th><th className="hide-s">Weight</th><th className="hide-s">Age group</th><th className="n hide-s">International</th><th className="n hide-s">National</th><th className="n hide-s">Scoring events</th><th className="n">Points</th></>}
          rows={rows.map((r) => ({ id: r.athlete_id, name: personName(r.display_name),
            cells: <><td className="n">{r.rank}</td>
              <td><Boxer id={r.athlete_id} name={r.display_name} />{r.identity_status === "unsure" && <> <span className="tag">identity unsure</span></>}<span className="sub">{r.gender === "F" ? "Women" : "Men"}<span className="only-s"> {r.weight_class}</span>{r.home_team && `, ${teamName(r.home_team)}`}</span></td>
              <td className="nowrap hide-s">{r.weight_class}{inLA28(r.gender, r.weight_class, r.age_group) && <LA28Mark />}</td><td className="nowrap hide-s">{r.age_group}</td>
              <td className="n hide-s">{r.intl ? points(r.intl) : "–"}</td><td className="n hide-s">{r.national ? points(r.national) : "–"}</td><td className="n hide-s">{r.events}</td><td className="n"><strong>{points(r.points)}</strong></td></>,
            detail: <Breakdown total={r.points} finishes={of.get(r.athlete_id) ?? []} /> }))} />
        {total > PAGE && <nav className="pager" aria-label="Pages">
          {page > 1 && <Link className="btn" href={to(page - 1)}>Previous</Link>}<span>Page {page} of {Math.ceil(total / PAGE)}</span>{page * PAGE < total && <Link className="btn" href={to(page + 1)}>Next</Link>}</nav>}
      </>}
    </Shell>
  );
}

const why = (f: Finish) => f.coverage === "partial" ? "partial results, not counted" : !f.first_points ? "gives no points" : "no points for this finish";

const Breakdown = ({ finishes, total }: { finishes: Finish[]; total: number }) => (
  <table><thead><tr><th>Competition</th><th>Finish</th><th className="n hide-s">Event value</th><th className="n hide-s">Share</th><th className="n">Points</th></tr></thead>
    <tbody>{finishes.map((f) => <tr key={`${f.competition_id}${classKey(f)}`} className={f.points ? undefined : "muted"}>
      <td><Link href={`/events/${f.competition_id}?class=${encodeURIComponent(classKey(f))}`}>{eventName(f.name)}</Link><span className="sub">{month(f.month)}, {f.age_group} {f.weight_class}</span></td>
      <td>{PLACES[f.place] ?? `Place ${f.place}`}{f.covers && <span className="sub hide-s">{f.covers}</span>}</td>
      <td className="n hide-s">{f.first_points ? points(f.first_points) : "–"}</td><td className="n hide-s">{f.points ? `${Math.round(f.share! * 100)}%` : "–"}</td>
      <td className="n">{f.points ? points(f.points) : <>0<span className="sub wrap-s">{why(f)}</span></>}</td></tr>)}</tbody>
    <tfoot><tr><th scope="row" colSpan={2}>Total</th><td className="hide-s" colSpan={2} /><td className="n"><strong>{points(total)}</strong></td></tr></tfoot></table>);
