# Shot 44 v4 (user 2026-12-25): "add more people", umbrellas black / yellow / orange (each person their own),
# the white blocks need "some anatomy of a building", the road should read as a road, lose the cut-off tree.
# exec'd inside the d43/d44 block of stills_BERGEN.py (uses _Q, _dR, _nR, _at, _hd, walker, zat, _RT, _iq, _cum).
import random as _r4
_R = _r4.Random(44)

# ---- 1) busier pavement: extra walkers on a jittered grid, kept apart from each other and from her ----
_taken = [(3.0, 0.2), (1.2, -0.3), (4.6, 1.2), (5.4, -0.1), (7.5, 0.6), (2.2, 1.9), (9.0, 0.3), (10.5, 1.0), (-1.5, 1.5), (12.0, 0.5), (6.4, 2.4)]
_names = ['pa_m1', 'pa_m2', 'pa_m3', 'pa_f1', 'pa_f2', 'pa_f3']
_poses = ['umbrella'] * 6 + ['walk'] * 3 + ['pockets'] * 2 + ['briefcase', 'bag']
_extra = 0
for _ in range(400):
    if _extra >= 26: break
    u, v = _R.uniform(-9.0, 21.0), _R.uniform(-0.45, 2.45)
    if min(math.hypot(u - a, v - b) for a, b in _taken) < (1.25 if math.hypot(u - 3.0, v - 0.2) < 2.0 else 0.95): continue
    _p = _at(u, v)
    if abs(_p[2] - _Q.z) > 0.6: continue                                   # off the pavement (a roof or the road below the kerb)
    _taken.append((u, v)); _extra += 1
    walker(_R.choice(_names), 0, 0, 1, _R.choice((-1, 1)), at=_at(u, v), face=_hd(_R.choice((1, 1, -1))), only='d44',
           pose=_R.choice(_poses), scl=_R.uniform(0.93, 1.06), sz=_R.uniform(0.7, 1.0))
log('d44 extra walkers', _extra)

# ---- 2) umbrellas: black, mustard yellow, orange - a different one over each head ----
def _umat(name, hexv, rough):
    m_ = bpy.data.materials.new(name); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']
    b_.inputs['Base Color'].default_value = lin(hexv); b_.inputs['Roughness'].default_value = rough
    try: b_.inputs['Sheen Weight'].default_value = 0.3
    except Exception: pass
    return m_
_UM = [_umat('umb_black', 0x141414, 0.35), _umat('umb_yellow', 0xe2b21c, 0.45), _umat('umb_orange', 0xe0621a, 0.45)]
_nu = 0
for o in [o for o in bpy.data.objects if o.get('only') == 'd44' and o.type == 'MESH' and o.name.startswith('Cone')]:
    o.data.materials.clear(); o.data.materials.append(_UM[_nu % 3]); _nu += 1
log('d44 umbrellas', _nu)

# ---- 3) building anatomy on every traced block near the shot: shopfronts, doors, fascia, windows with sills and
#         lintels, floor bands, cornice, roof parapet, rooftop plant / stair houses ----
_Vm = D['V']; _cen = _Vm[Fc].mean(1)
_sel = np.isin(Mi, (1, 6, 7)) & (np.hypot(_cen[:, 0] - _Q.x, _cen[:, 1] - _Q.y) < 80.0)
_tri = _Vm[Fc[_sel]].astype('float64')
_nrm = np.cross(_tri[:, 1] - _tri[:, 0], _tri[:, 2] - _tri[:, 0]); _nrm /= np.linalg.norm(_nrm, axis=1)[:, None] + 1e-12
FV, FF, FM = [], [], []; _nv = [0]
def fbox(o, t, n, s, d, z, w, dep, hh, m):
    c = _cube * np.array([w, dep, hh], 'float32')
    P = o[None, :] + (s + c[:, 0:1]) * t[None] + (d + c[:, 1:2]) * n[None]
    FV.append(np.column_stack([P, z + c[:, 2]]))
    for f in _cf: FF.append([_nv[0] + i for i in f]); FM.append(m)
    _nv[0] += 8
