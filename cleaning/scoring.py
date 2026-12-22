"""Tie the Boxing Scoring Index workbook to the cleaned boxers and placings.

    python -m cleaning.scoring --workbook "Boxing Scoring Index.xlsx" --data <cleaned csv folder>

Writes scoring_workbook_links.csv next to the cleaned tables: one row per row of "Boxing Points Breakup". The workbook itself is
not changed. Its BoxerID comes from another run of the old pipeline, so boxers are matched by event, class, team and name.
"""
from __future__ import annotations

import argparse
import collections
from pathlib import Path

from openpyxl import load_workbook

from cleaning.common import name_key, read_csv, write_csv
from cleaning.names import name_confidence

SHEET = "Boxing Points Breakup"


def appearances(bouts, placings, aliases):
    """(event, gender) -> {(athlete, age group, weight class): (names, teams)}"""
    names = collections.defaultdict(set)
    for a in aliases:
        names[a["competition_id"], a["athlete_id"]].add((name_key(a["alias"]), a["team"]))
    seen = collections.defaultdict(dict)
    for b in bouts:
        for s in ("red", "blue"):
            if b[f"{s}_athlete_id"]:
                seen[b["competition_id"], b["gender"]][b[f"{s}_athlete_id"], b["age_group"], b["weight_class"]] = names[b["competition_id"], b[f"{s}_athlete_id"]]
    for p in placings:
        seen[p["competition_id"], p["gender"]][p["athlete_id"], p["age_group"], p["weight_class"]] = names[p["competition_id"], p["athlete_id"]]
    return seen


def find(entry, seen):
    """Best (athlete, age, weight) for a workbook row, or None. The name must fit; class and team choose between namesakes."""
    best = []
    for gender in (entry["gender"], "F" if entry["gender"] == "M" else "M"):
        for who, names in seen.get((entry["cid"], gender), {}).items():
            name = max((1.0 if n == entry["key"] else name_confidence(n, entry["key"]) for n, _ in names), default=0)
            if name < 0.4:
                continue
            team = any(t == entry["team"] for _, t in names)
            weight, age = who[2] == entry["weight"], who[1] == entry["age"]
            if name < 0.95 and not (weight and (team or name > 0.7)):  # the workbook often adds a father's or family name
                continue
            best.append((name >= 0.95, weight, team, age, gender == entry["gender"], name, who))
        if best:
            break
    best.sort(reverse=True)
    if not best or (len(best) > 1 and best[0][:5] == best[1][:5] and best[0][5] == best[1][5] and best[0][6][0] != best[1][6][0]):
        return None
    return best[0][6]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workbook", type=Path, required=True)
    ap.add_argument("--data", type=Path, required=True)
    args = ap.parse_args()
    bouts, placings, aliases = (read_csv(args.data / f"{n}.csv") for n in ("bouts", "placings", "athlete_aliases"))
    seen = appearances(bouts, placings, aliases)
    places = {(p["competition_id"], p["athlete_id"]): p for p in placings}
    record = collections.defaultdict(lambda: [0, 0])
    for b in bouts:
        for s in ("red", "blue"):
            r = record[b["competition_id"], b[f"{s}_athlete_id"]]
            r[0] += 1
            r[1] += b["winner"] == s[0].upper()
    sheet = load_workbook(args.workbook, read_only=True, data_only=True)[SHEET]
    rows = sheet.iter_rows(values_only=True)
    head = next(rows)
    out = []
    for i, values in enumerate(rows, 2):
        r = dict(zip(head, values))
        if not r["PlayerName"]:
            continue
        cid, age = (x.strip() for x in r["Key"].split("|"))
        who = find(dict(cid=cid, age=age, gender="F" if r["Gender"] == "Women" else "M", weight=r["WtCat"], team=r["Club"] or "", key=name_key(r["PlayerName"])), seen)
        old = str(r["Position"])
        place = places.get((cid, who[0]), {}) if who else {}
        new = place.get("place", "")
        status = "boxer not found" if not who else "no finish known" if not new and old == "Unknown" else "no finish in cleaned data" if not new else \
            "finish filled in" if old == "Unknown" else "same finish" if old == new else "finish differs"
        out.append(dict(workbook_row=i, competition_id=cid, competition=r["CompName"], player_name=r["PlayerName"], club=r["Club"], gender=r["Gender"], age_group=age,
                        weight_class=r["WtCat"], workbook_boxer_id=r["BoxerID"], athlete_id=who[0] if who else "", cleaned_weight_class=who[2] if who else "",
                        workbook_position=old, cleaned_place=new, place_source=place.get("source", ""),
                        cleaned_bouts=record[cid, who[0]][0] if who else "", cleaned_wins=record[cid, who[0]][1] if who else "", status=status))
    write_csv(args.data / "scoring_workbook_links.csv", out)
    print(len(out), "workbook rows:", dict(collections.Counter(r["status"] for r in out)))


if __name__ == "__main__":
    main()
