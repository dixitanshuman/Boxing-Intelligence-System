import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";
import { Filters, Select } from "@/components/filters";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Boxer, Medals, classKey } from "@/components/ui";
import { bracket, size, type Node } from "@/lib/bracket";
import { query } from "@/lib/db";
import { AGE_GROUPS, METHODS, ROUND_NAMES, STOPPAGES, day, eventName, id, month, num, one, personName, score, teamName, type Params } from "@/lib/format";
import { inLA28 } from "@/lib/la28";

interface Event { competition_id: number; name: string; scope: "national" | "international"; age_level: string; gender: string; month: string; date_from: string | null; date_to: string | null; coverage: string; bouts_loaded: number; india_bouts: number; source_url: string | null }
interface Bout { bout_id: number; bout_no: string | null; bout_date: string | null; round: string | null; gender: string; age_group: string; weight_class: string; red_athlete_id: number | null; red_name: string | null; red_team: string | null; blue_athlete_id: number | null; blue_name: string | null; blue_team: string | null; winner: string | null; method: string | null; score_red: number | null; score_blue: number | null; stop_round: number | null; verification: string }
type Props = { params: Promise<{ id: string }>; searchParams: Promise<Params> };

const load = cache(async (value: string) => {
  const event = id(value);
  return event ? (await query<Event>("SELECT * FROM boxing.competitions WHERE competition_id = $1", [event]))[0] : undefined;
});
export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const event = await load((await params).id);
  return { title: event ? eventName(event.name) : "Not found" };
}

