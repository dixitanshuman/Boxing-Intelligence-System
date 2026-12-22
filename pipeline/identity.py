import json, re, collections, unicodedata
from build import nkey
E = json.load(open('events_a.json'))
def _unused_wnum(w):
    try: return float(str(w).rstrip('+')) + (5 if str(w).endswith('+') else 0)
    except: return None
def _unused_title(s):
    s = re.sub(r'\s+', ' ', s).strip()
    toks = s.split()
    if len(toks) == 2 and toks[0].upper() == toks[1].upper(): toks = toks[:1]
    return ' '.join(t.capitalize() if t.isupper() or t.islower() else t for t in toks)

from util import wnum, title
# ---- appearances ----
apps = []  # one row per bout side
for code, ev in E.items():
    m = ev['meta']; d0 = ev['date_from'] or (m['ym'] + '-15')
    for bi, b in enumerate(ev['bouts']):
        for side in 'RB':
            nm = b['red'] if side == 'R' else b['blue']; tm = b['rt'] if side == 'R' else b['bt']
            if not nm: continue
            ind = m['scope'] == 'national' or tm == 'IND'
            apps.append(dict(ev=code, bi=bi, side=side, name=nm, nk=nkey(nm), team=tm, g=b['g'], age=b['age'], w=b['weight'],
                             date=b['date'] or d0, ind=ind, nat=m['scope'] == 'national'))
    for pi, p in enumerate(ev['placings']):
        if not any(a for a in []): pass
# gender propagation: same (nk, team) across files
known = collections.defaultdict(collections.Counter)
for a in apps:
    if a['g']: known[(a['nk'], a['team'])][a['g']] += 1
gfix = 0
for a in apps:
    if not a['g']:
        c = known.get((a['nk'], a['team']))
        if c and len(c) == 1: a['g'] = next(iter(c)); gfix += 1
# fix bout gender from both sides
bg = {}
for a in apps:
    if a['g']: bg.setdefault((a['ev'], a['bi']), a['g'])
for code, ev in E.items():
    for bi, b in enumerate(ev['bouts']):
        if not b['g'] and (code, bi) in bg: b['g'] = bg[(code, bi)]; b['g_src'] = 'other events'
for a in apps:
    if not a['g']: a['g'] = bg.get((a['ev'], a['bi']))
print('gender filled from other events:', gfix, '| still unknown sides:', sum(1 for a in apps if not a['g']))

# ---- Indian identity ----
epk = lambda a: (a['ev'], a['nk'], a['team'], a['g'], a['w'])
eps = collections.OrderedDict()
for a in sorted((a for a in apps if a['ind']), key=lambda a: a['date']):
    k = epk(a)
    if k not in eps: eps[k] = dict(ev=a['ev'], nk=a['nk'], team=a['team'], g=a['g'], w=a['w'], date=a['date'], names=collections.Counter(), nat=a['nat'])
    eps[k]['names'][a['name']] += 1
# dob from entry lists
for code, ev in E.items():
    for en in ev['entries']:
        nk = nkey(en['name']); et = set(nk.split())
        cands = [e for k, e in eps.items() if e['ev'] == code and e['g'] == en['g'] and (e['nk'] == nk or (et and set(e['nk'].split()) & et)) ]
        if len(cands) > 1: cands = [e for e in cands if e['w'] == en['weight']] or cands
        if len(cands) == 1: cands[0]['dob'] = en['dob']
persons = []; byname = collections.defaultdict(list); cand_pairs = []
for k, e in eps.items():
    best = []; 
    for pid in byname[(e['nk'], e['g'])]:
        p = persons[pid]
        if e['ev'] in p['events']: continue
        if e.get('dob') and p.get('dob') and e['dob'] != p['dob']: continue
        sc = 0
        if e.get('dob') and p.get('dob') == e['dob']: sc += 100
        if e['team'] in p['teams']: sc += 3
        lw = wnum(p['last_w']); ew = wnum(e['w'])
        if lw is not None and ew is not None:
            dw = abs(lw - ew); sc += 2 if dw <= 5 else 1 if dw <= 10 else (-3 if dw > 15 else 0)
        if len(e['nk'].split()) >= 2: sc += 2
        best.append((sc, pid))
    best.sort(reverse=True)
    if best and best[0][0] >= 4 and (len(best) == 1 or best[1][0] < best[0][0] - 1):
        pid = best[0][1]; how = 'auto'
    else:
        pid = len(persons); persons.append(dict(nk=e['nk'], g=e['g'], events=set(), teams=collections.Counter(), names=collections.Counter(), eps=[], dob=None, last_w=None))
        byname[(e['nk'], e['g'])].append(pid)
        for sc, other in best:
            if sc >= 1: cand_pairs.append((other, pid, sc))
    p = persons[pid]; p['events'].add(e['ev']); p['teams'][e['team']] += 1; p['names'].update(e['names']); p['eps'].append(k); p['last_w'] = e['w']
    if e.get('dob'): p['dob'] = e['dob']
    e['pid'] = pid
