"""Make the two sheets that go out for data collection: boxers who may be the same person, and boxers with no date of birth.

    python -m cleaning.collect --data <cleaned csv folder> --decisions identity_decisions.csv --out <folder>
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from cleaning.common import read_csv

# Units whose code is certain. Any other code (mostly universities) is shown as printed on the result sheet.
UNITS = {"HAR": "Haryana", "AP": "Andhra Pradesh", "MAH": "Maharashtra", "PUN": "Punjab", "DEL": "Delhi", "TN": "Tamil Nadu", "RAJ": "Rajasthan",
         "UP": "Uttar Pradesh", "KAR": "Karnataka", "KER": "Kerala", "TEL": "Telangana", "UTK": "Uttarakhand", "MP": "Madhya Pradesh", "CHD": "Chandigarh",
         "MAN": "Manipur", "HP": "Himachal Pradesh", "ASM": "Assam", "GUJ": "Gujarat", "JHA": "Jharkhand", "BIH": "Bihar", "ORI": "Odisha",
         "J&K": "Jammu & Kashmir", "ARU": "Arunachal Pradesh", "SSCB": "Services", "CHT": "Chhattisgarh", "SIK": "Sikkim", "MIZ": "Mizoram", "GOA": "Goa",
         "MEG": "Meghalaya", "AIP": "All India Police", "BEN": "West Bengal", "WB": "West Bengal", "PON": "Puducherry", "LAD": "Ladakh", "RSPB": "Railways",
         "NAG": "Nagaland", "TRI": "Tripura", "IND": "India"}
GROUPS = ["1 - Boxed for India", "2 - National medallist", "3 - Two or more events", "4 - One event"]
THIN = Side(style="thin", color="BFBFBF")
THICK = Side(style="medium", color="1F3864")
FILL_IN = PatternFill("solid", fgColor="FFF2CC")


def date(text: str):
    return dt.date.fromisoformat(text) if text else None


def units(codes: str) -> str:
    return ", ".join(dict.fromkeys(UNITS.get(c, c) for c in codes.split(", ") if c))


def profiles(data: Path) -> dict[str, dict]:
    """Every Indian boxer with what helps a person recognise them."""
    athletes, aliases, comps, bouts, placings = (read_csv(data / f"{n}.csv") for n in ("athletes", "athlete_aliases", "competitions", "bouts", "placings"))
    comp = {c["competition_id"]: c for c in comps}
    out = {a["athlete_id"]: dict(a, entries={}, names=collections.Counter(), medals=0) for a in athletes if a["is_indian"] == "1"}
    for row, i in [(b, b[f"{s}_athlete_id"]) for b in bouts for s in ("red", "blue")] + [(p, p["athlete_id"]) for p in placings]:
        if i in out:
            out[i]["entries"][row["competition_id"]] = (row["weight_class"], row["age_group"])
    for p in placings:
        if p["athlete_id"] in out and int(p["place"]) <= 3 and comp[p["competition_id"]]["scope"] == "national":
            out[p["athlete_id"]]["medals"] += 1
    for a in aliases:
        if a["athlete_id"] in out:
            out[a["athlete_id"]]["names"][" ".join(a["alias"].split()).upper()] += 1
    for p in out.values():
        newest = sorted(p["entries"], key=lambda c: (comp[c]["month"], int(c)), reverse=True)
        p["events"] = [comp[c]["name"] + f" ({comp[c]['month']})" for c in newest]
        p["weights"] = list(dict.fromkeys(p["entries"][c][0] for c in newest))
        p["age_group"] = p["entries"][newest[0]][1]
        p["group"] = GROUPS[0 if "IND" in p["teams"].split(", ") else 1 if p["medals"] else 2 if int(p["n_events"]) > 1 else 3]
    return out


def pairs(data: Path, decisions: Path, people: dict) -> list[tuple[str, str]]:
    """The boxer on each side of every match that was kept apart as unsure."""
    codes = {c["competition_id"]: c["code"] for c in read_csv(data / "competitions.csv")}
    who = collections.defaultdict(set)
    for a in read_csv(data / "athlete_aliases.csv"):
        if a["athlete_id"] in people:
            who[a["alias"], a["team"], codes[a["competition_id"]]].add((a["athlete_id"], people[a["athlete_id"]]["entries"].get(a["competition_id"], ("",))[0]))

    def votes(records):
        n = collections.Counter()
        for r in records.split("; "):
            name, rest = r.rsplit(" (", 1)
            teams, weight, code = rest.rstrip(")").split(", ", 2)
            n.update({i for t in teams.split("/") for i, w in who[name, t, code] if w == weight})
        return n
    out = []
    for row in read_csv(decisions):
        if row["decision"] != "different":
            continue
        a, b = votes(row["records_a"]), votes(row["records_b"])
        linked = [(a[x] + b[y], x, y) for x in a for y in b if x != y and y in people[x]["may_be_same_as"].split(", ")]
        if not linked:
            raise ValueError(f"question {row['question']} names no pair marked as unsure")
        out.append(max(linked)[1:])
    return list(dict.fromkeys(out))


def sheet(book, title, head, widths, first_input):
    ws = book.create_sheet(title)
    ws.append(head)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
        c = ws.cell(1, i)
        c.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3864" if i < first_input else "BF8F00")
        c.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 32
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    return ws


def finish(ws, first_input, date_cols, dob_col):
    font, top = Font(name="Arial", size=10), Alignment(vertical="top", wrap_text=True)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.font, c.alignment = font, top
            c.border = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)
            if c.column >= first_input:
                c.fill = FILL_IN
            if c.column in date_cols:
                c.number_format = "dd-mmm-yyyy"
    col = get_column_letter(dob_col)
    dob = DataValidation(type="date", operator="between", formula1="DATE(1975,1,1)", formula2="TODAY()", allow_blank=True, showErrorMessage=True,
                         errorTitle="Date of birth", error="Please enter a date as day-month-year, such as 15-Aug-2005.")
    ws.add_data_validation(dob)
    dob.add(f"{col}2:{col}{ws.max_row}")


def same_boxer(people, matches) -> Workbook:
    book = Workbook()
    book.remove(book.active)
    head = ["Pair", "Record", "Boxer ID", "Name", "Gender", "State / unit", "All teams", "Weight classes (newest first)", "Latest age group", "Events", "First seen",
            "Last seen", "Competitions (newest first)", "Same boxer? (Yes/No)", "Date of birth (dd-mmm-yyyy)", "BFI registration no.", "Remarks"]
    ws = sheet(book, "Same boxer", head, [6, 8, 9, 26, 8, 17, 24, 17, 14, 8, 13, 13, 62, 13, 16, 17, 26], 14)
    order = sorted(matches, key=lambda m: (min(people[i]["group"] for i in m), -max(int(people[i]["n_events"]) for i in m), people[m[0]]["display_name"]))
    for n, match in enumerate(order, 1):
        for side, i in zip("AB", match):
            p = people[i]
            more = len(p["events"]) - 4
            ws.append([n, side, int(i), p["display_name"], {"M": "Men", "F": "Women"}[p["gender"]], units(p["home_team"]), units(p["teams"]), ", ".join(p["weights"]),
                       p["age_group"], int(p["n_events"]), date(p["first_seen"]), date(p["last_seen"]),
                       "\n".join(p["events"][:4]) + (f"\nand {more} more" if more > 0 else ""), None, date(p["date_of_birth"]), None, None])
    finish(ws, 14, {11, 12, 15}, 15)
    for r in range(2, ws.max_row, 2):
        ws.merge_cells(start_row=r, end_row=r + 1, start_column=1, end_column=1)
        ws.merge_cells(start_row=r, end_row=r + 1, start_column=14, end_column=14)
        for c in ws[r]:
            c.border = Border(top=THICK, bottom=THIN, left=THIN, right=THIN)
        for k in (r, r + 1):
            lines = max(sum(1 + len(x) // 60 for x in ws.cell(k, 13).value.split("\n")), 1 + len(ws.cell(k, 7).value) // 22, 1 + len(ws.cell(k, 8).value) // 15,
                        1 + len(ws.cell(k, 4).value) // 23)
            ws.row_dimensions[k].height = 13.5 * lines + 4
    answer = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    ws.add_data_validation(answer)
    answer.add(f"N2:N{ws.max_row}")
    ws.freeze_panes = "E2"
    return book


def missing_birth(people, matches) -> Workbook:
    book = Workbook()
    book.remove(book.active)
    unsure = {i for m in matches for i in m}
    rows = sorted((p for p in people.values() if not p["date_of_birth"]),
                  key=lambda p: (p["group"], -int(p["n_events"]), p["display_name"], int(p["athlete_id"])))
    head = ["No.", "Priority", "Boxer ID", "Name", "Other spellings", "Gender", "State / unit", "All teams", "Latest weight class", "Latest age group", "Events",
            "Last seen", "Latest competition", "In the same-boxer list?", "Date of birth (dd-mmm-yyyy)", "BFI registration no.", "Remarks"]
    ws = sheet(book, "Missing date of birth", head, [7, 24, 9, 28, 34, 9, 18, 26, 12, 15, 8, 13, 52, 13, 16, 17, 26], 15)
    for n, p in enumerate(rows, 1):
        shown = set(p["display_name"].upper().split())
        other = [a.title() for a, _ in p["names"].most_common() if set(a.split()) != shown]
        ws.append([n, p["group"], int(p["athlete_id"]), p["display_name"], ", ".join(other[:4]), {"M": "Men", "F": "Women"}[p["gender"]], units(p["home_team"]),
                   units(p["teams"]), p["weights"][0], p["age_group"], int(p["n_events"]), date(p["last_seen"]), p["events"][0],
                   "Yes" if p["athlete_id"] in unsure else None, None, None, None])
    finish(ws, 15, {12, 15}, 15)
    ws.freeze_panes = "E2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(head))}{ws.max_row}"
    count = collections.Counter(p["group"] for p in rows)
    print(len(rows), "without a date of birth:", dict(sorted(count.items())))
    return book


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--decisions", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    people = profiles(args.data)
    matches = pairs(args.data, args.decisions, people)
    print(len(matches), "possible matches on", len({i for m in matches for i in m}), "boxers")
    args.out.mkdir(parents=True, exist_ok=True)
    same_boxer(people, matches).save(args.out / "possible_same_boxers.xlsx")
    missing_birth(people, matches).save(args.out / "boxers_missing_dob.xlsx")


if __name__ == "__main__":
    main()
