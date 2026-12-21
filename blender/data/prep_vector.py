# Bergen model, sharp version (user 2026-12-19): trace buildings, shoreline, roads and paving into clean vector shapes,
# then build ready-to-load triangle meshes (real metres, origin = hotel) for stills_BERGEN.py.
# Inputs (scratch dir S): raw.npz (prep_bergen.py), roads.npz (roads_bergen.py), teig.json + teig47.json (hotel plots).
# All source data Kartverket / Geonorge, CC BY 4.0.
import sys, json, numpy as np, shapely
from shapely.geometry import shape, Polygon, MultiPolygon, LineString, box
from shapely.ops import unary_union
from rasterio import features
from rasterio.transform import Affine
import mapbox_earcut as earcut
from scipy import ndimage as nd
S, OUT = sys.argv[1], sys.argv[2]
R = np.load(f'{S}/raw.npz'); roof, bld, water, g, T = R['roof'], R['bld'], R['water'], R['g'], R['trees']
NR, NC = g.shape; R0, C0 = 250, 300; E0, N0 = 296000, 6702300
ID = Affine.identity()                                    # pixel (col,row) space, 1 m cells

def polys(geom):
    if geom.is_empty: return []
    if isinstance(geom, Polygon): return [geom]
    if isinstance(geom, MultiPolygon): return list(geom.geoms)
    return [p for gg in getattr(geom, 'geoms', []) for p in polys(gg)]

def gz(x, y):                                             # ground height, bilinear, at crop coords
    return nd.map_coordinates(g, [np.asarray(y) - 0.5, np.asarray(x) - 0.5], order=1, mode='nearest')

# ---- hotel plots (C. Sundts gate 18 / Strandgaten 77 = 165/49, Strandgaten 75 = 165/47) ----
def plot(fn):
    P = np.array(json.load(open(f'{S}/{fn}'))['features'][0]['geometry']['coordinates'][0])
    return Polygon(np.column_stack([P[:, 0] - E0 - C0, N0 - P[:, 1] - R0]))
H49, H47 = plot('teig.json'), plot('teig47.json')
HOTEL = unary_union([H49, H47]).buffer(0.05).buffer(-0.05)
CX, CY = H49.centroid.x, H49.centroid.y                   # model origin stays on C. Sundts gate 18

# ---- buildings, one block per real building (user 2026-12-20, ref: London city model - separate blocks, own heights) ----
# Matrikkelen building points (Kartverket, CC BY 4.0) split the built-up area: each pixel goes to its nearest building point.
DSM = nd.median_filter(np.load(f'{S}/dom.npy')[R0:R0 + NR, C0:C0 + NC], 3)
BP = json.load(open(f'{S}/bpts.json'))
seed = np.zeros(g.shape, 'int32'); k = 0
for e, n_, st, ty in BP:
    if st in ('IG', 'GR', 'RA'): continue                    # under construction / only approved: not standing
    c, r = int(e - E0 - C0), int(N0 - n_ - R0)
    if 0 <= r < NR and 0 <= c < NC and seed[r, c] == 0: k += 1; seed[r, c] = k
# straight party walls (user 2026-12-20): a pixel goes to the building point that is nearest *along the street*,
# so the splits between neighbours run square to the street instead of at odd Voronoi angles.
from scipy.spatial import cKDTree
RD_ = np.load(f'{S}/roads.npz'); mids, dirs = [], []
for kk in RD_.files:
    P_ = RD_[kk]
    if len(P_) < 2 or P_[0, 3] > 0: continue
    d_ = np.diff(P_[:, :2], axis=0); L_ = np.linalg.norm(d_, axis=1); ok_ = L_ > 0.5
    mids.append(((P_[:-1, :2] + P_[1:, :2]) / 2)[ok_]); dirs.append((d_ / np.maximum(L_, 1e-6)[:, None])[ok_])