export default async function EventPage({ params, searchParams }: Props) {
  const event = await load((await params).id);
  if (!event) notFound();
  const wanted = one((await searchParams).class);
  const [classes, medals, table, issues] = await Promise.all([
    query<{ gender: string; age_group: string; weight_class: string; india: boolean }>(
      `SELECT gender, age_group, weight_class, bool_or(team = 'IND') AS india FROM (
         SELECT gender, age_group, weight_class, weight_kg, is_plus, unnest(ARRAY[red_team, blue_team]) AS team FROM boxing.bouts WHERE competition_id = $1
         UNION ALL SELECT gender, age_group, weight_class, substring(weight_class FROM '[0-9.]+')::numeric, weight_class LIKE '%+%', team FROM boxing.placings WHERE competition_id = $1) x
       GROUP BY 1, 2, 3 ORDER BY gender, array_position($2::text[], age_group), bool_or(is_plus), min(weight_kg)`, [event.competition_id, AGE_GROUPS]),
    query<{ gender: string; age_group: string; weight_class: string; place: number; athlete_id: number | null; name: string; team: string }>(
      `SELECT gender, age_group, weight_class, place, athlete_id, name, team FROM boxing.placings WHERE competition_id = $1 AND place <= 3 ORDER BY place, name`, [event.competition_id]),
    query<{ team: string; g: number; s: number; b: number }>(
      `SELECT team, count(*) FILTER (WHERE place = 1) AS g, count(*) FILTER (WHERE place = 2) AS s, count(*) FILTER (WHERE place = 3) AS b
       FROM boxing.placings WHERE competition_id = $1 AND place <= 3 AND team IS NOT NULL GROUP BY team ORDER BY g DESC, s DESC, b DESC, team LIMIT 10`, [event.competition_id]),
    query<{ message: string }>("SELECT message FROM boxing.data_quality_issues WHERE competition_id = $1 ORDER BY issue_id", [event.competition_id]),
  ]);
  const chosen = classes.find((c) => classKey(c) === wanted) ?? classes.find((c) => c.india) ?? classes[0];
  const bouts = chosen ? await query<Bout>(
    `SELECT * FROM boxing.bouts WHERE competition_id = $1 AND gender = $2 AND age_group = $3 AND weight_class = $4
     ORDER BY array_position(ARRAY['F','SF','QF','R16','R32','R64'], round) NULLS LAST, bout_date DESC NULLS LAST, bout_id`, [event.competition_id, chosen.gender, chosen.age_group, chosen.weight_class]) : [];
  const tree = event.coverage === "complete" ? bracket(bouts) : null;
  const outside = tree ? bouts.length - size(tree) : 0;
  const mixed = new Set(classes.map((c) => c.age_group)).size > 1;
  const label = (c: { gender: string; age_group: string; weight_class: string }) => `${c.gender === "F" ? "Women" : "Men"} ${c.weight_class}${mixed ? `, ${c.age_group}` : ""}${inLA28(c.gender, c.weight_class, c.age_group) ? ", LA28 class" : ""}`;
  const mine = chosen ? medals.filter((m) => classKey(m) === classKey(chosen)) : [];
  const source = event.source_url && /^https?:\/\//.test(event.source_url) ? event.source_url : null;

  return (
    <Shell>
      <div className="head"><h1>{eventName(event.name)}</h1>
        <p className="lede">{event.date_from ? `${day(event.date_from)}${event.date_to && event.date_to !== event.date_from ? ` to ${day(event.date_to)}` : ""}` : month(event.month)}. {event.bouts_loaded ? `${num(event.bouts_loaded)} bouts` : "Medal list only"}{event.scope === "international" ? `, ${event.india_bouts} with an Indian boxer` : ""}. {source && <a href={source} rel="noreferrer" target="_blank">Official results (PDF)</a>}</p></div>
      {event.coverage === "partial" && <div className="alert">The published results for this event have gaps, so it is left out of every total on this site. <Info topic="coverage" /></div>}
      <section className="two">
        {table.length > 0 && <div className="panel"><h3>Medal table <Info topic="medals" /></h3><table><thead><tr><th>{event.scope === "national" ? "State or unit" : "Country"}</th><th>Medals</th></tr></thead>
          <tbody>{table.map((t) => <tr key={t.team}><td>{teamName(t.team, event.scope)}</td><td><Medals g={t.g} s={t.s} b={t.b} /></td></tr>)}</tbody></table></div>}
        {chosen && <div className="panel"><h3>{label(chosen)}</h3><table><tbody>{mine.map((m, i) => <tr key={i}><td className="nowrap"><i className={`dot ${["", "g", "s", "z"][m.place]}`} /> {["", "Gold", "Silver", "Bronze"][m.place]}</td>
          <td><Boxer id={m.athlete_id} name={m.name} /><span className="sub">{teamName(m.team, event.scope)}</span></td></tr>)}</tbody></table>{mine.length === 0 && <p className="note">No medallists on file for this class.</p>}</div>}
      </section>
      {chosen && <section className="section"><header><h2>{tree ? "Bracket" : "Bouts"} <Info topic={tree ? "brackets" : "bouts"} /></h2></header>
        <Filters><Select name="class" label="Class" value={classKey(chosen)} options={classes.map((c) => [classKey(c), label(c) + (c.india && event.scope === "international" ? " (India)" : "")])} /></Filters>
        {tree && <div className="tree"><Tree node={tree} scope={event.scope} /></div>}
        {tree && outside > 0 && <p className="note">{outside} more {outside === 1 ? "bout is" : "bouts are"} listed below but could not be placed in the bracket.</p>}
        {bouts.length === 0 && <p className="empty">Only the medal list was published for this event.</p>}
        {bouts.length > 0 && <div className="panel scroll" style={{ marginTop: "1.2rem" }}><table><thead><tr><th>Round</th><th>Red corner</th><th>Blue corner</th><th>Result</th></tr></thead><tbody>
          {bouts.map((b) => <tr key={b.bout_id}><td className="nowrap">{b.round ? ROUND_NAMES[b.round] : "–"}<span className="sub">{day(b.bout_date)}</span></td>
            <td style={{ opacity: b.winner === "B" ? 0.75 : 1 }}><Boxer id={b.red_athlete_id} name={b.red_name} /><span className="sub">{teamName(b.red_team, event.scope)}</span></td>
            <td style={{ opacity: b.winner === "R" ? 0.75 : 1 }}><Boxer id={b.blue_athlete_id} name={b.blue_name} /><span className="sub">{teamName(b.blue_team, event.scope)}</span></td>
            <td className="nowrap">{b.winner ? <><i className={`dot ${b.winner === "R" ? "cr" : "cb"}`} /> {b.winner === "R" ? "Red" : "Blue"} {b.winner === "R" ? score(b.method, b.score_red, b.score_blue) : score(b.method, b.score_blue, b.score_red)}</> : METHODS[b.method ?? "NC"]}
              {b.stop_round && STOPPAGES.includes(b.method ?? "") && <span className="sub">round {b.stop_round}</span>}</td></tr>)}</tbody></table></div>}
      </section>}
      {issues.length > 0 && <section className="section"><header><h2>Known gaps <Info topic="coverage" /></h2></header><ul className="note">{issues.map((x, i) => <li key={i}>{x.message}</li>)}</ul></section>}
    </Shell>
  );
}

function Tree({ node, scope }: { node: Node<Bout>; scope: "national" | "international" }) {
  const b = node.bout;
  const kids = [node.red, node.blue].filter((k) => k !== null);
  const line = (side: "R" | "B", athlete: number | null, name: string | null, team: string | null) => (
    <p className={b.winner === side ? "won" : undefined}><i className={side === "R" ? "cr" : "cb"} /><span title={`${personName(name)}, ${teamName(team, scope)}`}><Boxer id={athlete} name={name} /></span><span>{team}</span></p>);
  return (
    <div className="node">
      {kids.length > 0 && <div className="kids">{kids.map((k) => <div className="kid" key={k.bout.bout_id}><Tree node={k} scope={scope} /></div>)}</div>}
      <div className={`match${scope === "international" && (b.red_team === "IND" || b.blue_team === "IND") ? " india" : ""}`}>
        {line("R", b.red_athlete_id, b.red_name, b.red_team)}{line("B", b.blue_athlete_id, b.blue_name, b.blue_team)}
        <small>{ROUND_NAMES[b.round!]}, {b.winner === "B" ? score(b.method, b.score_blue, b.score_red) : score(b.method, b.score_red, b.score_blue)}</small>
      </div>
    </div>
  );
}
