import type { Metadata } from "next";
import { Filters, Select } from "@/components/filters";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Split, WinBars } from "@/components/ui";
import { query } from "@/lib/db";
import { AGE_GROUPS, ROUND_NAMES, num, pct, pick, teamName, type Params } from "@/lib/format";
import { inLA28 } from "@/lib/la28";

export const metadata: Metadata = { title: "India’s record" };

export default async function India({ searchParams }: { searchParams: Promise<Params> }) {
  const p = await searchParams;
  const age = pick(p.age, ["All", ...AGE_GROUPS], "Elite");
  const gender = pick(p.gender, ["All", "F", "M"], "All");
  const since = pick(p.since, ["2025", "2022"], "2025");
  const where = `scope = 'international' AND team = 'IND' AND counted AND ($1 = 'All' OR age_group = $1) AND ($2 = 'All' OR gender = $2) AND month >= $3`;
  const values = [age, gender, since];
  const wins = `count(*) FILTER (WHERE result = 'W') AS wins`;

  const [classes, methods, rounds, countries, years] = await Promise.all([
    query<{ gender: string; weight_class: string; bouts: number; wins: number }>(
      `SELECT gender, weight_class, count(*) AS bouts, ${wins} FROM boxing.v_corners WHERE ${where} GROUP BY gender, weight_class ORDER BY gender, bool_or(is_plus), min(weight_kg)`, values),
    query<{ result: string; how: string; n: number }>(
      `SELECT result, CASE WHEN method IN ('RSC','RSC-I','KO','ABD') THEN 'stopped' WHEN method = 'DSQ' THEN 'dsq' WHEN votes_for IS NULL OR votes_against IS NULL THEN 'other'
         WHEN least(votes_for, votes_against) = 0 THEN 'unanimous' ELSE 'split' END AS how, count(*) AS n
       FROM boxing.v_corners WHERE ${where} GROUP BY 1, 2`, values),
    query<{ round: string; bouts: number; wins: number }>(
      `SELECT round, count(*) AS bouts, ${wins} FROM boxing.v_corners WHERE ${where} AND round IS NOT NULL GROUP BY round ORDER BY array_position(ARRAY['R64','R32','R16','QF','SF','F'], round)`, values),
    query<{ team: string; bouts: number; wins: number }>(
      `SELECT CASE WHEN opponent_team ~ '^[A-Z]{3}[0-9]$' THEN left(opponent_team, 3) ELSE opponent_team END AS team, count(*) AS bouts, ${wins}
       FROM boxing.v_corners WHERE ${where} AND opponent_team IS NOT NULL AND opponent_team <> 'IND' GROUP BY 1 ORDER BY bouts DESC, team LIMIT 20`, values),
    query<{ year: string; gender: string; bouts: number; wins: number }>(
      `SELECT left(month, 4) AS year, gender, count(*) AS bouts, ${wins} FROM boxing.v_corners WHERE ${where.replace("$3", "'2022'")} AND $3 <> '' GROUP BY 1, 2 ORDER BY 1`, values),
  ]);
  const bouts = classes.reduce((t, c) => t + c.bouts, 0);
  const won = classes.reduce((t, c) => t + c.wins, 0);
  const n = (result: string, how: string) => methods.find((m) => m.result === result && m.how === how)?.n ?? 0;
  const parts = (result: string) => [
    { name: "Unanimous points", n: n(result, "unanimous"), color: "c1" as const }, { name: "Split points", n: n(result, "split"), color: "c2" as const },
    { name: "Stoppage", n: n(result, "stopped"), color: "c3" as const }, { name: "Other", n: n(result, "dsq") + n(result, "other"), color: "c4" as const }];

  return (
    <Shell>
      <div className="head"><h1>India’s record</h1><p className="lede">How Indian boxers do at international events: by weight, by round, by opponent, and how bouts are won and lost.</p></div>
      <Filters>
        <Select name="age" label="Age group" value={age} options={[["All", "All age groups"], ...AGE_GROUPS.map((a) => [a, a] as [string, string])]} />
        <Select name="gender" label="Boxers" value={gender} options={[["All", "Women and men"], ["F", "Women"], ["M", "Men"]]} />
        <Select name="since" label="Period" value={since} options={[["2025", "Since January 2025"], ["2022", "Since December 2022"]]} />
      </Filters>
      {bouts === 0 ? <p className="empty">No contested bouts match these choices. Try a longer period or another age group.</p> : <>
        <dl className="stats panel">
          <div><dt>Win rate <Info topic="win-rate" /></dt><dd>{pct(won, bouts)}</dd></div><div><dt>Won</dt><dd>{num(won)}</dd></div><div><dt>Lost</dt><dd>{num(bouts - won)}</dd></div>
          <div><dt>Won by stoppage <Info topic="decided" /></dt><dd>{n("W", "stopped")}</dd></div><div><dt>Lost by stoppage</dt><dd>{n("L", "stopped")}</dd></div>
        </dl>
        <section className="section"><header><h2>By weight class <Info topic="win-rate" /></h2><p>The notch marks 50%. Paler bars rest on fewer than 10 bouts.</p></header>
          <div className="two">{(["F", "M"] as const).filter((g) => classes.some((c) => c.gender === g)).map((g) => (
            <div className="panel" key={g}><h3>{g === "F" ? "Women" : "Men"}</h3><WinBars label="118px" rows={classes.filter((c) => c.gender === g).map((c) => ({ ...c, key: c.weight_class, name: c.weight_class, la28: inLA28(g, c.weight_class, age) }))} /></div>))}</div></section>
        <section className="section"><header><h2>How bouts are decided <Info topic="decided" /></h2><p>Unanimous means the losing boxer got no judge&apos;s vote. A split loss is the closest to being turned around.</p></header>
          <div className="two"><div className="panel"><h3>{won} wins</h3><Split name="How wins were decided" parts={parts("W")} /></div>
            <div className="panel"><h3>{bouts - won} losses</h3><Split name="How losses were decided" parts={parts("L")} /></div></div></section>
        <section className="section two">
          <div className="panel"><h3>By round <Info topic="rounds" /></h3><WinBars label="130px" rows={rounds.map((r) => ({ ...r, key: r.round, name: ROUND_NAMES[r.round]! }))} />
            <p className="note" style={{ marginTop: "1rem" }}>Round-robin groups and Olympic qualifiers have no round on file, so they are left out here.</p></div>
          <div className="panel"><h3>By year, since 2023 <Info topic="years" /></h3><Years rows={years} /></div>
        </section>
        <section className="section"><header><h2>By opponent <Info topic="opponents" /></h2><p>The 20 countries India has met most often in this period.</p></header>
          <div className="panel two">{[countries.slice(0, 10), countries.slice(10)].map((half, i) => half.length > 0 &&
            <WinBars key={i} label="140px" rows={half.map((c) => ({ ...c, key: c.team, name: teamName(c.team, "international") }))} />)}</div></section>
      </>}
    </Shell>
  );
}

