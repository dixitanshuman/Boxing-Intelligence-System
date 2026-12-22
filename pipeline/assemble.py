import json, re, collections, os, datetime as dt
from build import nkey
from parse_c74 import norm_dec, kg
from validate import derive
from entries import ind_entries
E = json.load(open('events.json'))
SRC = {l.split('|')[1] + ' ' + l.split('|')[2]: 'http://amateur-boxing.strefa.pl/' + l.strip().split('|')[3] for l in open('../files.txt') if l.strip()}
issues = []
def issue(sev, comp, msg): issues.append(dict(severity=sev, competition=comp, message=msg))

# ---------- dual matches (text report) ----------
def dual(text):
    out = []; date = None
    for s in text.split('\n'):
        m = re.match(r'^(\w+) (\d{1,2}), (\d{4})', s.strip())
        if m:
            try: date = dt.datetime.strptime(s.strip(), '%B %d, %Y').date().isoformat()
            except ValueError: pass
        m = re.match(r'^(\d{2,3}\+?)\s*kg\s+(.+?)\s+beat\s+(.+?)(?:,\s*|\s+by\s+)(\d-\d|RSCi|RSC|WO)\s*$', s.strip())
        if not m: continue
        w, a, b, sc = m.groups()
        a_ind = ',' not in a; b = re.sub(r',\s*\d-\d$', '', b)
        b_ind = ',' not in b
        an = a.split(',')[0].strip(); bn = b.split(',')[0].strip()
        res = 'WP' if '-' in sc else ('RSC-I' if sc.lower() == 'rsci' else sc.upper())
        hi, lo = (map(int, sc.split('-')) if '-' in sc else (None, None))
        out.append(dict(line=0, date=date, bout_no=None, phase=None, wcat=w + 'kg', weight=w, g=None, age='elite',
                        red=an, rt='IND' if a_ind else 'IRL', blue=bn, bt='IND' if b_ind else 'IRL', winner='R', res=res,
                        dec=f"{hi}:{lo}" if hi is not None else None, judges=[]))
    return out
k = '2025-11 Dual Matches Ireland v India Dublin'
E[k]['bouts'] = dual(open('../txt/' + k + '.txt').read())
ng = collections.defaultdict(set)
for c2, ev2 in E.items():
    if ev2['meta']['scope'] == 'national':
        for b in ev2['bouts']:
            if b['g']: ng[nkey(b['red'])].add(b['g']); ng[nkey(b['blue'])].add(b['g'])
FEM = {'48','51','54','57'}
for b in E[k]['bouts']:
    ind = b['red'] if b['rt'] == 'IND' else b['blue']
    gs = ng.get(nkey(ind), set())
    b['g'] = next(iter(gs)) if len(gs) == 1 else ('F' if b['weight'] in FEM else None)
E['2025-04 Asian U17 and U15 Championships Amman']['bouts'] = json.load(open('amman.json'))

# ---------- normalise each bout ----------
LEVEL_ORDER = {}
for code, ev in E.items():
    m = ev['meta']; bs = ev['bouts']
    txt = open('../txt/' + code + '.txt', errors='replace').read()
    ev['entries'] = ind_entries(txt)
    dates = sorted(b['date'] for b in bs if b['date'])
    ev['date_from'] = dates[0] if dates else None; ev['date_to'] = dates[-1] if dates else None
    for b in bs:
        d = norm_dec(b['dec'] or '')
        b['score_red'] = b['score_blue'] = None
        if b['res'] == 'WP' and d and d[0] != d[1]:
            hi, lo = max(d), min(d)
            b['score_red'], b['score_blue'] = (hi, lo) if b['winner'] == 'R' else (lo, hi)
        elif b['res'] == 'WP' and d:
            b['score_red'], b['score_blue'] = d
        st = re.search(r'R(\d)\s*(\d{1,2}:\d{2})?', b['dec'] or '') if b['res'] in ('RSC', 'RSC-I', 'KO', 'DSQ', 'ABD') else None
        b['stop_round'] = int(st.group(1)) if st else None
        b['stop_time'] = st.group(2) if st and st.group(2) else None
        j = [tuple(x) for x in b['judges']]
        if all(x == (0, 0) for x in j): j = []
        b['judges'] = j
        if j and b['winner'] and b['res'] == 'WP':
            r = sum(a > c for a, c in j); bl = sum(a < c for a, c in j)
            if (b['winner'] == 'R' and bl > r) or (b['winner'] == 'B' and r > bl):
                b['qa'] = 'judges disagree with winner'
        if not b['winner']: b['qa'] = 'winner missing'
        if not b['date']: b['date'] = None
        b['round'] = b['phase'] if b['phase'] in ('F', 'SF', 'QF', 'R16', 'R32', 'R64') else None
        b['round_src'] = 'sheet' if b['round'] else None
    # derive rounds / placings per bracket
    groups = collections.defaultdict(list)
    for b in bs:
        if b['winner']: groups[(b['g'], b['age'], b['weight'])].append(b)
    ev['placings'] = []
    for key, gb in groups.items():
        place, multi, unb = derive(gb)
        for b in gb:
            if not b['round'] and b.get('round_derived'): b['round'], b['round_src'] = b['round_derived'], 'derived'
        if place:
            for b in gb:
                for side in ('R', 'B'):
                    nm = b['red'] if side == 'R' else b['blue']; tm = b['rt'] if side == 'R' else b['bt']
                    p = place.get(nkey(nm) + '|' + str(tm))
                    if p and not any(x['nk'] == nkey(nm) and x['key'] == key for x in ev['placings']):
                        ev['placings'].append(dict(key=key, nk=nkey(nm), name=nm, team=tm, place=p, src='derived'))
        elif gb:
            issue('info', code, f"{key[0] or '?'} {key[1]} {key[2]}kg: bracket incomplete or not a single knockout ({len(gb)} bouts); medals not derived")
    # official medal lists where no bouts (or to fill)
    have = {(x['key'][2], x['nk']) for x in ev['placings']}
    for md in ev['medals']:
        if (md['weight'], nkey(md['name'])) in have: continue
        if bs: continue
        ev['placings'].append(dict(key=(md['g'] or m['gender'], m['level'], md['weight']), nk=nkey(md['name']), name=md['name'], team=md['team'],
                                   place={'GOLD': 1, 'SILVER': 2, 'BRONZE': 3}[md['medal']], src='official medal list'))
json.dump(E, open('events_a.json', 'w'), default=list)
json.dump(issues, open('issues.json', 'w'))
print('bouts', sum(len(v['bouts']) for v in E.values()), 'placings', sum(len(v['placings']) for v in E.values()), 'entries', sum(len(v['entries']) for v in E.values()), 'issues', len(issues))
print('dual', len(E[k]['bouts']), E[k]['bouts'][:2])
print(collections.Counter(b['round_src'] for v in E.values() for b in v['bouts']))
print(collections.Counter(b.get('qa') for v in E.values() for b in v['bouts']))
for c in ['2022-12 IND Junior Nationals 4th Patna', '2025-12 IND University Games Men']: print(c, len(E[c]['placings']))
