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
_umb = [o for o in bpy.data.objects if o.get('only') == 'd44' and o.type == 'MESH' and o.name.startswith('Cone')]
_umb.sort(key=lambda o: (o.location / SC - _Q).dot(_dR))                  # along the street, so neighbours never share a colour
_nu = 0
for o in _umb:
    o.data.materials.clear(); o.data.materials.append(_UM[(0, 1, 2, 1, 0, 2)[_nu % 6]]); _nu += 1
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
_nroof = 0                                                                # roofs (v4c, user: "fix the roof"): a working flat roof
_tt = np.array([_dR.x, _dR.y]); _nn = np.array([_nR.x, _nR.y]); _placed = []
def _roofz(p):
    z = zat(p[0], p[1]); return z if z - _Q.z > 4.0 else None
for gu in np.arange(-30.0, 46.0, 2.0):
    for gv in np.arange(2.0, 40.0, 2.0):
        p = np.array([_Q.x, _Q.y]) + _tt * (gu + _R.uniform(-0.7, 0.7)) + _nn * (gv + _R.uniform(-0.7, 0.7))
        z = _roofz(p)
        if z is None: continue
        if any(_roofz(p + d_) is None or abs(_roofz(p + d_) - z) > 0.3 for d_ in (_tt * 3, -_tt * 3, _nn * 3, -_nn * 3)): continue   # keep off the edges
        if any(np.linalg.norm(p - q) < 4.5 for q in _placed): continue
        if _R.random() > 0.55: continue
        _placed.append(p); kind = _R.random(); _nroof += 1
        if kind < 0.14:                                                     # stair house with its door and a flat cap
            fbox(p, _tt, _nn, 0, 0, z, 3.2, 2.6, 2.6, ROOFP); fbox(p, _tt, _nn, 0, 1.33, z, 0.95, 0.08, 2.1, DOOR)
            fbox(p, _tt, _nn, 0, 0, z + 2.6, 3.5, 2.9, 0.15, TRIM)
        elif kind < 0.40:                                                   # row of air-con units, dark fan grilles on top
            for j in range(_R.randint(2, 4)):
                fbox(p, _tt, _nn, j * 1.25, 0, z, 1.05, 0.85, 0.85, ROOFP); fbox(p, _tt, _nn, j * 1.25, 0, z + 0.85, 0.7, 0.55, 0.03, GLASS)
        elif kind < 0.62:                                                   # skylight: glass box on a kerb
            fbox(p, _tt, _nn, 0, 0, z, 2.6, 1.6, 0.25, TRIM); fbox(p, _tt, _nn, 0, 0, z + 0.25, 2.3, 1.3, 0.12, GLASS)
        elif kind < 0.78:                                                   # pair of chimneys with caps
            for j in (-0.5, 0.5):
                fbox(p, _tt, _nn, j, 0, z, 0.6, 0.6, 1.5, ROOFP); fbox(p, _tt, _nn, j, 0, z + 1.5, 0.75, 0.75, 0.1, TRIM)
        elif kind < 0.90:                                                   # roof hatch + vent pipes
            fbox(p, _tt, _nn, 0, 0, z, 1.0, 1.0, 0.35, ROOFP)
            for j in range(3): fbox(p, _tt, _nn, 1.0 + j * 0.5, 0.4, z, 0.18, 0.18, 0.7, TRIM)
        else:                                                               # water tank on legs
            fbox(p, _tt, _nn, 0, 0, z + 0.5, 1.8, 1.8, 1.4, ROOFP)
            for a_, b_ in ((-0.75, -0.75), (0.75, -0.75), (-0.75, 0.75), (0.75, 0.75)): fbox(p, _tt, _nn, a_, b_, z, 0.12, 0.12, 0.5, TRIM)
for gu in np.arange(-30.0, 46.0, 1.6):                                     # roofing-membrane seams across the flat roofs
    for gv in np.arange(1.0, 40.0, 4.0):
        p = np.array([_Q.x, _Q.y]) + _tt * gu + _nn * gv; z = _roofz(p)
        if z is None or any(np.linalg.norm(p - q) < 2.6 for q in _placed): continue
        if _roofz(p + _nn * 2.2) is None or _roofz(p - _nn * 2.2) is None: continue
        fbox(p, _tt, _nn, 0, 0, z, 0.05, 4.0, 0.03, TRIM)
if FV:
    M_LITW = bpy.data.materials.new('d44_lit_window'); M_LITW.use_nodes = True; _lb = M_LITW.node_tree.nodes['Principled BSDF']
    _lb.inputs['Base Color'].default_value = lin(0xf2c58a); _lb.inputs['Emission Color'].default_value = lin(0xffb866); _lb.inputs['Emission Strength'].default_value = 2.2
    M_DOORW = mat('d44_door', 0x4a3a2e, 0.6)
    _fm = bpy.data.meshes.new('d44_facades'); _fm.from_pydata((np.concatenate(FV) * SC).tolist(), [], FF)
    for m_ in (M_BLD, M_WIN, M_LITW, M_DOORW, M_ROOF): _fm.materials.append(m_)
    _fm.polygons.foreach_set('material_index', np.array(FM, 'int32')); _fm.update(); _fm.validate()
    _fo = bpy.data.objects.new('d44_facades', _fm); sc.collection.objects.link(_fo); _fo['only'] = 'd44'
