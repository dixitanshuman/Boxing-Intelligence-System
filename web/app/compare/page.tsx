import type { Metadata } from "next";
import Link from "next/link";
import { BoxerPicker } from "@/components/boxer-picker";
import { Glove } from "@/components/ring";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Boxer, BoutTable, Result, type Corner } from "@/components/ui";
import { query } from "@/lib/db";
import { id, pct, personName, teamName, type Params } from "@/lib/format";

export const metadata: Metadata = { title: "Head to head" };

interface Side { athlete_id: number; display_name: string; gender: string; nation: string | null; is_indian: boolean; home_team: string | null; weight_class: string | null; bouts: number; wins: number; intl_bouts: number; intl_wins: number; stoppage_wins: number; intl_gold: number; intl_silver: number; intl_bronze: number; clean: number; points_wins: number; stopped: number }

const side = async (athlete: number | undefined) => athlete === undefined ? undefined : (await query<Side>(
  `SELECT a.athlete_id, a.display_name, a.gender, a.nation, a.is_indian, a.home_team, s.*, c.* FROM boxing.athletes a JOIN boxing.athlete_summary s USING (athlete_id)
   CROSS JOIN LATERAL (SELECT count(*) FILTER (WHERE result = 'W' AND method = 'WP' AND votes_against = 0) AS clean, count(*) FILTER (WHERE result = 'W' AND method = 'WP' AND votes_against IS NOT NULL) AS points_wins,
      count(*) FILTER (WHERE result = 'L' AND method IN ('RSC','RSC-I','KO','ABD')) AS stopped FROM boxing.v_corners v WHERE v.athlete_id = a.athlete_id AND counted) c
   WHERE a.athlete_id = $1`, [athlete]))[0];
const from = (s: Side) => [s.weight_class, s.is_indian ? teamName(s.home_team) || "India" : teamName(s.nation, "international")].filter(Boolean).join(", ");