mids = np.concatenate(mids); dirs = np.concatenate(dirs); rtree = cKDTree(mids)
sr, sc_ = np.nonzero(seed); sid = seed[sr, sc_]; spt = np.column_stack([sc_ + 0.5, sr + 0.5])
sdir = dirs[rtree.query(spt)[1]]                                        # street direction at each building point
ptree = cKDTree(spt)
br, bc = np.nonzero(bld); bpx = np.column_stack([bc + 0.5, br + 0.5])
dd, ii = ptree.query(bpx, k=8, distance_upper_bound=40)
ii_c = np.minimum(ii, len(spt) - 1); vv = bpx[:, None, :] - spt[ii_c]
along = np.abs((vv * sdir[ii_c]).sum(-1)); across = np.abs(vv[..., 0] * sdir[ii_c][..., 1] - vv[..., 1] * sdir[ii_c][..., 0])
cost = np.where(np.isinf(dd), np.inf, along ** 2 + (0.25 * across) ** 2)
best = np.argmin(cost, axis=1); okb = np.isfinite(cost[np.arange(len(best)), best])
lab = np.zeros(g.shape, 'int32'); lab[br[okb], bc[okb]] = sid[ii_c[np.arange(len(best)), best][okb]]
rest, nr_ = nd.label(bld & (lab == 0)); lab = np.where(rest > 0, rest + 100000, lab)
lab = np.where(bld, lab, 0).astype('int32')
ids = np.unique(lab[lab > 0])
med = dict(zip(ids, nd.labeled_comprehension(DSM, lab, ids, lambda v: np.percentile(v, 60), float, 0)))
from shapely import affinity
def ortho(p):
    rr = np.asarray(p.minimum_rotated_rectangle.exterior.coords); e = rr[1] - rr[0]; ang = np.degrees(np.arctan2(e[1], e[0]))
    c = p.centroid; q = affinity.rotate(p, -ang, origin=c)
    x0, y0, x1, y1 = q.bounds; W, H = int(np.ceil(x1 - x0)) + 2, int(np.ceil(y1 - y0)) + 2
    tr = Affine.translation(x0 - 1, y0 - 1)
    m = features.rasterize([(q, 1)], out_shape=(H, W), transform=tr).astype('uint8')
    if m.sum() == 0: return p
    out = unary_union([shape(gm) for gm, v in features.shapes(m, mask=m > 0, transform=tr)])
    out = out.buffer(-1.5, join_style='mitre').buffer(1.5, join_style='mitre')          # drop 1 m steps
    out = out.simplify(1.05)                                                              # staircases -> straight edges
    return affinity.rotate(out, ang, origin=c) if not out.is_empty else p
# every mapped street, lane and footway is cut through the blocks so lanes read between them (user 2026-12-20)
_ln = []
for kk in RD_.files:
    P_ = RD_[kk]
    if len(P_) < 2: continue
    _ln.append(LineString(P_[:, :2]).buffer(max(float(P_[0, 2]) / 2, 1.4), cap_style='flat', join_style='mitre'))
LANES = unary_union(_ln).difference(HOTEL.buffer(1.0))
B = []; SEAM = 0.45
for gm, v in features.shapes(lab, mask=lab > 0, connectivity=4, transform=ID):
    q = shape(gm)
    if q.area < 12: continue
    q = q.buffer(0.3, join_style='mitre').simplify(1.0).buffer(-0.3, join_style='mitre')
    q = q.buffer(-1.0, join_style='mitre').buffer(1.0, join_style='mitre')                       # no notches / spurs
    for qq in polys(shapely.make_valid(q)):
        r_ = qq.minimum_rotated_rectangle
        if qq.area / max(r_.area, 1e-6) > 0.7: qq = r_                                           # crisp rectangles
        else: qq = ortho(qq)                                                                       # crisp right angles
        qq = qq.difference(LANES).buffer(-SEAM, join_style='mitre').difference(HOTEL.buffer(0.6))
        for q3 in polys(qq):
            if q3.area < 10 or q3.buffer(-1.4).is_empty: continue                                   # no slivers
            q3 = q3.simplify(0.3)
            if q3.intersects(HOTEL.buffer(4.0)) and q3.buffer(-1.6).is_empty: continue            # hotel scan spill-over
            B.append((q3, max(float(med[int(v)]), float(gz(*np.asarray(q3.exterior.coords).T).max()) + 2.5)))
print('separate buildings', len(B), 'from points', k)
BU = unary_union([p for p, _ in B]).buffer(0)

# ---- land / water ----
land_r = nd.binary_opening(~water, iterations=1)
land = unary_union([shape(gm) for gm, v in features.shapes(land_r.astype('uint8'), mask=land_r, transform=ID)])
land = land.buffer(1.2, join_style='round').buffer(-1.2, join_style='round').simplify(0.6)
CROP = box(0, 0, NC, NR); land = land.intersection(CROP)
print('land km2', round(land.area / 1e6, 3))

