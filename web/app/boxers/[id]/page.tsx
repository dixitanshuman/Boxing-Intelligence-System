import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Boxer, BoutTable, LA28Mark, Medals, Result, classKey, type Corner } from "@/components/ui";
import { query } from "@/lib/db";
import { STOPPAGES, eventName, id, month, pct, personName, score, teamName, type Params } from "@/lib/format";
import { inLA28 } from "@/lib/la28";

interface Profile {
  athlete_id: number; display_name: string; gender: string; nation: string | null; is_indian: boolean; home_team: string | null; teams: string | null; n_events: number;
  identity_basis: string; identity_status: string | null; may_be_same_as: string | null; weight_class: string | null; age_group: string | null;
  rating: number | null; gain: number | null; bouts: number; wins: number; intl_bouts: number; intl_wins: number; stoppage_wins: number; partial_bouts: number;
  intl_gold: number; intl_silver: number; intl_bronze: number; nat_gold: number; nat_silver: number; nat_bronze: number;
}
type Props = { params: Promise<{ id: string }>; searchParams: Promise<Params> };

const load = cache(async (value: string) => {
  const athlete = id(value);
  if (!athlete) return undefined;
  return (await query<Profile>(
    `SELECT a.athlete_id, a.display_name, a.gender, a.nation, a.is_indian, a.home_team, a.teams, a.n_events, a.identity_basis, a.identity_status, a.may_be_same_as, s.*, r.rating, r.rating - r.rating_year_ago AS gain
     FROM boxing.athletes a JOIN boxing.athlete_summary s USING (athlete_id) LEFT JOIN boxing.athlete_rating r USING (athlete_id) WHERE a.athlete_id = $1`, [athlete]))[0];
});

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const boxer = await load((await params).id);
  return { title: boxer ? personName(boxer.display_name) : "Not found" };
}

