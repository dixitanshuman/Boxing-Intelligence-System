import type { Metadata } from "next";
import { Filters, Select } from "@/components/filters";
import { Glove } from "@/components/ring";
import { Shell } from "@/components/shell";
import { Boxer, LA28Mark } from "@/components/ui";
import { query } from "@/lib/db";
import { AGE_GROUPS, month, num, pct, pick, teamName, type Params } from "@/lib/format";
import { inLA28 } from "@/lib/la28";

export const metadata: Metadata = { title: "Scouting" };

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
    LEFT JOIN (SELECT athlete_id, sum(points) AS points FROM boxing.v_finish_points GROUP BY 1) p USING (athlete_id)
    WHERE a.is_indian AND s.age_group = ANY($1) AND r.rated_bouts >= 2 AND a.last_seen > (SELECT max(bout_date) - 730 FROM boxing.bouts)
  ), scored AS (
    SELECT *, 50 * (cume_dist() OVER (PARTITION BY age_group, gender ORDER BY rating) + cume_dist() OVER (PARTITION BY age_group, gender ORDER BY points)) AS score,
           count(*) OVER (PARTITION BY age_group, gender) AS pool
    FROM pool
  )`;

export default async function Scouting({ searchParams }: { searchParams: Promise<Params> }) {
  const p = await searchParams;
  const age = pick(p.age, AGE_GROUPS, "Youth U19");
  const gender = pick(p.gender, ["All", "F", "M"], "All");
  const view = pick(p.view, Object.keys(VIEWS) as View[], "all");
  const [rows, classes] = await Promise.all([
    query<Prospect>(`${PROSPECTS} SELECT *, count(*) OVER () AS total FROM scored WHERE age_group = $2 AND ($3 = 'All' OR gender = $3) AND ${VIEWS[view]}
      ORDER BY score DESC, rating DESC, athlete_id LIMIT 53`, [AGE_GROUPS, age, gender]),
    query<Prospect & { n: number }>(`${PROSPECTS} SELECT DISTINCT ON (gender, plus, kg) *, count(*) OVER (PARTITION BY gender, weight_class) AS n
      FROM (SELECT *, weight_class LIKE '%+%' AS plus, substring(weight_class FROM '[0-9.]+')::numeric AS kg FROM scored) x
      WHERE age_group = $2 AND ($3 = 'All' OR gender = $3) ORDER BY gender, plus, kg, score DESC, rating DESC`, [AGE_GROUPS, age, gender]),
  ]);
  const top = rows.slice(0, 3);
  const rest = rows.slice(3);

  return (
    <Shell>
      <div className="head"><h1>Scouting</h1><p className="lede">Indian boxers from under-15 to elite, ranked against others of the same age group and gender, on who they have beaten and what they have won. A shortlist to go and watch, not a verdict.</p></div>
      <Filters>
        <Select name="age" label="Latest age group" value={age} options={[...AGE_GROUPS].reverse().map((a) => [a, a])} />
        <Select name="gender" label="Boxers" value={gender} options={[["All", "Women and men"], ["F", "Women"], ["M", "Men"]]} />
        <Select name="view" label="Show" value={view} options={[["all", "All prospects"], ["abroad", "Not yet tested abroad"], ["climbing", "Climbing fast"], ["finishers", "Finishers"]]} />
      </Filters>
      <p className="note" style={{ marginBottom: "1.2rem" }}>{{
        all: `Everyone with at least two rated bouts who boxed in the last 24 months on file. ${age === "Elite" ? "Many at the top are already in the India team; choose Not yet tested abroad to find new names." : "The latest youth, junior and sub-junior nationals we hold are from May to August 2025, so check who has moved up since."}`,
        abroad: "Strong at home with no counted international bout yet. Selection hides these boxers, so start here for new names.",
        climbing: "Strength rating up by 100 or more in 12 months. For boxers with few bouts, some of that is noise.",
        finishers: "At least five wins, with 40% or more inside the distance.",
      }[view]}</p>
      {rows.length === 0 ? <p className="empty">No boxers match these choices. Try another age group or show all prospects.</p> : <>
        <ol className="prospects">{top.map((b, i) => (
          <li key={b.athlete_id} className="boxer-card">
            <Glove /><span className="place">{i + 1}</span>
            <h2><Boxer id={b.athlete_id} name={b.display_name} /></h2>
            <p>{[b.gender === "F" ? "Women" : "Men", b.weight_class, teamName(b.home_team)].filter(Boolean).join(", ")}. Last seen {month(b.last_seen)}</p>
            <p><Tags b={b} /></p>
            <dl><div><dt>Score</dt><dd>{Math.round(b.score)}</dd></div><div><dt>Rating</dt><dd>{Math.round(b.rating)}</dd></div><div><dt>Won, lost</dt><dd>{b.wins}–{b.bouts - b.wins}</dd></div><div><dt>Abroad</dt><dd>{b.intl_bouts ? `${b.intl_wins}–${b.intl_bouts - b.intl_wins}` : "–"}</dd></div></dl>
          </li>))}</ol>
        {rest.length > 0 && <div className="panel scroll" style={{ marginTop: "1.5rem" }}><table>
          <thead><tr><th className="n">Rank</th><th>Boxer</th><th>Weight</th><th>Score</th><th className="n">Rating</th><th className="n">12 months</th><th className="n">Points</th><th className="n">Record</th><th className="n">Abroad</th><th>Last seen</th></tr></thead>
          <tbody>{rest.map((b, i) => (
            <tr key={b.athlete_id}><td className="n">{i + 4}</td>
              <td><Boxer id={b.athlete_id} name={b.display_name} /> <Tags b={b} /><span className="sub">{b.gender === "F" ? "Women" : "Men"}{b.home_team && `, ${teamName(b.home_team)}`}</span></td>
              <td className="nowrap">{b.weight_class}</td>
              <td className="nowrap"><span className="meter" aria-hidden><span style={{ width: `${b.score}%` }} /></span>{Math.round(b.score)}</td>
              <td className="n">{Math.round(b.rating)}</td><td className="n">{b.gain === null ? <span className="muted">new</span> : b.gain === 0 ? "–" : `${b.gain >= 0 ? "+" : "−"}${Math.abs(Math.round(b.gain))}`}</td>
              <td className="n">{b.points}</td><td className="n">{b.wins}–{b.bouts - b.wins}</td><td className="n">{b.intl_bouts ? `${b.intl_wins}–${b.intl_bouts - b.intl_wins}` : "–"}</td><td className="nowrap">{month(b.last_seen)}</td></tr>))}</tbody>
        </table></div>}
        {rows[0]!.total > rows.length && <p className="note" style={{ marginTop: ".8rem" }}>Showing the first {rows.length} of {num(rows[0]!.total)}. Use the filters to narrow the list.</p>}
      </>}

      <section className="section"><header><h2>Depth by weight class</h2><p>The highest-scoring {age} boxer in each class and how many active boxers we hold in that class.</p></header>
        <div className="two">{(["F", "M"] as const).filter((g) => classes.some((c) => c.gender === g)).map((g) => <div className="panel" key={g}><h3>{g === "F" ? "Women" : "Men"}</h3><table>
          <thead><tr><th>Class</th><th>Top prospect</th><th className="n">Score</th><th className="n">Boxers</th></tr></thead>
          <tbody>{classes.filter((c) => c.gender === g).map((c) => <tr key={c.weight_class}><td className="nowrap">{c.weight_class}{inLA28(g, c.weight_class, age) && <LA28Mark />}</td><td><Boxer id={c.athlete_id} name={c.display_name} /><span className="sub">{teamName(c.home_team)}</span></td><td className="n">{Math.round(c.score)}</td><td className="n">{c.n}</td></tr>)}</tbody></table></div>)}</div></section>

      <section className="section"><header><h2>How the score works</h2></header>
        <div className="two">
          <div className="panel rules">
            <p><strong>Score, 0 to 100:</strong> the average of two standings among active boxers of the same age group and gender, one for strength rating and one for finish points.</p>
            <p><strong>Strength rating:</strong> goes up more for beating a strong boxer than a weak one. Since January 2025 it has picked the winner of 68% of bouts in advance.</p>
            <p><strong>Finish points:</strong> international gold 6, silver 5, bronze 4; national gold 4, silver 3, bronze 2; quarter-final 1. These weights are provisional.</p>
            <p><strong>What it can&apos;t see:</strong> age within the group, growth, technique, training or injury. Birth dates are known for only about 50 Indian boxers, so an older, more mature boxer can look like a talent.</p>
          </div>
          <div className="panel scroll"><h3>Tested on the past</h3><p>Share of {age === "Elite" ? "elite" : "under-15 to under-23"} boxers who later won an international medal.</p>
            <table><thead><tr><th>Lists drawn up in</th><th className="n">Top 10 lists</th><th className="n">Everyone else</th></tr></thead>
              <tbody>{BACKTEST[age === "Elite" ? "elite" : "young"].map(([when, hit, of, others, pool]) => <tr key={when}><td>{when}</td><td className="n">{pct(hit, of)} <span className="muted">{hit} of {of}</span></td><td className="n">{((100 * others) / pool).toFixed(1)}% <span className="muted">{others} of {pool}</span></td></tr>)}</tbody></table>
            <p className="note" style={{ marginTop: ".8rem" }}>Each list used only results from before its date. Recent lists have had less time to win medals. Boxers must be selected to win abroad, and selectors look at the same results, so part of this link is selection.</p></div>
        </div></section>
    </Shell>
  );
}

// From analysis/backtest_scouting.py on the December 2026 data. Run it again after a reload.
const BACKTEST: Record<"young" | "elite", [string, number, number, number, number][]> = {
  young: [["January 2024", 22, 40, 17, 503], ["July 2024", 38, 80, 28, 754], ["January 2025", 29, 80, 17, 774], ["July 2025", 19, 67, 23, 954], ["January 2026", 10, 68, 16, 1124]],
  elite: [["January 2024", 11, 20, 38, 609], ["July 2024", 10, 20, 19, 602], ["January 2025", 10, 20, 19, 543], ["July 2025", 15, 20, 23, 657], ["January 2026", 14, 20, 22, 625]],
};

const Tags = ({ b }: { b: Prospect }) => <span className="tags">
  {inLA28(b.gender, b.weight_class, b.age_group) && <LA28Mark />}
  {b.identity_status === "unsure" && <span className="tag">identity unsure</span>}
  {b.rated_bouts < 5 && <span className="tag">few bouts</span>}
  {b.intl_bouts === 0 && <span className="tag">untested abroad</span>}
  {b.gain !== null && b.gain >= 100 && <span className="tag">climbing</span>}
  {b.wins >= 5 && b.stoppage_wins >= 0.4 * b.wins && <span className="tag">finisher</span>}
</span>;
