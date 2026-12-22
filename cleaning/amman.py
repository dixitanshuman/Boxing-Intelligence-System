"""Asian U17/U15 2025 (Amman) is a scanned book that was read by OCR. When a bout ended early the reader pushed the
country and corner into the name and stored the result code as the team. Repair those, and add the two bouts it missed."""
from __future__ import annotations

import re
from pathlib import Path

from rapidfuzz import fuzz

from cleaning.common import ChangeLog, name_key

MEDALLISTS = Path(__file__).parent / "data" / "amman_2025_medallists.txt"
AGES = {"u17": "Junior U17", "u15": "Sub-junior U15"}
NOCS = {"IPE": "TPE", "JPE": "TPE", "RE": "TPE", "IRL": "IRI"}
# Read from the page images: numbers the OCR got wrong (bout_id -> bout number), and bouts it skipped (pages 31 and 38).
NUMBERS = {"11023": "11", "11163": "153", "11203": "192"}
SKIPPED = [
    dict(bout_no="143", bout_date="2025-04-24", gender="F", weight_class="57kg", age_group="Junior U17", weight_label="57kg",
         red_name="ROSETSKA Viktoriia", red_team="UKR", blue_name="HE Shan-Yi", blue_team="TPE", winner="R", method="WP",
         score_red="4", score_blue="1", cards=[(30, 27), (30, 27), (30, 27), (27, 30), (30, 27)]),
    dict(bout_no="77", bout_date="2025-04-26", gender="M", weight_class="33kg", age_group="Sub-junior U15", weight_label="30-33kg",
         red_name="SANZHARBEKOV Aziretali", red_team="KGZ", blue_name="JANSHILIKOV Damir", blue_team="KAZ", winner="B", method="RSC",
         stop_round="3", stop_time="0:21", cards=[(18, 20), (18, 20), (17, 20), (17, 20), (17, 20)])]
MERGED = re.compile(r"^(?P<name>.+?)\s+(?P<team>[A-Z]{3})\W*\s*=?\s*(?P<corner>RED|BLUE)\b\s*(?P<rest>.*)$")


def medallists() -> list[dict]:
    out = []
    for line in MEDALLISTS.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        age, sex, weight, *people = line.split("|")
        for place, person in zip((1, 2, 3, 3), people):
            if person:
                name, team = person.rsplit(" ", 1)
                out.append(dict(gender=sex, age_group=AGES[age], weight_class=f"{weight}kg", place=place, name=name, team=team))
    return out


def repair(rows: list[dict], log: ChangeLog, next_id: int) -> list[dict]:
    why = "scanned book: country, corner and result had been read into the name"
    for r in rows:
        log.set(r, "bout_no", NUMBERS.get(r["bout_id"], r["bout_no"]), "bout number checked on the page image")
        for side in ("red", "blue"):
            name, team = r[f"{side}_name"], r[f"{side}_team"]
            m = MERGED.match(name)
            if m:
                rest = f"{team} {m['rest']}"
                method = re.search(r"\b(WP|RSC|ABD|KO|DSQ|WO)\b", rest)
                log.set(r, f"{side}_name", m["name"].strip(" -="), why)
                log.set(r, f"{side}_team", m["team"], why)
                log.set(r, "winner", m["corner"][0], why)
                if method:
                    log.set(r, "method", method.group(1), why)
                stop = re.search(r"R([1-3])\s*(\d{1,2}:\d{2})", rest)
                if stop:
                    log.set(r, "stop_round", stop.group(1), why)
                    log.set(r, "stop_time", stop.group(2), why)
                score = re.search(r"\b([0-5]):([0-5])\b", rest) if method and method.group(1) == "WP" else None
                if score:
                    high, low = max(score.groups()), min(score.groups())
                    log.set(r, "score_red", high if r["winner"] == "R" else low, why)
                    log.set(r, "score_blue", low if r["winner"] == "R" else high, why)
            else:
                m = re.match(r"^(.+?)\s+RE$", name)  # "HUANG Zih-Jin RE", team column shifted
                if m:
                    log.set(r, f"{side}_name", m.group(1), why)
                    log.set(r, f"{side}_team", "TPE", why)
            name = re.sub(r"[^\w .'\-]", "", re.sub(r"(?<=[A-Z])[!|]", "I", r[f"{side}_name"])).strip()
            log.set(r, f"{side}_name", name, "character misread by OCR")
            log.set(r, f"{side}_team", NOCS.get(r[f"{side}_team"], r[f"{side}_team"]), "country code misread by OCR")
        if r["weight_class"] == "62kg":
            log.set(r, "weight_class", "52kg", "bout 122 is men's 52kg on the page image")
        if r["age_group"] in ("", "Unknown"):
            log.set(r, "age_group", "Junior U17", "bout number falls inside the U17 sessions")
    for extra in SKIPPED:
        extra = dict(extra)
        row = dict.fromkeys(rows[0], "")
        cards = extra.pop("cards")
        row.update(extra, bout_id=str(next_id), competition_id=rows[0]["competition_id"], verification="ocr")
        for i, (a, b) in enumerate(cards, 1):
            row[f"j{i}_red"], row[f"j{i}_blue"] = str(a), str(b)
        next_id += 1
        rows.append(row)
        log.add("bouts", row["bout_id"], row["competition_id"], "(row)", "", f"{row['red_name']} v {row['blue_name']}",
                "bout printed in the scanned book but missed by OCR")
    official = medallists()
    for r in rows:  # spelling from the medal list, which is clean type
        for side in ("red", "blue"):
            for p in official:
                if p["team"] == r[f"{side}_team"] and p["gender"] == r["gender"] and p["weight_class"] == r["weight_class"] \
                        and p["age_group"] == r["age_group"] and fuzz.ratio(name_key(p["name"]), name_key(r[f"{side}_name"])) >= 85:
                    log.set(r, f"{side}_name", p["name"], "spelling on the official medal list")
    return rows
