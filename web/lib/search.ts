/** Every word typed must start a word of the name, in any order. */
export function nameFilter(text: string, first: number): { sql: string; values: string[] } | null {
  const words = text.normalize("NFKD").replace(/\p{M}/gu, "").toUpperCase().match(/[A-Z]+/g)?.slice(0, 5) ?? [];
  if (words.length === 0) return null;
  return { sql: words.map((_, i) => `a.name_key ~ $${first + i}`).join(" AND "), values: words.map((w) => `\\m${w}`) };
}