export default async function BoxerPage({ params }: Props) {
  const boxer = await load((await params).id);
  if (!boxer) notFound();
  const similar = (boxer.may_be_same_as ?? "").split(",").map((v) => id(v.trim())).filter((v) => v !== undefined);
  const [bouts, finishes, others] = await Promise.all([
    query<Corner>(`SELECT * FROM boxing.v_corners WHERE athlete_id = $1 ORDER BY month DESC, bout_date DESC NULLS LAST, array_position(ARRAY['R64','R32','R16','QF','SF','F'], round) DESC NULLS LAST, bout_id DESC`, [boxer.athlete_id]),
    query<{ competition_id: number; name: string; scope: string; month: string; gender: string; age_group: string; weight_class: string; place: number; coverage: string }>(
      `SELECT c.competition_id, c.name, c.scope, c.month, p.gender, p.age_group, p.weight_class, p.place, p.coverage FROM boxing.placings p JOIN boxing.competitions c USING (competition_id)
       WHERE p.athlete_id = $1 AND p.place <= 3 ORDER BY c.month DESC, c.competition_id DESC`, [boxer.athlete_id]),
    query<{ athlete_id: number; display_name: string; home_team: string | null; nation: string | null; is_indian: boolean; weight_class: string | null }>(
      `SELECT a.athlete_id, a.display_name, a.home_team, a.nation, a.is_indian, s.weight_class FROM boxing.athletes a JOIN boxing.athlete_summary s USING (athlete_id) WHERE a.athlete_id = ANY($1)`, [similar]),
  ]);
  const byYear = Object.entries(Object.groupBy(bouts, (b) => b.month.slice(0, 4))).sort(([a], [b]) => a.localeCompare(b));
  const weights = [...new Map([...bouts].reverse().map((b) => [b.weight_class, b.weight_class])).values()];

  return (
    <Shell>
      <div className="head"><h1>{personName(boxer.display_name)}</h1>
        <p className="lede">{[boxer.gender === "F" ? "Women" : "Men", boxer.weight_class, boxer.age_group, boxer.is_indian ? teamName(boxer.home_team) || "India" : teamName(boxer.nation, "international")].filter(Boolean).join(", ")}{inLA28(boxer.gender, boxer.weight_class, boxer.age_group) && <LA28Mark />}</p></div>
      {boxer.identity_status === "unsure" && <div className="alert"><p><strong>Identity not confirmed.</strong> <Info topic="names" /> This may be the same person as another record, so the two are kept apart and either record may be incomplete.</p>
        {others.length > 0 && <ul>{others.map((o) => <li key={o.athlete_id}><Boxer id={o.athlete_id} name={o.display_name} />, {[o.weight_class, o.is_indian ? teamName(o.home_team) || "India" : teamName(o.nation, "international")].filter(Boolean).join(", ")}</li>)}</ul>}</div>}
      <dl className="stats panel">
        <div><dt>All bouts <Info topic="records" /></dt><dd>{boxer.wins}–{boxer.bouts - boxer.wins}<small>{pct(boxer.wins, boxer.bouts)} won</small></dd></div>
        <div><dt>International</dt><dd>{boxer.intl_wins}–{boxer.intl_bouts - boxer.intl_wins}<small>{pct(boxer.intl_wins, boxer.intl_bouts)} won</small></dd></div>
        {boxer.rating !== null && <div><dt>Strength rating <Info topic="rating" /></dt><dd>{Math.round(boxer.rating)}<small>{boxer.gain === null ? "first rated in the last 12 months" : `${boxer.gain >= 0 ? "up" : "down"} ${Math.abs(Math.round(boxer.gain))} in 12 months`}</small></dd></div>}
        <div><dt>Wins by stoppage</dt><dd>{boxer.stoppage_wins}<small>{pct(boxer.stoppage_wins, boxer.wins)} of wins</small></dd></div>
        <div><dt>Weights boxed</dt><dd>{weights.length > 1 ? `${weights.length}` : (weights[0] ?? boxer.weight_class)}<small>{weights.length > 1 ? weights.join(", then ") : ""}</small></dd></div>
        <div><dt>International medals <Info topic="medals" /></dt><dd><Medals g={boxer.intl_gold} s={boxer.intl_silver} b={boxer.intl_bronze} /></dd></div>
        {boxer.is_indian && <div><dt>National medals</dt><dd><Medals g={boxer.nat_gold} s={boxer.nat_silver} b={boxer.nat_bronze} /></dd></div>}
      </dl>
      <p className="note" style={{ marginTop: ".8rem" }}>Won and lost cover contested bouts at events with complete results. Walkovers{boxer.partial_bouts > 0 ? ` and ${boxer.partial_bouts} bouts at partly recorded events` : ""} are listed below but not counted. <Link href={`/compare?a=${boxer.athlete_id}`}>Compare with another boxer</Link></p>

      {bouts.length > 0 && <section className="section"><header><h2>Every bout in order <Info topic="bouts" /></h2><p>Oldest first. Filled is a win, outlined is a loss, grey is a walkover or no contest.</p></header>
        <div className="panel form">{byYear.map(([year, list]) => <div key={year}><p>{year}</p><ol>{[...list!].reverse().map((b) => <li key={b.bout_id}>
          <Result r={b.result} method={b.method} tip={`${b.result === "W" ? "Beat" : b.result === "L" ? "Lost to" : "Met"} ${personName(b.opponent)} (${b.opponent_team ?? "?"}), ${score(b.method, b.votes_for, b.votes_against)}${b.stop_round && STOPPAGES.includes(b.method ?? "") ? ` in round ${b.stop_round}` : ""}. ${eventName(b.competition)}, ${month(b.month)}`} /></li>)}</ol></div>)}</div></section>}

      {finishes.length > 0 && <section className="section"><header><h2>Medals <Info topic="medals" /></h2></header><div className="panel scroll"><table><thead><tr><th>Medal</th><th>Event</th><th>Class</th></tr></thead><tbody>
        {finishes.map((f, i) => <tr key={i}><td className="nowrap"><i className={`dot ${["", "g", "s", "z"][f.place]}`} /> {["", "Gold", "Silver", "Bronze"][f.place]}</td>
          <td><Link href={`/events/${f.competition_id}?class=${encodeURIComponent(classKey(f))}`}>{eventName(f.name)}</Link><span className="sub">{month(f.month)}, {f.scope}{f.coverage === "partial" ? ", partial event, not counted" : ""}</span></td>
          <td>{f.weight_class}<span className="sub">{f.age_group}</span></td></tr>)}</tbody></table></div></section>}

      <section className="section"><header><h2>Bouts <Info topic="bouts" /></h2></header>
        {bouts.length ? <div className="panel"><BoutTable bouts={bouts} /></div> : <p className="empty">No bouts on file. This boxer appears only in a medal list.</p>}</section>
    </Shell>
  );
}
