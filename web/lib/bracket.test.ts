import assert from "node:assert/strict";
import { test } from "node:test";
import { bracket, size, type BracketBout } from "./bracket.ts";

const bout = (bout_id: number, round: string | null, red: number, blue: number, winner: string): BracketBout =>
  ({ bout_id, round, red_athlete_id: red, blue_athlete_id: blue, winner });

test("each finalist is traced back through the bouts they won, and a bye stops the trace", () => {
  const tree = bracket([bout(1, "SF", 10, 11, "R"), bout(2, "SF", 12, 13, "B"), bout(3, "F", 13, 10, "R"), bout(4, "QF", 13, 14, "R")]);
  assert.equal(tree?.bout.bout_id, 3);
  assert.equal(tree?.red?.bout.bout_id, 2);
  assert.equal(tree?.red?.blue?.bout.bout_id, 4);
  assert.equal(tree?.blue?.bout.bout_id, 1);
  assert.equal(tree?.blue?.red, null);
  assert.equal(size(tree), 4);
});

test("a round robin has no bracket", () => assert.equal(bracket([bout(1, null, 1, 2, "R")]), null));
