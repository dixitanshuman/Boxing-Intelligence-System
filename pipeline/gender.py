import re, collections
def schedule_sets(text):
    """weights listed under Men / Women headers in schedule tables."""
    L = text.split('\n'); sets = {'M': set(), 'F': set()}
    for i, s in enumerate(L):
        m = re.search(r'\b(Women|Men|Boys|Girls)\b', s)
        if not m or 'Total' not in s and 'Weight' not in L[i-1] + L[i-2] + L[i-3]: continue
        g = 'F' if m.group(1) in ('Women', 'Girls') else 'M'
        for t in L[i+1:i+4]:
            nums = re.findall(r'(?<![\d:])(\d{2,3}(?:\.\d)?)(\+)?(?![\d:])', t.replace(',', '.'))
            ws = []
            for n, p in nums:
                v = float(n)
                if 30 <= v <= 120: ws.append(f"{v:g}+" if p else f"{v:g}")
            if len(ws) >= 3:
                # ranges like 44-46 -> upper bound
                rng = re.findall(r'(\d{2,3})-(\d{2,3})', t)
                if rng: ws = [f"{float(b):g}" for a, b in rng] + [w for w in ws if w.endswith('+')]
                sets[g].update(ws); break
    return sets

def resolve(bouts, text, default=None):
    marked = collections.Counter(b['g'] for b in bouts if b.get('g'))
    for b in bouts: b['g_src'] = 'label' if b.get('g') else None
    if default:
        for b in bouts:
            if not b['g']: b['g'], b['g_src'] = default, 'file'
        return
    # rule 1: only one gender explicitly marked -> unmarked are the other (labels are only used to flag the minority)
    unl = [b for b in bouts if not b['g']]
    if not unl: return
    lab_cats = collections.defaultdict(set)
    for b in bouts:
        if b['g']: lab_cats[b['g']].add(re.sub(r'^\s*\d+(\s+\d+)?\s*', '', b['wcat'])[:30])
    # rule 2: schedule weight sets
    sets = schedule_sets(text)
    for b in unl:
        w = b['weight']
        inm, inf = w in sets['M'], w in sets['F']
        if inm != inf: b['g'], b['g_src'] = ('M' if inm else 'F'), 'schedule'
    # rule 3: propagate through shared boxers within weight
    for _ in range(5):
        known = {}
        for b in bouts:
            if b['g']:
                for nm in (b['red'], b['blue']): known[(nm, b['weight'])] = b['g']
        for b in bouts:
            if not b['g']:
                g = known.get((b['red'], b['weight'])) or known.get((b['blue'], b['weight']))
                if g: b['g'], b['g_src'] = g, 'linked'
    # rule 1 fallback
    left = [b for b in bouts if not b['g']]
    if left and len(marked) == 1:
        other = 'M' if 'F' in marked else 'F'
        for b in left: b['g'], b['g_src'] = other, 'unlabelled'