export default async function Compare({ searchParams }: { searchParams: Promise<Params> }) {
  const p = await searchParams;
  const [a, b] = await Promise.all([side(id(p.a)), side(id(p.b))]);
  const pair = a && b && a.athlete_id !== b.athlete_id ? { a, b } : null;
  const [met, common, form] = pair ? await Promise.all([
    query<Corner>("SELECT * FROM boxing.v_corners WHERE athlete_id = $1 AND opponent_id = $2 ORDER BY month DESC, bout_date DESC", [pair.a.athlete_id, pair.b.athlete_id]),
    query<{ opponent_id: number; opponent: string; team: string; scope: "national" | "international"; aw: number; al: number; bw: number; bl: number }>(
      `SELECT opponent_id, max(opponent) AS opponent, max(opponent_team) AS team, max(scope) AS scope,
         count(*) FILTER (WHERE athlete_id = $1 AND result = 'W') AS aw, count(*) FILTER (WHERE athlete_id = $1 AND result = 'L') AS al,
         count(*) FILTER (WHERE athlete_id = $2 AND result = 'W') AS bw, count(*) FILTER (WHERE athlete_id = $2 AND result = 'L') AS bl
       FROM boxing.v_corners WHERE athlete_id IN ($1, $2) AND counted AND opponent_id IS NOT NULL AND opponent_id NOT IN ($1, $2)
       GROUP BY opponent_id HAVING count(DISTINCT athlete_id) = 2 ORDER BY max(month) DESC`, [pair.a.athlete_id, pair.b.athlete_id]),
    query<{ athlete_id: number; result: string; method: string; opponent: string }>(
      `SELECT * FROM (SELECT athlete_id, result, method, opponent, row_number() OVER (PARTITION BY athlete_id ORDER BY month DESC, bout_date DESC NULLS LAST, bout_id DESC) AS n
       FROM boxing.v_corners WHERE athlete_id IN ($1, $2) AND counted) x WHERE n <= 6 ORDER BY n DESC`, [pair.a.athlete_id, pair.b.athlete_id]),
  ]) : [[], [], []];

  return (
    <Shell>
      <div className="head"><h1>Head to head</h1><p className="lede">Put any two boxers in the ring: records, past meetings and shared opponents.</p></div>
      <div className="pickers">
        <BoxerPicker key={`a${a?.athlete_id}`} corner="a" label="Red corner" current={a ? personName(a.display_name) : ""} />
        <BoxerPicker key={`b${b?.athlete_id}`} corner="b" label="Blue corner" current={b ? personName(b.display_name) : ""} />
      </div>
      {!pair && <p className="empty">{a && b ? "Both corners have the same boxer. Change one of them." : "Choose a boxer for each corner to see the comparison."}</p>}
      {pair && <>
        <div className="card">
          <div className="corners">{[pair.a, pair.b].flatMap((s, i) => [i === 1 && <span className="vs" key="vs">v</span>,
            <div key={s.athlete_id} className={`corner ${i ? "b" : "a"}`}><Glove /><h2><Link href={`/boxers/${s.athlete_id}`} style={{ textDecoration: "none" }}>{personName(s.display_name)}</Link></h2><p>{from(s)}</p></div>])}</div>
          <p className="card-info">Tale of the tape <Info topic="head-to-head" /></p>
          <div className="tape">
            <Row name="Won and lost" a={pair.a} b={pair.b} show={(s) => `${s.wins}–${s.bouts - s.wins}`} />
            <Row name="Win rate" a={pair.a} b={pair.b} show={(s) => pct(s.wins, s.bouts)} value={(s) => s.bouts ? s.wins / s.bouts : -1} />
            <Row name="International win rate" a={pair.a} b={pair.b} show={(s) => pct(s.intl_wins, s.intl_bouts)} value={(s) => s.intl_bouts ? s.intl_wins / s.intl_bouts : -1} />
            <Row name="Points wins without losing a judge" a={pair.a} b={pair.b} show={(s) => pct(s.clean, s.points_wins)} value={(s) => s.points_wins ? s.clean / s.points_wins : -1} />
            <Row name="Wins by stoppage" a={pair.a} b={pair.b} show={(s) => String(s.stoppage_wins)} value={(s) => s.stoppage_wins} />
            <Row name="Times stopped" a={pair.a} b={pair.b} show={(s) => String(s.stopped)} value={(s) => -s.stopped} />
            <Row name="International medals" a={pair.a} b={pair.b} show={(s) => String(s.intl_gold + s.intl_silver + s.intl_bronze)} value={(s) => s.intl_gold + s.intl_silver + s.intl_bronze} />
          </div>
        </div>
        {pair.a.gender !== pair.b.gender && <p className="note" style={{ marginTop: ".8rem" }}>These two box in different competitions, women&apos;s and men&apos;s.</p>}
        <section className="section two">{[pair.a, pair.b].map((s) => <div className="panel" key={s.athlete_id}><h3>{personName(s.display_name)}: last six <Info topic="bouts" /></h3>
          <ol style={{ display: "flex", gap: 4 }}>{form.filter((f) => f.athlete_id === s.athlete_id).map((f, i) => <li key={i}><Result r={f.result} method={f.method} tip={`${f.result === "W" ? "Beat" : "Lost to"} ${personName(f.opponent)}`} /></li>)}</ol>
          <p className="note" style={{ marginTop: ".6rem" }}>Latest on the right.</p></div>)}</section>
        <section className="section"><header><h2>Past meetings <Info topic="bouts" /></h2>{met.length > 0 && <p>Results are from the red corner&apos;s side, {personName(pair.a.display_name)}.</p>}</header>
          {met.length ? <div className="panel"><BoutTable bouts={met} /></div> : <p className="empty">They have not met at any event on file.</p>}</section>
        <section className="section"><header><h2>Shared opponents <Info topic="head-to-head" /></h2></header>
          {common.length ? <div className="panel scroll"><table><thead><tr><th>Opponent</th><th className="n">{personName(pair.a.display_name)}</th><th className="n">{personName(pair.b.display_name)}</th></tr></thead>
            <tbody>{common.map((c) => <tr key={c.opponent_id}><td><Boxer id={c.opponent_id} name={c.opponent} /><span className="sub">{teamName(c.team, c.scope)}</span></td><td className="n">won {c.aw}, lost {c.al}</td><td className="n">won {c.bw}, lost {c.bl}</td></tr>)}</tbody></table></div>
            : <p className="empty">No opponent on file has boxed both of them.</p>}</section>
      </>}
    </Shell>
  );
}

function Row({ name, a, b, show, value }: { name: string; a: Side; b: Side; show: (s: Side) => string; value?: (s: Side) => number }) {
  const lead = value ? Math.sign(value(a) - value(b)) : 0;
  return <div><b className={lead >= 0 ? "lead" : undefined}>{show(a)}</b><span>{name}</span><b className={lead <= 0 ? "lead" : undefined}>{show(b)}</b></div>;
}