log('d44 facades: walls', nwall, 'roof objects', _nroof)

# ---- 3b) traffic (user 2026-12-26: "add traffic on the road, cars taxi and bus"): white model vehicles like the people,
#          dark glass, warm headlamps, red tail lamps; parked cars at the kerb, a taxi and cars in the lanes, a bus ----
FV, FF, FM = [], [], []; _nv[0] = 0
BODY, VGL, TYRE, HEAD, TAIL, SIGN = 0, 1, 2, 3, 4, 5
def _veh(u, v, hd, kind):
    p3 = _at(u, v); o = np.array(p3[:2]); z = p3[2]
    t = np.array([_dR.x, _dR.y]) * hd; n = np.array([-t[1], t[0]])
    if kind == 'bus':
        Lb, Wb = 11.0, 2.5
        for s_ in (-3.6, 3.4):
            for d_ in (-1.1, 1.1): fbox(o, t, n, s_, d_, z, 1.0, 0.3, 1.0, TYRE)
        fbox(o, t, n, 0, 0, z + 0.35, Lb, Wb, 1.25, BODY); fbox(o, t, n, 0, 0, z + 1.6, Lb - 0.2, Wb - 0.06, 1.0, VGL)
        fbox(o, t, n, 0, 0, z + 2.6, Lb, Wb, 0.45, BODY); fbox(o, t, n, Lb / 2 - 0.02, 0, z + 2.65, 0.1, 1.8, 0.3, SIGN)
        for d_ in (-0.9, 0.9): fbox(o, t, n, Lb / 2, d_, z + 0.6, 0.1, 0.3, 0.2, HEAD); fbox(o, t, n, -Lb / 2, d_, z + 0.7, 0.1, 0.25, 0.3, TAIL)
        return
    Lc, Wc = (4.4, 1.72)
    for s_ in (-1.35, 1.35):
        for d_ in (-0.78, 0.78): fbox(o, t, n, s_, d_, z, 0.64, 0.22, 0.64, TYRE)
    fbox(o, t, n, 0, 0, z + 0.28, Lc, Wc, 0.62, BODY)                                   # lower body
    fbox(o, t, n, -0.25, 0, z + 0.9, 2.2, Wc - 0.16, 0.5, VGL)                          # glasshouse
    fbox(o, t, n, -0.25, 0, z + 1.38, 2.3, Wc - 0.12, 0.09, BODY)                       # roof
    for d_ in (-0.62, 0.62): fbox(o, t, n, Lc / 2, d_, z + 0.6, 0.08, 0.28, 0.16, HEAD); fbox(o, t, n, -Lc / 2, d_, z + 0.62, 0.08, 0.24, 0.14, TAIL)
    if kind == 'taxi': fbox(o, t, n, -0.25, 0, z + 1.47, 0.55, 0.28, 0.2, SIGN)
for u, v, hd, kind in ((-5.0, -1.7, 1, 'car'), (8.5, -1.7, 1, 'car'), (14.5, -1.7, 1, 'car'),        # parked at the kerb
                       (4.0, -4.0, 1, 'taxi'), (-12.0, -4.0, 1, 'car'), (23.0, -4.0, 1, 'car'),        # near lane
                       (11.0, -8.4, -1, 'bus'), (-1.0, -8.4, -1, 'car'), (26.0, -8.4, -1, 'taxi')):     # far lane
    _veh(u, v, hd, kind)
def _emit(name, base, emit, strength):
    m_ = bpy.data.materials.new(name); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']
    b_.inputs['Base Color'].default_value = lin(base); b_.inputs['Emission Color'].default_value = lin(emit); b_.inputs['Emission Strength'].default_value = strength
    return m_
_vm = bpy.data.meshes.new('d44_traffic'); _vm.from_pydata((np.concatenate(FV) * SC).tolist(), [], FF)
for m_ in (M_CRAY, M_WIN, mat('tyre', 0x1c1c1e, 0.8), _emit('headlamp', 0xfff1d6, 0xffe2b0, 6.0), _emit('taillamp', 0x9a1c1c, 0xff2a1a, 4.0), _emit('taxi_sign', 0xf2c040, 0xffc84a, 5.0)):
    _vm.materials.append(m_)
_vm.polygons.foreach_set('material_index', np.array(FM, 'int32')); _vm.update(); _vm.validate()
_vo = bpy.data.objects.new('d44_traffic', _vm); sc.collection.objects.link(_vo); _vo['only'] = 'd44'
log('d44 traffic', len(FV) // 1, 'boxes')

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
