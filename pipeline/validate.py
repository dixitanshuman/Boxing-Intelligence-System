import json, collections, re
from build import nkey
from parse_c74 import norm_dec
E=json.load(open('events.json')) if __name__=='__main__' else {}
issues=collections.Counter(); per=collections.defaultdict(collections.Counter)
def derive(bs):
    """assign round and placing in one bracket. returns placings dict nkey->place"""
    order = sorted(range(len(bs)), key=lambda i:(bs[i]['date'] or '', int(bs[i]['bout_no']) if (bs[i]['bout_no'] or '').isdigit() else 0, bs[i]['line']))
    losses = collections.Counter(); last = {}
    for i in order:
        b = bs[i]; w = b['red'] if b['winner']=='R' else b['blue']; l = b['blue'] if b['winner']=='R' else b['red']
        wt = b['rt'] if b['winner']=='R' else b['bt']; lt = b['bt'] if b['winner']=='R' else b['rt']
        b['_w'], b['_l'] = nkey(w)+'|'+str(wt), nkey(l)+'|'+str(lt)
        losses[b['_l']] += 1
        last[b['_w']] = i; last[b['_l']] = i
    multi = [k for k,v in losses.items() if v>1]
    unbeaten = {b['_w'] for b in bs} - set(losses)
    place = {}
    if len(unbeaten)==1 and not multi:
        champ = next(iter(unbeaten)); f = bs[last[champ]]
        place[champ]=1; place[f['_l']]=2
        # rounds backwards
        rnd = {last[champ]:'F'}; frontier=[(last[champ],0)]
        names = ['F','SF','QF','R16','R32','R64','R128']
        idx = {i:(bs[i]['_w'],bs[i]['_l']) for i in order}
        # for each bout, the next bout of its winner
        nxt = {}
        byb = collections.defaultdict(list)
        for i in order:
            for k in idx[i]: byb[k].append(i)
        for i in order:
            w = idx[i][0]; seq = byb[w]; p = seq.index(i)
            if p+1 < len(seq): nxt[i] = seq[p+1]
        def depth(i):
            d=0
            while i in nxt: i = nxt[i]; d+=1
            return d if i==last[champ] else None
        for i in order:
            d = depth(i)
            if d is not None and d < len(names): bs[i]['round_derived'] = names[d]
            if d==1: place[idx[i][1]]=3
    return place, multi, unbeaten
def _main():
  pass
if __name__=='__main__':
    summary=[]
    for k,v in E.items():
        bs=v['bouts']
        for b in bs:
            d = norm_dec(b['dec'] or '')
            if b['res']=='WP' and d:
                if (d[0]>d[1]) != (b['winner']=='R') and d[0]!=d[1]: issues['score_vs_winner']+=1; per[k]['score_vs_winner']+=1
                j=b['judges']
                if len(j)>=3 and not all(a==0 and c==0 for a,c in j):
                    r=sum(a>c for a,c in j); bl=sum(a<c for a,c in j); t=len(j)-r-bl
                    if not (r<=d[0]<=r+t and bl<=d[1]<=bl+t): issues['judges_vs_decision']+=1; per[k]['judges_vs_decision']+=1
            if not b['winner']: issues['no_winner']+=1; per[k]['no_winner']+=1
        groups=collections.defaultdict(list)
        for b in bs: groups[(b['g'],b['age'],b['weight'])].append(b)
        med={ (m['weight'],nkey(m['name'])):m['medal'] for m in v['medals']}
        ok=bad=0; complete=0
        for g,gb in groups.items():
            place,multi,unb=derive(gb)
            if multi: per[k]['boxer_lost_twice']+=len(multi)
            if place: complete+=1
            for (w,n),mdl in med.items():
                if w!=g[2] or n not in place: continue
                exp={'GOLD':1,'SILVER':2,'BRONZE':3}[mdl]
                if place[n]==exp: ok+=1
                else: bad+=1
        v['brackets']=len(groups); v['complete_brackets']=complete
        summary.append((k,len(bs),len(groups),complete,ok,bad,dict(per[k])))
    json.dump(E,open('events_v.json','w'))
    print(issues)
    print(f"{'file':52} {'bouts':>5} {'brk':>4} {'full':>4} {'medOK':>5} {'medBad':>6}  other")
    for s in summary: print(f"{s[0][:52]:52} {s[1]:5} {s[2]:4} {s[3]:4} {s[4]:5} {s[5]:6}  {s[6] or ''}")
    