# ---- waterfront buildings near the hotel -> clean rectangles with facade detail (user 2026-12-20) ----
dW = nd.distance_transform_edt(~water)
def dwat(x, y): return nd.map_coordinates(dW, [np.asarray(y) - 0.5, np.asarray(x) - 0.5], order=1, mode='nearest')
HC = HOTEL.centroid
def _wf(p):
    return dwat(*np.asarray(p.exterior.coords).T).min() < 15
def _rectish(p):
    return p.area / max(p.minimum_rotated_rectangle.area, 1e-6) > 0.6
# waterfront + inland old town (user 2026-12-20: gabled roofs inland too); very large blocks stay plain
isw = [i for i, (p, h) in enumerate(B) if p.centroid.distance(HC) < 600 and 30 < p.area < 2500 and (_wf(p) or _rectish(p))]
isw.sort(key=lambda i: -B[i][0].area)
others = unary_union([B[i][0] for i in range(len(B)) if i not in set(isw)])
placed = Polygon(); WF = []; DONE = set()
for i in isw:
    p, h = B[i]
    r = p.minimum_rotated_rectangle.intersection(land).difference(others.buffer(0.9)).difference(placed.buffer(0.9)).difference(HOTEL.buffer(1.5))
    r = max(polys(r), key=lambda a: a.area, default=None) if not r.is_empty else None
    if r is None or r.area < 12: continue                      # keep it; the flat-block pass below handles it
    m_ = r.minimum_rotated_rectangle
    if r.area / m_.area > 0.92: r = m_
    else:
        r = r.buffer(-1.5, join_style='mitre').buffer(1.5, join_style='mitre')
        r = max(polys(r), key=lambda a: a.area, default=Polygon())
        r = r.minimum_rotated_rectangle.intersection(r.buffer(0.01)) if not r.is_empty else r
        if r.is_empty or r.area < 12: continue
        r = r.minimum_rotated_rectangle if r.area / r.minimum_rotated_rectangle.area > 0.85 else r
    B[i] = (r, h); placed = placed.union(r)
    if len(r.exterior.coords) == 5:
        cc = np.asarray(r.exterior.coords)[:4]
        if Polygon(cc).exterior.is_ccw is False: cc = cc[::-1]
        c0 = cc.mean(0); fl = []
        for e in range(4):
            a, b = cc[e], cc[(e + 1) % 4]; mid = (a + b) / 2; n = mid - c0; n /= np.linalg.norm(n)
            fl.append(float(dwat([mid[0] + n[0] * 7], [mid[1] + n[1] * 7])[0] < 3))
        zb = float(gz(*cc.T).min())
        WF.append([*np.array([(x - CX, -(y - CY)) for x, y in cc]).ravel(), zb, h, *fl])
        DONE.add(i)
# flat blocks near the hotel that were too big or too irregular (user 2026-12-20: make them gabled too):
# cut each into the largest axis-aligned rectangles of its own grid, each rectangle a row of gabled houses
def _rows(r, h):
    cc = np.asarray(r.exterior.coords)[:4]
    if Polygon(cc).exterior.is_ccw is False: cc = cc[::-1]
    c0 = cc.mean(0); fl = []
    for e in range(4):
        a, b = cc[e], cc[(e + 1) % 4]; mid = (a + b) / 2; n = mid - c0; n /= np.linalg.norm(n)
        fl.append(float(dwat([mid[0] + n[0] * 7], [mid[1] + n[1] * 7])[0] < 3))
    return [*np.array([(x - CX, -(y - CY)) for x, y in cc]).ravel(), float(gz(*cc.T).min()), h, *fl]
def _maxrect(m):
    best = (0, 0, 0, 0, 0); hgt = np.zeros(m.shape[1], int)
    for r0 in range(m.shape[0]):
        hgt = np.where(m[r0], hgt + 1, 0); st = []
        for c in range(len(hgt) + 1):
            hc = hgt[c] if c < len(hgt) else 0; start = c
            while st and st[-1][1] >= hc:
                s0, hs = st.pop(); ar = hs * (c - s0)
                if ar > best[0]: best = (ar, r0 - hs + 1, s0, hs, c - s0)
                start = s0
            st.append((start, hc))
    return best
