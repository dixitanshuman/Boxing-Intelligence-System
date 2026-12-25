import assert from "node:assert/strict";
import { test } from "node:test";
import { inRange, pickWeight, weightFilter, weightRanges } from "./weight.ts";

const holds = (weight: string, age: string) => weightRanges(age).filter((r) => inRange(weight, r)).map((r) => r.label);

test("a class falls in the one range that holds its limit", () => {
  assert.deepEqual(holds("51kg", "Elite"), ["Under 55kg"]);
  assert.deepEqual(holds("55kg", "Elite"), ["Under 55kg"]);
  assert.deepEqual(holds("57kg", "Elite"), ["55–60kg"]);
  assert.deepEqual(holds("60kg", "Elite"), ["55–60kg"]);
  assert.deepEqual(holds("63.5kg", "Elite"), ["60–65kg"]);
  assert.deepEqual(holds("92kg", "Elite"), ["Over 90kg"]);
  assert.deepEqual(holds("37kg", "Sub-junior U15"), ["Under 40kg"]);
});

test("an open class is in every range above its start", () => {
  assert.deepEqual(holds("90+kg", "Elite"), ["Over 90kg"]);
  assert.deepEqual(holds("80+kg", "Elite"), ["80–85kg", "85–90kg", "Over 90kg"]);
});

test("the ranges have no gaps", () => {
  for (const age of ["Elite", "Junior U17"]) weightRanges(age).forEach((r, i, all) => assert.equal(r.over, i ? all[i - 1]!.upTo : 0));
});

test("only choices on offer are accepted", () => {
  assert.equal(pickWeight("55-60", "Elite"), "55-60");
  assert.equal(pickWeight("45-50", "Elite"), "");
  assert.equal(pickWeight("51kg", "Elite", ["51kg"]), "51kg");
  assert.equal(pickWeight("' OR 1=1", "Elite", ["51kg"]), "");
  assert.deepEqual(weightFilter("55-60", "Elite", 4).values, [55, 60]);
});
