import type { Metadata } from "next";
import Link from "next/link";
import { Filters, Select, WeightSelect } from "@/components/filters";
import { Glove } from "@/components/ring";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Boxer, LA28Mark } from "@/components/ui";
import { query } from "@/lib/db";
import { AGE_GROUPS, month, num, one, pick, points, teamName, type Params } from "@/lib/format";
import { inLA28 } from "@/lib/la28";
import { pickWeight, weightFilter } from "@/lib/weight";

export const metadata: Metadata = { title: "Talent ID" };

const VIEWS = { all: "true", abroad: "intl_bouts = 0", climbing: "gain >= 100", finishers: "wins >= 5 AND stoppage_wins >= 0.4 * wins" };
type View = keyof typeof VIEWS;

interface Prospect {
  athlete_id: number; display_name: string; gender: string; home_team: string | null; identity_status: string | null; last_seen: string; weight_class: string; age_group: string;
  bouts: number; wins: number; intl_bouts: number; intl_wins: number; stoppage_wins: number; rating: number; gain: number | null; rated_bouts: number; points: number; score: number; pool: number; total: number;
}

// Percentiles are taken before any filter, so a boxer's score never changes with the choices on the page.
const PROSPECTS = `
  WITH pool AS (
    SELECT a.athlete_id, a.display_name, a.gender, a.home_team, a.identity_status, a.last_seen, s.weight_class, s.age_group, s.bouts, s.wins, s.intl_bouts, s.intl_wins, s.stoppage_wins,
           r.rating, r.rating - r.rating_year_ago AS gain, r.rated_bouts, coalesce(p.points, 0)::int AS points
    FROM boxing.athletes a JOIN boxing.athlete_summary s USING (athlete_id) JOIN boxing.athlete_rating r USING (athlete_id)
    LEFT JOIN (SELECT athlete_id, sum(points) AS points FROM boxing.v_index_points GROUP BY 1) p USING (athlete_id)
    WHERE a.is_indian AND s.age_group = ANY($1) AND r.rated_bouts >= 2 AND a.last_seen > (SELECT max(bout_date) - 730 FROM boxing.bouts)
  ), scored AS (
    SELECT *, 50 * (cume_dist() OVER (PARTITION BY age_group, gender ORDER BY rating) + cume_dist() OVER (PARTITION BY age_group, gender ORDER BY points)) AS score,
           count(*) OVER (PARTITION BY age_group, gender) AS pool
    FROM pool
  )`;

