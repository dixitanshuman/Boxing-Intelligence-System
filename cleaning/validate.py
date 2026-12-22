"""Check the cleaned tables. Prints one line per check and exits with 1 if any fails.

    python -m cleaning.validate --data <cleaned csv folder> --source "<Boxing Data folder>" --cache <folder with sheet text>
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import sys
from pathlib import Path

from cleaning import placings as brackets
from cleaning import sheets
from cleaning.bouts import AMMAN, DUAL
from cleaning.common import name_key, read_csv

TABLES = ["competitions", "bouts", "athletes", "placings", "athlete_aliases", "athlete_id_map", "change_log"]
METHODS = {"WP", "RSC", "RSC-I", "KO", "WO", "DSQ", "ABD", "NC", "BP", ""}


def class_of(x):
    return x["competition_id"], x["gender"], x["age_group"], x["weight_class"]


def structure(t):
    comps, athletes = {c["competition_id"] for c in t["competitions"]}, {a["athlete_id"]: a for a in t["athletes"]}
    bouts = t["bouts"]
    yield "bout ids are unique", [i for i, n in collections.Counter(b["bout_id"] for b in bouts).items() if n > 1]
    yield "athlete ids are unique", [i for i, n in collections.Counter(a["athlete_id"] for a in t["athletes"]).items() if n > 1]
    yield "every bout belongs to a competition", [b["bout_id"] for b in bouts if b["competition_id"] not in comps]
    sides = [(b, s) for b in bouts for s in ("red", "blue")]
    yield "every corner points to a boxer (placeholder opponents excepted)", [
        (b["bout_id"], b[f"{s}_name"]) for b, s in sides
        if b[f"{s}_athlete_id"] not in athletes and not (b[f"{s}_athlete_id"] == "" and b[f"{s}_name"].upper() == "XYZ")]
    yield "every placing and alias points to a boxer", [x["athlete_id"] for n in ("placings", "athlete_aliases") for x in t[n] if x["athlete_id"] not in athletes]
    yield "no boxer meets themselves", [b["bout_id"] for b in bouts if b["red_athlete_id"] and b["red_athlete_id"] == b["blue_athlete_id"]]
    yield "a boxer has one gender", [(b["bout_id"], b[f"{s}_name"]) for b, s in sides
                                     if b[f"{s}_athlete_id"] and athletes[b[f"{s}_athlete_id"]]["gender"] != b["gender"]]
    yield "a boxer boxes in one class per event", [
        k for k, v in _group(((b["competition_id"], b[f"{s}_athlete_id"]), class_of(b)[1:]) for b, s in sides if b[f"{s}_athlete_id"] and b["competition_id"] != DUAL).items() if len(v) > 1]
    yield "one placing per boxer per event", [k for k, n in collections.Counter((p["competition_id"], p["athlete_id"]) for p in t["placings"]).items() if n > 1]


def _group(pairs):
    out = collections.defaultdict(set)
    for k, v in pairs:
        out[k].add(v)
    return out


def content(t):
    bouts, comps = t["bouts"], {c["competition_id"]: c for c in t["competitions"]}
    for field in ("gender", "age_group", "weight_class", "bout_date"):
        yield f"no bout without {field}", [b["bout_id"] for b in bouts if b[field] in ("", "Unknown")]
    yield "winner is R, B or flagged", [b["bout_id"] for b in bouts if b["winner"] not in ("R", "B") and not b["qa_flag"]]
    yield "result codes are known", [(b["bout_id"], b["method"]) for b in bouts if b["method"] not in METHODS]
    yield "no team is a result code", [b["bout_id"] for b in bouts if {b["red_team"], b["blue_team"]} & {"RSC", "WP", "KO", "WO", "NC"}]
    yield "dates fit the event", [
        (b["bout_id"], b["bout_date"]) for b in bouts
        if not -45 <= (dt.date.fromisoformat(b["bout_date"]) - dt.date.fromisoformat(comps[b["competition_id"]]["month"] + "-01")).days <= 75]
    span = _group((b["competition_id"], dt.date.fromisoformat(b["bout_date"])) for b in bouts)
    yield "no event lasts over 21 days", [(c, str(min(d)), str(max(d))) for c, d in span.items() if (max(d) - min(d)).days > 21]
    yield "team score adds up", [
        (b["bout_id"], b["score_red"], b["score_blue"]) for b in bouts if b["method"] == "WP" and b["score_red"] != "" and b["winner"]
        and (int(b["score_red"]) > int(b["score_blue"])) != (b["winner"] == "R")]
    ages = [a for a in t["athletes"] if a["date_of_birth"]]
    yield "boxers with a birth date were 11 to 45 at their events", [
        (a["athlete_id"], a["date_of_birth"], a["first_seen"]) for a in ages
        if not 11 <= int(a["first_seen"][:4]) - int(a["date_of_birth"][:4]) or int(a["last_seen"][:4]) - int(a["date_of_birth"][:4]) > 45]


def results(t):
    count = collections.Counter((class_of(p), p["place"]) for p in t["placings"])
    most = {"1": 1, "2": 1, "3": 2, "5": 4, "9": 8, "17": 16, "33": 32}
    yield "no class has too many boxers on one place", [(k, n) for k, n in count.items() if n > most[k[1]]]
    place = {(p["competition_id"], p["athlete_id"]): int(p["place"]) for p in t["placings"]}
    skip = brackets.ROUND_ROBIN | brackets.QUALIFIERS | {DUAL}
    bad = []
    for b in t["bouts"]:
        if b["winner"] and b["competition_id"] not in skip and "result changed after" not in b["qa_flag"]:
            r, l = (place.get((b["competition_id"], b[f"{s}_athlete_id"])) for s in ("red", "blue"))
            if r and l and (r < l) != (b["winner"] == "R"):
                bad.append((b["bout_id"], b["competition_id"], b["red_name"], r, b["blue_name"], l))
    yield "winner finishes above the boxer they beat", bad
    size = {"F": 1, "SF": 2, "QF": 4, "R16": 8, "R32": 16, "R64": 32}
    held = collections.Counter((class_of(b), b["round"]) for b in t["bouts"] if b["round"] and b["competition_id"] != DUAL)
    yield "no round has more bouts than a bracket allows", [(k, n) for k, n in held.items() if n > size.get(k[1], 64)]


def known_results(t):
    """Totals that were checked against the official reports by hand."""
    code = {c["code"]: c["competition_id"] for c in t["competitions"]}

    def india(prefix):
        cid = next(v for k, v in code.items() if k.startswith(prefix))
        medals = collections.Counter(p["place"] for p in t["placings"] if p["competition_id"] == cid and p["team"] == "IND" and p["place"] in "123")
        bouts = [(b["winner"] == s[0].upper()) for b in t["bouts"] if b["competition_id"] == cid for s in ("red", "blue") if b[f"{s}_team"] == "IND"]
        return (medals["1"], medals["2"], medals["3"]), len(bouts), sum(bouts)

    for prefix, medals, bouts, wins in (("2026-11 World Boxing Cup Finals", (0, 4, 8), 29, 12), ("2025-09 World Boxing Championships", (2, 1, 1), None, None),
                                        ("2025-11 World Boxing Cup Final Greater", (9, 6, 5), None, None)):
        got = india(prefix)
        want = (medals, bouts or got[1], wins or got[2])
        yield f"India at {prefix}: medals {medals}" + (f", {bouts} bouts, {wins} wins" if bouts else ""), [] if got == want else [got]


def decisions_kept(t, path):
    """A person's decisions hold: pairs kept apart are two boxers marked unsure, confirmed pairs are one."""
    rows = read_csv(path)
    status = {a["athlete_id"]: a for a in t["athletes"]}
    codes = {c["competition_id"]: c["code"] for c in t["competitions"]}
    who = collections.defaultdict(set)
    for a in t["athlete_aliases"]:
        who[a["alias"], codes[a["competition_id"]]].add((a["athlete_id"], a["team"]))

    def ids(records):
        out = set()
        for r in records.split("; "):
            name, rest = r.rsplit(" (", 1)
            parts = rest.rstrip(")").split(", ", 2)
            out |= {i for i, team in who[name, parts[2]] if team in parts[0].split("/")}
        return out
    together, unmarked, parted = [], [], []
    for row in rows:
        a, b = ids(row["records_a"]), ids(row["records_b"])
        if row["decision"] == "same":
            if len(a | b) != 1:
                parted.append(row["question"])
            continue
        if not any(x != y and y in status[x]["may_be_same_as"].split(", ") for x in a for y in b):
            unmarked.append(row["question"])
        if len(a) == 1 and a == b:
            together.append(row["question"])
    yield "confirmed matches are one boxer", parted
    yield "listed matches are kept as two boxers", together
    yield "boxers in listed matches are marked unsure", unmarked


