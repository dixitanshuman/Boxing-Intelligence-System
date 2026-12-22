import re
def meta(stem):
    """file stem -> dict(code, name, scope, level, gender, ym)"""
    ym, rest = stem[:7], stem[8:]
    nat = rest.startswith('IND ')
    name = rest[4:] if nat else rest
    low = name.lower()
    g = 'F' if re.search(r'women|girls|female', low) else ('M' if re.search(r'\bmen\b|boys|male', low) else None)
    if 'Patna' in name or 'Jullang' in name: g = 'M'
    if re.search(r'sub-junior|schoolboys|schoolgirls|asian schools|u15', low): lvl = 'u15'
    elif re.search(r'junior|u17|youth games|youth olympic', low) and 'junior championships' not in low or 'u17' in low: lvl = 'u17'
    elif re.search(r'u19|youth|school games u19|futures', low): lvl = 'u19'
    elif re.search(r'u22|u23', low): lvl = 'u22'
    elif re.search(r'boxam u22 youth|boxam youth', low): lvl = 'mixed'
    else: lvl = 'elite'
    if 'Asian Junior Championships' in name or 'World Junior Championships' in name: lvl = 'u17'
    if 'IBA World Youth' in name: lvl = 'u19'
    if 'Asian Youth Games' in name: lvl = 'u17'
    if 'Youth Olympic' in name: lvl = 'u19'
    if 'Khelo India Youth Games' in name: lvl = 'u19'
    if 'Boxam' in name and ('Youth' in name or 'U22' in name): lvl = 'mixed'
    if 'U17 and U15' in name: lvl = 'mixed'
    if 'University' in name: lvl = 'elite'
    return dict(code=stem, name=('IND ' if nat else '') + name, scope='national' if nat else 'international', level=lvl, gender=g, ym=ym)
if __name__=='__main__':
    import os
    for f in sorted(os.listdir('../txt')): 
        m=meta(f[:-4]); print(m['scope'][:3], m['level'].ljust(6), m['gender'] or '-', f)
