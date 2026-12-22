"""Repair the bout table field by field against the printed result books."""
from __future__ import annotations

import collections
import datetime as dt
import re

from rapidfuzz import fuzz

from cleaning import sheets
from cleaning.common import ChangeLog, name_key, weight_number
from pipeline.parse_c74 import kg

AMMAN, DUAL, ELORDA, KHELO_WOMEN, JUNIOR_ASTANA = "53", "73", "12", "58", "19"
AGE = {"elite": "Elite", "u22": "U22/U23", "u19": "Youth U19", "u17": "Junior U17", "u15": "Sub-junior U15"}
NOT_A_TEAM = re.compile(r"^(R\d|WP|WO|NC|RSC|KO)$")


def bout_number(label: str) -> str:
    """'1    102 Minimum (46-48kg)' -> 102 (order, then bout); '74 Prelims - Round of 16' -> 74."""
    m = re.match(r"^\s*(\d+)(?:\s+(\d+)(?=\s|$))?", label or "")
    return (m.group(2) or m.group(1)) if m else ""


def same_pair(row: dict, read: dict) -> float:
    return min(fuzz.ratio(name_key(row["red_name"]), name_key(read["red"])),
               fuzz.ratio(name_key(row["blue_name"]), name_key(read["blue"])))


def align(rows: list[dict], reads: list[dict]) -> tuple[dict[int, dict], list[dict]]:
    """Pair each stored bout with the sheet entry it came from; both lists are in page order."""
    pairs, used, i = {}, set(), 0
    for k, row in enumerate(rows):
        ahead = range(i, min(i + 80, len(reads)))
        j = next((x for x in ahead if same_pair(row, reads[x]) >= 70), None)
        if j is None:  # one name was cut short
            j = next((x for x in ahead if x < i + 5 and max(
                fuzz.ratio(name_key(row["red_name"]), name_key(reads[x]["red"])),
                fuzz.ratio(name_key(row["blue_name"]), name_key(reads[x]["blue"]))) >= 95), None)
        if j is None:
            raise ValueError(f"bout {row['bout_id']} ({row['red_name']} v {row['blue_name']}) not found on the sheet")
        pairs[k] = reads[j]
        used.add(j)
        i = j + 1
    return pairs, [r for j, r in enumerate(reads) if j not in used]


def event_date(date: dt.date | None, month: str) -> dt.date | None:
    """Repair a year misprinted in a session header (Patna 2025 sheets say 2015)."""
    if not date:
        return None
    first = dt.date(int(month[:4]), int(month[5:]), 1)
    for year in (date.year, first.year, first.year + 1):
        d = date.replace(year=year)
        if -45 <= (d - first).days <= 75:
            return d
    return None


def clean_name(name: str) -> str:
    name = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", name or "")
    name = re.sub(r"\s*\.\.\s*$", "", name)
    name = re.sub(r"\s+(?:[A-Z]{2})?\d{1,2}$", "", name)  # seed, or a stray "GN70"
    name = name.replace(" / ", " ").replace("’", "'").replace("`", "'")
    return re.sub(r"\s+", " ", name).strip(" .-,")


def complete_name(name: str, full_names: set[str]) -> str | None:
    """The single longer name on the entry list that starts with a cut-off one."""
    start = clean_name(name).upper()
    hits = {n for n in full_names if n.startswith(start) and n != start}
    return hits.pop() if len(hits) == 1 else None


def category(label: str, comp: dict) -> tuple[str, str, str]:
    """(gender, weight class, age group) from the printed category."""
    text = re.sub(r"^\s*\d+(\s+\d+(?=\s))?(\s*\d{1,2}:\d{2}(:\d{2})?)?", "", label or "")
    weight, gender, age = kg(text)
    if re.search(r"\(J?G", text):
        gender = "F"
    return gender or "", f"{weight}kg" if weight else "", AGE.get(age, "")