TRIM, GLASS, LIT, DOOR, ROOFP = 0, 1, 2, 3, 4
nwall = 0
for tri, nn in zip(_tri, _nrm):
    if abs(nn[2]) > 0.15: continue
    zs = np.argsort(tri[:, 2]); lo0, lo1, hi = tri[zs[0]], tri[zs[1]], tri[zs[2]]
    if lo1[2] - lo0[2] > 0.25 or hi[2] - lo1[2] < 3.0: continue          # one triangle per wall quad: the one with the bottom edge
    A, B = lo0[:2], lo1[:2]; L = float(np.linalg.norm(B - A))
    if L < 2.6: continue
    t = (B - A) / L; n = np.array([nn[0], nn[1]]); n /= np.linalg.norm(n)
    zb, top = float(min(lo0[2], lo1[2])), float(hi[2]); H = top - zb
    mid = (A + B) / 2
    if zat(*(mid + n * 0.8)) > top - 1.0: n = -n                          # normal pointed into the block: flip it
    if zat(*(mid + n * 0.8)) > top - 1.0: continue                        # party wall between two blocks
    nwall += 1
    ncol = max(1, int(L // 2.7)); st = L / ncol
    gh = 3.6 if H > 6 else 0.0                                            # ground floor storey (shops)
    if gh:
        for ci in range(ncol):
            sx = st * (ci + 0.5)
            if ci % 3 == 1 or ncol == 1: fbox(A, t, n, sx, 0.05, zb, min(1.1, st * 0.6), 0.12, 2.4, DOOR)
            else: fbox(A, t, n, sx, 0.05, zb + 0.45, st * 0.82, 0.1, 2.3, LIT if _R.random() < 0.45 else GLASS)
        fbox(A, t, n, L / 2, 0.14, zb + gh - 0.55, L, 0.28, 0.42, TRIM)     # shop fascia
    nfl = max(0, int((H - gh - 1.0) // 3.0))
    ww = min(1.15, st * 0.5)
    for f in range(nfl):
        zf = zb + gh + 3.0 * f
        if f: fbox(A, t, n, L / 2, 0.05, zf - 0.05, L, 0.1, 0.14, TRIM)    # floor band
        for ci in range(ncol):
            sx = st * (ci + 0.5)
            fbox(A, t, n, sx, 0.04, zf + 0.85, ww, 0.1, 1.55, LIT if _R.random() < 0.22 else GLASS)
            fbox(A, t, n, sx, 0.1, zf + 0.75, ww + 0.2, 0.22, 0.09, TRIM)    # sill
            fbox(A, t, n, sx, 0.07, zf + 2.42, ww + 0.16, 0.16, 0.14, TRIM)  # lintel
    fbox(A, t, n, L / 2, 0.22, top - 0.5, L + 0.4, 0.45, 0.45, TRIM)       # cornice
    fbox(A, t, n, L / 2, -0.12, top, L, 0.24, 0.65, ROOFP)                 # parapet on the roof edge
_nroof = 0
for tri, nn in zip(_tri, _nrm):                                           # roofs: a few plant boxes and stair houses
    if nn[2] < 0.95: continue
    a2 = 0.5 * np.linalg.norm(np.cross(tri[1] - tri[0], tri[2] - tri[0]))
    if a2 < 35 or _R.random() > 0.35: continue
    c = tri.mean(0); ang = _R.uniform(0, math.pi); t = np.array([math.cos(ang), math.sin(ang)]); n = np.array([-t[1], t[0]])
    if _R.random() < 0.4: fbox(c[:2], t, n, 0, 0, c[2], 3.0, 2.4, 2.6, ROOFP)                        # stair house
    else: fbox(c[:2], t, n, 0, 0, c[2], _R.uniform(1.0, 2.2), _R.uniform(0.8, 1.6), _R.uniform(0.7, 1.3), ROOFP)   # vent / plant
    _nroof += 1
if FV:
    M_LITW = bpy.data.materials.new('d44_lit_window'); M_LITW.use_nodes = True; _lb = M_LITW.node_tree.nodes['Principled BSDF']
    _lb.inputs['Base Color'].default_value = lin(0xf2c58a); _lb.inputs['Emission Color'].default_value = lin(0xffb866); _lb.inputs['Emission Strength'].default_value = 2.2
    M_DOORW = mat('d44_door', 0x4a3a2e, 0.6)
    _fm = bpy.data.meshes.new('d44_facades'); _fm.from_pydata((np.concatenate(FV) * SC).tolist(), [], FF)
    for m_ in (M_BLD, M_WIN, M_LITW, M_DOORW, M_ROOF): _fm.materials.append(m_)
    _fm.polygons.foreach_set('material_index', np.array(FM, 'int32')); _fm.update(); _fm.validate()
    _fo = bpy.data.objects.new('d44_facades', _fm); sc.collection.objects.link(_fo); _fo['only'] = 'd44'
log('d44 facades: walls', nwall, 'roof objects', _nroof)

# ---- 4) road markings along the real road centre line (dashes), a zebra crossing ahead of the crowd ----
M_PAINT = mat('road_paint', 0xe8e6df, 0.55)
_pb4 = bmesh.new()
def _flat(cx, cy, tx, ty, ln, wd):
    z = zat(cx, cy) + 0.03; nx, ny = -ty, tx
    vs = [_pb4.verts.new(((cx + tx * a * ln / 2 + nx * b * wd / 2) * SC, (cy + ty * a * ln / 2 + ny * b * wd / 2) * SC, z * SC)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    _pb4.faces.new(vs)
_s0 = _cum[_iq]
_sd = _s0 - 60.0
while _sd < _s0 + 80.0:
    i_ = max(1, min(len(_RT) - 1, next((j for j in range(len(_cum)) if _cum[j] >= _sd), len(_RT) - 1)))
    a_, b_ = Vector((*_RT[i_ - 1], 0)), Vector((*_RT[i_], 0)); dd = (b_ - a_); seg = dd.length
    if seg > 1e-6:
        dd /= seg; p = a_ + dd * max(0.0, min(seg, _sd - _cum[i_ - 1])); _flat(p.x, p.y, dd.x, dd.y, 3.0, 0.15)
    _sd += 9.0
_zc = _Q + _dR * 19.0 - _nR * 6.0                                          # crossing, ~19 m ahead along the street
for k_ in range(-4, 5):
    p = _zc + _nR * (k_ * 1.0); _flat(p.x, p.y, _dR.x, _dR.y, 3.0, 0.5)
_pm = bpy.data.meshes.new('d44_paint'); _pb4.to_mesh(_pm); _pb4.free(); _pm.materials.append(M_PAINT)
_po = bpy.data.objects.new('d44_paint', _pm); sc.collection.objects.link(_po); _po['only'] = 'd44'

# ---- 5) at render time: road lighter and less mirror-like (it read as a black slab), no tree clumps in this frame ----
def _pre_d44():
    b_ = M_ROAD.node_tree.nodes['Principled BSDF']; b_.inputs['Base Color'].default_value = lin(0x6a6e74)
    for nd in M_ROAD.node_tree.nodes:
        if nd.type == 'MAP_RANGE': nd.inputs['To Min'].default_value = 0.45; nd.inputs['To Max'].default_value = 0.8
    for nm in ('model_tree_crowns', 'model_tree_trunks'):
        o = bpy.data.objects.get(nm)
        if o: o.hide_render = True
PRE_RENDER = globals().setdefault('PRE_RENDER', {}); PRE_RENDER['d44'] = _pre_d44
