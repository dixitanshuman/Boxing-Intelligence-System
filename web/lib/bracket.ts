export interface BracketBout {
  bout_id: number;
  round: string | null;
  red_athlete_id: number | null;
  blue_athlete_id: number | null;
  winner: string | null;
}
export interface Node<T> { bout: T; red: Node<T> | null; blue: Node<T> | null }

const ORDER = ["R64", "R32", "R16", "QF", "SF", "F"];

/** Links each bout to the bouts its two boxers won to get there. Null when the class has no single final. */
export function bracket<T extends BracketBout>(bouts: T[]): Node<T> | null {
  const finals = bouts.filter((b) => b.round === "F");
  if (finals.length !== 1) return null;
  const won = new Map<string, T>();
  for (const b of bouts) {
    const winner = b.winner === "R" ? b.red_athlete_id : b.winner === "B" ? b.blue_athlete_id : null;
    if (winner !== null && b.round) won.set(`${winner}|${b.round}`, b);
  }
  const before = (athlete: number | null, round: string): Node<T> | null => {
    const earlier = ORDER[ORDER.indexOf(round) - 1];
    const bout = athlete !== null && earlier ? won.get(`${athlete}|${earlier}`) : undefined;
    return bout ? node(bout) : null;
  };
  const node = (bout: T): Node<T> => ({ bout, red: before(bout.red_athlete_id, bout.round!), blue: before(bout.blue_athlete_id, bout.round!) });
  return node(finals[0]!);
}

export const size = (n: Node<unknown> | null): number => (n ? 1 + size(n.red) + size(n.blue) : 0);
