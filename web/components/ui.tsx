import Link from "next/link";
import { Glove } from "./ring";
import { STOPPAGES, day, eventName, month, pct, personName, score, teamName, ROUND_NAMES } from "@/lib/format";

export function Medals({ g, s, b }: { g: number; s: number; b: number }) {
  if (!g && !s && !b) return <span className="none">–</span>;
  return (
    <span className="medals" aria-label={`${g} gold, ${s} silver, ${b} bronze`}>
      <span><i className="g" />{g}</span><span><i className="s" />{s}</span><span><i className="z" />{b}</span>
    </span>
  );
}

export const LA28Mark = () => <> <span className="la28" title="Weight class at the LA 2028 Olympics">LA28</span></>;

/** Win share with the 50% line cut into the track. Bars on few bouts are paler. */
export function WinBars({ rows, label, fewUnder = 10 }: { rows: { key: string; name: string; wins: number; bouts: number; la28?: boolean }[]; label?: string; fewUnder?: number }) {
  return (
    <div className="bars" style={label ? { ["--label" as string]: label, ["--label-s" as string]: "104px" } : undefined}>
      {rows.map((r) => (
        <div key={r.key} className={`bar${r.bouts < fewUnder ? " few" : ""}`} tabIndex={0} data-tip={`${r.name}: won ${r.wins}, lost ${r.bouts - r.wins}`}>
          <span>{r.name}{r.la28 && <LA28Mark />}</span>
          <span className="track"><span className="fill" style={{ width: `${(100 * r.wins) / Math.max(1, r.bouts)}%`, display: "block" }}><Glove /></span></span>
          <span className="val">{pct(r.wins, r.bouts)}<small>of {r.bouts}</small></span>
        </div>
      ))}
    </div>
  );
}

export function Split({ parts, name }: { name: string; parts: { name: string; n: number; color: "c1" | "c2" | "c3" | "c4" }[] }) {
  const total = parts.reduce((t, p) => t + p.n, 0);
  return (
    <figure aria-label={name}>
      <div className="split">
        {parts.filter((p) => p.n > 0).map((p) => (
          <span key={p.name} tabIndex={0} className={p.color} style={{ flex: `${p.n} 0 0` }} data-tip={`${p.name}: ${p.n} (${pct(p.n, total)})`}>
            {p.n / total > 0.12 ? pct(p.n, total) : ""}
          </span>
        ))}
      </div>
      <figcaption className="legend">
        {parts.filter((p) => p.n > 0).map((p) => <span key={p.name}><i className={p.color} />{p.name}, {p.n}</span>)}
      </figcaption>
    </figure>
  );
}

export interface Corner {
  bout_id: number; competition_id: number; competition: string; scope: "national" | "international"; month: string; coverage: string;
  bout_date: string | null; round: string | null; gender: string; age_group: string; weight_class: string; result: "W" | "L" | null; method: string | null;
  votes_for: number | null; votes_against: number | null; stop_round: number | null; opponent_id: number | null; opponent: string | null; opponent_team: string | null;
}

export const Result = ({ r, method, tip }: { r: string | null; method?: string | null; tip?: string }) => {
  const kind = r && method !== "WO" ? r : "X";
  return <span className={`r ${kind}`} data-tip={tip} tabIndex={tip ? 0 : undefined}>{r ?? "–"}</span>;
};

export function BoutTable({ bouts, showEvent = true }: { bouts: Corner[]; showEvent?: boolean }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Result</th><th>Opponent</th><th>Score</th>{showEvent && <th>Event</th>}<th>Round</th><th>Weight</th></tr></thead>
        <tbody>
          {bouts.map((b) => (
            <tr key={b.bout_id}>
              <td><Result r={b.result} method={b.method} /></td>
              <td><Boxer id={b.opponent_id} name={b.opponent} /><span className="sub">{teamName(b.opponent_team, b.scope)}</span></td>
              <td className="nowrap">{score(b.method, b.votes_for, b.votes_against)}<Judges b={b} />
                {b.stop_round && STOPPAGES.includes(b.method ?? "") && <span className="sub">round {b.stop_round}</span>}</td>
              {showEvent && <td><Link href={`/events/${b.competition_id}?class=${encodeURIComponent(classKey(b))}`}>{eventName(b.competition)}</Link>
                <span className="sub">{day(b.bout_date) || month(b.month)}{b.coverage === "partial" && <> <span className="tag">partial event, not counted</span></>}</span></td>}
              <td className="nowrap">{b.round ? ROUND_NAMES[b.round] : <span className="muted">Not given</span>}</td>
              <td className="nowrap">{b.weight_class}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export const classKey = (b: { gender: string; age_group: string; weight_class: string }) => `${b.gender}|${b.age_group}|${b.weight_class}`;

export const Boxer = ({ id, name }: { id: number | null; name: string | null }) =>
  id ? <Link href={`/boxers/${id}`}>{personName(name)}</Link> : <>{personName(name)}</>;

/** One mark per judge: filled for a vote for this boxer, open for a vote against. */
const Judges = ({ b }: { b: Corner }) => b.method !== "WP" || b.votes_for === null || b.votes_against === null ? null :
  <span className="judges" aria-hidden>{Array.from({ length: b.votes_for + b.votes_against }, (_, i) => <i key={i} className={i < b.votes_for! ? "for" : undefined} />)}</span>;
