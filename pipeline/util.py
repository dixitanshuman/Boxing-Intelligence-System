import json, re, collections, unicodedata
from build import nkey
def wnum(w):
    try: return float(str(w).rstrip('+')) + (5 if str(w).endswith('+') else 0)
    except: return None
def title(s):
    s = re.sub(r'\s+', ' ', s).strip()
    toks = s.split()
    if len(toks) == 2 and toks[0].upper() == toks[1].upper(): toks = toks[:1]
    return ' '.join(t.capitalize() if t.isupper() or t.islower() else t for t in toks)

