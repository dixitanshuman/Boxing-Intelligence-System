import json, collections, csv, os, re, hashlib, sqlite3
from build import nkey
from util import title, wnum
E = json.load(open('events_b.json')); I = json.load(open('identity.json'))
SRC = {}
for l in open('../files.txt'):
    if l.strip():
        sc, ym, nm, path = l.strip().split('|'); SRC[f"{ym} {nm}"] = 'http://amateur-boxing.strefa.pl/' + path
OUT = '/home/claude/boxing/db'; os.makedirs(OUT, exist_ok=True)
AGE = {'elite': 'Elite', 'u22': 'U22/U23', 'u19': 'Youth U19', 'u17': 'Junior U17', 'u15': 'Sub-junior U15', None: 'Unknown', 'mixed': 'Unknown'}
# ---------- athletes ----------
athletes = []; aid_ind = {}
for pid, p in enumerate(I['persons']):
    names = collections.Counter(p['names'])
    top = sorted(names.items(), key=lambda x: (-x[1], -len(x[0].split())))
    full = max((n for n, c in top[:4]), key=lambda n: (len(set(nkey(n).split())), names[n]))
    teams = collections.Counter(p['teams'])
    home = next((t for t, _ in teams.most_common() if t != 'IND'), None)
    athletes.append(dict(athlete_id=len(athletes) + 1, display_name=title(full), name_key=p['nk'], gender=p['g'], nation='IND', is_indian=1,
                         date_of_birth=p['dob'], dob_source='entry list' if p['dob'] else None, home_team=home,
                         teams=', '.join(t for t, _ in teams.most_common()), n_events=p['n_events'], is_provisional=0 if p['dob'] else 1))
    aid_ind[pid] = len(athletes)
ep_pid = {tuple(e['key']): e['pid'] for e in I['eps']}
foreign = {}
def foreign_id(nm, team, g):
    k = (nkey(nm), team, g)
    if k not in foreign:
        athletes.append(dict(athlete_id=len(athletes) + 1, display_name=title(nm), name_key=k[0], gender=g, nation=team, is_indian=0,
                             date_of_birth=None, dob_source=None, home_team=None, teams=team, n_events=0, is_provisional=0))
        foreign[k] = len(athletes)
    return foreign[k]
# ---------- competitions / bouts ----------
comps = []; bouts = []; aliases = set(); placings = []; issues = json.load(open('issues.json')); srcdocs = []
for cid, (code, ev) in enumerate(sorted(E.items()), 1):
    m = ev['meta']; bs = ev['bouts']
    path = f"/mnt/user-data/uploads/Boxing Data/{'National' if m['scope']=='national' else 'International'}/{code}.pdf"
    raw = open(path, 'rb').read()
    srcdocs.append(dict(source_document_id=cid, competition_id=cid, filename=code + '.pdf', source_url=SRC.get(code), sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw)))
    ocr = any(b.get('ocr') for b in bs); dual = 'Dual' in code
    groups = collections.Counter((b['g'], b['age'], b['weight']) for b in bs)
    derived_groups = {tuple(p['key']) for p in ev['placings'] if p['src'] == 'derived'}
    if not bs and ev['placings']: cov = 'medals only'
    elif not bs: cov = 'no data'
    elif dual: cov = 'complete'
    elif groups and len(derived_groups) >= 0.8 * len(groups): cov = 'complete'
    else: cov = 'partial'
    if cov == 'no data': issues.append(dict(severity='error', competition=code, message='Source PDF is a low-quality scan with no readable results; need another copy'))
    if ocr: issues.append(dict(severity='warning', competition=code, message='Loaded by OCR from a scanned PDF; names and scores may contain OCR errors'))
    gset = {b['g'] for b in bs if b['g']} | {m['gender']} - {None}
    ind_b = 0
    for bi, b in enumerate(bs):
        ids = {}
        for side in 'RB':
            nm = b['red'] if side == 'R' else b['blue']; tm = b['rt'] if side == 'R' else b['bt']
            if m['scope'] == 'national' or tm == 'IND':
                pid = ep_pid.get((code, nkey(nm), tm, b['g'], b['weight']))
                ids[side] = aid_ind.get(pid)
                if ids[side]: aliases.add((ids[side], nm, tm, cid))
            else:
                ids[side] = foreign_id(nm, tm, b['g']) if nm else None
        isind = m['scope'] == 'national' or 'IND' in (b['rt'], b['bt'])
        ind_b += isind
        j = b['judges'] + [[None, None]] * (5 - len(b['judges']))
        bouts.append(dict(bout_id=len(bouts) + 1, competition_id=cid, gender=b['g'], age_group=AGE.get(b['age'], 'Unknown'), weight_class=(b['weight'] or '') + ('kg' if b['weight'] else ''),
                          weight_kg=wnum(b['weight']) and float(str(b['weight']).rstrip('+')), is_plus=1 if str(b['weight']).endswith('+') else 0,
                          weight_label=b['wcat'].strip()[:80], bout_no=b['bout_no'], bout_date=b['date'], round=b['round'], round_source=b['round_src'],
                          red_athlete_id=ids.get('R'), red_name=b['red'], red_team=b['rt'], blue_athlete_id=ids.get('B'), blue_name=b['blue'], blue_team=b['bt'],
                          winner=b['winner'], method=b['res'], score_red=b['score_red'], score_blue=b['score_blue'], stop_round=b['stop_round'], stop_time=b['stop_time'],
                          **{f'j{i+1}_red': j[i][0] for i in range(5)}, **{f'j{i+1}_blue': j[i][1] for i in range(5)},
                          involves_india=1 if isind else 0, verification='ocr' if b.get('ocr') else ('press report' if dual else 'official sheet'), qa_flag=b.get('qa')))
        if b.get('qa'): pass
    for p in ev['placings']:
        g, age, w = p['key']
        if m['scope'] == 'national' or p['team'] == 'IND':
            a = aid_ind.get(ep_pid.get((code, p['nk'], p['team'], g, w)))
            if a is None:  # medal-only events: create/attach by name within event
                a = None
        else:
            a = foreign_id(p['name'], p['team'], g)
        placings.append(dict(competition_id=cid, athlete_id=a, name=p['name'], team=p['team'], gender=g, age_group=AGE.get(age, 'Unknown'), weight_class=(w or '') + 'kg', place=p['place'], source=p['src']))
    comps.append(dict(competition_id=cid, code=code, name=m['name'].replace('IND ', 'India: ', 1) if m['scope']=='national' else m['name'], scope=m['scope'],
                      age_level=AGE.get(m['level'], 'Mixed'), gender={frozenset({'M'}): 'Men', frozenset({'F'}): 'Women'}.get(frozenset(gset), 'Men and Women'),
                      month=m['ym'], date_from=ev['date_from'], date_to=ev['date_to'], coverage=cov, bouts_loaded=len(bs), india_bouts=ind_b, source_url=SRC.get(code)))
