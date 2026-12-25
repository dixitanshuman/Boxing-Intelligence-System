import Link from "next/link";
import { RingScene } from "@/components/ring";
import { Info } from "@/components/info";
import { Shell } from "@/components/shell";
import { Boxer, LA28Mark, Medals, WinBars } from "@/components/ui";
import { query } from "@/lib/db";
import { eventName, month, num, pct } from "@/lib/format";
import { inLA28 } from "@/lib/la28";

export default async function Home() {
  const [[total], [medals], [size], events, leaders, classes] = await Promise.all([
    query<{ bouts: number; wins: number }>(
      `SELECT count(*) AS bouts, count(*) FILTER (WHERE result = 'W') AS wins FROM boxing.v_corners WHERE scope = 'international' AND team = 'IND' AND counted`),
    query<{ g: number; s: number; b: number }>(
      `SELECT count(*) FILTER (WHERE place = 1) AS g, count(*) FILTER (WHERE place = 2) AS s, count(*) FILTER (WHERE place = 3) AS b
       FROM boxing.placings p JOIN boxing.competitions c USING (competition_id) WHERE c.scope = 'international' AND p.team = 'IND' AND p.coverage <> 'partial'`),
    query<{ boxers: number; international: number; national: number }>(
      `SELECT (SELECT count(*) FROM boxing.athletes WHERE is_indian) AS boxers, (SELECT count(*) FROM boxing.competitions WHERE scope = 'international') AS international,
              (SELECT count(*) FROM boxing.competitions WHERE scope = 'national') AS national`),
    query<{ competition_id: number; name: string; month: string; age_level: string; wins: number; losses: number; g: number; s: number; b: number }>(
      `SELECT c.competition_id, c.name, c.month, c.age_level,
         (SELECT count(*) FROM boxing.v_corners v WHERE v.competition_id = c.competition_id AND team = 'IND' AND counted AND result = 'W') AS wins,
         (SELECT count(*) FROM boxing.v_corners v WHERE v.competition_id = c.competition_id AND team = 'IND' AND counted AND result = 'L') AS losses,
         (SELECT count(*) FROM boxing.placings p WHERE p.competition_id = c.competition_id AND team = 'IND' AND place = 1) AS g,
         (SELECT count(*) FROM boxing.placings p WHERE p.competition_id = c.competition_id AND team = 'IND' AND place = 2) AS s,
         (SELECT count(*) FROM boxing.placings p WHERE p.competition_id = c.competition_id AND team = 'IND' AND place = 3) AS b
       FROM boxing.competitions c WHERE c.scope = 'international' AND c.india_bouts > 0 AND c.coverage = 'complete'
       ORDER BY c.month DESC, c.competition_id DESC LIMIT 8`),
    query<{ athlete_id: number; display_name: string; gender: string; weight_class: string; intl_bouts: number; intl_wins: number; g: number; s: number; b: number }>(
      `SELECT v.athlete_id, a.display_name, a.gender, s.weight_class, s.intl_bouts, s.intl_wins,
              count(*) FILTER (WHERE place = 1) AS g, count(*) FILTER (WHERE place = 2) AS s, count(*) FILTER (WHERE place = 3) AS b
       FROM boxing.placings v JOIN boxing.competitions c USING (competition_id) JOIN boxing.athletes a USING (athlete_id) JOIN boxing.athlete_summary s USING (athlete_id)
       WHERE c.scope = 'international' AND v.team = 'IND' AND v.age_group = 'Elite' AND v.place <= 3 AND v.coverage <> 'partial'
       GROUP BY v.athlete_id, a.display_name, a.gender, s.weight_class, s.intl_bouts, s.intl_wins
       ORDER BY g DESC, s DESC, b DESC, s.intl_wins DESC LIMIT 10`),
    query<{ gender: string; weight_class: string; bouts: number; wins: number }>(
      `SELECT gender, weight_class, count(*) AS bouts, count(*) FILTER (WHERE result = 'W') AS wins
       FROM boxing.v_corners WHERE scope = 'international' AND team = 'IND' AND counted AND age_group = 'Elite' AND month >= '2025'
       GROUP BY gender, weight_class ORDER BY gender, bool_or(is_plus), min(weight_kg)`),
  ]);
  const losses = total!.bouts - total!.wins;

  return (
    <Shell hero={
      <section className="ring">
        <div className="wrap">
          <h1>India in the ring, bout by bout</h1>
          <p className="lede">Every Indian result we could find at {size!.international} international and {size!.national} national events since December 2022.</p>
        </div>
        <div className="stage wrap"><RingScene />
          <div className="result">
            <p><b>{num(total!.wins)}</b>won by India</p>
            <p className="mid"><b>{pct(total!.wins, total!.bouts)}</b>of {num(total!.bouts)} contested international bouts <Info topic="win-rate" /></p>
            <p><b>{num(losses)}</b>lost</p>
          </div>
        </div>
        <div className="canvas"><dl className="facts wrap">
          <div><dt>International medals <Info topic="medals" /></dt><dd>{medals!.g + medals!.s + medals!.b}</dd></div>
          <div><dt>Gold</dt><dd>{medals!.g}</dd></div>
          <div><dt>Silver</dt><dd>{medals!.s}</dd></div>
          <div><dt>Bronze</dt><dd>{medals!.b}</dd></div>
          <div><dt>Indian boxers on file <Info topic="names" /></dt><dd>{num(size!.boxers)}</dd></div>
        </dl></div>
      </section>}>
      <section>
        <header className="head" style={{ marginBottom: "1.2rem" }}><h2>Latest international competitions <Info topic="medals" /></h2></header>
        <div className="scroll panel"><table>
          <thead><tr><th>Event</th><th className="hide-s">Level</th><th className="n">Won</th><th className="n">Lost</th><th>Medals</th></tr></thead>
          <tbody>{events.map((e) => (
            <tr key={e.competition_id}>
              <td><Link href={`/events/${e.competition_id}`}>{eventName(e.name)}</Link><span className="sub">{month(e.month)}</span></td>
              <td className="hide-s">{e.age_level}</td><td className="n">{e.wins}</td><td className="n">{e.losses}</td><td><Medals g={e.g} s={e.s} b={e.b} /></td>
            </tr>))}</tbody>
        </table></div>
        <Link className="more" href="/events?scope=international">All international competitions</Link>
      </section>

      <section className="section">
        <header><h2>Win rate by weight class <Info topic="win-rate" /></h2><p>Elite boxers at international events since January 2025, when the current weight classes came in. The notch marks 50%. Paler bars rest on fewer than 10 bouts. Classes marked LA28 are at the next Olympics.</p></header>
        <div className="two">
          {(["F", "M"] as const).map((g) => (
            <div className="panel" key={g}><h3>{g === "F" ? "Women" : "Men"}</h3>
              <WinBars label="118px" rows={classes.filter((c) => c.gender === g).map((c) => ({ key: c.weight_class, name: c.weight_class, wins: c.wins, bouts: c.bouts, la28: inLA28(g, c.weight_class, "Elite") }))} /></div>))}
        </div>
        <Link className="more" href="/la28">Road to LA 2028</Link> <Link className="more" href="/india">India&apos;s record in detail</Link>
      </section>

      <section className="section">
        <header><h2>Most decorated elite boxers <Info topic="medals" /></h2><p>Elite medals at international events. Win rate covers every international bout on file, at any age level.</p></header>
        <div className="scroll panel"><table>
          <thead><tr><th>Boxer</th><th className="hide-s">Weight</th><th>Elite medals</th><th className="n">International win rate</th></tr></thead>
          <tbody>{leaders.map((a) => (
            <tr key={a.athlete_id}><td><Boxer id={a.athlete_id} name={a.display_name} /><span className="sub">{a.gender === "F" ? "Women" : "Men"}</span></td>
              <td className="hide-s nowrap">{a.weight_class}{inLA28(a.gender, a.weight_class, "Elite") && <LA28Mark />}</td><td><Medals g={a.g} s={a.s} b={a.b} /></td>
              <td className="n">{pct(a.intl_wins, a.intl_bouts)} <span className="muted">of {a.intl_bouts}</span></td></tr>))}</tbody>
        </table></div>
        <Link className="more" href="/boxers">Search all boxers</Link>
      </section>
    </Shell>
  );
}