nflat = 0
for i, (p, h) in enumerate(B):
    if p.is_empty or i in DONE or p.centroid.distance(HC) > 300 or p.area < 12: continue
    rr = np.asarray(p.minimum_rotated_rectangle.exterior.coords); e_ = rr[1] - rr[0]; ang = np.degrees(np.arctan2(e_[1], e_[0]))
    c = p.centroid; q = affinity.rotate(p, -ang, origin=c); x0, y0, x1, y1 = q.bounds
    Wd, Hd = int(np.ceil(x1 - x0)), int(np.ceil(y1 - y0))
    m = features.rasterize([(q, 1)], out_shape=(Hd, Wd), transform=Affine.translation(x0, y0)).astype(bool)
    got = []
    for _ in range(12):
        ar, r0, c0_, hh, ww = _maxrect(m)
        if ar < 12 or min(hh, ww) < 3: break
        m[r0:r0 + hh, c0_:c0_ + ww] = False
        got.append(box(x0 + c0_ + 0.25, y0 + r0 + 0.25, x0 + c0_ + ww - 0.25, y0 + r0 + hh - 0.25))
    if not got: continue
    for g_ in got:
        WF.append(_rows(affinity.rotate(g_, ang, origin=c), h))
    B[i] = (Polygon(), h); nflat += 1
print('flat blocks near hotel made gabled', nflat)
B = [(p, h) for p, h in B if not p.is_empty]
BU = unary_union([p for p, _ in B]).buffer(0)
WF = np.array(WF, 'float32').reshape(-1, 14)
print('waterfront rectangles', len(WF), 'water-facing sides', int(WF[:, 10:].sum()) if len(WF) else 0)

# ---- roads + paving ----
RD = np.load(f'{S}/roads.npz'); car, foot = [], []
for k in RD.files:
    P_ = RD[k]
    if len(P_) < 2: continue
    ln = LineString(P_[:, :2]); w = float(P_[0, 2])
    (foot if P_[0, 3] > 0 else car).append(ln.buffer(w / 2, cap_style='round', join_style='round', quad_segs=6))
CAR = unary_union(car).intersection(land).difference(BU).difference(HOTEL)
CAR = CAR.buffer(-0.3).buffer(0.3).simplify(0.15)
quay = land.difference(land.buffer(-14)).intersection(unary_union([b for b in polys(land)]))
lowmask = unary_union([shape(gm) for gm, v in features.shapes((g < 4.0).astype('uint8'), mask=(g < 4.0), transform=ID)])
PAVE = unary_union(foot + [unary_union(car).buffer(4.5), BU.buffer(1.5), HOTEL.buffer(4.0), quay.intersection(lowmask)])
PAVE = PAVE.intersection(land).difference(CAR).difference(BU).difference(HOTEL)
PAVE = PAVE.buffer(-0.2).buffer(0.2).simplify(0.15)
GRASS = land.difference(CAR).difference(PAVE).difference(BU).difference(HOTEL).buffer(-0.05)
print('road km2', round(CAR.area / 1e6, 3), 'paving', round(PAVE.area / 1e6, 3), 'grass', round(GRASS.area / 1e6, 3))

# ---- mesh builders (real metres; x east, y north; origin hotel) ----
VV, FF, MM = [], [], []; NV = [0]
def add(v, f, m):
    VV.append(np.asarray(v, 'float32')); FF.append(np.asarray(f, 'int64') + NV[0]); MM.append(np.full(len(f), m, 'int8')); NV[0] += len(v)
def tm(x, y): return x - CX, -(y - CY)
def cap(p, zf, m, flip=False):
    rings = [np.asarray(p.exterior.coords)[:-1]] + [np.asarray(i.coords)[:-1] for i in p.interiors]
    rings = [r for r in rings if len(r) >= 3]
    if not rings: return
    xy = np.concatenate(rings); ends = np.cumsum([len(r) for r in rings]).astype('uint32')
    tri = earcut.triangulate_float64(xy.astype('float64'), ends).reshape(-1, 3)
    if len(tri) == 0: return
    z = zf(xy[:, 0], xy[:, 1]); X, Y = tm(xy[:, 0], xy[:, 1])
    v = np.column_stack([X, Y, z])
    # earcut winding in pixel space (y down) -> fix so normals face up in model space
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    up = np.cross(b - a, c - a)[:, 2] > 0
    tri = np.where(up[:, None], tri, tri[:, ::-1])
    if flip: tri = tri[:, ::-1]
    add(v, tri, m)
