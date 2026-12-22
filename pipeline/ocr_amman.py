import re, glob, json
U15 = {'33','35','37','40','43','46','49','52','55','58','61','64','67','70','70+'}
U17 = {'46','48','50','52','54','57','60','63','66','70','75','80','80+'}
def noc(t): 
    t = re.sub(r'[^A-Z]', '', t.upper()); return t if len(t) == 3 else None
RED = re.compile(r"^\s*(\d+)?\s*(Men|Women)\S*\s*\(([^)]*)\)\s+RED\s+(.*)$")
BLUE = re.compile(r"^\s*BLUE\s+(.*)$")
def side(rest):
    toks = rest.split()
    # find NOC token: 3 caps letters possibly with trailing punctuation, followed by optional winner/res/dec
    for i in range(len(toks) - 1, 0, -1):
        n = noc(toks[i])
        if n and n not in ('RED','BLU','WPE') and toks[i].rstrip('-.,:;').isupper() and toks[i][:3].isalpha():
            tail = toks[i+1:]
            if all(re.fullmatch(r'(RED|BLUE|WP\W*|wp\w*|WO|RSC\S*|KO|DSQ|ABD|R\d|\d{1,2}:\d{2}|\d{1,2}:?\d|\S{0,3})', t, re.I) for t in tail):
                return ' '.join(toks[:i]), n, tail
    return rest, None, []
def parse_tail(tail):
    win = res = dec = None
    for t in tail:
        u = t.upper().strip('.,')
        if u in ('RED', 'BLUE'): win = u[0]
        elif u.startswith('WP') or u in ('WPE',): res = 'WP'
        elif u.startswith('RSC'): res = 'RSC-I' if 'I' in u[3:] else 'RSC'
        elif u in ('WO', 'KO', 'DSQ', 'ABD'): res = u
        elif re.fullmatch(r'\d:\d', u): dec = u
        elif re.fullmatch(r'\d\d', u) and res == 'WP': dec = u[0] + ':' + u[1]
        elif re.fullmatch(r'R\d', u): dec = (dec or '') + u
    return win, res, dec
def parse(folder):
    bouts = []
    pages = sorted(glob.glob(folder + '/p-*.txt'))
    for p in pages:
        L = open(p, errors='replace').read().split('\n')
        dm = re.search(r'(MON|TUE|WED|THU|FRI|SAT|SUN) (\d{1,2}) APR 2025', ' '.join(L))
        date = f"2025-04-{int(dm.group(2)):02d}" if dm else None
        for i, s in enumerate(L):
            m = RED.match(s)
            if not m: continue
            j = next((k for k in range(i+1, min(i+3, len(L))) if BLUE.match(L[k])), None)
            if j is None: continue
            cat = m.group(3).replace('kq', 'kg').replace('k)', 'kg)')
            rn, rt, rtail = side(m.group(4)); bn, bt, btail = side(BLUE.match(L[j]).group(1))
            w1, r1, d1 = parse_tail(rtail); w2, r2, d2 = parse_tail(btail)
            judges = []
            for t in L[j:j+7]:
                jm = re.search(r'(\d{1,2}):(\d{1,2})\s*$', t)
                if jm and 'Judge' in t: judges.append((int(jm.group(1)), int(jm.group(2))))
            nums = re.findall(r'\d{2,3}', cat); plus = '+' in cat
            w = (nums[-1] + ('+' if plus else '')) if nums else None
            if cat.startswith('44-46'): age = 'u17'
            elif w in U15 and w not in U17: age = 'u15'
            elif w in U17 and w not in U15: age = 'u17'
            else: age = None
            bouts.append(dict(line=i, page=p[-6:-4], date=date, bout_no=m.group(1), phase=None, wcat=cat, weight=w, g='F' if m.group(2) == 'Women' else 'M',
                              age=age, red=rn.strip(), rt=rt, blue=bn.strip(), bt=bt, winner=w1 or w2, res=r1 or r2, dec=d1 or d2, judges=judges[:5]))
    # resolve ambiguous age by neighbouring bout numbers
    by = sorted(bouts, key=lambda b: int(b['bout_no']))
    for k, b in enumerate(by):
        if b['age']: continue
        for off in (1, -1, 2, -2, 3, -3):
            if 0 <= k + off < len(by) and by[k+off]['age'] and by[k+off]['g'] == b['g']: b['age'] = by[k+off]['age']; break
    # winner from judges when missing / decision fix
    for b in bouts:
        j = b['judges']
        if j and b['res'] in (None, 'WP'):
            r = sum(a > c for a, c in j); bl = sum(a < c for a, c in j)
            if not b['winner'] and r != bl: b['winner'] = 'R' if r > bl else 'B'
            ok = False
            if re.fullmatch(r'\d:\d', b['dec'] or ''):
                a1, a2 = map(int, b['dec'].split(':')); hi, lo = max(a1, a2), min(a1, a2)
                w = max(r, bl); l = min(r, bl); t = len(j) - r - bl
                ok = a1 + a2 <= 5 and w <= hi <= w + t and l <= lo <= l + t
            if b['winner'] and not ok and len(j) == 5:
                hi = max(r, bl); b['dec'] = f"{hi}:{5-hi}" if not (len(j)-r-bl) else None
        b['ocr'] = True
    return bouts
if __name__ == '__main__':
    bs = parse('/home/claude/boxing/ocr/2025-04 Asian U17 and U15 Championships Amman')
    import collections
    print(len(bs), collections.Counter((b['age'], b['g']) for b in bs))
    print('no winner', sum(1 for b in bs if not b['winner']), 'no noc', sum(1 for b in bs if not b['rt'] or not b['bt']), 'IND', sum(1 for b in bs if 'IND' in (b['rt'], b['bt'])))
    for b in [b for b in bs if 'IND' in (b['rt'], b['bt'])][:8]: print(b['bout_no'], b['age'], b['g'], b['weight'], b['red'], b['rt'], '|', b['blue'], b['bt'], b['winner'], b['res'], b['dec'])
    json.dump(bs, open('amman.json', 'w'))
