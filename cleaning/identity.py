"""Decide which appearances belong to the same boxer.

Rule set by the data owner: two records are the same boxer when the name match is above 50% confidence.
Records are still kept apart when they cannot be one person:
  * both are at the same event, or boxed elsewhere during the same days,
  * the entry lists give different dates of birth,
  * the age groups leave no common year of birth,
  * the weight classes are too far apart for the time between them.
When a short name could belong to several different boxers, it goes to the one whose team, weight and dates fit best,
provided that boxer is more likely than all the rivals together (above 50%); otherwise it stays separate.
"""
from __future__ import annotations

import collections
import datetime as dt
import heapq
import math

from cleaning.common import name_key, weight_number
from cleaning.names import GENERIC, fold, name_confidence

THRESHOLD = 0.5
PLACEHOLDERS = {"XYZ"}
# Employers and institutions select from every state, so a change to or from them is not evidence of a different boxer.
OPEN_TEAMS = {"IND", "SSCB", "SPSCB", "RSPB", "AIP", "AIPSCB", "REC", "SAI", "SAI N", "NCOE", "BSF", "CRPF", "ITBP", "IBA", "AIPUK"}
SAME_NATION = {"ENG": "GBR", "SCO": "GBR", "WAL": "GBR", "NIR": "IRL", "SIN": "SGP", "IBA-N": "NEUTRAL", "AIN": "NEUTRAL"}
# Oldest and youngest age in the year of the event (checked against the dates of birth on the entry lists).
BIRTH = {"Sub-junior U15": (14, 12), "Junior U17": (16, 14), "Youth U19": (18, 15), "U22/U23": (23, 18), "Elite": (41, 19)}
# The January 2023 Khelo India Games were the 2022 edition, with the 2022 age limits.
BIRTH_EVENT = {"University Games": (29, 17), "School Games": (19, 13), "Asian Youth Games": (17, 14), "Youth Games Men Bhopal": (19, 15), "Youth Games Women Bhopal": (19, 15)}


class Record:
    """One boxer at one event (all of their bouts there)."""
    __slots__ = ("rid", "comp", "pool", "gender", "age", "weight", "teams", "names", "key", "first", "last", "born", "dob",
                 "old_ids", "sides", "domestic", "losses", "wins", "opponents")


def birth_years(age_group, comp_name, year):
    young = next((v for k, v in BIRTH_EVENT.items() if k in comp_name), None) or BIRTH.get(age_group)
    return (year - young[0], year - young[1]) if young else (1900, 2100)


def dob_conflict(a, b):
    """Dates clash when the year and another part differ; a single mistyped part, or a 1 January filler, does not count."""
    if not a or not b or a[:4] == b[:4] or "-01-01" in (a[4:], b[4:]):
        return False
    return a[5:] != b[5:]


def attach_births(records, births):
    """births: competition_id -> list of {name, team, born} read from that event's entry list."""
    found = 0
    for r in records:
        hits = {b["born"] for b in births.get(r.comp, ()) if (b["team"] in (None, *r.teams)) and name_confidence(name_key(b["name"]), r.key) >= 0.9}
        if len(hits) == 1:
            r.dob = hits.pop()
            found += 1
    return found


