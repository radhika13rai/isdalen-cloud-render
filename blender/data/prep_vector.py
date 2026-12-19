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

# ---- buildings: equal-height pieces -> polygons -> one shared simplification (no gaps / slivers) ----
hq = np.where(bld, np.round(roof * 2).astype('int32'), 0)
shp = [(shape(gm), v / 2) for gm, v in features.shapes(hq, mask=bld, connectivity=4, transform=ID) if v > 0]
geoms = [p for p, _ in shp]; hts = np.array([v for _, v in shp])
simp = shapely.coverage_simplify(np.array(geoms, dtype=object), tolerance=0.9)
B = []
for p, hgt in zip(simp, hts):
    for q in polys(shapely.make_valid(p)):
        q = q.buffer(0.45, join_style='mitre').simplify(1.1).buffer(-0.1, join_style='mitre')   # straight walls, neighbours touch
        q = q.difference(HOTEL.buffer(0.3))
        for qq in polys(q):
            if qq.intersects(HOTEL.buffer(4.0)) and qq.buffer(-1.6).is_empty: continue   # scan spill-over of the hotel itself
            if qq.area >= 10: B.append((qq, hgt))
print('building pieces', len(B))
BU = unary_union([p for p, _ in B]).buffer(0)

# ---- land / water ----
land_r = nd.binary_opening(~water, iterations=1)
land = unary_union([shape(gm) for gm, v in features.shapes(land_r.astype('uint8'), mask=land_r, transform=ID)])
land = land.buffer(1.2, join_style='round').buffer(-1.2, join_style='round').simplify(0.6)
CROP = box(0, 0, NC, NR); land = land.intersection(CROP)
print('land km2', round(land.area / 1e6, 3))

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
for p, hgt in B:
    zb = float(gz(*np.asarray(p.exterior.coords).T).min()) - 0.4
    cap(p, lambda x, y, h=hgt: np.full(len(x), h), 1)
    walls(p, lambda x, y, h=hgt: np.full(len(x), h), lambda x, y, z=zb: np.full(len(x), z), 1)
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
np.savez_compressed(OUT, V=V, F=Fc, M=Mc, trees=T2[keep],
    h49=np.array([tm(x, y) for x, y in H49.exterior.coords], 'float32'),
    h47=np.array([tm(x, y) for x, y in H47.exterior.coords], 'float32'),
    hotel_ground=np.float32(gz(*np.asarray(HOTEL.exterior.coords).T).mean()), hotel_dsm=HR,
    extent=np.array([*tm(0, NR), *tm(NC, 0)], 'float32'))
print('verts', len(V), 'tris', len(Fc), 'trees', int(keep.sum()))
