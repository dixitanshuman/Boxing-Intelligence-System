/** LA28 boxing programme, from the IOC and World Boxing qualification system (version of 6 November 2026).
 *  Places are all the places in the class; worlds, asia, first and last are what each event gives. */
export interface OlympicClass { gender: "F" | "M"; weight: string; from: number | null; places: number; worlds: number; asia: number; first: number; last: string }
const row = (gender: "F" | "M", weight: string, from: number, places: number, worlds: number, first: number, last: string): OlympicClass => ({ gender, weight, from, places, worlds, asia: 2, first, last });

export const LA28: OlympicClass[] = [
  row("F", "51kg", 48, 18, 4, 2, "2–3"), row("F", "54kg", 51, 18, 4, 2, "2–3"), row("F", "57kg", 54, 20, 4, 4, "2–3"), row("F", "60kg", 57, 18, 4, 2, "2–3"),
  row("F", "65kg", 60, 18, 2, 4, "4"), row("F", "70kg", 65, 16, 2, 4, "2"), row("F", "75kg", 70, 16, 2, 4, "2"),
  row("M", "55kg", 50, 18, 4, 2, "2–3"), row("M", "60kg", 55, 18, 4, 2, "2–3"), row("M", "65kg", 60, 20, 4, 4, "2–3"), row("M", "70kg", 65, 20, 4, 4, "2–3"),
  row("M", "80kg", 70, 16, 2, 4, "2"), row("M", "90kg", 80, 16, 2, 4, "2"), row("M", "90+kg", 90, 16, 2, 4, "2"),
];

/** Current World Boxing classes that are not at LA28, and where their boxers would go. */
export const NOT_AT_LA28 = [
  { gender: "F", weight: "48kg", move: "Up to 51kg" }, { gender: "F", weight: "80kg", move: "Down to 75kg" }, { gender: "F", weight: "80+kg", move: "Down to 75kg" },
  { gender: "M", weight: "50kg", move: "Up to 55kg" }, { gender: "M", weight: "75kg", move: "80kg, which covers 70 to 80kg" }, { gender: "M", weight: "85kg", move: "90kg, which covers 80 to 90kg" },
] as const;

export const QUALIFIERS = [
  { name: "World Championships", where: "Astana", when: "10–26 April 2027", places: "2 or 4 per class" },
  { name: "Asian Qualifier", where: "Guiyang", when: "10–19 September 2027", places: "2 per class" },
  { name: "First World Qualification Tournament", where: "Rome", when: "5–21 March 2028", places: "2 or 4 per class" },
  { name: "Second World Qualification Tournament", where: "Budapest", when: "11–25 May 2028", places: "2 to 4 per class" },
] as const;

const KEYS = new Set(LA28.map((c) => `${c.gender}|${c.weight}`));
// Under-17 and under-15 classes share some of these names but are separate programmes, so they are never marked.
const AGES = ["Elite", "U22/U23", "Youth U19"];
export const inLA28 = (gender: string, weight: string | null, age: string | null) => KEYS.has(`${gender}|${weight}`) && AGES.includes(age ?? "");
