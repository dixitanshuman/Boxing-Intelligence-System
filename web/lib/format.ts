export const AGE_GROUPS = ["Elite", "U22/U23", "Youth U19", "Junior U17", "Sub-junior U15"] as const;
export const ROUND_NAMES: Record<string, string> = { R64: "Round of 64", R32: "Round of 32", R16: "Round of 16", QF: "Quarter-final", SF: "Semi-final", F: "Final" };
export const METHODS: Record<string, string> = {
  WP: "Points", RSC: "Stopped (RSC)", "RSC-I": "Stopped, injury", KO: "Knockout", WO: "Walkover",
  DSQ: "Disqualified", ABD: "Abandoned", NC: "No contest",
};
export const STOPPAGES = ["RSC", "RSC-I", "KO", "ABD"];

const TEAMS: Record<string, string> = {
  HAR: "Haryana", SSCB: "Services", MAH: "Maharashtra", PUN: "Punjab", DEL: "Delhi", RAJ: "Rajasthan", UP: "Uttar Pradesh",
  HP: "Himachal Pradesh", UTK: "Uttarakhand", CHD: "Chandigarh", TN: "Tamil Nadu", MP: "Madhya Pradesh", RSPB: "Railways",
  AP: "Andhra Pradesh", MAN: "Manipur", ASM: "Assam", KAR: "Karnataka", TEL: "Telangana", AIP: "All India Police", KER: "Kerala",
  JHA: "Jharkhand", ARU: "Arunachal Pradesh", BIH: "Bihar", GUJ: "Gujarat", CHT: "Chhattisgarh", MIZ: "Mizoram",
  "J&K": "Jammu & Kashmir", ORI: "Odisha", SIK: "Sikkim", GOA: "Goa", LAD: "Ladakh", MEG: "Meghalaya", BEN: "West Bengal",
  WB: "West Bengal", NAG: "Nagaland", PON: "Puducherry", TRI: "Tripura",
};
const COUNTRIES: Record<string, string> = {
  IND: "India", KAZ: "Kazakhstan", UZB: "Uzbekistan", UKR: "Ukraine", KGZ: "Kyrgyzstan", HUN: "Hungary", TPE: "Chinese Taipei",
  ESP: "Spain", CHN: "China", MEX: "Mexico", KOR: "South Korea", POL: "Poland", MGL: "Mongolia", TJK: "Tajikistan", IRL: "Ireland",
  JPN: "Japan", TUR: "Türkiye", GER: "Germany", ENG: "England", IRI: "Iran", THA: "Thailand", FRA: "France", VIE: "Vietnam",
  RUS: "Russia", AUS: "Australia", USA: "United States", BRA: "Brazil", ITA: "Italy", PHI: "Philippines", GBR: "Great Britain",
  AZE: "Azerbaijan", ARM: "Armenia", BUL: "Bulgaria", ROU: "Romania", SRB: "Serbia", CUB: "Cuba", CAN: "Canada", COL: "Colombia",
  PAK: "Pakistan", NEP: "Nepal", SRI: "Sri Lanka", BAN: "Bangladesh", BHU: "Bhutan", JOR: "Jordan", KSA: "Saudi Arabia",
  UAE: "UAE", IRQ: "Iraq", SYR: "Syria", TKM: "Turkmenistan", TPO: "Chinese Taipei", INA: "Indonesia", MAS: "Malaysia",
  SGP: "Singapore", NZL: "New Zealand", SCO: "Scotland", WAL: "Wales", NIR: "Northern Ireland", EGY: "Egypt", MAR: "Morocco",
  ALG: "Algeria", NGR: "Nigeria", KEN: "Kenya", UGA: "Uganda", TAN: "Tanzania", ZAM: "Zambia", NOR: "Norway", SWE: "Sweden",
  FIN: "Finland", DEN: "Denmark", NED: "Netherlands", BEL: "Belgium", AUT: "Austria", SUI: "Switzerland", CZE: "Czechia",
  SVK: "Slovakia", SLO: "Slovenia", CRO: "Croatia", GRE: "Greece", LTU: "Lithuania", MDA: "Moldova", GEO: "Georgia", PRK: "North Korea",
  AFG: "Afghanistan", KUW: "Kuwait", QAT: "Qatar", LES: "Lesotho", BOT: "Botswana", RSA: "South Africa", ECU: "Ecuador",
  DOM: "Dominican Republic", VEN: "Venezuela", PUR: "Puerto Rico", POR: "Portugal", BLR: "Belarus", MKD: "North Macedonia",
  TTO: "Trinidad and Tobago", SAM: "Samoa", TUV: "Tuvalu", SEY: "Seychelles", MOZ: "Mozambique", MLI: "Mali", MAW: "Malawi",
  NAM: "Namibia", GUY: "Guyana", KOS: "Kosovo", ISR: "Israel", LAT: "Latvia", EST: "Estonia", YEM: "Yemen", PLE: "Palestine",
  TLS: "Timor-Leste", ARG: "Argentina", CHI: "Chile", PER: "Peru", GHA: "Ghana", CMR: "Cameroon", SEN: "Senegal", TUN: "Tunisia",
};

export const teamName = (code: string | null, scope: "national" | "international" = "national") =>
  !code ? "" : (scope === "national" ? TEAMS[code] : COUNTRIES[code]) ?? code;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function month(value: string | null): string {
  const m = /^(\d{4})-(\d{2})/.exec(value ?? "");
  return m ? `${MONTHS[Number(m[2]) - 1]} ${m[1]}` : "";
}
export function day(value: string | null): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(value ?? "");
  return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}` : "";
}
export const pct = (part: number, whole: number) => (whole ? `${Math.round((100 * part) / whole)}%` : "–");
/** Finishes as the results tables number them. */
export const PLACES: Record<number, string> = { 1: "Gold", 2: "Silver", 3: "Bronze", 5: "Lost quarter-final", 9: "Lost round of 16", 17: "Lost round of 32", 33: "Lost round of 64" };
export const points = (n: number) => n.toLocaleString("en-US");
export const num = (n: number) => n.toLocaleString("en-IN");
export const eventName = (name: string) => name.replace(/^India: /, "");

/** Result sheets print international names as "KHUDOYNAZAROV Turabek"; show every name in ordinary capitals.
 *  A boxer with one name is sometimes printed with it twice. */
export const personName = (name: string | null) =>
  (name ?? "Unknown").replace(/^(\S+) \1$/i, "$1").toLowerCase().replace(/(^|[\s'’.\-(])(\p{L})/gu, (_, a: string, b: string) => a + b.toUpperCase());

export function score(method: string | null, mine: number | null, theirs: number | null): string {
  if (method === "WP" && mine !== null && theirs !== null) return `${mine}–${theirs}`;
  return method === "WP" ? "Points" : METHODS[method ?? ""] ?? "";
}

export type Params = Record<string, string | string[] | undefined>;
export const one = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value)?.trim() || undefined;
export const pick = <T extends string>(value: string | string[] | undefined, allowed: readonly T[], fallback: T): T =>
  allowed.includes(one(value) as T) ? (one(value) as T) : fallback;
/** A positive 32-bit id, or undefined. */
export function id(value: string | string[] | undefined): number | undefined {
  const v = one(value);
  return v && /^\d{1,9}$/.test(v) ? Number(v) : undefined;
}
