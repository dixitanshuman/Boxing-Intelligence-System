"""Parse Swiss-Timing / World Boxing style session-result text (pdftotext -layout)."""
import re, sys, json, os, datetime as dt
from pathlib import Path

RES = r'(?:WP|WO|W\.?O|RSC-I|RSCI|RSC-H|RSC|KO|DSQ|DQ|ABD|BP|AB|W/O|RET|WP\*|BD|DNS|NC)'
SEP = re.compile(r'\s{2,}')
TEAM = re.compile(r"^[A-Z][A-Z0-9&/\.]{1,6}$")
DEC = re.compile(r'^(\d{1,2}\s*[:\-]\s*\d{1,2}|R\d(\s*\d{1,2}:\d{2})?|\(R\d\s*\d{1,2}:\d{2}\)|-)$')
MONTHS = {m: i for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(), 1)}
DATE1 = re.compile(r'\b(?:MON|TUE|WED|THU|FRI|SAT|SUN)\w*\s+(\d{1,2})\s+([A-Z]{3})\w*\s+(\d{4})', re.I)
DATE2 = re.compile(r'Session\s*\d+\s+(\d{4})-(\d{2})-(\d{2})', re.I)
PHASES = [('semi', 'SF'), ('quarter', 'QF'), ('1/4', 'QF'), ('1/2', 'SF'), ('bronze', 'F'), ('final', 'F'), ('round of 16', 'R16'), ('r16', 'R16'), ('1/8', 'R16'),
          ('round of 32', 'R32'), ('r32', 'R32'), ('1/16', 'R32'), ('round of 64', 'R64'), ('r64', 'R64'), ('prelim', 'PR')]

def kg(text):
    """Return (weight_code, gender_hint, age_hint) from a weight-category string."""
    t = text.replace(',', '.')
    g = None
    tl = t.lower()
    if re.search(r"women|female|girl|\bw\s?-?\d|\(w|-f-|\bf\d|femenin|wom", tl): g = 'F'
    elif re.search(r"\bmen|male|boy|\(m\d|-m-|\bm\d|masculin", tl): g = 'M'
    age = None
    for pat, a in [(r'u-?19|youth', 'u19'), (r'u-?2[23]', 'u22'), (r'u-?17|junior', 'u17'), (r'u-?15|school|cadet', 'u15'), (r'elite|e-[mf]-', 'elite')]:
        if re.search(pat, tl): age = a; break
    plus = '+' in t
    nums = re.findall(r'(\d{2,3}(?:\.\d)?)\s*(?:\+)?\s*(?:kg|k)?', t, re.I)
    nums = [float(n) for n in nums if 25 <= float(n) <= 120]
    if not nums: return None, g, age
    w = max(nums)
    # "90-90+" or "+80kg" or "(80+kg)" style super-heavy
    if plus or re.search(r'super\s*heavy|\+\s*\d|\d\s*\+', t, re.I):
        wc = f"{w:g}+"
    else:
        wc = f"{w:g}"
    return wc, g, age

def norm_dec(d):
    d = re.sub(r'\(BR.*?\)', '', d.strip()).replace(' ', '')
    m = re.match(r'^(\d{1,2})[:\-](\d{1,2})$', d)
    return (int(m.group(1)), int(m.group(2))) if m else None

def method(r):
    r = r.upper().replace('.', '').replace('/', '')
    return {'WP*': 'WP', 'RSCI': 'RSC-I', 'RSC-H': 'RSC', 'DQ': 'DSQ', 'AB': 'ABD', 'W0': 'WO', 'WO': 'WO', 'RET': 'ABD', 'DNS': 'WO', 'BD': 'ABD'}.get(r, r)

def fields_after(line, corner):
    i = re.search(r'\b' + corner + r'\b', line).end()
    return [f for f in SEP.split(line[i:].strip()) if f]

