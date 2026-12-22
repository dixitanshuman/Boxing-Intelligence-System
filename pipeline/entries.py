import re, datetime as dt
MON = {m: i for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(), 1)}
ROW = re.compile(r"^\s{2,}(?P<name>[^\s].*?)\s{2,}(?:\(\d+\)\s+)?(?P<ev>(?:Men|Women|Boys|Girls)['`’]?s?[^0-9]*?\+?\d{2,3}(?:\.\d)?\s*\+?\s*K?g)\s+(?P<d>\d{1,2})\s+(?P<m>[A-Za-z]{3})\s+(?P<y>\d{4})", re.I)
def ind_entries(text):
    L = text.split('\n'); out = []
    for i, s in enumerate(L):
        if not re.match(r'^\s*IND\s*-\s*India\s*$', s): continue
        for t in L[i+1:i+60]:
            if re.match(r'^\s*[A-Z]{3}\s*-\s*\S', t) or 'Total:' in t: break
            m = ROW.match(t)
            if m:
                try: d = dt.date(int(m['y']), MON[m['m'].upper()], int(m['d'])).isoformat()
                except (KeyError, ValueError): continue
                ev = m['ev']; g = 'F' if re.match(r'(Women|Girls)', ev, re.I) else 'M'
                w = re.search(r'(\+?)(\d{2,3}(?:\.\d)?)\s*(\+?)', ev)
                wc = f"{float(w.group(2)):g}" + ('+' if (w.group(1) or w.group(3)) else '')
                out.append(dict(name=m['name'].strip(), g=g, weight=wc, dob=d))
    return out
if __name__ == '__main__':
    import os
    tot = 0
    for f in sorted(os.listdir('../txt')):
        e = ind_entries(open('../txt/' + f, errors='replace').read())
        if e: print(len(e), f, e[:2]); tot += len(e)
    print(tot)