def build_records(bouts, comps):
    """Group bout corners into event records and join spelling variants inside one bracket."""
    groups = collections.OrderedDict()
    for b in bouts:
        comp = comps[b["competition_id"]]
        for side in ("red", "blue"):
            name, team = b[f"{side}_name"], b[f"{side}_team"]
            if not name or name.upper() in PLACEHOLDERS:
                continue
            k = (b["competition_id"], b["gender"], b["age_group"], b["weight_class"], name_key(name), team)
            groups.setdefault(k, []).append((b, side))
    brackets = collections.defaultdict(list)
    for (cid, gender, age, weight, key, team), sides in groups.items():
        r = Record()
        comp = comps[cid]
        r.comp, r.gender, r.age, r.weight = cid, gender, age, weight
        r.domestic = comp["scope"] == "national"
        r.pool = "IND" if r.domestic or team == "IND" else SAME_NATION.get(team, team)
        r.teams, r.key, r.sides = collections.Counter({team: len(sides)}), key, list(sides)
        r.names = collections.Counter(b[f"{s}_name"] for b, s in sides)
        r.old_ids = collections.Counter(b[f"{s}_athlete_id"] for b, s in sides if b[f"{s}_athlete_id"])
        r.opponents = {name_key(b["blue_name" if s == "red" else "red_name"]) for b, s in sides}
        r.losses = sum(1 for b, s in sides if b["winner"] and b["winner"] != s[0].upper())
        dates = sorted(b["bout_date"] for b, _ in sides)
        r.first, r.last = (dt.date.fromisoformat(d) for d in (dates[0], dates[-1]))
        r.born = birth_years(age, comp["name"], int(comp["month"][:4]))
        r.wins = sum(1 for b, s in sides if b["winner"] == s[0].upper() and b["method"] != "WO")
        r.dob = None
        brackets[cid, gender, age, weight].append(r)
    joined, records = [], []
    for members in brackets.values():
        records += _join_bracket(members, joined, single_loss=members[0].comp != "73")
    for i, r in enumerate(records):
        r.rid = i
    return records, joined


def _join_bracket(members, joined, single_loss):
    """Same bracket, near-identical name, never met, and at most one loss between them: one boxer spelt two ways."""
    changed = True
    while changed:
        changed = False
        best = None
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                same_team = bool(set(a.teams) & set(b.teams)) or "" in a.teams or "" in b.teams
                conf = name_confidence(a.key, b.key)
                if not same_team and (conf < 0.9 or len(a.key.split()) < 2):
                    continue
                if same_team and conf <= THRESHOLD and _typo(a.key, b.key):
                    conf = 0.6
                if conf <= THRESHOLD or b.key in a.opponents or (single_loss and a.losses + b.losses > 1):
                    continue
                if {id(x) for x, _ in a.sides} & {id(x) for x, _ in b.sides}:
                    continue
                if single_loss and not _in_sequence(a, b):
                    continue
                if best is None or conf > best[0]:
                    best = (conf, a, b)
        if best:
            conf, a, b = best
            joined.append((conf, a.comp, max(a.names, key=a.names.get), "/".join(a.teams), max(b.names, key=b.names.get), "/".join(b.teams)))
            a.names += b.names
            a.teams += b.teams
            a.old_ids += b.old_ids
            a.sides += b.sides
            a.losses += b.losses
            a.wins += b.wins
            a.opponents |= b.opponents
            a.key = max((a.key, b.key), key=lambda k: (len(k.split()), len(k)))
            a.first, a.last, a.dob = min(a.first, b.first), max(a.last, b.last), a.dob or b.dob
            members = [m for m in members if m is not b]
            changed = True
    return members


def _typo(a, b):
    from rapidfuzz import fuzz
    return min(len(a), len(b)) >= 5 and fuzz.ratio(a, b) >= 82


def _in_sequence(a, b):
    """The record that lost must not box again afterwards, and two bouts cannot fall on one day."""
    days_a, days_b = ({x["bout_date"] for x, _ in r.sides} for r in (a, b))
    if days_a & days_b:
        return False
    for loser, other in ((a, b), (b, a)):
        lost = [x["bout_date"] for x, s in loser.sides if x["winner"] and x["winner"] != s[0].upper()]
        if lost and max(x["bout_date"] for x, _ in other.sides) > max(lost):
            return False
    return True


