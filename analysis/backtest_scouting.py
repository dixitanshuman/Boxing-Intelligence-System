"""Would the scouting score have found boxers who went on to win international medals?

    python analysis/backtest_scouting.py --data <cleaned folder> --index "Boxing Scoring Index.xlsx"

For each past date it rebuilds ratings and index points from results before that date only, lists the
top 10 per age group and gender, and counts who later won an international medal. The rating rules
mirror supabase/migrations/*_ratings.sql.
"""
import argparse
from pathlib import Path

import openpyxl
import pandas as pd

AGES = ["Sub-junior U15", "Junior U17", "Youth U19", "U22/U23", "Elite"]
ROUNDS = {"R64": 1, "R32": 2, "R16": 3, "QF": 4, "SF": 5, "F": 6}
SHARES = {"International": {1: 1, 2: 0.65, 3: 0.4, 5: 0.2, 9: 0.1}, "Domestic": {1: 1, 2: 0.65, 3: 0.4, 5: 0.2}}
CUTS = ["2024-01", "2024-07", "2025-01", "2025-07", "2026-01"]


def rate(bouts: pd.DataFrame, before: str = "9999") -> tuple[dict, dict, list]:
    rating, seen, forecasts = {}, {}, []
    for b in bouts[bouts.on_date < before].itertuples():
        start = 1500 - 50 * (4 - AGES.index(b.age_group)) + (200 if b.scope == "international" else 0)
        red, blue = rating.get(b.red_athlete_id, start), rating.get(b.blue_athlete_id, start)
        n_red, n_blue = seen.get(b.red_athlete_id, 0), seen.get(b.blue_athlete_id, 0)
        expected, won = 1 / (1 + 10 ** ((blue - red) / 400)), float(b.winner == "R")
        if n_red or n_blue:
            forecasts.append((b.on_date, (expected > 0.5) == (won > 0.5), min(n_red, n_blue)))
        split = b.method == "WP" and min(b.score_red, b.score_blue) > 0
        weight = 1.15 if b.method in ("RSC", "KO") else 0.7 if split else 1
        rating[b.red_athlete_id] = red + 80 * (1 + 2 / (1 + n_red)) * weight * (won - expected)
        rating[b.blue_athlete_id] = blue - 80 * (1 + 2 / (1 + n_blue)) * weight * (won - expected)
        seen[b.red_athlete_id], seen[b.blue_athlete_id] = n_red + 1, n_blue + 1
    return rating, seen, forecasts


def index_points(places: pd.DataFrame, workbook: Path) -> list[float]:
    """Points per placing: first-place value of the event's tier x share for the place."""
    book = openpyxl.load_workbook(workbook, read_only=True)
    first = {row[0]: (row[1], row[2]) for row in book["BoxingScoringIndex"].iter_rows(min_row=2, max_row=30, max_col=3, values_only=True)}
    tier = {row[0]: row[5] for row in book["Competition Tiers"].iter_rows(min_row=2, max_col=6, values_only=True) if row[0]}
    points = []
    for event, age, place in zip(places.competition_id, places.age_group, places.place):
        kind, value = first[tier[f"{event} | {age}"]]
        points.append(value * SHARES[kind].get(place, 0))
    return points


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True, help="the Boxing Scoring Index workbook")
    args = parser.parse_args()
    data = args.data
    events = pd.read_csv(data / "competitions.csv")[["competition_id", "scope", "month"]]
    athletes = pd.read_csv(data / "athletes.csv", low_memory=False)
    indian = set(athletes[athletes.is_indian == 1].athlete_id)

    bouts = pd.read_csv(data / "bouts.csv", low_memory=False).merge(events, on="competition_id")
    bouts = bouts[(bouts.coverage == "complete") & bouts.winner.notna() & (bouts.method != "WO")
                  & bouts.red_athlete_id.notna() & bouts.blue_athlete_id.notna()]
    bouts = bouts.assign(on_date=bouts.bout_date.fillna(bouts.month + "-15"), stage=bouts["round"].map(ROUNDS).fillna(1))
    bouts = bouts.sort_values(["on_date", "stage", "bout_id"])
    places = pd.read_csv(data / "placings.csv").merge(events, on="competition_id")
    places = places[(places.coverage != "partial") & places.athlete_id.notna()]
    places["points"] = index_points(places, args.index)

    forecasts = [f for f in rate(bouts)[2] if f[0] >= "2025"]
    known = [f for f in forecasts if f[2] >= 3]
    print(f"rating picks the winner in {sum(f[1] for f in forecasts) / len(forecasts):.1%} of {len(forecasts)} bouts since 2025, "
          f"{sum(f[1] for f in known) / len(known):.1%} of {len(known)} where both had 3 or more bouts")

    corners = pd.concat([bouts.assign(athlete_id=bouts[f"{side}_athlete_id"]) for side in ("red", "blue")]).sort_values("on_date", kind="stable")
    for name, ages in (("under-15 to under-23", AGES[:4]), ("elite", AGES[4:])):
        for cut in CUTS:
            rating, seen, _ = rate(bouts, cut)
            window_start = f"{int(cut[:4]) - 2}{cut[4:]}"
            pool = corners[(corners.on_date < cut) & corners.athlete_id.isin(indian)].groupby("athlete_id").agg(
                age=("age_group", "last"), gender=("gender", "last"), last=("on_date", "last"))
            pool = pool[(pool["last"] >= window_start) & pool.age.isin(ages) & (pool.index.map(seen) >= 2)]
            pool["rating"] = [rating[i] for i in pool.index]
            pool["points"] = places[places.month < cut].groupby("athlete_id").points.sum().reindex(pool.index).fillna(0)
            groups = pool.groupby(["age", "gender"])
            pool["score"] = 50 * (groups.rating.rank(pct=True, method="max") + groups.points.rank(pct=True, method="max"))
            later = set(places[(places.month >= cut) & (places.scope == "international") & (places.place <= 3)].athlete_id)
            pool["medal"] = [i in later for i in pool.index]
            listed = pool.groupby(["age", "gender"]).score.rank(ascending=False, method="first") <= 10
            top, rest = pool[listed], pool[~listed]
            print(f"{name} {cut}: top-10 lists {top.medal.sum()} of {len(top)} ({top.medal.mean():.0%}); everyone else {rest.medal.sum()} of {len(rest)} ({rest.medal.mean():.1%})")


if __name__ == "__main__":
    main()
