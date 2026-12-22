"""Make the yes/no list of uncertain boxers who matter most: boxed for India, or at five or more events.

    python -m cleaning.review --data <cleaned csv folder> --out boxers_to_confirm.xlsx
"""
from __future__ import annotations

import argparse
import collections
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from cleaning.common import read_csv
from cleaning.identity import AMBIGUOUS, CONFIRMED

HEAD = ["No.", "Boxer", "Events", "Records A", "Records B", "Name match", "Weights A", "Weights B", "Why it is unsure", "Now stored as", "Same boxer? (Yes/No)"]
WIDTHS = [6, 24, 8, 58, 58, 9, 16, 16, 34, 13, 14]


def short(records: str, most=4) -> str:
    """'NAME (TEAM, 54kg, 2023-01 IND Event)' lines, newest first."""
    parts = sorted((r.strip() for r in records.split("; ") if r.strip()), key=lambda r: r.rsplit(", ", 1)[-1], reverse=True)
    return "\n".join(parts[:most]) + (f"\nand {len(parts) - most} more" if len(parts) > most else "")


def weights(records: str) -> str:
    found = {r.rsplit(", ", 2)[-2] for r in records.split("; ") if r.count(", ") >= 2}
    return ", ".join(sorted(found, key=lambda w: (float(w.rstrip("kg+") or 0), w)))


def teams(records: str) -> set[str]:
    return {t for r in records.split("; ") if "(" in r for t in r.rsplit("(", 1)[1].split(", ")[0].split("/")}


def gap(a: str, b: str) -> float:
    """Kilos between the closest classes of two sets of records."""
    kilos = [[float(w.rstrip("kg+") or 0) for w in weights(x).split(", ") if w] for x in (a, b)]
    return min((abs(x - y) for x in kilos[0] for y in kilos[1]), default=0)


def questions(data: Path) -> list[dict]:
    athletes, merges, apart = (read_csv(data / f"{n}.csv") for n in ("athletes", "athlete_merges", "athletes_kept_apart"))
    top = {a["athlete_id"]: a for a in athletes if a["is_indian"] == "1" and ("IND" in a["teams"].split(", ") or int(a["n_events"]) >= 5)}
    weakest = {i for i, a in top.items() if a["identity_basis"] == "one-word name, different teams"}
    out, unsure = [], collections.defaultdict(list)
    for m in merges:
        a = top.get(m["athlete_id"])
        if not a or m["evidence"] == CONFIRMED or m["evidence"].startswith("two spellings"):
            continue
        thin = float(m["name_confidence"]) <= 0.7
        crossing = a["athlete_id"] in weakest and "same team" not in m["evidence"] and "one-word name" in m["evidence"]
        settled = teams(m["records_a"]) & teams(m["records_b"]) and gap(m["records_a"], m["records_b"]) <= 3  # same team, same class
        if (thin or crossing) and not settled:
            unsure[a["athlete_id"]].append(dict(boxer=a, a=m["records_a"], b=m["records_b"], conf=m["name_confidence"], why=m["evidence"], now="Same boxer"))
    for asked in unsure.values():  # one question per boxer: the merge with the least behind it
        out.append(min(asked, key=lambda q: (float(q["conf"]), -gap(q["a"], q["b"]))))
    pairs = collections.defaultdict(list)
    for k in apart:
        if k["is_indian"] == "1" and k["reason"] == AMBIGUOUS:
            for me, x, y in (("athlete_id", "record", "other_record"), ("other_athlete_id", "other_record", "record")):
                if k[me] in top:
                    pairs[k[me]].append((float(k["name_confidence"]), {k["athlete_id"], k["other_athlete_id"]}, k[x], k[y]))
    asked = set()
    for i, options in pairs.items():
        for conf, ids, x, y in sorted(options, key=lambda o: (-o[0], gap(o[2], o[3])))[:1]:
            if frozenset(ids) not in asked:
                asked.add(frozenset(ids))
                out.append(dict(boxer=top[i], a=x, b=y, conf=conf, why="name fits more than one boxer", now="Two boxers"))
    out.sort(key=lambda q: ("IND" not in q["boxer"]["teams"].split(", "), -int(q["boxer"]["n_events"]), q["boxer"]["display_name"], q["boxer"]["athlete_id"]))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    rows = questions(args.data)
    book = Workbook()
    ws = book.active
    ws.title = "Confirm"
    ws.append(HEAD)
    for i, q in enumerate(rows, 1):
        ws.append([i, q["boxer"]["display_name"], int(q["boxer"]["n_events"]), short(q["a"]), short(q["b"]), float(q["conf"]), weights(q["a"]), weights(q["b"]),
                   q["why"], q["now"], None])
    for i, w in enumerate(WIDTHS, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows():
        for c in row:
            c.font, c.alignment = Font(name="Arial", size=10), Alignment(vertical="top", wrap_text=True)
    for c in ws[1]:
        c.font, c.fill = Font(name="Arial", size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")
    for r in range(2, ws.max_row + 1):
        lines = max(str(ws.cell(r, k).value).count("\n") + 1 + sum(len(x) > 60 for x in str(ws.cell(r, k).value).split("\n")) for k in (4, 5))
        ws.row_dimensions[r].height = 14 * max(lines, 2) + 4
        ws.cell(r, 6).number_format = "0%"
        ws.cell(r, 11).fill = PatternFill("solid", fgColor="FFF2CC")
    answer = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    ws.add_data_validation(answer)
    answer.add(f"K2:K{ws.max_row}")
    ws.conditional_formatting.add(f"K2:K{ws.max_row}", FormulaRule(formula=['K2<>""'], fill=PatternFill("solid", bgColor="C6E0B4")))
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:K{ws.max_row}"
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    book.save(args.out)
    print(len(rows), "questions on", len({q["boxer"]["athlete_id"] for q in rows}), "boxers;", dict(collections.Counter(q["now"] for q in rows)))


if __name__ == "__main__":
    main()