def explain_judges(row: dict) -> str:
    """'' when the five cards support the winner, else why they do not appear to."""
    cards = [(int(row[f"j{i}_red"]), int(row[f"j{i}_blue"])) for i in range(1, 6) if row[f"j{i}_red"] not in ("", None)]
    if row["method"] != "WP" or not cards or not row["winner"] or row["score_red"] in ("", None):
        return ""
    red, blue = sum(r > b for r, b in cards), sum(r < b for r, b in cards)
    open_cards = 5 - red - blue  # level cards, and cards that are not printed
    won, lost = (red, blue) if row["winner"] == "R" else (blue, red)
    official = max(int(row["score_red"]), int(row["score_blue"]))
    if int(row["score_red"]) + int(row["score_blue"]) == 7:
        return "review"
    if won > lost:
        return ""
    if len(cards) < 5 and won <= official <= won + open_cards:
        return "incomplete"
    return "tie-break" if won <= official <= won + open_cards else "unexplained"


def set_result(log, row, read, reason):
    if not row["winner"] and read["winner"]:
        log.set(row, "winner", read["winner"], reason)
    if read["method"] and row["method"] != read["method"] and (not row["method"] or read["winner"]):
        if not row["method"] or row["method"] not in ("RSC", "RSC-I"):
            log.set(row, "method", read["method"], reason)
    if row["method"] == "WP" and row["winner"] and row["score_red"] == "" and read["score"]:
        hi, lo = max(read["score"]), min(read["score"])
        if hi != lo:
            log.set(row, "score_red", hi if row["winner"] == "R" else lo, reason)
            log.set(row, "score_blue", lo if row["winner"] == "R" else hi, reason)


def new_row(columns, read, bout_id, comp) -> dict:
    row = dict.fromkeys(columns, "")
    label = re.sub(r"\s+", " ", read["category"] or "")
    row.update(bout_id=str(bout_id), competition_id=comp["competition_id"], weight_label=label[:80], bout_no=bout_number(label),
               bout_date=read["date"].isoformat() if read["date"] else "", red_name=read["red"], red_team=read["red_team"] or "",
               blue_name=read["blue"], blue_team=read["blue_team"] or "", winner=read["winner"] or "",
               method=read["method"] or "", verification="official sheet")
    if read["method"] == "WP" and read["score"] and read["winner"]:
        hi, lo = max(read["score"]), min(read["score"])
        row["score_red"], row["score_blue"] = map(str, (hi, lo) if read["winner"] == "R" else (lo, hi))
    if read["stop"] and read["method"] in ("RSC", "RSC-I", "KO", "DSQ", "ABD"):
        row["stop_round"], row["stop_time"] = str(read["stop"][0]), read["stop"][1] or ""
    for i, (r, b) in enumerate(read["judges"], 1):
        row[f"j{i}_red"], row[f"j{i}_blue"] = str(r), str(b)
    return row


def is_reprint(read, rows, numbers) -> bool:
    """True when the bout is already stored: same number (or same category) and the same two boxers and teams."""
    for row in rows:
        if same_pair(row, read) >= 85 and (row["red_team"], row["blue_team"]) == (read["red_team"] or "", read["blue_team"] or ""):
            return True
        if bout_number(read["category"]) and row["bout_no"] == bout_number(read["category"]) and same_pair(row, read) >= 60 \
                and (row["red_team"] == (read["red_team"] or "") or row["blue_team"] == (read["blue_team"] or "")):
            return True
    return False


