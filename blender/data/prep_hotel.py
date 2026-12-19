# Hotel Hordaheimen outline (plots 165/49 + 165/47) in model metres, with which edges face a street (get windows)
# and which are party walls against neighbours. Roof form read from the 1 m surface model (eaves ~16.5 m, flat top ~20.7 m).
import sys, json, numpy as np, shapely
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
S, OUT = sys.argv[1], sys.argv[2]
R0, C0, E0, N0 = 250, 300, 296000, 6702300
R = np.load(f'{S}/raw.npz'); bld = R['bld']; g = R['g']
def plot(fn):
    P = np.array(json.load(open(f'{S}/{fn}'))['features'][0]['geometry']['coordinates'][0])
    return Polygon(np.column_stack([P[:, 0] - E0 - C0, N0 - P[:, 1] - R0]))
A, B = plot('teig.json'), plot('teig47.json'); CX, CY = A.centroid.x, A.centroid.y
U = unary_union([A, B]).buffer(0.05, join_style='mitre').buffer(-0.05, join_style='mitre').simplify(0.25)
if U.exterior.is_ccw is False: U = Polygon(list(U.exterior.coords)[::-1])
xy = np.asarray(U.exterior.coords)[:-1]; n = len(xy); street = []
for i in range(n):
    a, b = xy[i], xy[(i + 1) % n]; m = (a + b) / 2; t = (b - a) / (np.linalg.norm(b - a) + 1e-9)
    nrm = np.array([t[1], -t[0]])                              # candidate outward normal (pixel space)
    if U.contains(Point(m + nrm * 0.5)): nrm = -nrm
    hits = 0
    for dd in (1.5, 2.5, 3.5):
        p = m + nrm * dd; r, c = int(p[1]), int(p[0])
        hits += bool(bld[r, c]) and not U.contains(Point(p))
    street.append(hits <= 1)
M = lambda p: [float(p[0] - CX), float(-(p[1] - CY))]
gr = float(np.mean([g[int(p[1]), int(p[0])] for p in xy]))
json.dump({'outline': [M(p) for p in xy], 'street': street, 'ground': gr, 'eave': 16.5, 'top': 20.7,
           'plot_165_49': [M(p) for p in np.asarray(A.exterior.coords)[:-1]], 'plot_165_47': [M(p) for p in np.asarray(B.exterior.coords)[:-1]],
           'note': 'Hotell Hordaheimen, C. Sundts gate 18 (1918, arch. Ingolf Danielsen) + Strandgaten 77 (1919) / 75 (1949). Kartverket CC BY 4.0.'},
          open(OUT, 'w'), indent=1)
print('edges', n, 'street-facing', sum(street), [round(float(np.linalg.norm(xy[(i+1)%n]-xy[i])),1) for i in range(n)], street)