def parse_side(fs):
    """fields after RED/BLUE -> name, team, winner, result, decision."""
    out = dict(name=None, team=None, winner=None, result=None, dec=None)
    fs = list(fs)
    # split fields that glue tokens: e.g. 'Red WP 5:0' or 'RSC-I(R2 00:02)'
    exp = []
    for f in fs:
        m = re.match(r'^(RSC-I|RSC|KO|WP)\s*\((R\d.*)\)$', f)
        if m: exp += [m.group(1), m.group(2)]; continue
        exp += [f] if len(f.split()) == 1 or not re.match(r'^(Red|Blue|RED|BLUE)\b', f) else f.split()
    fs = exp
    if fs and re.fullmatch(r'\(?\d{1,2}\)?', fs[0]) and len(fs) > 1: fs = fs[1:]
    if not fs: return out
    out['name'] = fs[0]
    rest = fs[1:]
    # name may carry a trailing team code separated by one space ("HUANG Hsiao Wen TPE")
    for k, f in enumerate(rest):
        f2 = f.strip()
        if out['team'] is None and TEAM.match(f2) and f2 not in ('RED', 'BLUE', 'WP', 'WO', 'RSC', 'KO', 'DSQ', 'ABD'):
            out['team'] = f2; continue
        if re.fullmatch(r'\(?\d{1,2}\)?', f2) and out['team'] is None:  # seed
            continue
        if f2.upper() in ('RED', 'BLUE'):
            out['winner'] = f2.upper()[0]; continue
        if re.fullmatch(RES, f2.upper()) or re.fullmatch(r'RSC-?I|RSC|WP\*?', f2.upper()):
            out['result'] = method(f2); continue
        if DEC.match(re.sub(r'\(BR.*?\)', '', f2)) or re.fullmatch(r'R\d\s*\d{1,2}:\d{2}', f2):
            out['dec'] = f2; continue
        # combined "WP 5:0" or "RSC R2"
        m = re.fullmatch(r'(' + RES + r')\s+(.+)', f2.upper())
        if m: out['result'] = method(m.group(1)); out['dec'] = m.group(2); continue
    if out['team'] is None:
        m = re.match(r'^(.*\S)\s+([A-Z]{3})$', out['name'])
        if m: out['name'], out['team'] = m.group(1), m.group(2)
    return out

def parse(path):
    L = Path(path).read_text(errors='replace').split('\n')
    bouts = []
    date = None; phase = None; i = 0
    n = len(L)
    while i < n:
        s = L[i]
        m = DATE1.search(s)
        if m and m.group(2).upper()[:3] in MONTHS:
            try: date = dt.date(int(m.group(3)), MONTHS[m.group(2).upper()[:3]], int(m.group(1))).isoformat()
            except ValueError: pass
        m = DATE2.search(s)
        if m: date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        if re.search(r'\bRED\b', s) and not re.search(r'Corner|Red Corner', s, re.I) and re.search(r'\bRED\s+\S', s):
            # find BLUE line within next 3 lines
            j = next((k for k in range(i + 1, min(i + 4, n)) if re.search(r'\bBLUE\b\s+\S', L[k])), None)
            if j is None: i += 1; continue
            pre = s[:re.search(r'\bRED\b', s).start()]
            preb = L[j][:re.search(r'\bBLUE\b', L[j]).start()]
            prev = L[i - 1] if i else ''
            ctx = ' '.join([pre, preb])
            r = parse_side(fields_after(s, 'RED')); b = parse_side(fields_after(L[j], 'BLUE'))
            nums = re.findall(r'^\s*(\d+)\s+(\d+)?', pre)
            bout_no = None
            t = pre.strip().split()
            ints = [x for x in t if x.isdigit()]
            if ints: bout_no = ints[1] if len(ints) > 1 and ':' not in pre else ints[0]
            if len(ints) >= 2: bout_no = ints[1]
            wc, g, age = kg(re.sub(r'^\s*\d+(\s+\d+)?', '', pre) + ' ' + preb)
            ph = None
            low = (ctx + ' ' + prev).lower()
            for key, code in PHASES:
                if key in low: ph = code; break
            if ph == 'F' and not re.search(r'\bfinals?\b', low): ph = None
            winner = r['winner'] or b['winner']
            res = r['result'] or b['result']
            dec = r['dec'] or b['dec']
            # judges: scan following lines until next RED
            judges = []
            k = j + 1
            while k < n and k < j + 12 and not re.search(r'\bRED\s+\S', L[k]):
                mm = re.search(r'(\d{1,2})\s*:\s*(\d{1,2})\s*\*?\s*$', L[k])
                if mm and 'Report' not in L[k] and 'Page' not in L[k]: judges.append((int(mm.group(1)), int(mm.group(2))))
                k += 1
            bouts.append(dict(line=i + 1, date=date, bout_no=bout_no, phase=ph, wcat=(pre.strip() + ' ' + preb.strip()).strip(),
                              weight=wc, g=g, age=age, red=r['name'], rt=r['team'], blue=b['name'], bt=b['team'],
                              winner=winner, res=res, dec=dec, judges=judges[:5]))
            i = j + 1; continue
        i += 1
    return bouts

if __name__ == '__main__':
    for p in sys.argv[1:]:
        bs = parse(p)
        print(Path(p).stem, len(bs))
        for b in bs[:3]: print('   ', b)
