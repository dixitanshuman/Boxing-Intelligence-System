"""Second reading of the result sheets (pdftotext -layout), used to repair what the first parser missed.

The first parser (pipeline/parse_c74.py) finds almost every bout, but loses fields when a long name wraps
onto the next line, when a corner label is glued to a name ("BLUEMUKHAMMED..."), when a decision code is
spelled unusually ("W.O.", "Walkover", "DISQ") and when the date is not in English.
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata

GAP = re.compile(r"\s{2,}")
SCORE = re.compile(r"(\d{1,2})\s*[:\-]\s*(\d{1,2})")
CORNER_WORDS = {"RED", "BLUE"}
# Every spelling seen on the sheets, reduced to letters only.
METHODS = {
    "WP": "WP", "RSC": "RSC", "REC": "RSC", "SRC": "RSC", "RSAC": "RSC", "RSCH": "RSC", "RSCI": "RSC-I",
    "KO": "KO", "OK": "KO", "WO": "WO", "W0": "WO", "WALKOVER": "WO", "DNS": "WO",
    "DSQ": "DSQ", "DQ": "DSQ", "DISQ": "DSQ", "ABD": "ABD", "AB": "ABD", "RET": "ABD", "BD": "ABD",
    "BP": "BP", "NC": "NC", "CANCELLED": "NC", "BR": "WP",
}
TEAM = re.compile(r"^(?:(?!R\d$)[A-Z][A-Z0-9&/.]{1,6}|IBA-[NG]\s*(?:\.\.)?|SAI N|SAI \w)$")
MONTHS = {}
for number, names in enumerate([
        "JAN ENE STY LED", "FEB FEV LUT UNO", "MAR", "APR ABR KWI DUB", "MAY MAI MAJ KVE", "JUN CZE VN CVN",
        "JUL LIP CVC", "AUG AGO SIE SRP", "SEP SET WRZ ZAR", "OCT OUT PAZ RIJ", "NOV LIS", "DEC DIC DEZ GRU PRO"], 1):
    for name in names.split():
        MONTHS[name] = number
# Weekday abbreviations as printed (English, Spanish, Portuguese, Polish, Czech) -> Monday = 0.
WEEKDAYS = {w: d for d, words in enumerate([
    "MON LU SEG PON PO", "TUE MA TER WT UT", "WED MI QUA SR ST", "THU JU QUI CZW CT T", "FRI VI SEX PT PA",
    "SAT SA SAB SOB SO", "SUN DO DOM NIEDZ NE"]) for w in words.split()}
HEADER_DATE = re.compile(r"(?<![A-Z])([A-Z]{1,6})\.?\s+(\d{1,2})\.?\s+([A-Z]{2,4})[A-Z]*\.?\s+(\d{4})(?!\d)")
# The blue corner's own line: the label comes first, not at the end where it marks the winner.
BLUE_LINE = re.compile(r"^\s*(?:\S.{0,95}\s)?BLUE\s+\S|^\s*BLUE\s*$")
JUDGE = re.compile(r"(\d{1,2})\s*:\s*(\d{1,2})\s*\*?\s*$")
PRINTED = re.compile(r"Printed:\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\s+\d{1,2}:\d{2}")


def plain(text: str) -> str:
    text = (text or "").replace("Ł", "L").replace("ł", "l")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[\x00-\x08\x0e-\x1f]", "", text)


def fields(text: str) -> list[str]:
    return [f.strip() for f in GAP.split(text.strip()) if f.strip()]


def unglue(lines: list[str]) -> list[str]:
    """Separate a corner label printed hard against the name. Line numbers do not change."""
    out = list(lines)
    for i, s in enumerate(out):
        m = re.match(r"^(\s*)BLUE(?=[A-Z][A-Za-z\-]+[ A-Z])(?!\s)", s)
        if m and any(re.search(r"\bRED\b", p) for p in out[max(0, i - 3):i]):
            out[i] = s[:m.end()] + "  " + s[m.end():]
            continue
        m = re.match(r"^(\s*\d+\s+\d+\s+\S*(?:kg|KG|Kg)\S*\s+)RED(?=[A-Z])", s)
        if m:
            out[i] = s[:m.end()] + "  " + s[m.end():]
    return out


def method_of(field: str) -> tuple[str | None, str]:
    """'RSC(R2 01:08)' -> ('RSC', 'R2 01:08'); a field that is not a method -> (None, field)."""
    m = re.match(r"^\s*(RSC\s*-\s*[IH]|[A-Za-z]\.?[A-Za-z0]+\.?|Walkover)\*?\s*(?:\((.*)\)|\s(.*))?$", field)
    if not m:
        return None, field
    code = METHODS.get(re.sub(r"[^A-Z0]", "", m.group(1).upper()))
    return (code, (m.group(2) or m.group(3) or "").strip()) if code else (None, field)


def read_corner(head: str, wraps: list[str]) -> dict:
    """One corner: the text after RED/BLUE, plus any lines the name wrapped onto."""
    out = dict(name=None, team=None, won=False, method=None, detail="", review=False, wrapped=False)
    parts = fields(head)
    if parts and re.fullmatch(r"\(?\d{1,2}\)?", parts[0]):  # seed
        parts = parts[1:]
    if not parts:
        parts = fields(wraps.pop(0)) if wraps else []
        if not parts:
            return out
    name = parts[0]
    rest = parts[1:]
    for wrap in wraps:
        for f in fields(wrap):
            if f == "..":
                out["wrapped"] = True
            elif re.fullmatch(r"None|:|\.+", f):
                continue
            else:
                rest.append(f)
    m = re.match(r"^(.*\S)\s*\.\.$", name)
    if m:
        name, out["wrapped"] = m.group(1), True
    name = re.sub(r"\s+\d{1,2}$", "", name)  # seed printed after the name
    for f in rest:
        if f.upper() in CORNER_WORDS:
            out["won"] = f.upper()
            continue
        if re.fullmatch(r"(Red|Blue|RED|BLUE)\s+\S.*", f):
            out["won"] = f.split()[0].upper()
            f = f.split(None, 1)[1]
        code, tail = method_of(f)
        is_team = TEAM.match(f.upper() if len(f) == 3 else f)
        if out["team"] is None and is_team and not (code and out["won"]) and (code not in ("WP", "RSC", "KO", "WO", "NC") or f == "REC"):
            out["team"] = re.sub(r"\s*\.\.$", "", f).upper()
        elif code:
            out["method"] = code
            out["review"] |= f.upper().startswith("BR")
            out["detail"] = (out["detail"] + " " + tail).strip()
        elif re.match(r"^\(?R\d", f) or SCORE.match(f):
            out["detail"] = (out["detail"] + " " + f).strip()
    if out["team"] is None:
        m = re.match(r"^(.*\S)\s+([A-Z]{3})$", name)
        if m and not out["wrapped"]:
            name, out["team"] = m.group(1), m.group(2)
    out["name"] = name
    return out


def header_date(line: str) -> tuple[dt.date | None, int | None]:
    """A session date and the weekday printed beside it, or (None, None)."""
    if re.search(r"Report Created|As of", line):
        return None, None
    m = HEADER_DATE.search(plain(line))
    if m and m.group(1) in WEEKDAYS and m.group(3)[:3] in MONTHS:
        try:
            return dt.date(int(m.group(4)), MONTHS[m.group(3)[:3]], int(m.group(2))), WEEKDAYS[m.group(1)]
        except ValueError:
            return None, None
    m = re.match(r"^\s*(?:Ring \d+\s+BX\d+\s+)?(20\d\d)-(\d{2})-(\d{2}) \d{2}:\d{2}(?::\d{2})?(?:\s+Session.*)?\s*$", line) or \
        re.search(r"Session\s*\d+\s+(20\d\d)-(\d{2})-(\d{2})", line)
    if m:
        return dt.date(*map(int, m.groups())), None
    return None, None


def read_bouts(text: str) -> list[dict]:
    lines = unglue(text.split("\n"))
    bouts = []
    date = weekday = None
    page_start = 0
    heading_no = heading_cat = None
    i = 0
    while i < len(lines):
        s = lines[i]
        d, w = header_date(s)
        if d:
            date, weekday = d, w
        m = PRINTED.search(s)
        if m:  # IBA sheets carry the date only in the page footer
            printed = dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            for b in bouts[page_start:]:
                if b["date"] is None:
                    b["date"], b["date_source"] = printed, "print date on the results page"
            page_start = len(bouts)
        m = re.match(r"^\s*Bout (\d+)\s*$", s)
        if m:
            heading_no = m.group(1)
        m = re.match(r"^\s*(U\d\d-(?:Fem|M)ale-\d+\+?Kg)\s*$", s, re.I)
        if m:
            heading_cat = m.group(1)
        red = re.search(r"\bRED\b", s)
        if not red or re.search(r"Corner|Bout Result", s) or not re.search(r"\bRED\s+\S", s):
            i += 1
            continue
        j = next((k for k in range(i + 1, min(i + 5, len(lines))) if BLUE_LINE.search(lines[k])), None)
        if j is None or re.fullmatch(r"\s*(RED|BLUE)?\s*(WO|W\.O\.)?\s*", s[red.end():]):
            i += 1
            continue
        end = next((k for k in range(j + 1, min(j + 5, len(lines)))
                    if re.search(r"Referee|\bRED\s+\S|Judge", lines[k])), j + 1)
        blue = re.search(r"\bBLUE\b", lines[j])
        between = [x for x in lines[i + 1:j]]
        r = read_corner(s[red.end():], [x for x in between if x.strip()])
        b = read_corner(lines[j][blue.end():], [x for x in lines[j + 1:end] if x.strip() and "http" not in x])
        if not r["name"] or not b["name"]:
            i = j + 1
            continue
        judges = []
        for x in lines[j + 1:j + 11]:
            if re.search(r"\bRED\s+\S", x):
                break
            m = JUDGE.search(x)
            if m and "Report" not in x and "Page" not in x:
                judges.append((int(m.group(1)), int(m.group(2))))
        nothing_held = any(re.search(r"\bNone\b", x) for x in between)
        won = r["won"] or b["won"]
        method = r["method"] or b["method"]
        detail = r["detail"] or b["detail"]
        no_contest = method == "NC" or (nothing_held and not won)
        score = SCORE.search(re.sub(r"\(BR.*?\)|R\d\s*\d{1,2}:\d{2}", "", detail))
        if not method and won and score:
            method = "WP"
        stop = re.search(r"R(\d)\s*(\d{1,2}:\d{2})?", detail)
        pre = s[:red.start()]
        category = (pre + " " + lines[j][:blue.start()]).strip()
        if category and not re.search(r"kg", category, re.I):  # category pushed onto the line below
            category += "".join("   " + x.strip() for x in between if re.search(r"\d\s*kg", x, re.I))
        bouts.append(dict(
            line=i + 1, date=date, weekday=weekday, date_source="session header" if date else None,
            category=category or heading_cat, heading_no=heading_no if not pre.strip() else None,
            red=r["name"], red_team=r["team"], blue=b["name"], blue_team=b["team"],
            red_cut=r["wrapped"], blue_cut=b["wrapped"],
            winner=won[0] if won else None, method="NC" if no_contest else method, no_contest=no_contest,
            score=tuple(map(int, score.groups())) if score else None,
            review="BR" in detail or r["review"] or b["review"],
            judges=judges[:5] if any(a or c for a, c in judges[:5]) else [],
            stop=(int(stop.group(1)), stop.group(2)) if stop else None))
        i = j + 1
    return bouts


STANDING = re.compile(r"(?<![\d.])(\d{1,2})\.\s+([^\d()]+?)\s*\(([A-Z][A-Z0-9&/.\- ]{0,7})\)\s*(Gold|Silver|Bronze)?")
CATEGORY = re.compile(r"kg", re.I)


def read_standings(text: str) -> list[dict]:
    """Final placings printed on the draw sheets ("1. NAME (HAR) Gold ... 5. NAME (UP)")."""
    out, category = [], None
    lines = text.split("\n")
    for i, s in enumerate(lines):
        if "Draw Sheet" in s:
            near = [x for x in lines[max(0, i - 5):i + 6] if CATEGORY.search(x) and not re.search(r"\bRED\b", x)]
            category = re.sub(r"\s+", " ", near[0].strip()) if near else None
        for m in STANDING.finditer(s):
            place = int(m.group(1))
            if category and place in (1, 2, 3, 5, 9, 17):
                out.append(dict(category=category, place=place, name=m.group(2).strip(), team=m.group(3).strip(), line=i + 1))
    return out


MEDAL = re.compile(r"\b(GOLD|SILVER|BRONZE)\b\s+(.+?)\s{2,}([A-Z][A-Z0-9&/.\-]{1,7})\b")


def read_medals(text: str) -> list[dict]:
    """Medallists by event. The weight class is printed on the line above the gold medallist, beside the gold medallist, or
    beside the middle of the four names, so names are held until their block is complete."""
    out, block = [], []
    category = above = None  # class of the current block; class seen since the last medal line
    beside_gold = False  # then a class beside a silver medallist starts a new block: a title fight that was not held

    def close():
        nonlocal block
        if category:
            out.extend(dict(category=category, **m) for m in block)
        block = []

    for i, s in enumerate(text.split("\n")):
        if re.search(r"Weight Category|Medallists", s, re.I):
            above = None
        corner = re.search(r"\bRED\b|\bBLUE\b", s[:s.find("GOLD")] if "GOLD" in s else s)
        m = None if corner else MEDAL.search(s)
        before = s[:m.start()] if m else s
        heading = re.sub(r"\s+", " ", before.strip()) if not corner and re.search(r"\d\s*\+?\s*K?kg", before, re.I) else None
        if m and m.group(1) == "GOLD":
            close()
            category, above = above, None
            beside_gold = bool(heading)
        elif m and heading and beside_gold:
            close()
        if heading and (m or (block and not category)):
            category = heading
        elif heading:
            above = heading
        if m:
            block.append(dict(place={"GOLD": 1, "SILVER": 2, "BRONZE": 3}[m.group(1)], name=m.group(2).strip(), team=m.group(3), line=i + 1))
    close()
    return out


FINAL = re.compile(r"\bGOLD\s+(\S.*?)\s{2,}(?:\d{1,2}\s+)?([A-Z]{2,4})\s+(RED|BLUE)\s+(\S+)(?:\s+(.*))?$")


def read_finals(text: str) -> list[dict]:
    """Finals from the 'Finals Results' and 'Medallists by Event' tables that print the winning corner and the decision.
    Some books carry no other record of the last day. Same keys as read_bouts."""
    out, date, lines = [], None, text.split("\n")
    for i, s in enumerate(lines):
        head = HEADER_DATE.search(plain(s))
        if head and head.group(3) in MONTHS and "REPORT CREATED" not in plain(s):
            date = dt.date(int(head.group(4)), MONTHS[head.group(3)], int(head.group(2)))
        m = FINAL.search(s)
        method = METHODS.get(re.sub(r"[^A-Z0-9]", "", m.group(4).upper())) if m else None
        if m and SCORE.fullmatch(m.group(4)):  # decision printed without "WP"
            method = "WP"
        medal = next((x for x in map(MEDAL.search, lines[i + 1:i + 25]) if x), None)
        silver = medal if medal and medal.group(1) == "SILVER" else None
        if not method or not silver:
            continue
        rest = s[m.end(3):]
        stop = re.search(r"R(\d)(?:\s+(\d:\d{2}))?", rest)
        score = None if stop else SCORE.search(rest)
        gold, beaten = (m.group(1), m.group(2)), (silver.group(2).strip(), silver.group(3))
        red, blue = (gold, beaten) if m.group(3) == "RED" else (beaten, gold)
        out.append(dict(category=s[:m.start()].strip(), date=date, red=red[0], red_team=red[1], blue=blue[0], blue_team=blue[1],
                        winner=m.group(3)[0], method=method, score=tuple(map(int, score.groups())) if score else None,
                        stop=(int(stop.group(1)), stop.group(2)) if stop else None, judges=[], line=i + 1))
    return out


ENTRY = re.compile(r"^\s*(?:\d+\s+)?(Male|Female)\s{2,}(\S.*?)\s{2,}(\S.*?)\s{2,}((?:Elite|Youth|Junior)\s.*kg.*)$", re.I)


def read_entry_names(text: str) -> set[str]:
    """Full names from the IBA entry lists, family name first as on the bout sheets."""
    return {re.sub(r"\s+", " ", f"{m.group(2)} {m.group(3)}").upper()
            for m in map(ENTRY.match, text.split("\n")) if m}


NATION = re.compile(r"^\s*([A-Z]{3})\s*-\s*\S")
BORN = re.compile(r"^(?P<left>.*?\S)\s{2,}(?:(?P<d>\d{1,2})\s+(?P<m>[A-Za-z]{3})\s+(?P<y>(?:19|20)\d\d)|(?P<iso>(?:19|20)\d\d-\d\d-\d\d)(?:T[\d:.]+Z)?)\s*$")


def read_births(text: str) -> list[dict]:
    """Dates of birth on the entry lists: name, team (when shown), date."""
    out, nation = [], None
    for s in text.split("\n"):
        m = NATION.match(s)
        if m:
            nation = m.group(1)
        elif re.search(r"Total|Report Created|As of", s):
            nation = None if "Total" in s else nation
            continue
        m = BORN.match(s)
        if not m:
            continue
        try:
            born = dt.date.fromisoformat(m["iso"]) if m["iso"] else dt.date(int(m["y"]), MONTHS[m["m"].upper()], int(m["d"]))
        except (KeyError, ValueError):
            continue
        if not 1980 <= born.year <= 2014:
            continue
        parts = [p for p in fields(m["left"]) if not re.search(r"\d", p) and p not in ("M", "W", "F")]
        team = nation
        codes = [p for p in parts if re.fullmatch(r"[A-Z]{3}", p)]
        if codes and len(parts) > 1:
            team = codes[0]
            parts.remove(codes[0])
        if parts and team in (None, "BOX"):  # one table for all nations: "ARM RUDOLF GARBOYAN"
            m = re.match(r"^([A-Z]{3})\s+(\S.*)$", parts[-1])
            if m:
                team, parts = m.group(1), [m.group(2)]
        if parts:
            out.append(dict(name=parts[-1] if codes else parts[0], team=team, born=born.isoformat()))
    return out
