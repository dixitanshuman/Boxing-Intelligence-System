import json, re, collections, os, unicodedata
from parse_c74 import parse, norm_dec
from meta import meta
from gender import resolve

def nkey(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().upper()
    s = re.sub(r'[^A-Z ]', ' ', s)
    toks = s.split()
    # collapse duplicated single-name style "MINAKSHI MINAKSHI"
    if len(toks) == 2 and toks[0] == toks[1]: toks = toks[:1]
    return ' '.join(sorted(toks))

MEDAL = re.compile(r'\b(GOLD|SILVER|BRONZE)\b\s{1,}(.+?)\s{2,}([A-Z][A-Z&/\.]{1,6})\b')
def medals(text):
    out = []; wc = None
    from parse_c74 import kg
    for s in text.split('\n'):
        m = MEDAL.search(s)
        pre = s[:m.start()] if m else s
        w, g, _ = kg(pre)
        if w and (m or re.search(r'kg', pre, re.I)): wc = (w, g)
        if m and wc:
            out.append(dict(weight=wc[0], g=wc[1], medal=m.group(1), name=m.group(2).strip(), team=m.group(3)))
    return out

if __name__=='__main__':
    events = {}
    for f in sorted(os.listdir('../txt')):
        stem = f[:-4]; m = meta(stem); text = open('../txt/' + f, errors='replace').read()
        bs = parse('../txt/' + f)
        for b in bs:
            if b['g'] and m['gender'] and b['g'] != m['gender']: b['g'] = m['gender']
        resolve(bs, text, m['gender'])
        # dedupe
        seen = set(); uniq = []
        for b in bs:
            k = (b['weight'], b['g'], nkey(b['red']), nkey(b['blue']), b['winner'])
            if k in seen: continue
            seen.add(k); uniq.append(b)
        for b in uniq:
            b['age'] = b['age'] if m['level'] == 'mixed' else m['level']
            if not b['date']: b['date'] = None
        events[stem] = dict(meta=m, bouts=uniq, medals=medals(text), dup=len(bs) - len(uniq))
    json.dump(events, open('events.json', 'w'))
    print(sum(len(v['bouts']) for v in events.values()), 'bouts;', sum(v['dup'] for v in events.values()), 'duplicates removed;', sum(len(v['medals']) for v in events.values()), 'medal rows')
    
