import "server-only";
import { attachDatabasePool } from "@vercel/functions";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import pg from "pg";
import { COOKIE, validSession } from "./session";
import { SUPABASE_CA } from "./supabase-ca";

// Counts arrive as bigint and shares as numeric; every one here is small enough for a number.
pg.types.setTypeParser(pg.types.builtins.INT8, Number);
pg.types.setTypeParser(pg.types.builtins.NUMERIC, Number);
pg.types.setTypeParser(pg.types.builtins.DATE, (v) => v);

let pool: pg.Pool | undefined;
function getPool(): pg.Pool {
  if (pool) return pool;
  const connectionString = process.env.DATABASE_URL;
  if (!connectionString) throw new Error("DATABASE_URL is not set");
  const local = /@(localhost|127\.0\.0\.1)[:/]/.test(connectionString);
  pool = new pg.Pool({ connectionString, max: 4, idleTimeoutMillis: 5000, connectionTimeoutMillis: 8000, ssl: local ? false : { ca: SUPABASE_CA } });
  attachDatabasePool(pool);
  return pool;
}

/** For the sign-in page only. Everything else reads through `query`. */
export async function openQuery<T>(sql: string, values: unknown[] = []): Promise<T[]> {
  return (await getPool().query(sql, values)).rows as T[];
}

/** Reads results. Checks the session itself, so no page can leak data by forgetting to. */
export async function query<T>(sql: string, values: unknown[] = []): Promise<T[]> {
  if (!validSession((await cookies()).get(COOKIE)?.value)) redirect("/login");
  return openQuery<T>(sql, values);
}