def walls(p, z_top, z_bot, m):
    for ring in [p.exterior] + list(p.interiors):
        xy = np.asarray(ring.coords); n = len(xy) - 1
        if n < 3: continue
        X, Y = tm(xy[:-1, 0], xy[:-1, 1]); zt = z_top(xy[:-1, 0], xy[:-1, 1]); zb = z_bot(xy[:-1, 0], xy[:-1, 1])
        v = np.concatenate([np.column_stack([X, Y, zt]), np.column_stack([X, Y, zb])])
        i = np.arange(n); j = (i + 1) % n
        f = np.concatenate([np.column_stack([i, j, n + j]), np.column_stack([i, n + j, n + i])])
        # outward normals: make walls face away from the polygon interior
        mid = (v[f[:, 0]] + v[f[:, 1]] + v[f[:, 2]]) / 3; nrm = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        probe = mid[:, :2] + nrm[:, :2] / (np.linalg.norm(nrm[:, :2], axis=1)[:, None] + 1e-9) * 0.05
        px_, py_ = probe[:, 0] + CX, CY - probe[:, 1]
        inside = shapely.contains_xy(p, px_, py_)
        f = np.where(inside[:, None], f[:, ::-1], f)
        add(v, f, m)
def tiled(geom, zoff, m, step=4.0, kerb=None):
    for p in polys(geom):
        x0, y0, x1, y1 = p.bounds
        xs = np.arange(np.floor(x0 / step) * step, x1 + step, step); ys = np.arange(np.floor(y0 / step) * step, y1 + step, step)
        cells = [box(a, b, a + step, b + step) for a in xs[:-1] for b in ys[:-1]]
        tree = shapely.STRtree(cells); hit = tree.query(p, predicate='intersects')
        for c in np.asarray(cells, dtype=object)[hit]:
            for q in polys(p.intersection(c)):
                if q.area > 0.02: cap(q, lambda x, y: gz(x, y) + zoff, m)
        if kerb: walls(p, lambda x, y: gz(x, y) + zoff, lambda x, y: gz(x, y) + kerb, m)

# material ids: 0 grass, 1 blocks, 2 water, 3 base, 4 road, 5 paving
rng = np.random.default_rng(7)
for p, hgt in B:                                               # flat-topped blocks, three shades of model white
    zb = float(gz(*np.asarray(p.exterior.coords).T).min()) - 0.4
    mid = int(rng.choice([1, 6, 7], p=[0.55, 0.3, 0.15]))
    cap(p, lambda x, y, h=hgt: np.full(len(x), h), mid)
    walls(p, lambda x, y, h=hgt: np.full(len(x), h), lambda x, y, z=zb: np.full(len(x), z), mid)
print('buildings done', NV[0])
tiled(GRASS, 0.0, 0)
tiled(CAR, 0.03, 4)
tiled(PAVE, 0.14, 5, kerb=0.0)                            # pavements stand a kerb above the road
for p in polys(land):                                      # quay walls down to the water
    walls(p, lambda x, y: gz(x, y), lambda x, y: np.full(len(x), -1.6), 5)
print('ground done', NV[0])
V = np.concatenate(VV); Fc = np.concatenate(FF).astype('int32'); Mc = np.concatenate(MM)
# hotel plots + roof data for the detailed hotel model
dsm = np.load(f'{S}/dom.npy')[R0:R0 + NR, C0:C0 + NC]
hm = features.rasterize([(HOTEL, 1)], out_shape=g.shape, transform=ID).astype(bool)
yy, xx = np.nonzero(hm)
HR = np.column_stack([xx + 0.5 - CX, -(yy + 0.5 - CY), dsm[yy, xx]]).astype('float32')
T2 = T.copy(); T2[:, 0] -= CX; T2[:, 1] = -(T2[:, 1] - CY)
keep = ~shapely.contains_xy(BU.buffer(0.5), T[:, 0], T[:, 1])
np.savez_compressed(OUT, V=V, F=Fc, M=Mc, trees=T2[keep], wf=WF,
    h49=np.array([tm(x, y) for x, y in H49.exterior.coords], 'float32'),
    h47=np.array([tm(x, y) for x, y in H47.exterior.coords], 'float32'),
    hotel_ground=np.float32(gz(*np.asarray(HOTEL.exterior.coords).T).mean()), hotel_dsm=HR,
    extent=np.array([*tm(0, NR), *tm(NC, 0)], 'float32'))
print('verts', len(V), 'tris', len(Fc), 'trees', int(keep.sum()))