def attach_official(records, officials, comps):
    """Tie every line of the official medal lists and standings to an event record; add records for medallists whose bouts
    are not in the result book. Returns {record id: {source: place}} and the lines that could not be placed."""
    by_event = collections.defaultdict(list)
    for r in records:
        by_event[r.comp].append(r)
    places, unplaced = collections.defaultdict(dict), []
    for o in officials:
        key = name_key(o["name"])
        if not key or key in PLACEHOLDERS:
            continue
        best = None
        for r in by_event[o["competition_id"]]:
            if (o["gender"] and r.gender != o["gender"]) or (o["weight_class"] and r.weight and r.weight != o["weight_class"]):
                continue
            if o["age_group"] and r.age != o["age_group"] and comps[r.comp]["age_level"] == "Unknown":
                continue
            conf = max(name_confidence(key, name_key(n)) for n in (*r.names, r.key))
            if conf <= THRESHOLD and o["team"] in r.teams and _typo(key, r.key):
                conf = 0.6
            printed = o["name"].upper()
            if len(printed) >= 10 and any(n.upper().startswith(printed) or printed.startswith(n.upper()) for n in r.names if len(n) >= 10):
                conf = max(conf, 0.95)  # draw sheets cut names at 18 letters
            short = key.split()
            if conf < 0.9 and min(map(len, short)) == 1 and o["team"] in r.teams:  # draw sheets print "AMANKUL U"
                initials, rest = [t for t in short if len(t) == 1], set(r.key.split())
                if {t for t in short if len(t) > 1} <= rest and all(any(t[0] == i for t in rest) for i in initials):
                    conf = 0.9
            if o["team"] not in r.teams:
                conf -= 0.35
            if conf > THRESHOLD and (best is None or conf > best[0]):
                best = (conf, r)
        if best:
            r = best[1]
        elif o["gender"] and o["weight_class"]:
            comp = comps[o["competition_id"]]
            r = Record()
            r.comp, r.gender, r.weight = o["competition_id"], o["gender"], o["weight_class"]
            r.age = o["age_group"] or comp["age_level"]
            r.domestic = comp["scope"] == "national"
            r.pool = "IND" if r.domestic or o["team"] == "IND" else SAME_NATION.get(o["team"], o["team"])
            r.teams, r.key, r.sides, r.names = collections.Counter([o["team"]]), key, [], collections.Counter([o["name"]])
            r.old_ids, r.opponents, r.losses, r.dob = collections.Counter(o.get("old_ids", ())), set(), 0, None
            r.wins = {1: 3, 2: 2, 3: 1}.get(o["place"], 0)
            start = comp["date_from"] or comp["month"] + "-15"
            r.first = r.last = dt.date.fromisoformat(start)
            r.born = birth_years(r.age, comp["name"], int(comp["month"][:4]))
            r.rid = len(records)
            records.append(r)
            by_event[r.comp].append(r)
        else:
            unplaced.append(o)
            continue
        places[r.rid].setdefault(o["source"], o["place"])
    return places, unplaced


class Cluster:
    __slots__ = ("records", "events", "spans", "keys", "born", "dob", "teams", "timeline", "version", "strength", "national")

    def __init__(self, r):
        self.records, self.events, self.spans = [r], {r.comp}, [(r.first, r.last)] if r.sides else []
        self.keys, self.born, self.dob = {r.key}, r.born, r.dob
        if r.dob and not r.dob.endswith("-01-01"):  # one year either way, for a misprint
            year = int(r.dob[:4])
            narrow = max(r.born[0], year - 1), min(r.born[1], year + 1)
            self.born = narrow if narrow[0] <= narrow[1] else (year - 1, year + 1)
        self.teams = set(r.teams) - {""}
        self.timeline = [(r.first, weight_number(r.weight), r.age, "+" in r.weight)]
        self.version = 0
        self.national = r.pool == "IND" and not r.domestic
        self.strength = r.wins if r.domestic else None  # best domestic run, None for national-team records only

    def absorb(self, b):
        a = self
        a.records += b.records
        a.events |= b.events
        a.spans += b.spans
        a.keys |= b.keys
        born = max(a.born[0], b.born[0]), min(a.born[1], b.born[1])
        a.born = born if born[0] <= born[1] else a.born
        a.dob, a.teams = a.dob or b.dob, a.teams | b.teams
        a.timeline += b.timeline
        a.national = a.national or b.national
        a.strength = max((x for x in (a.strength, b.strength) if x is not None), default=None)