def repair_event(comp: dict, rows: list[dict], text: str, log: ChangeLog, next_id: int) -> list[dict]:
    reads = sheets.read_bouts(text)
    pairs, extras = align(rows, reads)
    full_names = sheets.read_entry_names(text)
    by_page = {id(rows[k]): read for k, read in pairs.items()}
    numbers = {r["bout_no"] for r in rows}

    for read in extras:
        if is_reprint(read, rows, numbers):
            continue
        row = new_row(list(rows[0]), read, next_id, comp)
        gender, weight, age = category(read["category"], comp)
        row.update(gender=gender, weight_class=weight, age_group=age)
        next_id += 1
        rows.append(row)
        by_page[id(row)] = read
        log.add("bouts", row["bout_id"], comp["competition_id"], "(row)", "", f"{read['red']} v {read['blue']}",
                "bout printed on the sheet but missing from the table")
    rows.sort(key=lambda r: by_page[id(r)]["line"])

    for row in rows:  # no class beside the bout: take it from the page heading or from a second printing of the bout
        if not row["weight_class"] or not re.search("kg", row["weight_label"], re.I):
            again = [by_page[id(row)]] + [r for r in extras if same_pair(row, r) >= 95]
            label = next((r["category"] for r in again if category(r["category"], comp)[1]), None)
            if label:
                log.set(row, "weight_class", category(label, comp)[1], "weight class printed elsewhere for the same bout")
                log.set(row, "weight_label", re.sub(r"\s+", " ", label), "weight class printed elsewhere for the same bout")
    known = {clean_name(n).upper() for r in rows for n in (r["red_name"], r["blue_name"])}
    for row in rows:
        read = by_page[id(row)]
        date = event_date(read["date"], comp["month"])
        if date:
            why = "session date printed on the sheet"
            if read["date"] != date:
                why = "year misprinted on the sheet"
            elif read["date_source"] != "session header":
                why = read["date_source"]
            log.set(row, "bout_date", date.isoformat(), why)
        number = bout_number(read["category"]) or read["heading_no"] or row["bout_no"]
        log.set(row, "bout_no", number, "bout number re-read from the sheet")
        set_result(log, row, read, "result re-read from the sheet")
        for side in ("red", "blue"):
            team = read[f"{side}_team"]
            if team and team != row[f"{side}_team"]:
                log.set(row, f"{side}_team", team, "team re-read from the sheet")
            elif NOT_A_TEAM.match(row[f"{side}_team"]):
                log.set(row, f"{side}_team", "", "result code stored as a team")
            printed = read[side]
            name = clean_name(printed)
            if read[f"{side}_cut"]:
                full = complete_name(printed, full_names) or complete_name(printed, known)
                log.set(row, f"{side}_name", full or name, "cut-off name completed from the entry list" if full else "name tidied")
            else:
                log.set(row, f"{side}_name", name, "name tidied")
    return rows


def add_finals(comp: dict, rows: list[dict], text: str, log: ChangeLog, next_id: int) -> list[dict]:
    """Add the finals that a book records only in its medal table."""
    for read in sheets.read_finals(text):
        flipped = dict(read, red=read["blue"], blue=read["red"])
        if any(max(same_pair(r, read), same_pair(r, flipped)) >= 85 for r in rows):
            continue
        gender, weight, age = category(read["category"], comp)
        row = new_row(list(rows[0]), dict(read, red=clean_name(read["red"]), blue=clean_name(read["blue"])), next_id, comp)
        row.update(gender=gender or ("F" if comp["gender"] == "Women" else "M"), weight_class=weight, age_group=age,
                   verification="official medal table")
        next_id += 1
        rows.append(row)
        log.add("bouts", row["bout_id"], comp["competition_id"], "(row)", "", f"{row['red_name']} v {row['blue_name']}",
                "final recorded only in the medal table; judges' cards are not in the book")
    return rows


