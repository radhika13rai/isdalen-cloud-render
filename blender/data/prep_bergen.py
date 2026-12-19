# Bergen white model: clean Kartverket 1 m height data (CC BY 4.0) into ground / buildings / water / trees.
import json, sys, numpy as np
from scipy import ndimage as nd
S = sys.argv[1]; OUT = sys.argv[2]; TREE_T = float(sys.argv[3]) if len(sys.argv) > 3 else 2.8
d = np.load(f'{S}/dom.npy'); g = np.load(f'{S}/dtm.npy')
R0, R1, C0, C1 = 250, 1800, 300, 2350           # crop (rows = north->south, cols = west->east), 1 m cells
d = d[R0:R1, C0:C1]; g = g[R0:R1, C0:C1]
g = nd.gaussian_filter(g, 1.5)                   # terrain: soft, like carved foam
h = d - g
water = nd.binary_opening((d < 0.9) & (h < 0.6), iterations=2)
water = nd.binary_closing(water, iterations=2)
# trees: tall but rough (big local curvature); roofs are smooth planes
md = nd.median_filter(d, 3)
lap = np.abs(nd.laplace(d))   # raw returns: forest ~4.7, roofs ~0.9
tall = h > 2.2
inner = nd.binary_erosion(tall, iterations=2)            # ignore building edges (big steps, not trees)
rough = nd.uniform_filter(np.where(inner, lap, 0), 7) / np.maximum(nd.uniform_filter(inner.astype('float32'), 7), 1e-3)
seed = inner & (rough > TREE_T)
tree = nd.binary_dilation(seed, iterations=2) & tall
bld = tall & ~tree
bld = nd.binary_opening(bld, iterations=1)
lab, n = nd.label(bld); sz = nd.sum(bld, lab, range(1, n + 1))
bld = np.isin(lab, 1 + np.nonzero(sz >= 25)[0])
bld = nd.binary_closing(bld, iterations=1) & tall
tree = tree & ~bld
bld = bld | (tall & ~tree & nd.binary_dilation(bld, iterations=2))   # building rims stay building
roof = nd.median_filter(d, 5)
# massing-model look: split roofs where the height steps by > 0.8 m, give each piece one flat height
lbl = np.where(bld, np.arange(bld.size).reshape(bld.shape), -1).astype('int64'); BIG = bld.size + 1
cR = bld[:, 1:] & bld[:, :-1] & (np.abs(roof[:, 1:] - roof[:, :-1]) < 1.3)
cD = bld[1:, :] & bld[:-1, :] & (np.abs(roof[1:, :] - roof[:-1, :]) < 1.3)
L = np.where(bld, lbl, BIG)
for it in range(2000):
    L0 = L.copy()
    m = np.minimum(L[:, 1:], L[:, :-1]); L[:, 1:] = np.where(cR, m, L[:, 1:]); L[:, :-1] = np.where(cR, np.minimum(m, L[:, :-1]), L[:, :-1])
    m = np.minimum(L[1:, :], L[:-1, :]); L[1:, :] = np.where(cD, m, L[1:, :]); L[:-1, :] = np.where(cD, np.minimum(m, L[:-1, :]), L[:-1, :])
    flat = L.reshape(-1); ok = flat < BIG; flat[ok] = flat[flat[ok]]      # pointer jumping
    if np.array_equal(L, L0): break
u, inv = np.unique(L[bld], return_inverse=True)
order = np.argsort(inv); srt = roof[bld][order]; cnt = np.bincount(inv); st = np.concatenate([[0], np.cumsum(cnt)[:-1]])
hp = np.array([np.percentile(srt[a:a + c], 70) for a, c in zip(st, cnt)])
roof = roof.copy(); roof[bld] = hp[inv]
small = bld & (cnt[np.searchsorted(u, L)].reshape(L.shape) < 40) if False else None
pc = np.zeros(bld.shape, 'int64'); pc[bld] = cnt[inv]
small = bld & (pc < 40)                                  # crumbs: take the height of the big piece next to them
big_h = np.where(bld & ~small, roof, np.nan)
for _ in range(6):
    fill = nd.generic_filter(np.nan_to_num(big_h, nan=-1e3), np.max, size=3) if False else nd.maximum_filter(np.nan_to_num(big_h, nan=-1e3), 3)
    big_h = np.where(np.isnan(big_h) & small & (fill > -1e2), fill, big_h)
roof = np.where(small & ~np.isnan(big_h), big_h, roof)
print('crumb px', int(small.sum()), 'pieces >= 40 px', int((cnt >= 40).sum()))
print('roof pieces', len(u), 'iterations', it)
F = np.where(bld, roof, g)
F = np.where(water & ~bld, -1.0, F)
# hotel parcel (Matrikkelen teig 165/49, C. Sundts gate 18) - extruded separately in warm wood
P = np.array(json.load(open(f'{S}/teig.json'))['features'][0]['geometry']['coordinates'][0])
px = P[:, 0] - 296000 - C0; py = 6702300 - P[:, 1] - R0
Y, X = np.mgrid[0:F.shape[0], 0:F.shape[1]] + 0.5
M = np.zeros(F.shape, bool)
for i in range(len(px) - 1):
    x1, y1, x2, y2 = px[i], py[i], px[i + 1], py[i + 1]
    M ^= ((y1 > Y) != (y2 > Y)) & (X < (x2 - x1) * (Y - y1) / (y2 - y1 + 1e-12) + x1)
