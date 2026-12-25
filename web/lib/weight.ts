import { LA28 } from "./la28.ts";

export interface WeightRange { value: string; label: string; over: number; upTo: number }
const range = (over: number, upTo: number): WeightRange => ({ value: `${over}-${upTo}`, label: `${over}–${upTo}kg`, over, upTo });
const OPEN = 1000;
const UPPER = [range(55, 60), range(60, 65), range(65, 70), range(70, 75), range(75, 80), range(80, 85), range(85, 90), { value: "over-90", label: "Over 90kg", over: 90, upTo: OPEN }];
const SENIOR: WeightRange[] = [{ value: "under-55", label: "Under 55kg", over: 0, upTo: 55 }, ...UPPER];
// Most under-17 and under-15 classes are below 55kg, so one range would hold nearly everybody.
const JUNIOR: WeightRange[] = [{ value: "under-40", label: "Under 40kg", over: 0, upTo: 40 }, range(40, 45), range(45, 50), range(50, 55), ...UPPER];

export const weightRanges = (age: string): WeightRange[] => (age === "Junior U17" || age === "Sub-junior U15" ? JUNIOR : SENIOR);

/** The choice in the address if the page offers it for this age group, otherwise any weight. */
export const pickWeight = (value: string | undefined, age: string, classes: readonly string[] = []): string =>
  value && (value === "la28" || classes.includes(value) || weightRanges(age).some((r) => r.value === value)) ? value : "";

/** A class is named by its limit, so it falls in the range that holds the limit: 57kg and 60kg are both in 55–60kg.
 *  An open class such as 80+kg has no limit, so it is in every range above its start. */
export function inRange(weight: string, r: Pick<WeightRange, "over" | "upTo">): boolean {
  const kg = Number(/[0-9.]+/.exec(weight)?.[0]);
  return weight.includes("+") ? kg < r.upTo : kg > r.over && kg <= r.upTo;
}

/** The same rule as `inRange`, in SQL, on the columns gender, age_group and weight_class. */
export function weightFilter(value: string, age: string, first: number): { sql: string; values: unknown[] } {
  if (!value) return { sql: "true", values: [] };
  if (value === "la28") return { sql: `(gender || '|' || weight_class = ANY($${first}) AND age_group IN ('Elite', 'U22/U23', 'Youth U19'))`, values: [LA28.map((c) => `${c.gender}|${c.weight}`)] };
  const r = weightRanges(age).find((x) => x.value === value);
  if (!r) return { sql: `weight_class = $${first}`, values: [value] };
  const kg = "substring(weight_class FROM '[0-9.]+')::numeric";
  return { sql: `(CASE WHEN weight_class LIKE '%+%' THEN ${kg} < $${first + 1}::numeric ELSE ${kg} > $${first}::numeric AND ${kg} <= $${first + 1}::numeric END)`, values: [r.over, r.upTo] };
}