print('Indian event-appearances', len(eps), '-> boxers', len(persons), '| possible-same pairs', len(cand_pairs), '| with DOB', sum(1 for p in persons if p['dob']))
# ---- second pass: link national <-> international records conservatively ----
import statistics
parent = list(range(len(persons)))
def find(x):
    while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
    return x
INF = {}
for i, p in enumerate(persons):
    INF[i] = dict(events=set(k[0] for k in p['eps']), teams=set(k[2] for k in p['eps']), ws=[wnum(k[4]) for k in p['eps'] if wnum(k[4])], dobs={p['dob']} if p['dob'] else set())
med = lambda x: statistics.median(x) if x else None
bykey = collections.defaultdict(set)
for i, p in enumerate(persons):
    for t in p['nk'].split(): bykey[(t, p['g'])].add(i)
merges = []
def try_merge(rule):
    for r in range(len(persons)):
        if find(r) != r: continue
        A = INF[r]; ta = set(persons[r]['nk'].split())
        if rule == 'A' and A['teams'] != {'IND'}: continue
        if rule == 'B' and 'IND' in A['teams']: continue
        cands = set()
        for t in ta:
            for q in bykey[(t, persons[r]['g'])]:
                q = find(q)
                if q == r or q in cands: continue
                B = INF[q]; tb = set(persons[q]['nk'].split())
                if not (ta == tb or ((ta < tb or tb < ta) and min(len(ta), len(tb)) >= 2)): continue
                if A['events'] & B['events']: continue
                if A['dobs'] and B['dobs'] and A['dobs'] != B['dobs']: continue
                wa, wb = med(A['ws']), med(B['ws'])
                if wa is None or wb is None or abs(wa - wb) > 3: continue
                if rule == 'A' and B['teams'] == {'IND'}: continue
                if rule == 'B' and (not (A['teams'] & B['teams']) or ta == tb): continue
                cands.add(q)
        if len(cands) == 1:
            q = cands.pop(); parent[q] = r
            B = INF[q]; A['events'] |= B['events']; A['teams'] |= B['teams']; A['ws'] += B['ws']; A['dobs'] |= B['dobs']
            for t in persons[q]['nk'].split(): bykey[(t, persons[q]['g'])].add(r)
            merges.append(dict(rule=rule, kept=persons[r]['nk'], merged=persons[q]['nk'], teams=sorted(t or '' for t in A['teams'])))
try_merge('B'); try_merge('A')
print('second-pass merges', collections.Counter(m['rule'] for m in merges))
roots = sorted({find(i) for i in range(len(persons))}); newid = {r: i for i, r in enumerate(roots)}
merged = []
for r in roots:
    members = [i for i in range(len(persons)) if find(i) == r]
    p = dict(nk=persons[r]['nk'], g=persons[r]['g'], events=set(), teams=collections.Counter(), names=collections.Counter(), eps=[], dob=None, last_w=persons[r]['last_w'])
    for i in members:
        q = persons[i]; p['events'] |= q['events']; p['teams'].update(q['teams']); p['names'].update(q['names']); p['eps'] += q['eps']; p['dob'] = p['dob'] or q['dob']
    nks = collections.Counter(); 
    for k in p['eps']: nks[k[1]] += 1
    p['nk'] = max(nks, key=lambda n: (len(n.split()), nks[n]))
    merged.append(p)
for k, e in eps.items(): e['pid'] = newid[find(e['pid'])]
cand_pairs = [(newid[find(a)], newid[find(b)], sc) for a, b, sc in cand_pairs if find(a) != find(b)]
persons = merged
json.dump(merges, open('merges.json', 'w'))
# name-subset candidates between national and international (e.g. MINAKSHI vs HOODA MINAKSHI)
idx = collections.defaultdict(list)
for pid, p in enumerate(persons):
    for t in p['nk'].split(): idx[(t, p['g'])].append(pid)
sub = 0
for pid, p in enumerate(persons):
    toks = set(p['nk'].split())
    if 'IND' not in p['teams']: continue
    for t in toks:
        for o in idx[(t, p['g'])]:
            if o == pid: continue
            q = persons[o]; qt = set(q['nk'].split())
            if (toks < qt or qt < toks) and not (p['events'] & q['events']):
                lw, qw = wnum(p['last_w']), wnum(q['last_w'])
                if lw and qw and abs(lw - qw) <= 6: cand_pairs.append((o, pid, 2)); sub += 1
print('subset-name pairs added', sub)
json.dump(dict(eps=[dict(key=list(k), **{kk: vv for kk, vv in e.items() if kk != 'names'}, names=dict(e['names'])) for k, e in eps.items()],
               persons=[dict(nk=p['nk'], g=p['g'], dob=p['dob'], teams=dict(p['teams']), names=dict(p['names']), n_events=len(p['events'])) for p in persons],
               cands=cand_pairs, apps=apps), open('identity.json', 'w'))
json.dump(E, open('events_b.json', 'w'))
multi = sorted(persons, key=lambda p: -len(p['events']))[:12]
for p in multi: print(len(p['events']), p['g'], p['names'].most_common(3), dict(p['teams']), p['dob'])
