"""Rounds and final places: official standings first, the bracket worked out from the bouts second."""
from __future__ import annotations

import collections

ROUNDS = ["F", "SF", "QF", "R16", "R32", "R64", "R128"]
LOSER_PLACE = {"F": 2, "SF": 3, "QF": 5, "R16": 9, "R32": 17, "R64": 33, "R128": 65}
DEPTH = {2: 0, 3: 1, 5: 2, 9: 3, 17: 4}  # place of a beaten boxer -> rounds before the final
ROUND_ROBIN = {"39", "87"}  # Feliks Stamm 2024 and 2026: three-boxer groups
QUALIFIERS = {"31", "35"}  # several boxers per weight qualified, so there is no single final


def order(b):
    return b["bout_date"], int(b["bout_no"] or 0), int(b["bout_id"])


def sides(b, advanced=()):
    """(winning side, losing side); for bouts in `advanced` the printed loser is the one who went on."""
    red_won = (b["winner"] == "R") != (b["bout_id"] in advanced)
    return ("red", "blue") if red_won else ("blue", "red")


def loser_went_on(bouts):
    """Bouts after which the printed loser boxed on while the printed winner did not: a misprinted corner or an overturned
    result. Empty for round-robin groups, where losers box again by design."""
    if any(b["competition_id"] in ROUND_ROBIN for b in bouts):
        return []
    bouts = sorted((b for b in bouts if b["winner"]), key=order)
    odd = []
    for i, b in enumerate(bouts):
        win, lose = (b[f"{s}_athlete_id"] for s in sides(b))
        later = {x[f"{s}_athlete_id"] for x in bouts[i + 1:] for s in ("red", "blue")}
        if lose and lose in later:
            if win in later:
                return []
            odd.append(b)
    return odd


def bracket(bouts, places, listed=()):
    """Work back from the last bout of each branch.

    bouts: one weight class; places: athlete_id -> official place.
    listed: every official place given for the class, including boxers whose bouts are missing.
    Returns (rounds by bout_id, kind) with kind 'knockout', 'incomplete' or 'round robin'.
    """
    bouts = sorted(bouts, key=order)
    advanced = {b["bout_id"] for b in loser_went_on(bouts)}
    after, loses = {}, collections.Counter()
    for i, b in enumerate(bouts):
        if not b["winner"]:  # no contest, or a result that is not printed
            pair = {b["red_athlete_id"], b["blue_athlete_id"]} - {""}
            after[b["bout_id"]] = next((x["bout_id"] for x in bouts[i + 1:] if pair & {x["red_athlete_id"], x["blue_athlete_id"]}), None)
            continue
        side, other = sides(b, advanced)
        win, lose = b[f"{side}_athlete_id"], b[f"{other}_athlete_id"]
        later = bouts[i + 1:]
        if lose and any(lose in (x["red_athlete_id"], x["blue_athlete_id"]) for x in later):
            loses[lose] += 1
        after[b["bout_id"]] = next((x["bout_id"] for x in later if win and win in (x["red_athlete_id"], x["blue_athlete_id"])), None)
    if loses:
        return {}, "round robin"
    by_id = {b["bout_id"]: b for b in bouts}
    roots = [i for i in after if after[i] is None or after[i] not in after]
    offsets = {}
    count = collections.Counter(listed)
    # A beaten boxer who is not on a full official list went out earlier than the places it covers.
    earliest = 3 if count[5] >= 4 else 2 if count[3] >= 2 else 1 if count[2] else 0
    for i in roots:
        b = by_id[i]
        if not b["winner"]:
            known = max(places.get(b[f"{s}_athlete_id"], 0) for s in ("red", "blue"))
            if known in DEPTH:
                offsets[i] = DEPTH[known]
            elif len(roots) == 1 and not earliest:
                offsets[i] = 0
            continue
        side, other = sides(b, advanced)
        won, lost = places.get(b[f"{side}_athlete_id"]), places.get(b[f"{other}_athlete_id"])
        if lost in DEPTH:
            offsets[i] = DEPTH[lost]
        elif won in (3, 5, 9):
            offsets[i] = max({3: 2, 5: 3, 9: 4}[won], earliest)
        elif won in (1, 2) and (len(roots) > 1 or earliest):
            offsets[i] = max(1, earliest)
        elif len(roots) == 1 and not earliest:
            offsets[i] = 0  # nothing official to go by: the last bout of a single tree is the final
    depth = dict(offsets)
    for i in reversed([b["bout_id"] for b in bouts if b["bout_id"] in after]):
        b = by_id[i]
        lost = places.get(b[f"{sides(b, advanced)[1]}_athlete_id"]) if b["winner"] else None
        if lost in DEPTH:
            depth[i] = DEPTH[lost]
        elif after[i] in depth:
            depth[i] = max(depth[after[i]] + 1, earliest)
    rounds = {i: ROUNDS[d] for i, d in depth.items() if d < len(ROUNDS)}
    complete = len(roots) == 1 and offsets.get(roots[0]) == 0
    return rounds, "knockout" if complete else "incomplete"


def places_from_rounds(bouts):
    out = {}
    advanced = {b["bout_id"] for b in loser_went_on(bouts)}
    for b in bouts:
        if not b["winner"] or not b["round"]:
            continue
        side, other = sides(b, advanced)
        if b[f"{other}_athlete_id"]:
            out[b[f"{other}_athlete_id"]] = LOSER_PLACE[b["round"]]
        if b["round"] == "F" and b[f"{side}_athlete_id"]:
            out[b[f"{side}_athlete_id"]] = 1
    return out