export default async function TalentID({ searchParams }: { searchParams: Promise<Params> }) {
  const p = await searchParams;
  const age = pick(p.age, AGE_GROUPS, "Youth U19");
  const gender = pick(p.gender, ["All", "F", "M"], "All");
  const view = pick(p.view, Object.keys(VIEWS) as View[], "all");
  const classes = await query<Prospect & { n: number }>(`${PROSPECTS} SELECT DISTINCT ON (gender, plus, kg) *, count(*) OVER (PARTITION BY gender, weight_class) AS n
      FROM (SELECT *, weight_class LIKE '%+%' AS plus, substring(weight_class FROM '[0-9.]+')::numeric AS kg FROM scored) x
      WHERE age_group = $2 AND ($3 = 'All' OR gender = $3) ORDER BY gender, plus, kg, score DESC, rating DESC`, [AGE_GROUPS, age, gender]);
  const classNames = [...new Set(classes.map((c) => c.weight_class))].sort((a, b) => Number(a.includes("+")) - Number(b.includes("+")) || parseFloat(a) - parseFloat(b));
  const weight = pickWeight(one(p.weight), age, classNames);
  const inWeight = weightFilter(weight, age, 4);
  const rows = await query<Prospect>(`${PROSPECTS} SELECT *, count(*) OVER () AS total FROM scored WHERE age_group = $2 AND ($3 = 'All' OR gender = $3) AND ${VIEWS[view]} AND ${inWeight.sql}
      ORDER BY score DESC, rating DESC, athlete_id LIMIT 53`, [AGE_GROUPS, age, gender, ...inWeight.values]);
  const top = rows.slice(0, 3);
  const rest = rows.slice(3);

  return (
    <Shell>
      <div className="head"><h1>Talent ID</h1><p className="lede">Indian boxers from under-15 to elite, ranked against others of the same age group and gender, on who they have beaten and what they have won. A shortlist to go and watch, not a verdict. For the points ranking, see <Link href="/leaderboards">Leaderboards</Link>.</p></div>
      <Filters>
        <Select name="age" label="Latest age group" value={age} options={[...AGE_GROUPS].reverse().map((a) => [a, a])} />
        <Select name="gender" label="Boxers" value={gender} options={[["All", "Women and men"], ["F", "Women"], ["M", "Men"]]} />
        <WeightSelect value={weight} age={age} classes={classNames} label="Weight category" />
        <Select name="view" label="Show" value={view} options={[["all", "All prospects"], ["abroad", "Not yet tested abroad"], ["climbing", "Climbing fast"], ["finishers", "Finishers"]]} />
      </Filters>
      <p className="explain"><span>Score <Info topic="score" /></span><span>Rating <Info topic="rating" /></span><span>Points system <Info topic="points" /></span><span>Weight ranges <Info topic="weights" /></span><span>Lists and tags <Info topic="views" /></span><span>How well it works <Info topic="tested" /></span></p>
      <p className="note" style={{ marginBottom: "1.2rem" }}>{{
        all: `Everyone with at least two rated bouts who boxed in the last 24 months on file. ${age === "Elite" ? "Many at the top are already in the India team; choose Not yet tested abroad to find new names." : "The latest youth, junior and sub-junior nationals we hold are from May to August 2025, so check who has moved up since."}`,
        abroad: "Strong at home with no counted international bout yet. Selection hides these boxers, so start here for new names.",
        climbing: "Strength rating up by 100 or more in 12 months. For boxers with few bouts, some of that is noise.",
        finishers: "At least five wins, with 40% or more inside the distance.",
      }[view]}</p>
      {rows.length === 0 ? <p className="empty">No boxers match these choices. Try another weight, another age group or all prospects.</p> : <>
        <ol className="prospects">{top.map((b, i) => (
          <li key={b.athlete_id} className="boxer-card">
            <Glove /><span className="place">{i + 1}</span>
            <h2><Boxer id={b.athlete_id} name={b.display_name} /></h2>
            <p>{[b.gender === "F" ? "Women" : "Men", b.weight_class, teamName(b.home_team)].filter(Boolean).join(", ")}. Last seen {month(b.last_seen)}</p>
            <p><Tags b={b} /></p>
            <dl><div><dt>Score</dt><dd>{Math.round(b.score)}</dd></div><div><dt>Rating</dt><dd>{Math.round(b.rating)}</dd></div><div><dt>Points</dt><dd>{points(b.points)}</dd></div><div><dt>Won, lost</dt><dd>{b.wins}–{b.bouts - b.wins}</dd></div><div><dt>Abroad</dt><dd>{b.intl_bouts ? `${b.intl_wins}–${b.intl_bouts - b.intl_wins}` : "–"}</dd></div></dl>
          </li>))}</ol>
        {rest.length > 0 && <div className="panel scroll" style={{ marginTop: "1.5rem" }}><table>
          <thead><tr><th className="n">Rank</th><th>Boxer</th><th>Weight</th><th>Score <Info topic="score" /></th><th className="n">Rating <Info topic="rating" /></th><th className="n">12 months</th><th className="n">Points <Info topic="points" /></th><th className="n">Record</th><th className="n">Abroad</th><th>Last seen</th></tr></thead>
          <tbody>{rest.map((b, i) => (
            <tr key={b.athlete_id}><td className="n">{i + 4}</td>
              <td><Boxer id={b.athlete_id} name={b.display_name} /> <Tags b={b} /><span className="sub">{b.gender === "F" ? "Women" : "Men"}{b.home_team && `, ${teamName(b.home_team)}`}</span></td>
              <td className="nowrap">{b.weight_class}</td>
              <td className="nowrap"><span className="meter" aria-hidden><span style={{ width: `${b.score}%` }} /></span>{Math.round(b.score)}</td>
              <td className="n">{Math.round(b.rating)}</td><td className="n">{b.gain === null ? <span className="muted">new</span> : b.gain === 0 ? "–" : `${b.gain >= 0 ? "+" : "−"}${Math.abs(Math.round(b.gain))}`}</td>
              <td className="n">{points(b.points)}</td><td className="n">{b.wins}–{b.bouts - b.wins}</td><td className="n">{b.intl_bouts ? `${b.intl_wins}–${b.intl_bouts - b.intl_wins}` : "–"}</td><td className="nowrap">{month(b.last_seen)}</td></tr>))}</tbody>
        </table></div>}
        {rows[0]!.total > rows.length && <p className="note" style={{ marginTop: ".8rem" }}>Showing the first {rows.length} of {num(rows[0]!.total)}. Use the filters to narrow the list.</p>}
      </>}

      <section className="section"><header><h2>Depth by weight class <Info topic="depth" /></h2><p>The highest-scoring {age} boxer in each class and how many active boxers we hold in that class.</p></header>
        <div className="two">{(["F", "M"] as const).filter((g) => classes.some((c) => c.gender === g)).map((g) => <div className="panel" key={g}><h3>{g === "F" ? "Women" : "Men"}</h3><table>
          <thead><tr><th>Class</th><th>Top prospect</th><th className="n">Score</th><th className="n">Boxers</th></tr></thead>
          <tbody>{classes.filter((c) => c.gender === g).map((c) => <tr key={c.weight_class}><td className="nowrap">{c.weight_class}{inLA28(g, c.weight_class, age) && <LA28Mark />}</td><td><Boxer id={c.athlete_id} name={c.display_name} /><span className="sub">{teamName(c.home_team)}</span></td><td className="n">{Math.round(c.score)}</td><td className="n">{c.n}</td></tr>)}</tbody></table></div>)}</div></section>

    </Shell>
  );
}


const Tags = ({ b }: { b: Prospect }) => <span className="tags">
  {inLA28(b.gender, b.weight_class, b.age_group) && <LA28Mark />}
  {b.identity_status === "unsure" && <span className="tag">identity unsure</span>}
  {b.rated_bouts < 5 && <span className="tag">few bouts</span>}
  {b.intl_bouts === 0 && <span className="tag">untested abroad</span>}
  {b.gain !== null && b.gain >= 100 && <span className="tag">climbing</span>}
  {b.wins >= 5 && b.stoppage_wins >= 0.4 * b.wins && <span className="tag">finisher</span>}
</span>;