# medal-only Indian placings without bouts -> athletes by (name, team, gender)
med_only = {}
for p in placings:
    if p['athlete_id'] is None:
        k = (nkey(p['name']), p['team'], p['gender'])
        cand = [a for a in athletes if a['is_indian'] and a['name_key'] == k[0] and a['gender'] == k[2] and k[1] in (a['teams'] or '').split(', ')]
        if len(cand) == 1: p['athlete_id'] = cand[0]['athlete_id']
        else:
            if k not in med_only:
                athletes.append(dict(athlete_id=len(athletes) + 1, display_name=title(p['name']), name_key=k[0], gender=k[2], nation='IND', is_indian=1, date_of_birth=None, dob_source=None,
                                     home_team=p['team'], teams=p['team'], n_events=1, is_provisional=1))
                med_only[k] = len(athletes)
            p['athlete_id'] = med_only[k]
# foreign n_events
fe = collections.defaultdict(set)
for b in bouts:
    for s in ('red', 'blue'):
        if b[s + '_athlete_id']: fe[b[s + '_athlete_id']].add(b['competition_id'])
for a in athletes:
    a['n_events'] = len(fe.get(a['athlete_id'], ())) or a['n_events']
    ds = sorted(b['bout_date'] for b in bouts if False)
cands = []
seen = set()
for a, b, sc in I['cands']:
    x, y = aid_ind[a], aid_ind[b]
    if x == y or (min(x, y), max(x, y)) in seen: continue
    seen.add((min(x, y), max(x, y)))
    A, B = athletes[x - 1], athletes[y - 1]
    ev = []
    if A['name_key'] == B['name_key']: ev.append('same name')
    else: ev.append('one name is part of the other')
    if set(A['teams'].split(', ')) & set(B['teams'].split(', ')): ev.append('shared team')
    cands.append(dict(candidate_id=len(cands) + 1, athlete_id=x, other_athlete_id=y, evidence='; '.join(ev), score=sc, status='open'))
alias_rows = [dict(athlete_id=a, alias=n, team=t, competition_id=c) for a, n, t, c in sorted(aliases, key=lambda x: (x[0], x[3], x[1], x[2] or ''))]
iss = [dict(issue_id=i + 1, severity=x['severity'], competition_id=next((c['competition_id'] for c in comps if c['code'] == x['competition']), None), message=x['message']) for i, x in enumerate(issues)]
for b in bouts:
    if b['qa_flag']: iss.append(dict(issue_id=len(iss) + 1, severity='warning', competition_id=b['competition_id'], message=f"Bout {b['bout_no']} ({b['red_name']} v {b['blue_name']}): {b['qa_flag']}"))
T = dict(competitions=comps, athletes=athletes, athlete_aliases=alias_rows, bouts=bouts, placings=placings, identity_candidates=cands, data_quality_issues=iss, source_documents=srcdocs)
os.makedirs(OUT + '/csv', exist_ok=True)
for name, rows in T.items():
    with open(f'{OUT}/csv/{name}.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(name, len(rows))
json.dump({k: list(v[0].keys()) for k, v in T.items()}, open(OUT + '/columns.json', 'w'))
