"""Clean the boxing results database.

    python -m cleaning.run --source "<Boxing Data folder>" --out <folder> [--cache <folder for sheet text>]

Reads database/csv and the PDFs in National/ and International/; never writes to the source folder.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import re
from pathlib import Path

from cleaning import amman, bouts as repair, identity, placings, sheets
from cleaning.common import ChangeLog, name_key, read_csv, sheet_text, weight_number, write_csv

DROPPED = {"23"}  # National Games 2023 Goa: unreadable scan, left out at the owner's request
NO_READ = {repair.AMMAN, repair.DUAL}


def clean_bouts(comps, by_event, texts, log):
    out, next_id = [], 1 + max(int(b["bout_id"]) for rows in by_event.values() for b in rows)
    for comp in comps:
        cid, rows = comp["competition_id"], by_event.get(comp["competition_id"], [])
        if not rows:
            continue
        before = len(rows)
        if cid not in NO_READ:
            rows = repair.repair_event(comp, rows, texts[cid], log, next_id)
            rows = repair.add_finals(comp, rows, texts[cid], log, next_id + len(rows) - before)
        elif cid == repair.AMMAN:
            rows = amman.repair(rows, log, next_id)
        next_id += len(rows) - before
        repair.fix_categories(comp, rows, texts[cid], log)
        repair.fix_open_classes(rows, log)
        repair.fill_teams(rows, log)
        if cid not in NO_READ:
            rows = repair.drop_superseded(rows, log)
        repair.fill_published_finals(rows, log)
        repair.flag(rows, log)
        out += rows
    for b in out:
        weight = re.match(r"(\d+(?:\.\d+)?)(\+?)", b["weight_class"])
        b["weight_kg"], b["is_plus"] = f"{float(weight[1]):g}", "1" if weight[2] else "0"
        b["involves_india"] = "1" if next(c for c in comps if c["competition_id"] == b["competition_id"])["scope"] == "national" \
            or "IND" in (b["red_team"], b["blue_team"]) else "0"
    return out


def read_officials(comps, texts, old_placings, bouts):
    """Medal lists and draw-sheet standings of every event, one row per boxer."""
    rows, old_ids = [], collections.defaultdict(list)
    classes = {(b["competition_id"], b["gender"], b["weight_class"]) for b in bouts}
    for p in old_placings:
        old_ids[p["competition_id"], name_key(p["name"]), p["team"]].append(p["athlete_id"])
    for comp in comps:
        cid = comp["competition_id"]
        found = []
        if cid == repair.AMMAN:
            found = [dict(p, source="official medal list") for p in amman.medallists()]
        else:
            for kind, entries in (("official medal list", sheets.read_medals(texts[cid])), ("official standings", sheets.read_standings(texts[cid]))):
                women_marked = any(repair.category(e["category"], comp)[0] == "F" for e in entries)
                pages = repair.elorda_pages(texts[cid]) if cid == repair.ELORDA else None
                for e in entries:
                    gender, weight, age = repair.category(re.sub(r"^\s*\d+\s+(?=\D)", "", e["category"]), comp)
                    if cid == repair.JUNIOR_ASTANA:
                        gender = gender or "M"
                    if pages:
                        gender = pages[e["line"]] or gender
                    elif not gender and women_marked:
                        gender = "M"
                    if comp["gender"] in ("Men", "Women"):
                        gender = "F" if comp["gender"] == "Women" else "M"
                    below = f"{weight_number(weight[:-3] + 'kg') - 1:g}+kg" if weight.endswith("+kg") else ""
                    open_class = below if (cid, gender, weight) not in classes and (cid, gender, below) in classes else weight
                    found.append(dict(gender=gender, weight_class=open_class, age_group=age, place=e["place"],
                                      name=repair.clean_name(e["name"]), team=e["team"], source=kind))
        seen = set()
        for f in found:
            k = (f["gender"], f["weight_class"], f["age_group"], name_key(f["name"]), f["team"], f["place"], f["source"])
            if k not in seen:
                seen.add(k)
                f["old_ids"] = old_ids[cid, name_key(f["name"]), f["team"]][:1]
                rows.append(dict(f, competition_id=cid))
    return rows


def assign_ids(clusters, old_athletes):
    """Keep the old athlete_id of the record that carries most of its bouts; issue new ids only when a record was split."""
    claims = []
    for cid, c in clusters.items():
        ids = collections.Counter()
        for r in c.records:
            ids += r.old_ids
        claims += [(-n, int(i), cid) for i, n in ids.items()]
    new, taken = {}, set()
    for _, old, cid in sorted(claims):
        if cid not in new and old not in taken:
            new[cid] = old
            taken.add(old)
    next_id = max(int(a["athlete_id"]) for a in old_athletes) + 1
    for cid in sorted(clusters):
        if cid not in new:
            new[cid] = next_id
            next_id += 1
    return new


def display_name(cluster):
    """Fullest name printed at a fifth or more of the events; Indian names are written given name first, as on the national sheets."""
    counts = collections.Counter()
    for r in cluster.records:
        for n, k in r.names.items():
            counts[(n, r.domestic)] += k
    words = lambda n: len(set(name_key(n).split()))
    events = collections.Counter(k for r in cluster.records for k in {name_key(n) for n in r.names})
    usual = [x for x in counts if events[name_key(x[0])] >= 0.2 * len(cluster.records)] or list(counts)
    name, domestic = max(usual, key=lambda x: (words(x[0]), x[1], counts[x], x[0]))
    tokens = name.split()
    half = len(tokens) // 2
    if len(tokens) % 2 == 0 and name_key(" ".join(tokens[:half])) == name_key(" ".join(tokens[half:])):  # "NISHANT DEV Nishant Dev"
        tokens = tokens[half:]
    if cluster.records[0].pool == "IND" and not domestic and name != name.upper():
        family = [t for t in tokens if t.isupper() and len(t) > 1]
        given = [t for t in tokens if t not in family]
        if given and tokens[:len(family)] == family:
            tokens = given + family
    return " ".join(t if len(t) == 1 or not (t.isupper() or t.islower()) else re.sub(r"[^\W\d_]+", lambda m: m[0].capitalize(), t) for t in tokens)


def fill_results(rows, places, log):
    """A final without a printed result: the official standings say who won."""
    for b in rows:
        if b["winner"] or b["method"] == "NC":
            continue
        red, blue = (places.get(b["competition_id"], {}).get(b[f"{s}_athlete_id"]) for s in ("red", "blue"))
        if red and blue and red != blue:
            log.set(b, "winner", "R" if red < blue else "B", f"result not printed; official standings place them {red} and {blue}")
            log.set(b, "qa_flag", "winner taken from the official standings", "flag re-checked")
            continue
        later = {x[f"{s}_athlete_id"] for x in rows if x["competition_id"] == b["competition_id"] and placings.order(x) > placings.order(b) for s in ("red", "blue")}
        went_on = [s for s in ("red", "blue") if b[f"{s}_athlete_id"] in later]
        if len(went_on) == 1:
            log.set(b, "winner", went_on[0][0].upper(), "result not printed; only this boxer went on to the next round")
            log.set(b, "qa_flag", "winner taken from the next round", "flag re-checked")


def competition_facts(comp, rows, kinds, medal_only, log):
    def put(field, value, why):
        log.set(comp, field, value, why, table="competitions", key="competition_id")
    genders = {b["gender"] for b in rows} - {""}
    if genders:
        put("gender", {("M",): "Men", ("F",): "Women"}.get(tuple(sorted(genders)), "Men and Women"), "from the bouts at the event")
        dates = sorted(b["bout_date"] for b in rows)
        put("date_from", dates[0], "first bout date")
        put("date_to", dates[-1], "last bout date")
    put("bouts_loaded", len(rows), "recounted")
    put("india_bouts", sum(b["involves_india"] == "1" for b in rows), "recounted")
    if comp["competition_id"] in placings.QUALIFIERS:
        put("coverage", "complete", "qualifier: several boxers per weight went through, so there is no final by design")
    elif rows and comp["competition_id"] != repair.DUAL:
        done = sum(k != "incomplete" for k in kinds)
        put("coverage", "complete" if done >= 0.8 * len(kinds) else "partial", "share of weight classes with a full bracket")
    elif not rows and medal_only:
        put("coverage", "medals only", "official medal list")


def read_decisions(path, records, label):
    """decision ('different' or 'same') -> pairs of record groups, from the records named in each row."""
    by_label = collections.defaultdict(list)
    for r in records:
        by_label[label(r)].append(r.rid)
    out = {"different": [], "same": []}
    for row in read_csv(path):
        sides = [[i for name in row[k].split("; ") for i in by_label.get(name, [])] for k in ("records_a", "records_b")]
        if not all(sides):
            raise ValueError(f"{path.name}, question {row['question']}: records not found")
        out[row["decision"]].append(tuple(sides))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--decisions", type=Path, help="identity_decisions.csv: records that a person asked to keep apart, or confirmed as one boxer")
    ap.add_argument("--cache", type=Path, default=Path("sheet-text"))
    args = ap.parse_args()
    csvs = args.source / "database" / "csv"
    comps = [c for c in read_csv(csvs / "competitions.csv") if c["competition_id"] not in DROPPED]
    old_athletes = read_csv(csvs / "athletes.csv")
    old_bouts, old_placings = read_csv(csvs / "bouts.csv"), read_csv(csvs / "placings.csv")
    texts = {}
    for c in comps:
        pdf = args.source / ("National" if c["scope"] == "national" else "International") / f"{c['code']}.pdf"
        texts[c["competition_id"]] = sheet_text(pdf, args.cache)
    log, by_id = ChangeLog(), {c["competition_id"]: c for c in comps}
    by_event = collections.defaultdict(list)
    for b in old_bouts:
        by_event[b["competition_id"]].append(b)
    log.set(by_id[repair.KHELO_WOMEN], "gender", "Women", "women's event that had been loaded as men", "competitions", "competition_id")
    rows = clean_bouts(comps, by_event, texts, log)

    # who is who
    records, spelling = identity.build_records(rows, by_id)
    places_by_record, unplaced = identity.attach_official(records, read_officials(comps, texts, old_placings, rows), by_id)
    births = {cid: sheets.read_births(t) for cid, t in texts.items()}
    identity.attach_births(records, births)
    label = lambda r: f"{max(r.names, key=r.names.get)} ({'/'.join(r.teams)}, {r.weight}, {by_id[r.comp]['code']})"
    decisions = read_decisions(args.decisions, records, label) if args.decisions else {"different": [], "same": []}
    clusters, merges, apart = identity.link(records, decisions["different"], decisions["same"])
    ids = assign_ids(clusters, old_athletes)
    owner = {r.rid: ids[k] for k, c in clusters.items() for r in c.records}
    for r in records:
        for b, side in r.sides:
            b[f"{side}_athlete_id"] = owner[r.rid]
    for b in rows:
        for side in ("red", "blue"):
            if b[f"{side}_name"].upper() in identity.PLACEHOLDERS:
                b[f"{side}_athlete_id"] = ""

    # rounds and places
    official, official_class = collections.defaultdict(dict), collections.defaultdict(list)
    issues = []
    for rid, sources in places_by_record.items():
        r = records[rid]
        place = sources.get("official medal list", sources.get("official standings"))
        if len(set(sources.values())) > 1:
            issues.append(("warning", r.comp, f"{max(r.names, key=r.names.get)}: medal list says {sources['official medal list']}, standings say {sources['official standings']}"))
        official[r.comp][owner[rid]] = place
        official_class[r.comp].append((owner[rid], place, (r.gender, r.age, r.weight)))
    fill_results(rows, official, log)
    groups = collections.defaultdict(list)
    for b in rows:
        groups[b["competition_id"], b["gender"], b["age_group"], b["weight_class"]].append(b)
    kinds, final_places = collections.defaultdict(list), {}
    for key, group in groups.items():
        cid = key[0]
        if cid == repair.DUAL:
            continue
        for b in [] if cid in placings.QUALIFIERS else placings.loser_went_on(group):
            if b["method"] == "WP":  # judged bout: the result stands, but was changed outside the ring
                log.set(b, "qa_flag", "printed loser went on to the next round; result changed after the bout", "flag re-checked")
            else:
                log.set(b, "winner", "B" if b["winner"] == "R" else "R", "corner misprinted: the printed loser boxed on, the printed winner did not")
                log.set(b, "qa_flag", "winner corrected from the next round", "flag re-checked")
        listed = [place for a, place, k in official_class[cid] if k == key[1:]]
        rounds, kind = placings.bracket(group, {} if cid in placings.QUALIFIERS else official[cid], listed)
        kinds[cid].append(kind)
        for b in group:
            if b["round_source"] == "sheet" and (kind != "knockout" or rounds.get(b["bout_id"], b["round"]) == b["round"]):
                continue
            new = "" if cid in placings.QUALIFIERS else rounds.get(b["bout_id"], "")
            log.set(b, "round", new, "round recalculated from the repaired bracket")
            b["round_source"] = "derived" if new else ""
        if kind != "round robin" and cid not in placings.QUALIFIERS:
            final_places.update({(cid, a, key[1:]): (p, "derived from bouts") for a, p in placings.places_from_rounds(group).items()})
        elif kind == "round robin":
            issues.append(("info", cid, f"{key[1]} {key[2]} {key[3]}: boxers met more than once (round robin), so no rounds are given"))
    out_places = {}
    for (cid, a, cat), (p, src) in final_places.items():
        out_places[cid, a] = dict(competition_id=cid, athlete_id=a, gender=cat[0], age_group=cat[1], weight_class=cat[2], place=p, source=src)
    disagreements = 0
    for rid, sources in places_by_record.items():
        r, a = records[rid], owner[rid]
        place = official[r.comp][a]
        old = out_places.get((r.comp, a))
        if old and old["place"] != place and old["source"] == "derived from bouts":
            disagreements += 1
            issues.append(("warning", r.comp, f"{max(r.names, key=r.names.get)} {r.weight}: official place {place}, bouts suggest {old['place']}; official place kept"))
        source = "official medal list" if "official medal list" in sources else "official standings"
        out_places[r.comp, a] = dict(competition_id=r.comp, athlete_id=a, gender=r.gender, age_group=r.age, weight_class=r.weight, place=place, source=source)
    names = {}
    for r in records:
        names[r.comp, owner[r.rid]] = (max(r.names, key=r.names.get), r.teams.most_common(1)[0][0])
    placing_rows = [dict(competition_id=p["competition_id"], athlete_id=p["athlete_id"], name=names[p["competition_id"], p["athlete_id"]][0],
                         team=names[p["competition_id"], p["athlete_id"]][1], **{k: p[k] for k in ("gender", "age_group", "weight_class", "place", "source")})
                    for p in out_places.values()]
    placing_rows.sort(key=lambda p: (int(p["competition_id"]), p["gender"], p["age_group"], weight_number(p["weight_class"]) or 0, p["place"], p["name"]))

    # confirm flagged winners by what happened next
    for b in rows:
        if b["qa_flag"].startswith("judges'"):
            win, lose = (b["red_athlete_id"], b["blue_athlete_id"]) if b["winner"] == "R" else (b["blue_athlete_id"], b["red_athlete_id"])
            later = [x for x in rows if x["competition_id"] == b["competition_id"] and placings.order(x) > placings.order(b)]
            if any(win in (x["red_athlete_id"], x["blue_athlete_id"]) for x in later) and not any(lose in (x["red_athlete_id"], x["blue_athlete_id"]) for x in later):
                log.set(b, "qa_flag", "judges' cards printed against the winner; winner confirmed by the next round", "flag re-checked")

    # tables
    for c in comps:
        cid = c["competition_id"]
        competition_facts(c, [b for b in rows if b["competition_id"] == cid], kinds[cid], any(p["competition_id"] == cid for p in placing_rows), log)
    coverage = {c["competition_id"]: c["coverage"] for c in comps}
    for row in [*rows, *placing_rows]:
        row["coverage"] = coverage[row["competition_id"]]
    athletes, aliases = [], []
    in_doubt = collections.defaultdict(set)  # boxer -> boxers they may be the same as
    for one, other in decisions["different"]:
        for x in {owner[r] for r in one}:
            for y in {owner[r] for r in other}:
                in_doubt[x].add(y)
                in_doubt[y].add(x)
    for k, c in clusters.items():
        teams = collections.Counter()
        for r in c.records:
            teams.update({t: 1 for t in r.teams if t})
        indian = c.records[0].pool == "IND"
        dobs = collections.Counter(r.dob for r in c.records if r.dob)
        dob = max(dobs, key=lambda d: (not d.endswith("-01-01"), dobs[d])) if dobs else ""
        home = next((t for t, _ in teams.most_common() if t != "IND"), "") if indian else ""
        name = display_name(c)
        tokens = len(name_key(name).split())
        states = c.teams - identity.OPEN_TEAMS
        basis = "single event" if len(c.events) == 1 else "date of birth" if len([r for r in c.records if r.dob]) > 1 else \
            "full name" if tokens > 1 and min(len(x.split()) for x in c.keys) > 1 else \
            "one-word name, same team" if len(states) <= 1 else "one-word name, different teams"
        athletes.append(dict(athlete_id=ids[k], display_name=name, name_key=name_key(name), gender=c.records[0].gender,
                             nation="IND" if indian else teams.most_common(1)[0][0] if teams else "", is_indian=int(indian), date_of_birth=dob,
                             dob_source="entry list" if dob else "", home_team=home, teams=", ".join(t for t, _ in teams.most_common()),
                             n_events=len(c.events), is_provisional=int(indian and not dob), identity_basis=basis,
                             identity_status="unsure" if in_doubt[ids[k]] else "", may_be_same_as=", ".join(map(str, sorted(in_doubt[ids[k]]))),
                             born_from=max(c.born[0], 1900), born_to=c.born[1],
                             first_seen=min(r.first for r in c.records).isoformat(), last_seen=max(r.last for r in c.records).isoformat()))
        for r in c.records:
            for n in r.names:
                aliases += [dict(athlete_id=ids[k], alias=n, team=t, competition_id=r.comp) for t in r.teams]
    athletes.sort(key=lambda a: a["athlete_id"])
    aliases.sort(key=lambda a: (a["athlete_id"], int(a["competition_id"]), a["alias"]))
    merge_rows = []
    for i, m in enumerate(merges, 1):
        r = records[m["merged"]]
        if not {owner[i] for i in m["into"]} & {owner[i] for i in m["records"]}:
            continue  # taken apart again by a decision; listed in athletes_kept_apart
        merge_rows.append(dict(merge_id=i, athlete_id=owner[m["merged"]], name=next(iter(records[m["kept"]].names)), is_indian=int(r.pool == "IND"),
                               name_confidence=m["name_confidence"], share_against_rivals=m["share_against_rivals"], evidence=m["evidence"],
                               records_a="; ".join(label(records[i]) for i in m["into"]), records_b="; ".join(label(records[i]) for i in m["records"])))
    apart_rows = [dict(athlete_id=ids[x], other_athlete_id=ids[y], name=display_name(clusters[x]), other_name=display_name(clusters[y]),
                       is_indian=int(clusters[x].records[0].pool == "IND"), name_confidence=round(identity.cluster_confidence(clusters[x], clusters[y]), 2),
                       reason=why, record="; ".join(label(r) for r in clusters[x].records), other_record="; ".join(label(r) for r in clusters[y].records))
                  for (x, y), why in sorted(apart.items())]
    moved = collections.defaultdict(collections.Counter)
    for r in records:
        for old, n in r.old_ids.items():
            moved[old][owner[r.rid]] += n
    id_map = [dict(old_athlete_id=a["athlete_id"], old_name=a["display_name"], athlete_id=new, appearances=n, split=int(len(moved[a["athlete_id"]]) > 1))
              for a in old_athletes for new, n in moved.get(a["athlete_id"], {}).items()]
    at_event = {(r.comp, name_key(n)): owner[r.rid] for r in records for n in r.names}
    for a in old_athletes:  # boxers who only appear in a removed duplicate, and "XYZ" placeholders
        if a["athlete_id"] not in moved:
            events = {b["competition_id"] for b in old_bouts for s in ("red", "blue") if b[f"{s}_athlete_id"] == a["athlete_id"]}
            new = next((at_event[c, name_key(a["display_name"])] for c in events if (c, name_key(a["display_name"])) in at_event), "")
            id_map.append(dict(old_athlete_id=a["athlete_id"], old_name=a["display_name"], athlete_id=new, appearances=0, split=0))
    for b in rows:
        if b["qa_flag"]:
            issues.append(("info" if "confirmed" in b["qa_flag"] or "official standings" in b["qa_flag"] or b["qa_flag"].startswith(("no contest", "printed loser", "winner corrected", "winner taken")) else "warning",
                           b["competition_id"], f"Bout {b['bout_no']} ({b['red_name']} v {b['blue_name']}): {b['qa_flag']}"))
    issues.append(("warning", repair.AMMAN, "Read by OCR from a scanned book; stoppage round and time are missing for most early finishes"))
    for o in unplaced:
        issues.append(("info", o["competition_id"], f"Official list: {o['name']} ({o['team']}) place {o['place']} could not be tied to a weight class"))
    for conf, cid, a, ta, b, tb in spelling:
        merge_rows.append(dict(merge_id=len(merge_rows) + 1, athlete_id="", name=a, is_indian=int(by_id[cid]["scope"] == "national" or ta == "IND"),
                               name_confidence=round(conf, 2), share_against_rivals="", evidence="two spellings inside one bracket",
                               records_a=f"{a} ({ta}, {by_id[cid]['code']})", records_b=f"{b} ({tb}, {by_id[cid]['code']})"))

    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda b: (int(b["competition_id"]), b["bout_date"], int(b["bout_no"] or 0), int(b["bout_id"])))
    write_csv(out / "competitions.csv", comps)
    write_csv(out / "bouts.csv", rows, [*read_csv(csvs / "bouts.csv")[0], "decided_by", "coverage"])
    write_csv(out / "athletes.csv", athletes)
    write_csv(out / "athlete_aliases.csv", aliases)
    write_csv(out / "placings.csv", placing_rows)
    write_csv(out / "data_quality_issues.csv", [dict(issue_id=i, severity=s, competition_id=c, message=m) for i, (s, c, m) in enumerate(issues, 1)])
    write_csv(out / "source_documents.csv", [d for d in read_csv(csvs / "source_documents.csv") if d["competition_id"] not in DROPPED])
    write_csv(out / "change_log.csv", log.rows)
    write_csv(out / "athlete_merges.csv", merge_rows)
    write_csv(out / "athletes_kept_apart.csv", apart_rows)
    write_csv(out / "athlete_id_map.csv", id_map)
    print(f"{len(rows)} bouts, {len(athletes)} boxers ({sum(a['is_indian'] for a in athletes)} Indian), {len(placing_rows)} placings, "
          f"{len(log.rows)} field changes, {len(issues)} open notes, {disagreements} place disagreements")


if __name__ == "__main__":
    main()