def drop_superseded(rows: list[dict], log: ChangeLog) -> list[dict]:
    """A session sheet reissued after a review: keep the later version of each bout."""
    finals = {}
    for row in rows:  # the final is sometimes printed again on its own page
        finals.setdefault((row["gender"], row["bout_date"], name_key(row["red_name"]), name_key(row["blue_name"]), row["bout_no"]), []).append(row)
    for group in finals.values():
        for row in group[1:]:
            if row["bout_no"] and row["winner"] == group[0]["winner"] and row["weight_class"] in ("", group[0]["weight_class"]):
                log.add("bouts", row["bout_id"], row["competition_id"], "(row)", f"{row['red_name']} v {row['blue_name']}",
                        f"duplicate of bout_id {group[0]['bout_id']}", "same bout printed twice in the book")
                rows = [r for r in rows if r is not row]
    keep, last = [], {}
    for row in rows:
        key = (row["gender"], row["weight_class"], row["bout_no"])
        old = last.get(key) if row["bout_no"] else None
        if old and min(fuzz.token_set_ratio(old["red_name"], row["red_name"]), fuzz.token_set_ratio(old["blue_name"], row["blue_name"])) >= 90:
            log.add("bouts", old["bout_id"], old["competition_id"], "(row)", f"{old['red_name']} v {old['blue_name']}, winner {old['winner']}",
                    f"replaced by bout_id {row['bout_id']}, winner {row['winner']}", "sheet was reissued; the later version is kept")
            keep = [r for r in keep if r is not old]
        last[key] = row
        keep.append(row)
    return keep


def fill_teams(rows: list[dict], log: ChangeLog) -> None:
    teams = collections.defaultdict(set)
    for r in rows:
        for side in ("red", "blue"):
            if r[f"{side}_team"]:
                teams[name_key(r[f"{side}_name"])].add(r[f"{side}_team"])
    for r in rows:
        for side in ("red", "blue"):
            t = teams[name_key(r[f"{side}_name"])]
            if not r[f"{side}_team"] and len(t) == 1:
                log.set(r, f"{side}_team", next(iter(t)), "team taken from the boxer's other bouts at the event")


# Dublin 2025 press report: classes shared by men and women, settled by the boxers' names.
DUAL_GENDER = {"Gavin Ryan": "M", "Tadgh O'Donnell": "M", "Ava Henry": "F", "Gabrielle Mongan": "F", "Gabriel Mongan": "F"}


def fix_dual(rows: list[dict], log: ChangeLog) -> None:
    for r in rows:
        for side in ("red", "blue"):
            log.set(r, f"{side}_name", clean_name(r[f"{side}_name"]), "name tidied")
            if r[f"{side}_name"] in DUAL_GENDER:
                log.set(r, "gender", DUAL_GENDER[r[f"{side}_name"]], "class shared by men and women; set from the Irish boxer")


def elorda_pages(text: str) -> dict[int, str | None]:
    """Line number -> gender, from the spelling of the page heading."""
    page, sex = {}, None
    for i, s in enumerate(text.split("\n"), 1):
        m = re.search(r"II (intertantional|international) tournament Elorda", s)
        if m:
            sex = "F" if m.group(1) == "intertantional" else "M"
        page[i] = sex
    return page


def fix_categories(comp: dict, rows: list[dict], reads_text: str, log: ChangeLog) -> None:
    cid = comp["competition_id"]
    if cid == DUAL:
        fix_dual(rows, log)
    if cid == KHELO_WOMEN:
        for r in rows:
            log.set(r, "gender", "F", "women's event that had been loaded as men")
    if cid == ELORDA:  # women's pages are headed "intertantional", men's "international"
        page = elorda_pages(reads_text)
        for row, read in zip(rows, _in_order(rows, reads_text)):
            log.set(row, "gender", page[read["line"]], "women's and men's result pages have different headings")
    for r in rows:
        gender, weight, age = category(r["weight_label"], comp)
        if cid == JUNIOR_ASTANA:
            log.set(r, "gender", gender or "M", "girls' classes are marked JG on the sheet; the rest are boys")
        elif not r["gender"] and (gender or re.search(r"\(M", r["weight_label"])):
            log.set(r, "gender", gender or "M", "gender marked in the weight category")
        if comp["gender"] in ("Men", "Women") and cid != KHELO_WOMEN and not r["gender"]:
            log.set(r, "gender", comp["gender"][0].replace("W", "F"), "single-gender event")
        if weight and re.search(r"\d{1,2}:\d{2}", r["weight_label"]):  # "17:55:00 ... 48-50KG" had been read as 55 kg
            log.set(r, "weight_class", weight, "weight re-read; the bout's start time had been taken for it")
        if not r["weight_class"] and weight:
            log.set(r, "weight_class", weight, "weight re-read from the sheet")
        if r["age_group"] in ("", "Unknown"):
            if re.search(r"Young (Wo)?men", r["weight_label"], re.I):
                log.set(r, "age_group", "Youth U19", "'Young Men/Women' is the youth age group")
            elif age:
                log.set(r, "age_group", age, "age group in the weight category")
            elif comp["age_level"] in AGE.values():
                log.set(r, "age_group", comp["age_level"], "age group of the event")
            else:
                same = {x["age_group"] for x in rows if (x["gender"], x["weight_class"]) == (r["gender"], r["weight_class"])} - {"", "Unknown"}
                if len(same) == 1:
                    log.set(r, "age_group", same.pop(), "only age group with this weight at the event")


