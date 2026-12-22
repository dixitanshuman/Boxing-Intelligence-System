import assert from "node:assert/strict";
import { test } from "node:test";
import { LA28, NOT_AT_LA28, inLA28 } from "./la28.ts";

test("each gender has seven classes and 124 places, as in the qualification system", () => {
  for (const g of ["F", "M"]) {
    const mine = LA28.filter((c) => c.gender === g);
    assert.equal(mine.length, 7);
    assert.equal(mine.reduce((t, c) => t + c.places, 0), 124);
    assert.equal(mine.reduce((t, c) => t + c.worlds, 0), 22);
  }
  assert.equal(LA28.filter((c) => c.gender === "F").reduce((t, c) => t + c.first, 0), 22);
  assert.equal(LA28.filter((c) => c.gender === "M").reduce((t, c) => t + c.first, 0), 24);
});

test("classes are marked by gender and never for juniors", () => {
  assert.equal(inLA28("F", "51kg", "Elite"), true);
  assert.equal(inLA28("M", "51kg", "Elite"), false);
  assert.equal(inLA28("M", "90+kg", "Youth U19"), true);
  assert.equal(inLA28("M", "60kg", "Junior U17"), false);
  assert.equal(inLA28("F", null, null), false);
  for (const c of NOT_AT_LA28) assert.equal(inLA28(c.gender, c.weight, "Elite"), false);
});