hgr = float(np.median(g[M])); hroof = float(np.percentile(d[M], 60))
F = np.where(nd.binary_dilation(M, iterations=1), g, F)   # cut the hotel out of the city mesh
# roads (NVDB Vegnett, CC BY 4.0): asphalt for carriageways, light paving for pavements / footpaths
RD = np.load(f'{S}/roads.npz'); road = np.zeros(F.shape, bool); foot = np.zeros(F.shape, bool)
for key in RD.files:
    P_ = RD[key]
    for i in range(len(P_) - 1):
        (c1, r1, w, ft), (c2, r2) = P_[i], P_[i + 1][:2]
        L_ = max(1, int(np.hypot(c2 - c1, r2 - r1) * 2)); t = np.linspace(0, 1, L_ + 1)
        cc = c1 + (c2 - c1) * t; rr = r1 + (r2 - r1) * t; rad = w / 2
        for dr in np.arange(-np.ceil(rad), np.ceil(rad) + 1):
            for dc in np.arange(-np.ceil(rad), np.ceil(rad) + 1):
                if dr * dr + dc * dc > rad * rad: continue
                ri = np.round(rr + dr).astype(int); ci = np.round(cc + dc).astype(int)
                ok = (ri >= 0) & (ri < F.shape[0]) & (ci >= 0) & (ci < F.shape[1])
                (foot if ft else road)[ri[ok], ci[ok]] = True
foot &= ~road
open_ = ~bld & ~water
quay = open_ & nd.binary_dilation(water, iterations=14) & (g < 4.0)      # harbour quays stay paved, not grass
# tree crowns: local maxima of the canopy, thinned; crowns kept clear of buildings (no balls sunk into walls)
can = np.where(tree, d, -99)
pk = (can == nd.maximum_filter(can, 5)) & tree
ty, tx = np.nonzero(pk); keep = np.random.default_rng(1).random(len(ty)) < 0.85
ty, tx = ty[keep], tx[keep]
dist_b = nd.distance_transform_edt(~bld)
rad = np.clip(h[ty, tx] * 0.28, 1.6, 4.5); room = dist_b[ty, tx] - 0.8
rad = np.minimum(rad, room); ok = rad >= 1.3
ty, tx, rad = ty[ok], tx[ok], rad[ok]
T = np.stack([tx + 0.5, ty + 0.5, g[ty, tx], h[ty, tx], rad], 1).astype('float32')
# classes: 0 grass, 1 building, 2 water, 3 road, 4 paving (pavements, paths, quays)
cls = np.zeros(F.shape, 'uint8')
near = nd.binary_dilation(road | foot, iterations=5) | (nd.distance_transform_edt(~bld) < 2.5) & ~nd.binary_opening(open_, iterations=4)
cls[open_ & (quay | foot | near)] = 4; cls[open_ & road] = 3; cls[bld] = 1; cls[water & ~bld] = 2
cls[M] = 4
print('road %', round((cls == 3).mean() * 100, 1), 'paving %', round((cls == 4).mean() * 100, 1), 'grass %', round((cls == 0).mean() * 100, 1), 'trees kept', len(T))
np.savez_compressed(f'{S}/raw.npz', roof=np.where(bld, roof, 0).astype('float32'), bld=bld, water=water, g=g.astype('float32'), trees=T)
np.savez_compressed(OUT, F=(F * 10).round().astype('int16'), cls=cls, trees=T,
                    hotel=np.stack([px, py], 1).astype('float32'), hotel_z=np.array([hgr, hroof], 'float32'))
print('grid', F.shape, 'buildings %', round(bld.mean() * 100, 1), 'water %', round(water.mean() * 100, 1),
      'trees', len(T), 'hotel ground', round(hgr, 1), 'roof', round(hroof, 1), 'hotel centre', px.mean(), py.mean())
# preview: classes
v = np.clip((F - 0) / 40 * 160 + 60, 0, 230).astype('uint8'); rgb = np.stack([v, v, v], -1)
rgb[cls == 2] = [70, 85, 100]; rgb[cls == 0] = [110, 140, 90]; rgb[cls == 3] = [50, 50, 55]; rgb[cls == 4] = [170, 165, 155]; rgb[M] = [230, 140, 60]
rgb = rgb[::2, ::2]
open(OUT.replace('.npz', '_prev.ppm'), 'wb').write(b'P6 %d %d 255\n' % (rgb.shape[1], rgb.shape[0]) + rgb.tobytes())