def _in_order(rows, text):
    reads = sheets.read_bouts(text)
    pairs, _ = align(rows, reads)
    return [pairs[k] for k in range(len(rows))]


def fix_open_classes(rows: list[dict], log: ChangeLog) -> None:
    """'+92 (M93kg)' was stored as 93+; the open class starts at the limit below it."""
    limits = collections.defaultdict(set)
    for r in rows:
        w = weight_number(r["weight_class"])
        if w and "+" not in r["weight_class"]:
            limits[r["gender"], r["age_group"]].add(w)
    for r in rows:
        m = re.match(r"^(\d+(?:\.\d+)?)\+kg$", r["weight_class"])
        if m:
            printed = re.search(r"\+\s*(\d+)\s*(?:kg)?\s*\(", r["weight_label"], re.I)
            below = float(m.group(1)) - 1
            if (printed and float(printed.group(1)) == below) or \
                    (float(m.group(1)) not in limits[r["gender"], r["age_group"]] and below in limits[r["gender"], r["age_group"]] and below in (80, 81, 92)):
                log.set(r, "weight_class", f"{below:g}+kg", "open class written one kilo above the limit")


def flag(rows: list[dict], log: ChangeLog) -> None:
    for r in rows:
        why = explain_judges(r)
        r["decided_by"] = {"review": "bout review", "tie-break": "judges' tie-break"}.get(why, "")
        new = "judges' cards do not match the winner" if why == "unexplained" else ""
        if not r["winner"]:
            new = "no contest" if r["method"] == "NC" else "winner not printed on the sheet"
        log.set(r, "qa_flag", new, "flag re-checked")


# Khelo India Youth Games 2025, women's finals: the book was printed before they were boxed. Results from the published report,
# https://www.outlookindia.com/sports/others/khelo-india-youth-games-2025-samuel-zadeng-clinches-gold-in-boxing-puts-mizoram-on-medal-tally
# It agrees with the book's standings in all seven classes where the book names a champion.
KHELO_WOMEN_FINALS = {  # bout number: winner, method, team score of winner and loser, round of the stoppage
    "96": ("B", "WP", None, ""), "97": ("R", "WO", None, ""), "98": ("B", "WP", None, ""), "99": ("R", "WP", (3, 2), ""),
    "100": ("R", "WP", None, ""), "101": ("R", "WP", (3, 2), ""), "102": ("R", "WP", None, ""), "103": ("R", "WP", None, ""),
    "104": ("R", "WP", None, ""), "105": ("B", "RSC", None, "3")}


def fill_published_finals(rows: list[dict], log: ChangeLog) -> None:
    for row in rows:
        if row["competition_id"] != KHELO_WOMEN or row["bout_no"] not in KHELO_WOMEN_FINALS:
            continue
        winner, method, score, stop = KHELO_WOMEN_FINALS[row["bout_no"]]
        why = "not in the book; taken from the published report of the finals"
        log.set(row, "winner", winner, why)
        log.set(row, "method", method, why)
        log.set(row, "stop_round", stop, why)
        if score:
            log.set(row, "score_red", score[0] if winner == "R" else score[1], why)
            log.set(row, "score_blue", score[1] if winner == "R" else score[0], why)
        row["verification"] = "published report"