# Weight change between events, measured on boxers known by full name and team (3,300 adult, 820 youth, 690 junior pairs).
# Kilos up at once, kilos up per year, usual growth per year. About 99 in 100 real boxers stay inside.
GROWTH = {"adult": (5.5, 2.0, 0.5), "youth": (5.5, 3.5, 1.0), "junior": (6.0, 4.5, 2.5)}
STAGE = {"Youth U19": "youth", "Junior U17": "junior", "Sub-junior U15": "junior"}


def weight_strain(earlier, later):
    """How unusual the move between two weight classes is: 0 = as expected, 1 = at the limit, above 1 = outside it."""
    (d1, w1, age, plus1), (d2, w2, _, plus2) = earlier, later
    if w1 is None or w2 is None:
        return 0.0
    years = abs((d2 - d1).days) / 365.25
    start, per_year, usual = GROWTH[STAGE.get(age, "adult")]
    size = max(1.0, w1 / 65)  # classes are further apart for heavier boxers
    move = w2 - w1 - min(usual * years, max(w2 - w1, 0))
    limit = (start + (per_year - usual) * years) * size + (8 if plus2 else 0) if move > 0 else (5.5 + years) * size + (8 if plus1 else 0)
    return abs(move) / limit


def _weight_ok(earlier, later):
    """The outer limit, for boxers whose full name and team agree."""
    (d1, w1, age, plus1), (d2, w2, _, plus2) = earlier, later
    if w1 is None or w2 is None:
        return True
    years = (d2 - d1).days / 365.25
    up = 8 + (8 if age in STAGE else 3) * years + (8 if plus2 else 0)
    down = 7 + 2 * years + (8 if plus1 else 0)
    return -down <= w2 - w1 <= up


def well_named(a, b) -> bool:
    """Same full name and same team, or the same date of birth: weight then only rules out the impossible."""
    if a.dob and a.dob == b.dob:
        return True
    words = min(len([t for t in k.split() if t not in GENERIC and len(t) > 1]) for k in a.keys | b.keys)
    return words > 1 and bool(a.teams & b.teams) and cluster_confidence(a, b) >= 0.9


def contradiction(a: Cluster, b: Cluster) -> str:
    """Why these records cannot be one person, or ''."""
    if a.events & b.events:
        return "both at the same event"
    if dob_conflict(a.dob, b.dob):
        return "different dates of birth"
    lo, hi = max(a.born[0], b.born[0]), min(a.born[1], b.born[1])
    if lo > hi and not (a.dob and b.dob):  # two matching dates of birth settle it
        return "age groups do not fit one year of birth"
    if any(s1 <= e2 and s2 <= e1 for s1, e1 in a.spans for s2, e2 in b.spans):
        return "boxing at two events on the same days"
    line = sorted(a.timeline + b.timeline, key=lambda t: t[0])
    steps = [(x, y) for x, y in zip(line, line[1:])]
    if not all(_weight_ok(x, y) for x, y in steps) or (any(weight_strain(x, y) > 1 for x, y in steps) and not well_named(a, b)):
        return "weight classes too far apart"
    return ""


def cluster_confidence(a: Cluster, b: Cluster) -> float:
    return min(name_confidence(x, y) for x in a.keys for y in b.keys)


def context(a: Cluster, b: Cluster) -> float:
    """Weight of evidence: name, team, weight class and time. Used to choose between namesakes."""
    score = 0.0
    if a.dob and a.dob == b.dob:
        score += 8
    home_a, home_b = a.teams - OPEN_TEAMS, b.teams - OPEN_TEAMS
    if home_a & home_b:
        score += 2.5
    elif a.teams & b.teams - {"IND"}:
        score += 1.5
    elif home_a and home_b:
        score -= 1.0
    if (a.strength is None) != (b.strength is None):  # India selects boxers who win at the nationals
        score += min(b.strength if a.strength is None else a.strength, 4) * 0.5 - 0.5
    days, x, y = min(((abs((x[0] - y[0]).days), x, y) for x in a.timeline for y in b.timeline), key=lambda g: g[0])
    gap = days, abs((x[1] or 0) - (y[1] or 0))
    score += 1.5 - 3 * min(weight_strain(*sorted((x, y), key=lambda t: t[0])), 1.0)
    if a.national and b.national and gap[1] <= 5 and gap[0] <= 550:
        score += 2.5  # India rarely sends two namesakes to the same class within a year and a half
    return score + (0.5 if gap[0] <= 400 else 0) + 4 * cluster_confidence(a, b)


