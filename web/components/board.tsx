"use client";
import { Fragment, useState, type ReactNode } from "react";

export interface BoardRow { id: number; name: string; cells: ReactNode; detail: ReactNode }

/** A table whose rows open to show what is behind the number. */
export function Board({ head, rows, columns }: { head: ReactNode; rows: BoardRow[]; columns: number }) {
  const [open, setOpen] = useState<ReadonlySet<number>>(new Set());
  const all = rows.every((r) => open.has(r.id));
  const flip = (id: number) => setOpen((was) => { const now = new Set(was); if (!now.delete(id)) now.add(id); return now; });
  return (
    <>
      <button type="button" className="quiet board-all" aria-pressed={all} onClick={() => setOpen(all ? new Set() : new Set(rows.map((r) => r.id)))}>{all ? "Hide all competitions" : "Show all competitions"}</button>
      <div className="panel scroll"><table className="board">
        <thead><tr>{head}<th><span className="sr">Competitions</span></th></tr></thead>
        <tbody>{rows.map((r) => { const shown = open.has(r.id); return (
          <Fragment key={r.id}>
            <tr className={shown ? "opened" : undefined}>{r.cells}<td className="n"><button type="button" className="quiet expand" aria-expanded={shown} aria-controls={`d${r.id}`} aria-label={`Competitions behind the points of ${r.name}`} onClick={() => flip(r.id)}><span aria-hidden>{shown ? "−" : "+"}</span></button></td></tr>
            <tr id={`d${r.id}`} className="detail" hidden={!shown}><td colSpan={columns + 1}>{r.detail}</td></tr>
          </Fragment>); })}</tbody>
      </table></div>
    </>
  );
}
