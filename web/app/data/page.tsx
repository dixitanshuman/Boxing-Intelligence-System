import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { Shell } from "@/components/shell";
import { query } from "@/lib/db";
import { PLACES, day, eventName, month, num, pct, points } from "@/lib/format";
import { BACKTEST } from "@/lib/backtest";
import { TOPICS, type Topic } from "@/lib/topics";

export const metadata: Metadata = { title: "How we measure" };

const GROUPS: [string, Topic[]][] = [
  ["Points, Leaderboards and Talent ID", ["points", "leaderboards", "rating", "score", "tested", "views", "depth", "weights"]],
  ["Charts", ["win-rate", "decided", "rounds", "years", "opponents"]],
  ["Boxers", ["records", "bouts", "head-to-head"]],
  ["Medals and competitions", ["medals", "states", "brackets"]],
  ["LA 2028", ["la28", "qualifying"]],
  ["The data", ["names", "coverage"]],
];

export default async function HowItWorks() {
  const [tiers, shares, coverage, partial, [people], [load]] = await Promise.all([
    query<{ tier: string; kind: "International" | "Domestic"; covers: string; first_points: number }>("SELECT tier, kind, covers, first_points FROM boxing.scoring_tiers WHERE first_points > 0 ORDER BY position"),
    query<{ kind: "International" | "Domestic"; place: number; share: number }>("SELECT kind, place, share::float8 AS share FROM boxing.scoring_places ORDER BY kind, place"),
    query<{ coverage: string; events: number; bouts: number }>("SELECT coverage, count(*) AS events, sum(bouts_loaded) AS bouts FROM boxing.competitions GROUP BY 1 ORDER BY 1"),
    query<{ competition_id: number; name: string; month: string; coverage: string }>("SELECT competition_id, name, month, coverage FROM boxing.competitions WHERE coverage <> 'complete' ORDER BY month DESC"),
    query<{ indian: number; unsure: number }>("SELECT count(*) FILTER (WHERE is_indian) AS indian, count(*) FILTER (WHERE identity_status = 'unsure') AS unsure FROM boxing.athletes"),
    query<{ loaded_at: string }>("SELECT to_char(loaded_at AT TIME ZONE 'Asia/Kolkata', 'YYYY-MM-DD') AS loaded_at FROM ops.load_runs ORDER BY run_id DESC LIMIT 1"),
  ]);
  const share = (kind: string, place: number) => shares.find((s) => s.kind === kind && s.place === place)?.share ?? 0;
  const worked = tiers.find((t) => t.tier === "Elite_WCUP");

  const text: Record<Topic, ReactNode> = {
    points: <>
      <p>Points reward <strong>what a boxer won and how big the event was</strong>. This is VBF&apos;s Boxing Scoring Index, laid out like the judo index.</p>
      <p className="formula">Points = first-place value of the event × share for the place</p>
      {worked && <p><strong>Example:</strong> silver at a World Boxing Cup stage is {points(worked.first_points)} × {share("International", 2)} = {points(Math.round(worked.first_points * share("International", 2)))} points. A boxer&apos;s total adds up every counted event on file, with no reduction for older results.</p>}
      <div className="scroll"><table><thead><tr><th>Share for the place</th>{[1, 2, 3, 5, 9].map((p) => <th key={p} className="n">{PLACES[p]}</th>)}</tr></thead>
        <tbody>{(["International", "Domestic"] as const).map((k) => <tr key={k}><td>{k}</td>{[1, 2, 3, 5, 9].map((p) => <td key={p} className="n">{share(k, p) ? `${Math.round(share(k, p) * 100)}%` : "–"}</td>)}</tr>)}</tbody></table></div>
      {(["International", "Domestic"] as const).map((k) => <div className="scroll" key={k}><table><thead><tr><th>{k} events</th>{[1, 2, 3, 5, 9].filter((p) => share(k, p)).map((p) => <th key={p} className="n">{PLACES[p]}</th>)}</tr></thead>
        <tbody>{tiers.filter((t) => t.kind === k).map((t) => <tr key={t.tier}><td>{t.covers}</td>{[1, 2, 3, 5, 9].filter((p) => share(k, p)).map((p) => <td key={p} className="n">{points(Math.round(t.first_points * share(k, p)))}</td>)}</tr>)}</tbody></table></div>)}
      <ul className="plain">
        <li>Both losing semi-finalists get bronze, because boxing has no bronze bout.</li>
        <li>A boxer who loses before the round of 16 abroad, or before the quarter-final at home, gets no points.</li>
        <li>The gaps between elite international events follow World Boxing&apos;s own ranking points. Olympic qualifiers are not in that table, so their value is an estimate.</li>
        <li>Domestic values copy the VBF judo index, so the two sports can be compared.</li>
        <li>Partial events and dual matches give no points.</li>
      </ul></>,
    leaderboards: <>
      <p>The Leaderboards rank Indian boxers by their total <a href="#points">points</a>. Press + beside a boxer to see each competition on file, with the event&apos;s value, the share for the finish and the points it gave.</p>
      <ul className="plain">
        <li>The total covers every counted event since December 2022, at any age level. The age group and weight are from the boxer&apos;s latest event.</li>
        <li>Events that gave no points are listed too, with the reason.</li>
        <li>Ranks are counted within the filters chosen. Boxers level on points share a rank.</li>
        <li>Boxers with no bout in the last 24 months on file are hidden unless you ask for any time.</li>
      </ul>
      <p>Points reward long careers and selection for big events. <a href="#score">Talent ID</a> compares boxers with others of their own age group, and also counts who they beat.</p></>,
    weights: <ul className="plain">
      <li>A class is named by its upper limit, so it goes in the range that holds that limit: 57kg and 60kg are both in 55–60kg, and 55kg is in Under 55kg.</li>
      <li>An open class such as 80+kg has no upper limit, so it appears in every range above its start.</li>
      <li>For under-17 and under-15 boxers, the range below 55kg is split into four, because most of their classes are there.</li>
      <li>The weight is the class of the boxer&apos;s latest event.</li></ul>,
    rating: <>
      <p>The rating shows <strong>how strong a boxer is, judged by who they beat</strong>. Every counted bout moves both boxers&apos; ratings, in date order. It is an Elo rating, the method used in chess.</p>
      <p className="formula">New rating = old rating + step × (result − expected result)</p>
      <ul className="plain">
        <li><strong>Result</strong> is 1 for a win and 0 for a loss. <strong>Expected result</strong> is the chance of winning from the two ratings: 50% when level, about 64% when 100 points ahead, about 76% when 200 ahead.</li>
        <li>Beating a stronger boxer earns more than beating a weaker one. Losing to a weaker boxer costs more.</li>
        <li><strong>Step</strong> is 240 for a first bout, then 160, and settles towards 80 with more bouts. Early ratings move fast.</li>
        <li>A split points decision counts 30% less. A stoppage or knockout counts 15% more.</li>
        <li><strong>Start:</strong> 1,500 for elite, 50 less for each younger age group, and 200 more if the first bout is at an international event.</li>
      </ul>
      <p><strong>Example:</strong> two experienced boxers rated 1,800 and 1,700 meet and the lower one wins clearly. The winner gains a little over 50 points and the loser drops the same.</p>
      <p><strong>12 months</strong> is the rating now minus the rating a year before the latest bout on file. &quot;New&quot; means the boxer had no rating then. A dash means no bouts since.</p>
      <p>Tested on 7,890 bouts since January 2025, the higher-rated boxer won 68% of the time.</p></>,
    score: <>
      <p>The score puts <a href="#rating">rating</a> and <a href="#points">points</a> together, so a boxer needs <strong>both good wins and good finishes</strong> to rank high.</p>
      <p className="formula">Score = (standing on rating + standing on points) ÷ 2</p>
      <ul className="plain">
        <li>A standing of 90 means the boxer is level with or ahead of 90% of the group.</li>
        <li>The group is Indian boxers of the same gender whose latest event was in the same age group.</li>
        <li>A boxer is listed after at least two rated bouts, with one in the last 24 months on file.</li>
        <li>Filters never change a score.</li>
      </ul>
      <p><strong>Example:</strong> level with or ahead of 96% on rating and 88% on points gives a score of 92.</p>
      <p><strong>What it can&apos;t see:</strong> age within the group, growth, technique, training or injury. Few birth dates are known, so an older, more mature boxer can look like a talent.</p></>,
    tested: <>
      <p>We went back to five past dates, built the lists using only results from before each date, and counted <strong>who later won an international medal</strong>. Each list is the top 10 in an age group and gender.</p>
      {(["young", "elite"] as const).map((k) => <div className="scroll" key={k}><table><thead><tr><th>{k === "young" ? "Under-15 to under-23" : "Elite"}</th><th className="n">Top 10 lists</th><th className="n">Everyone else</th></tr></thead>
        <tbody>{BACKTEST[k].map(([when, hit, of, others, pool]) => <tr key={when}><td>{when}</td><td className="n">{pct(hit, of)} <span className="muted">{hit} of {of}</span></td><td className="n">{((100 * others) / pool).toFixed(1)}% <span className="muted">{others} of {pool}</span></td></tr>)}</tbody></table></div>)}
      <p>Recent lists have had less time to win medals. Boxers must be selected to win abroad, and selectors look at the same results, so part of this link is selection.</p></>,
    views: <ul className="plain">
      <li><strong>Untested abroad:</strong> no counted international bout yet.</li>
      <li><strong>Climbing:</strong> rating up by 100 or more in 12 months.</li>
      <li><strong>Finisher:</strong> at least five wins, with 40% or more inside the distance.</li>
      <li><strong>Few bouts:</strong> fewer than five rated bouts, so the rating is still rough.</li>
      <li><strong>Identity unsure:</strong> the record may belong to more than one person. See <a href="#names">names and identity</a>.</li></ul>,
    depth: <p>For each weight class, the boxer with the highest <a href="#score">score</a> in the chosen age group, and the number of Indian boxers who qualify for a score in that class. The class is the one the boxer last competed in.</p>,
    "win-rate": <>
      <p className="formula">Win rate = wins ÷ (wins + losses)</p>
      <ul className="plain">
        <li>Only contested bouts with a winner count. Walkovers and no contests are shown in lists but never counted.</li>
        <li>Events with gaps in their results are left out.</li>
        <li><strong>Reading the bars:</strong> the glove lands on the win rate, the notch marks 50%, and paler bars rest on fewer than 10 bouts. Hover or tap a bar for wins and losses.</li>
        <li>On the home page and LA 2028 page, the bars by weight class use elite international bouts since January 2025, when the current classes came in.</li>
      </ul></>,
    decided: <ul className="plain">
      <li><strong>Unanimous points:</strong> every judge chose the winner, such as 5–0.</li>
      <li><strong>Split points:</strong> at least one judge chose the loser, such as 4–1 or 3–2.</li>
      <li><strong>Stoppage:</strong> ended early by referee stop, injury, knockout or abandonment.</li>
      <li><strong>Other:</strong> disqualifications, and points wins where the sheet gives no judges&apos; votes.</li>
      <li>Each bar adds up to 100% of the wins or the losses.</li></ul>,
    rounds: <p>India&apos;s <a href="#win-rate">win rate</a> at each stage of the draw, for the filters chosen. Round-robin groups and Olympic qualifiers have no round on file, so they are left out of this chart only. Later rounds mean stronger opponents and fewer bouts.</p>,
    years: <p>India&apos;s <a href="#win-rate">win rate</a> per calendar year, women and men separately. It follows the age group and gender filters but always covers every year since 2023. The December 2022 events on file were all national, so the lines start in 2023. The table under the chart gives the number of bouts.</p>,
    opponents: <p>India&apos;s <a href="#win-rate">win rate</a> against the 20 countries it has met most often, for the filters chosen, most-met first. A country&apos;s second teams are added to the country.</p>,
    records: <ul className="plain">
      <li><strong>All bouts</strong> and <strong>International</strong> show wins–losses, counted as in <a href="#win-rate">win rates</a>.</li>
      <li><strong>Wins by stoppage</strong> are referee stops, injuries, knockouts and abandonments.</li>
      <li><strong>Weights boxed</strong> lists each class in the order first boxed.</li>
      <li><strong>Age group and weight</strong> are from the boxer&apos;s latest event.</li>
      <li><strong>Strength rating</strong> is explained <a href="#rating">here</a>.</li></ul>,
    bouts: <ul className="plain">
      <li>Each square is one bout, oldest first. Filled is a win, outlined is a loss, grey is a walkover or no contest.</li>
      <li>In bout tables, each small dot is one judge. A filled dot voted for the boxer on the page, an open dot for the opponent.</li>
      <li>Scores read the same way: 4–1 means four judges for this boxer and one against.</li></ul>,
    "head-to-head": <ul className="plain">
      <li>The brighter number is the better one in each row. For times stopped, lower is better.</li>
      <li><strong>Points wins without losing a judge</strong> is the share of points wins where no judge chose the opponent.</li>
      <li><strong>Last six</strong> shows each boxer&apos;s latest counted bouts, newest on the right.</li>
      <li><strong>Shared opponents</strong> are boxers both have met in counted bouts.</li></ul>,
    medals: <ul className="plain">
      <li>Medals come from the official medal lists and brackets. Both losing semi-finalists get bronze.</li>
      <li>Medals at partial events are shown on the boxer&apos;s page but left out of every total.</li>
      <li><strong>Most decorated</strong> ranks by elite international golds, then silvers, then bronzes.</li>
      <li><strong>Latest events</strong> counts India&apos;s wins and losses in contested bouts, and India&apos;s medals at that event.</li></ul>,
    states: <p>Medals at national events, ranked by golds, then silvers, then bronzes. The coloured bar is longest for the team with the most medals. <strong>Medallists</strong> counts each boxer once. A medal goes to the team the boxer entered for, so Services, Railways and police medals are not given to a home state.</p>,
    brackets: <p>The bracket is rebuilt from the bout results, with the winner of each bout moving to the next round. Bouts with an Indian boxer are outlined at international events. Bouts that can&apos;t be placed, such as round-robin groups, are in the table below the bracket.</p>,
    la28: <ul className="plain">
      <li>The gold LA28 mark shows the 14 Olympic classes. It is for elite, U22/U23 and U19 boxers only, because under-17 and under-15 classes are separate.</li>
      <li><strong>Highest-rated Indians</strong> are the top three on <a href="#rating">strength rating</a> whose latest class this is and who boxed in the last 12 months on file. It is not a selection order.</li>
      <li>Birth dates are mostly unknown, so the page can&apos;t check the Olympic age rule.</li></ul>,
    qualifying: <p>Places, dates and age limits are copied from the <a href="https://stillmed.olympics.com/media/Documents/Olympic-Games/LA28/BOX-LA28-Qualification-System.pdf" rel="noreferrer" target="_blank">LA28 qualification system of 6 November 2026 (PDF)</a>. A range such as 2–3 depends on which classes the host country uses its places in.</p>,
    names: <p>Many result sheets print one word for a name, so two boxers can look like one. {num(people!.unsure)} of {num(people!.indian)} Indian boxers are marked <strong>identity unsure</strong> and kept separate until someone confirms who they are. Their records may be incomplete.</p>,
    coverage: <>
      <p>Results come from the official result books, cleaned and checked. Last loaded {day(load?.loaded_at ?? null)}.</p>
      <table><thead><tr><th>Results on file</th><th className="n">Events</th><th className="n">Bouts</th></tr></thead><tbody>{coverage.map((c) => <tr key={c.coverage}><td style={{ textTransform: "capitalize" }}>{c.coverage}</td><td className="n">{c.events}</td><td className="n">{num(c.bouts)}</td></tr>)}</tbody></table>
      <p>Partial events have gaps in the published results, so they stay out of every total. Medals-only events count for medals and points but have no bouts.</p>
      <div className="scroll"><table><thead><tr><th>Events without complete results</th><th>Month</th><th>On file</th></tr></thead><tbody>{partial.map((e) => <tr key={e.competition_id}><td><Link href={`/events/${e.competition_id}`}>{eventName(e.name)}</Link></td><td className="nowrap">{month(e.month)}</td><td><span className="tag">{e.coverage}</span></td></tr>)}</tbody></table></div></>,
  };

  return (
    <Shell>
      <div className="head"><h1>How we measure</h1><p className="lede">How every chart, score and total on this site is made. Each <span className="info" aria-hidden><span>i</span></span> button opens its own section here.</p></div>
      <nav className="contents" aria-label="Sections">{GROUPS.map(([name, topics]) => <div key={name}><h2>{name}</h2><ul>{topics.map((t) => <li key={t}><a href={`#${t}`}>{TOPICS[t]}</a></li>)}</ul></div>)}</nav>
      {GROUPS.flatMap(([, topics]) => topics).map((t) => <section className="topic panel" id={t} key={t}><h2>{TOPICS[t]}</h2>{text[t]}</section>)}
    </Shell>
  );
}