CONFIRMED = "confirmed by a person"
UNCONFIRMED = "kept apart for now, not confirmed as the same boxer"
AMBIGUOUS = "several different boxers fit this name equally well"
TEAM_MARGIN = 0.5  # how much better than a team-mate a match must be


def link(records, apart=(), together=()):
    """Agglomerate records into boxers. Returns clusters, the merge log and the pairs held apart.

    apart, together: (record ids, record ids) pairs that a person asked to keep separate, or confirmed as one boxer."""
    clusters = {r.rid: Cluster(r) for r in records}
    by_token = collections.defaultdict(set)
    for r in records:
        for t in r.key.split():
            if t not in GENERIC and len(t) > 1:
                by_token[r.pool, r.gender, fold(t)[:4]].add(r.rid)
        by_token[r.pool, r.gender, "=" + "".join(sorted(r.key.replace(" ", "")))].add(r.rid)
    near = collections.defaultdict(set)
    rec = {r.rid: r for r in records}
    for ids in by_token.values():
        ids = sorted(ids)
        for i, x in enumerate(ids):
            for y in ids[i + 1:]:
                if y not in near[x] and name_confidence(rec[x].key, rec[y].key) > THRESHOLD:
                    near[x].add(y)
                    near[y].add(x)
    heap, blocked, merges = [], {}, []

    def push(x, y):
        a, b = clusters[x], clusters[y]
        conf = cluster_confidence(a, b)
        if conf <= THRESHOLD:
            return
        heapq.heappush(heap, (-(2 * conf + context(a, b)), min(x, y), max(x, y), a.version + b.version))

    def join(x, y, conf, share, support, note=""):
        a, b = clusters[x], clusters[y]
        blocked.pop((x, y), None)
        merges.append(dict(kept=x, merged=y, name_confidence=round(conf, 2), share_against_rivals=round(share, 2), support=round(support, 1),
                           evidence=evidence(a, b) + note, records=[r.rid for r in b.records], into=[r.rid for r in a.records]))
        a.absorb(b)
        a.version += b.version + 1
        del clusters[y]
        near[x] |= near.pop(y, set())
        near[x] = {z for z in near[x] if z in clusters and z != x}
        for z in near[x]:
            near[z].discard(y)
            near[z].add(x)
            push(x, z)

    for x in near:
        for y in near[x]:
            if x < y:
                push(x, y)
    while heap:
        _, x, y, version = heapq.heappop(heap)
        if x not in clusters or y not in clusters:
            continue
        a, b = clusters[x], clusters[y]
        if version != a.version + b.version:
            continue
        why = contradiction(a, b)
        if why:
            blocked[x, y] = why
            continue
        conf, support = cluster_confidence(a, b), context(a, b)
        share = 1.0
        for one, other, me in ((a, b, x), (b, a, y)):  # other boxers this record could equally be
            rivals = 0.0
            for z in near[me]:
                c = clusters.get(z)
                if c is None or c is other or c is one or cluster_confidence(one, c) <= THRESHOLD or contradiction(one, c):
                    continue
                if cluster_confidence(other, c) <= THRESHOLD or contradiction(other, c):
                    rivals += math.exp(context(one, c) - support)
            share = min(share, 1 / (1 + rivals))
        if share <= THRESHOLD:
            blocked[x, y] = AMBIGUOUS
            continue
        join(x, y, conf, share, support)

    # Second look at boxers left alone between several candidates: one who shows up again for the same state or employer is
    # taken to be that team's boxer, unless a team-mate fits about as well.
    while True:
        best = None
        for (x, y), why in blocked.items():
            if why != AMBIGUOUS or x not in clusters or y not in clusters:
                continue
            a, b = clusters[x], clusters[y]
            shared = (a.teams & b.teams) - {"IND"}
            conf = cluster_confidence(a, b)
            if not shared or conf <= THRESHOLD or contradiction(a, b):
                continue
            support = context(a, b)
            rivals = [context(one, c) for one, me, other in ((a, x, b), (b, y, a)) for z in near[me] if (c := clusters.get(z)) and c is not other
                      and c.teams & one.teams - {"IND"} and cluster_confidence(one, c) > THRESHOLD and not contradiction(one, c)
                      and (cluster_confidence(other, c) <= THRESHOLD or contradiction(other, c))]
            if all(support - r >= TEAM_MARGIN for r in rivals) and (best is None or support > best[0]):
                share = 1 / (1 + sum(math.exp(r - support) for r in rivals))
                best = support, x, y, conf, share
        if not best:
            break
        support, x, y, conf, share = best
        join(x, y, conf, share, support, "; settled by the shared team")
    for one, other in together:
        home = {r.rid: x for x, c in clusters.items() for r in c.records}
        for y in sorted({home[r] for r in (*one, *other)} - {home[one[0]]}):
            x = home[one[0]]
            if clusters[x].events & clusters[y].events:
                raise ValueError(f"confirmed match boxed twice at one event: {clusters[x].keys} and {clusters[y].keys}")
            merges.append(dict(kept=x, merged=y, name_confidence=round(cluster_confidence(clusters[x], clusters[y]), 2), share_against_rivals=1.0, support=0,
                               evidence=CONFIRMED, records=[r.rid for r in clusters[y].records], into=[r.rid for r in clusters[x].records]))
            clusters[x].absorb(clusters.pop(y))
    # Last, so that nothing else moves: take the listed matches apart again. Records that joined later go to the closer side.
    for one, other in apart:
        home = {r.rid: x for x, c in clusters.items() for r in c.records}
        for x in {home[r] for r in one} & {home[r] for r in other}:
            sides = []
            for seeds in (one, other):
                inside = [r for r in clusters[x].records if r.rid in seeds]
                side = Cluster(inside[0])
                for r in inside[1:]:
                    side.absorb(Cluster(r))
                sides.append(side)
            rest = [r for r in clusters[x].records if r.rid not in {*one, *other}]
            for r in sorted(rest, key=lambda r: -max(context(s, Cluster(r)) for s in sides)):
                single = Cluster(r)
                max(sides, key=lambda s: (not contradiction(s, single), context(s, single))).absorb(single)
            del clusters[x]
            for side in sides:
                clusters[min(r.rid for r in side.records)] = side
        home = {r.rid: x for x, c in clusters.items() for r in c.records}
        for x in {home[r] for r in one}:
            for y in {home[r] for r in other}:
                blocked[x, y] = UNCONFIRMED
                blocked.pop((y, x), None)
    return clusters, merges, {k: v for k, v in blocked.items() if k[0] in clusters and k[1] in clusters}


def evidence(a, b):
    out = []
    ka, kb = max(a.keys, key=len), max(b.keys, key=len)
    if a.dob and a.dob == b.dob:
        out.append("same date of birth")
    if a.keys & b.keys:
        out.append("same name" if len(max(a.keys & b.keys, key=len).split()) > 1 else "same one-word name")
    elif set(ka.split()) < set(kb.split()) or set(kb.split()) < set(ka.split()):
        out.append("one name is part of the other")
    else:
        out.append("spelling variant")
    if (a.teams & b.teams) - {"IND"}:
        out.append("same team")
    elif "IND" in a.teams or "IND" in b.teams:
        out.append("national team record")
    elif (a.teams | b.teams) & OPEN_TEAMS:
        out.append("service or institutional team")
    else:
        out.append("different teams")
    return "; ".join(out)
