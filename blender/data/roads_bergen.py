# NVDB Vegnett (Kartverket/Geonorge, CC BY 4.0) SOSI -> road centrelines with widths, in the model's 1 m crop grid.
import sys, re, numpy as np
from pyproj import Transformer
SOS, OUT = sys.argv[1], sys.argv[2]
R0, C0 = 250, 300; E0, N0 = 296000, 6702300            # same crop as prep_bergen.py
tr = Transformer.from_crs(25833, 25832, always_xy=True)
lines = open(SOS, encoding='utf-8-sig').read().split('\n')
segs = []; cur = None
def flush():
    if cur and cur['pts'] and cur['ok']:
        segs.append(cur)
for ln in lines:
    if ln.startswith('.') and not ln.startswith('..'):
        flush(); cur = {'pts': [], 'kind': ln.split()[0], 'typeveg': '', 'felt': '', 'medium': '', 'det': '', 'ok': ln.startswith('.KURVE'), 'nh': False}
        continue
    if cur is None: continue
    if ln.startswith('..'):
        cur['nh'] = ln.startswith('..NØH') or ln.startswith('..NØ')
        k = ln.split(' ', 1)
        if k[0] == '..TYPEVEG': cur['typeveg'] = k[1].strip('"')
        elif k[0] == '..FELTOVERSIKT': cur['felt'] = k[1].strip('"')
        elif k[0] == '..MEDIUM': cur['medium'] = k[1].strip('"')
        elif k[0] == '..DETALJNIVÅ': cur['det'] = k[1].strip('"')
    elif cur['nh'] and ln.strip() and ln[0] in '-0123456789':
        v = ln.split(); cur['pts'].append((int(v[1]) / 100, int(v[0]) / 100))
flush()
print('curves', len(segs)); from collections import Counter
print(Counter(s['typeveg'] for s in segs).most_common(12)); print(Counter(s['medium'] for s in segs)); print(Counter(s['det'] for s in segs))
out = []
for s in segs:
    if s['medium'] in ('U', 'B'): continue                 # tunnels / underground
    e, n = np.array(s['pts']).T; x, y = tr.transform(e, n)
    c = x - E0 - C0; r = N0 - y - R0
    if c.max() < -50 or c.min() > 2100 or r.max() < -50 or r.min() > 1950: continue
    tv = s['typeveg'].lower(); nl = max(1, len(re.findall(r'\d+', s['felt'])))
    if tv in ('kanalveg', ''): continue                     # virtual connector lines
    foot = tv in ('gangveg', 'fortau', 'gsv', 'gangfelt', 'trapp', 'sv', 'gagate')
    w = {'trapp': 2.0, 'fortau': 2.5}.get(tv, 3.0) if foot else min(3.3 * nl + 1.5, 16)
    out.append(np.column_stack([c, r, np.full(len(c), w), np.full(len(c), 1 if foot else 0)]).astype('float32'))
print('kept', len(out))
np.savez_compressed(OUT, *out)
