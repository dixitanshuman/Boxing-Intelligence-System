"""Put the cleaned tables into one Excel file for reading and filtering.

    python -m cleaning.workbook --data <cleaned csv folder> --out boxing_cleaned.xlsx
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from cleaning.common import read_csv

HEAD, FILL = Font(name="Arial", size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f]")  # left in some old values in the change log
NUMBER = re.compile(r"-?(0|[1-9]\d{0,14})(\.\d+)?")


def doubtful(m):
    return m["is_indian"] == "1" and float(m["name_confidence"]) <= 0.7


SHEETS = [  # title, table, rows to keep, what it holds
    ("Competitions", "competitions", None, "One row per event, with dates, bout counts and how complete the brackets are"),
    ("Bouts", "bouts", None, "Every bout, with boxer ids, class, date, round, winner, method and judges' cards"),
    ("Indian boxers", "athletes", lambda a: a["is_indian"] == "1", "One row per Indian boxer. identity_basis says what the match across events rests on"),
    ("Placings", "placings", None, "Finish of every boxer at every event; source says whether it is official or worked out from the bouts"),
    ("Merges to check", "athlete_merges", doubtful, "Indian records joined with 50 to 70% name confidence. These are the ones worth a look"),
    ("Kept apart", "athletes_kept_apart", lambda k: k["is_indian"] == "1", "Matching names that were not joined, and the reason"),
    ("Scoring links", "scoring_workbook_links", None, "Boxing Scoring Index rows tied to the cleaned boxers, with old and cleaned finish"),
    ("Open notes", "data_quality_issues", None, "What the sheets leave open, by event"),
    ("Change log", "change_log", None, "Every changed value: old, new and why"),
]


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
