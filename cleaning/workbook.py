"""Put the cleaned tables into one Excel file for reading and filtering.

    python -m cleaning.workbook --data <cleaned csv folder> --out boxing_cleaned.xlsx
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from cleaning.common import read_csv
from cleaning.identity import CONFIRMED

HEAD, FILL = Font(name="Arial", size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f]")  # left in some old values in the change log
NUMBER = re.compile(r"-?(0|[1-9]\d{0,14})(\.\d+)?")


def doubtful(m):
    return m["is_indian"] == "1" and float(m["name_confidence"]) <= 0.7 and m["evidence"] != CONFIRMED


def separate(row):
    return row["coverage"] == "partial"


SHEETS = [  # title, table, rows to keep, what it holds
    ("Competitions", "competitions", None, "One row per event, with dates, bout counts and how complete the brackets are"),
    ("Bouts", "bouts", lambda b: not separate(b), "Bouts of the complete events, with boxer ids, class, date, round, winner, method and judges' cards"),
    ("Indian boxers", "athletes", lambda a: a["is_indian"] == "1", "One row per Indian boxer. identity_basis says what the match across events rests on; identity_status and may_be_same_as mark the unsure ones"),
    ("Placings", "placings", lambda p: not separate(p), "Finish of every boxer at the complete and medals-only events; source says whether it is official or worked out from the bouts"),
    ("Partial bouts", "bouts", separate, "Bouts of the events with incomplete brackets, kept apart from the rest"),
    ("Partial placings", "placings", separate, "Known finishes at the events with incomplete brackets, kept apart from the rest"),
    ("Merges to check", "athlete_merges", doubtful, "Indian records joined with 50 to 70% name confidence. These are the ones worth a look"),
    ("Kept apart", "athletes_kept_apart", lambda k: k["is_indian"] == "1", "Matching names that were not joined, and the reason"),
    ("Scoring links", "scoring_workbook_links", None, "Boxing Scoring Index rows tied to the cleaned boxers, with old and cleaned finish"),
    ("Open notes", "data_quality_issues", None, "What the sheets leave open, by event"),
    ("Change log", "change_log", None, "Every changed value: old, new and why"),
]


def snapshot(data: Path) -> list[list]:
    """Counts of what the tables hold."""
    comps, bouts, athletes, placings = (read_csv(data / f"{n}.csv") for n in ("competitions", "bouts", "athletes", "placings"))
    out = []
    for level, label in (("complete", "Complete"), ("partial", "Partial (kept separate)"), ("medals only", "Medal list only")):
        for scope in ("national", "international"):
            ids = {c["competition_id"] for c in comps if (c["coverage"], c["scope"]) == (level, scope)}
            out.append(["Competitions", f"{label}, {scope}", len(ids), sum(b["competition_id"] in ids for b in bouts)])
    out.append(["Competitions", "All", len(comps), len(bouts)])
    indian = {a["athlete_id"]: a for a in athletes if a["is_indian"] == "1"}
    abroad = {c["competition_id"] for c in comps if c["scope"] == "international"}
    corners = Counter(b[f"{s}_athlete_id"] for b in bouts for s in ("red", "blue"))
    seen_abroad = {b[f"{s}_athlete_id"] for b in bouts for s in ("red", "blue") if b["competition_id"] in abroad} \
        | {p["athlete_id"] for p in placings if p["competition_id"] in abroad}
    medals = {p["athlete_id"] for p in placings if p["competition_id"] in abroad and int(p["place"]) <= 3}
    events = {i: int(a["n_events"]) for i, a in indian.items()}
    for label, n in (("All boxers", len(athletes)), ("Indian boxers", len(indian)), ("Indian men", sum(a["gender"] == "M" for a in indian.values())),
                     ("Indian women", sum(a["gender"] == "F" for a in indian.values())), ("Indian, 1 event", sum(n == 1 for n in events.values())),
                     ("Indian, 2 to 4 events", sum(2 <= n <= 4 for n in events.values())), ("Indian, 5 or more events", sum(n >= 5 for n in events.values())),
                     ("Indian, 10 or more bouts", sum(corners[i] >= 10 for i in indian)), ("Indian, boxed internationally", len(seen_abroad & set(indian))),
                     ("Indian, international medallists", len(medals & set(indian))), ("Indian, date of birth known", sum(a["date_of_birth"] != "" for a in indian.values()))):
        out.append(["Boxers", label, n, None])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    book = Workbook(write_only=True)
    tables = [(title, [r for r in read_csv(args.data / f"{table}.csv") if keep is None or keep(r)], about) for title, table, keep, about in SHEETS]

    def add(title, head, rows, widths):
        ws = book.create_sheet(title)
        ws.freeze_panes = "A2"
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        cells = [WriteOnlyCell(ws, value=h) for h in head]
        for c in cells:
            c.font, c.fill, c.alignment = HEAD, FILL, Alignment(vertical="center")
        ws.append(cells)
        for row in rows:
            ws.append(row)
        ws.auto_filter.ref = f"A1:{get_column_letter(len(head))}{len(rows) + 1}"

    add("Snapshot", ["About", "Group", "Count", "Bouts"], snapshot(args.data), [16, 38, 10, 10])
    add("Contents", ["Sheet", "Rows", "What it holds"], [[t, len(r), about] for t, r, about in tables], [20, 10, 110])
    for title, rows, _ in tables:
        head = list(rows[0])
        value = lambda v: (float(v) if "." in v else int(v)) if NUMBER.fullmatch(v) else CONTROL.sub("", v).lstrip("=")
        body = [[value(r[h]) for h in head] for r in rows]
        widths = [min(48, max([len(h) + 3] + [len(r[h]) + 1 for r in rows[:400]])) for h in head]
        add(title, head, body, widths)
    book.save(args.out)
    print(args.out, {t: len(r) for t, r, _ in tables})


if __name__ == "__main__":
    main()