def against_source(t, source, cache):
    raw = {b["bout_id"]: b for b in read_csv(source / "database" / "csv" / "bouts.csv")}
    now = {b["bout_id"] for b in t["bouts"]}
    dropped = {c["row_id"] for c in t["change_log"] if c["field"] == "(row)" and c["old_value"]}
    added = {c["row_id"] for c in t["change_log"] if c["field"] == "(row)" and not c["old_value"]}
    yield "every original bout is kept or logged as removed", sorted(set(raw) - now - dropped)
    yield "every new bout is logged", sorted(now - set(raw) - added)
    logged = {(c["row_id"], c["field"]) for c in t["change_log"] if c["table"] == "bouts"}
    fields = ("gender", "age_group", "weight_class", "bout_date", "bout_no", "red_name", "red_team", "blue_name", "blue_team", "winner", "method", "score_red", "score_blue")
    yield "every changed bout value is logged", [(b["bout_id"], f) for b in t["bouts"] if b["bout_id"] in raw for f in fields
                                                 if b[f] != raw[b["bout_id"]][f] and (b["bout_id"], f) not in logged]
    old = {a["athlete_id"] for a in read_csv(source / "database" / "csv" / "athletes.csv")}
    used = {b[f"{s}_athlete_id"] for b in raw.values() for s in ("red", "blue")}
    yield "every original boxer id is mapped", sorted((old & used) - {m["old_athlete_id"] for m in t["athlete_id_map"]})
    conflicts, checked = [], 0
    for c in t["competitions"]:
        text = cache / f"{c['code']}.txt"
        if c["competition_id"] == AMMAN or not text.exists():
            continue
        stored = {frozenset((name_key(b["red_name"]), name_key(b["blue_name"]))): b for b in t["bouts"] if b["competition_id"] == c["competition_id"]}
        for f in sheets.read_finals(text.read_text(encoding="utf-8")):
            b = stored.get(frozenset((name_key(f["red"]), name_key(f["blue"]))))
            if b:
                checked += 1
                if name_key(b["red_name"] if b["winner"] == "R" else b["blue_name"]) != name_key(f["red"] if f["winner"] == "R" else f["blue"]):
                    conflicts.append((b["bout_id"], c["code"]))
    yield f"winners of {checked} finals agree with the printed medal tables", conflicts


def run(data: Path, source: Path | None, cache: Path | None, decisions: Path | None = None) -> int:
    t = {n: read_csv(data / f"{n}.csv") for n in TABLES}
    checks = [*structure(t), *content(t), *results(t), *known_results(t)]
    if source and cache:
        checks += against_source(t, source, cache)
    if decisions:
        checks += decisions_kept(t, decisions)
    for name, bad in checks:
        print(("ok    " if not bad else f"FAIL  {len(bad)}x ") + name + (f": {bad[:5]}" if bad else ""))
    failed = sum(bool(bad) for _, bad in checks)
    print(f"{len(checks) - failed} of {len(checks)} checks passed")
    return failed


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--source", type=Path)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--decisions", type=Path)
    a = ap.parse_args()
    sys.exit(1 if run(a.data, a.source, a.cache, a.decisions) else 0)