const LINES = [["F", "Women", "var(--women)"], ["M", "Men", "var(--men)"]] as const;

/** Win rate per year for women and men, always over the whole period. */
function Years({ rows }: { rows: { year: string; gender: string; bouts: number; wins: number }[] }) {
  const years = [...new Set(rows.map((r) => r.year))];
  if (years.length < 2) return <p className="note">Only one year of bouts matches these choices.</p>;
  const x = (year: string) => 40 + (years.indexOf(year) * 400) / (years.length - 1);
  const y = (share: number) => 210 - share * 190;
  return (
    <figure>
      <svg className="chart" viewBox="0 0 480 240" role="img" aria-label="Win rate by year for women and men">
        {[0, 0.25, 0.5, 0.75, 1].map((t) => <g key={t}><line x1="40" x2="460" y1={y(t)} y2={y(t)} stroke="var(--track)" /><text x="32" y={y(t) + 4} textAnchor="end" fontSize="12" fill="var(--ink-2)">{t * 100}%</text></g>)}
        {years.map((v) => <text key={v} x={x(v)} y="232" textAnchor="middle" fontSize="12" fill="var(--ink-2)">{v}</text>)}
        {LINES.map(([g, name, color]) => {
          const mine = rows.filter((r) => r.gender === g);
          return <g key={g}>
            <polyline points={mine.map((r) => `${x(r.year)},${y(r.wins / r.bouts)}`).join(" ")} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" />
            {mine.map((r) => <circle key={r.year} cx={x(r.year)} cy={y(r.wins / r.bouts)} r="5" fill={color} stroke="var(--surface)" strokeWidth="2"><title>{`${name} ${r.year}: ${pct(r.wins, r.bouts)} of ${r.bouts} bouts`}</title></circle>)}
          </g>;
        })}
      </svg>
      <figcaption className="legend">{LINES.filter(([g]) => rows.some((r) => r.gender === g)).map(([g, name, color]) => <span key={g}><i style={{ background: color }} />{name}</span>)}</figcaption>
      <table style={{ marginTop: "1rem" }}><thead><tr><th>Year</th>{LINES.map(([g, name]) => <th key={g} className="n">{name}</th>)}</tr></thead>
        <tbody>{years.map((v) => <tr key={v}><td>{v}</td>{LINES.map(([g]) => { const r = rows.find((q) => q.year === v && q.gender === g); return <td key={g} className="n">{r ? <>{pct(r.wins, r.bouts)} <span className="muted">of {r.bouts}</span></> : "–"}</td>; })}</tr>)}</tbody></table>
    </figure>
  );
}
