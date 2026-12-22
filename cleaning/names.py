"""How likely is it that two printed names are the same name?  0 = no, 1 = identical."""
from __future__ import annotations

import re
from functools import lru_cache

from rapidfuzz.distance import Levenshtein

# Shared by a large part of the pool, so agreeing or differing on them says little.
GENERIC = {"KUMAR", "KUMARI", "SINGH", "DEVI", "KAUR", "RANI", "MD", "MOHD", "MOHAMMAD", "MOHAMMED", "MUHAMMAD", "MOHAMED",
           "CHANU", "CH", "KM", "LAL", "RAJ", "BAI", "DE", "DA", "DOS", "DEL", "AL", "EL", "UULU", "KYZY", "VAN", "BIN", "SAI", "SRI"}
FOLDS = [("PH", "F"), ("SH", "S"), ("TH", "T"), ("KH", "K"), ("GH", "G"), ("DH", "D"), ("BH", "B"), ("CK", "K"), ("Q", "K"),
         ("EE", "I"), ("OO", "U"), ("OU", "U"), ("W", "V"), ("Y", "I"), ("IE", "I")]


@lru_cache(maxsize=None)
def fold(token: str) -> str:
    """Sound-alike spelling: PREETI = PRITI, POOJA = PUJA, AARTI = ARTI."""
    for a, b in FOLDS:
        token = token.replace(a, b)
    token = re.sub(r"(.)\1+", r"\1", token)
    return token[:-1] if len(token) > 3 and token.endswith("H") else token


@lru_cache(maxsize=None)
def token_match(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if len(a) == 1 or len(b) == 1:
        return 0.8 if a[0] == b[0] else 0.0
    fa, fb = fold(a), fold(b)
    if fa == fb:
        return 0.92
    longest = max(len(fa), len(fb))
    if longest < 6 or fa[0] != fb[0]:
        return 0.0
    d = Levenshtein.distance(fa, fb)
    if d == 1:
        return 0.85 if longest >= 7 else 0.65
    return 0.7 if d == 2 and longest >= 9 else 0.0


@lru_cache(maxsize=None)
def common_word(token: str) -> str:
    """SIMGH, SIGH -> SINGH; KUMR, KUMAER -> KUMAR."""
    for word in ("SINGH", "KUMARI", "KUMAR"):
        if token[0] == word[0] and token not in GENERIC and Levenshtein.distance(token, word) == 1:
            return word
    return token


@lru_cache(maxsize=None)
def name_confidence(a: str, b: str) -> float:
    """Confidence from two name keys (upper-case, sorted tokens)."""
    if a == b:
        return 1.0
    ta, tb = [common_word(t) for t in a.split()], [common_word(t) for t in b.split()]
    if not ta or not tb:
        return 0.0
    if "".join(ta) == "".join(tb) or (len(ta) != len(tb) and sorted("".join(ta)) == sorted("".join(tb)) and _joined(ta, tb)):
        return 0.95
    pairs = sorted(((token_match(x, y), i, j) for i, x in enumerate(ta) for j, y in enumerate(tb)), reverse=True)
    ua, ub, sims = set(range(len(ta))), set(range(len(tb))), []
    strong = 0
    for sim, i, j in pairs:
        if sim and i in ua and j in ub:
            ua.discard(i)
            ub.discard(j)
            sims.append(sim)
            if ta[i] not in GENERIC and tb[j] not in GENERIC and min(len(ta[i]), len(tb[j])) > 1:
                strong += 1
    if not strong:
        return 0.0
    if strong == 1 and min(sims) < 0.9 and len(sims) == 1 and max(map(len, ta + tb)) < 8:
        return 0.3  # ANJALI / ANJANI: one short word that merely looks similar
    quality = min(sims)
    restA = [ta[i] for i in ua]
    restB = [tb[j] for j in ub]
    if strong == 1 and min(sims) < 0.9 and (restA or restB):
        return 0.4
    if strong == 1 and len(sims) > 1 and set(restA + restB) - GENERIC and not (set(ta) & set(tb) - GENERIC and len(sims) > 2):
        return 0.45  # only one real word agrees; the rest are initials or common words
    if restA and restB:
        if strong >= 2:
            return 0.55 * quality
        return 0.45 if set(restA + restB) <= GENERIC else 0.3
    rest = restA or restB
    if not rest:
        return quality
    if len(sims) >= 2:
        return 0.9 * quality
    return (0.8 if set(rest) <= GENERIC else 0.65) * quality


def _joined(ta, tb) -> bool:
    """SAROJBALA = SAROJ BALA, whatever the order."""
    long, short = (ta, tb) if len(ta) > len(tb) else (tb, ta)
    for word in short:
        for x in long:
            for y in long:
                if x is not y and x + y == word:
                    return True
    return False
