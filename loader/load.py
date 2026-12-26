"""Load the cleaned CSV files into the boxing database.

    python -m loader.load --data <cleaned folder> --check
    BOXING_INGEST_TOKEN=... SUPABASE_KEY=<publishable key> \
        python -m loader.load --data <cleaned folder> --url https://<project>.supabase.co

An owner opens a load first; see supabase/migrations/*_ingest.sql. The live tables change only
if every row arrives and the database's own checks pass.

For a local PostgreSQL, use --database-url instead of --url (needs psycopg).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

TABLES = ["competitions", "athletes", "athlete_aliases", "athletes_kept_apart", "bouts", "placings", "data_quality_issues"]
BATCH = 1000


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return [{k: (v if v != "" else None) for k, v in row.items()} for row in csv.DictReader(f)]


def check(tables: dict[str, list[dict]]) -> list[str]:
    """Problems that must stop a load."""
    problems = []
    ids = {a["athlete_id"] for a in tables["athletes"]}
    events = {c["competition_id"] for c in tables["competitions"]}
    for table, key in [("competitions", "competition_id"), ("athletes", "athlete_id"), ("bouts", "bout_id")]:
        if len({r[key] for r in tables[table]}) != len(tables[table]):
            problems.append(f"{table}: duplicate {key}")
    for table in ("athlete_aliases", "bouts", "placings"):
        missing = {r["competition_id"] for r in tables[table]} - events
        if missing:
            problems.append(f"{table}: unknown competitions {sorted(missing)}")
    for table, columns in {"athlete_aliases": ["athlete_id"], "placings": ["athlete_id"],
                           "athletes_kept_apart": ["athlete_id", "other_athlete_id"],
                           "bouts": ["red_athlete_id", "blue_athlete_id"]}.items():
        for column in columns:
            missing = {r[column] for r in tables[table]} - ids - {None}
            if missing:
                problems.append(f"{table}.{column}: {len(missing)} unknown boxers")
    for b in tables["bouts"]:
        if b["red_athlete_id"] and b["red_athlete_id"] == b["blue_athlete_id"]:
            problems.append(f"bout {b['bout_id']}: boxer meets themselves")
    return problems


def over_https(url: str, key: str):
    def call(function: str, **arguments):
        request = urllib.request.Request(
            f"{url.rstrip('/')}/rest/v1/rpc/{function}", data=json.dumps(arguments).encode(),
            headers={"apikey": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                return json.loads(response.read() or "null")
        except urllib.error.HTTPError as error:
            raise SystemExit(f"{function} failed ({error.code}): {error.read().decode()[:500]}") from None
    return call


def over_postgres(dsn: str):
    import psycopg
    from psycopg.types.json import Jsonb

    connection = psycopg.connect(dsn, autocommit=True)

    def call(function: str, **arguments):
        names = ", ".join(f"{name} => %({name})s" for name in arguments)
        values = {k: v if isinstance(v, str) else Jsonb(v) for k, v in arguments.items()}
        return connection.execute(f"select public.{function}({names})", values).fetchone()[0]
    return call


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="only check the files")
    parser.add_argument("--url")
    parser.add_argument("--database-url")
    args = parser.parse_args()

    tables = {t: read_csv(args.data / f"{t}.csv") for t in TABLES}
    problems = check(tables)
    if problems:
        raise SystemExit("Not loaded:\n" + "\n".join(problems[:20]))
    expected = {t: len(rows) for t, rows in tables.items()}
    print("files pass:", expected)
    if args.check:
        return

    token = os.environ["BOXING_INGEST_TOKEN"]
    call = over_postgres(args.database_url) if args.database_url else over_https(args.url, os.environ["SUPABASE_KEY"])
    call("boxing_ingest_begin", p_token=token)
    for table, rows in tables.items():
        for start in range(0, len(rows), BATCH):
            call("boxing_ingest_rows", p_token=token, p_table=table, p_rows=rows[start:start + BATCH])
        print(f"sent {table}: {len(rows)}")
    print("live:", call("boxing_ingest_commit", p_token=token, p_expected=expected))


if __name__ == "__main__":
    main()
