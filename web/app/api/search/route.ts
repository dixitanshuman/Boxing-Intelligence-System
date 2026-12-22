import { NextResponse, type NextRequest } from "next/server";
import { nameFilter } from "@/lib/search";
import { query } from "@/lib/db";
import { personName, teamName } from "@/lib/format";

export async function GET(request: NextRequest) {
  const filter = nameFilter(request.nextUrl.searchParams.get("q") ?? "", 1);
  if (!filter) return NextResponse.json([]);
  const rows = await query<{ athlete_id: number; display_name: string; is_indian: boolean; nation: string | null; home_team: string | null; weight_class: string | null; bouts: number }>(
    `SELECT a.athlete_id, a.display_name, a.is_indian, a.nation, a.home_team, s.weight_class, s.bouts
     FROM boxing.athletes a JOIN boxing.athlete_summary s USING (athlete_id)
     WHERE ${filter.sql} ORDER BY a.is_indian DESC, s.bouts DESC, a.athlete_id LIMIT 12`, filter.values);
  return NextResponse.json(rows.map((r) => ({
    id: r.athlete_id, name: personName(r.display_name),
    detail: [r.is_indian ? teamName(r.home_team) || "India" : teamName(r.nation, "international"), r.weight_class, `${r.bouts} bouts`].filter(Boolean).join(", "),
  })), { headers: { "cache-control": "private, no-store" } });
}
