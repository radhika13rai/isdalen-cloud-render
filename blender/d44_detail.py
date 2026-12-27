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

# ---- 3b) traffic (user 2026-12-26): real period vehicles from Sketchfab (CC BY, scene/vehicles/CREDITS.txt) in the
#          white-model look - VW Beetle 1963, Opel Rekord Caravan 1967, Peugeot 404, Mercedes W110 taxis, Leyland
#          National bus; dark glass, warm headlamps, red tail lamps, a lit roof sign on the taxis
#          (v4g: taxis are Peugeot 404s - the low-poly Mercedes looked blotchy textured and boxy plain) ----
import sys as _sys
if HERE not in _sys.path: _sys.path.insert(0, HERE)
import vehicles as _vh
_VDIR = os.path.join(HERE, '..', 'scene', 'vehicles', 'raw')
def _emit(name, base, emit, strength):
    m_ = bpy.data.materials.new(name); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']
    b_.inputs['Base Color'].default_value = lin(base); b_.inputs['Emission Color'].default_value = lin(emit); b_.inputs['Emission Strength'].default_value = strength
    return m_
M_TYRE = mat('tyre', 0x1c1c1e, 0.8)
M_LAMPS = [_emit('headlamp', 0xfff1d6, 0xffe2b0, 6.0), _emit('taillamp', 0x9a1c1c, 0xff2a1a, 4.0), _emit('taxi_sign', 0xf2c040, 0xffc84a, 5.0)]
def _rframe(u):
    """v4i: the road bends - point and tangent on the real route centre line at station u (m along the street from _Q)"""
    sd = _cum[_iq] + u
    i_ = max(1, min(len(_RT) - 1, next((j for j in range(len(_cum)) if _cum[j] >= sd), len(_RT) - 1)))
    a_, b_ = Vector((*_RT[i_ - 1], 0)), Vector((*_RT[i_], 0)); T_ = (b_ - a_); L_ = T_.length; T_ /= max(L_, 1e-9)
    # smooth the tangent over neighbouring segments so lanes do not kink at polyline joints
    j0, j1 = max(0, i_ - 3), min(len(_RT) - 1, i_ + 2); Ts = (Vector((*_RT[j1], 0)) - Vector((*_RT[j0], 0))).normalized()
    P_ = a_ + T_ * max(0.0, min(L_, sd - _cum[i_ - 1])); return P_, Ts, Vector((-Ts.y, Ts.x, 0))
def _road_at(u, v):
    P_, T_, N_ = _rframe(u); p_ = P_ + N_ * (6.0 + v); return p_, T_
def _veh(u, v, hd, key, taxi=False):
    objs, dims = _vh.load_vehicle(_VDIR, key, M_CRAY, M_WIN, M_TYRE, log=log)
    p_, T_ = _road_at(u, v); p3 = (p_.x, p_.y, zat(p_.x, p_.y)); ang = math.atan2(T_.y * hd, T_.x * hd)
    Mw = Matrix.Scale(SC, 4) @ Matrix.Translation(Vector((p3[0], p3[1], p3[2] + 0.02))) @ Matrix.Rotation(ang, 4, 'Z')
    L, W, H = dims; bms = {0: bmesh.new(), 1: bmesh.new(), 2: bmesh.new()}   # v4j: one mesh per lamp kind (indices got mixed up)
    def lamp(x, y, z, sx, sy, sz, k, round_=True):
        bm = bms[k]
        if not round_:
            r = bmesh.ops.create_cube(bm, size=1.0)['verts']
            for vv in r: vv.co = Vector((x + vv.co.x * sx, y + vv.co.y * sy, z + vv.co.z * sz))
            return
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.5, radius2=0.5, depth=1.0)['verts']   # round lamp (user)
        Ry = Matrix.Rotation(math.pi / 2, 3, 'Y'); d_ = min(sy, sz)
        for vv in r: c_ = Ry @ vv.co; vv.co = Vector((x + c_.x * sx, y + c_.y * d_, z + c_.z * d_))
    # lamp spots per model, set into the body (v4h: the Beetle's sat out in front of its rounded nose):
    # (head inset from nose, head half-spacing, head z, tail inset from back, tail half-spacing, tail z, lamp size)
    hx, hy, hz, tx, ty, tz, ls = {'beetle': (0.45, 0.52, 0.80, 0.30, 0.58, 0.78, 0.13), 'peugeot': (0.10, 0.62, 0.70, 0.08, 0.72, 0.76, 0.14),
                                  'opel': (0.08, 0.60, 0.66, 0.08, 0.70, 0.80, 0.14), 'bus': (0.06, 1.0, 0.55, 0.06, 1.1, 0.75, 0.22),
                                  'fintail': (0.08, 0.62, 0.66, 0.08, 0.70, 0.72, 0.14)}[key]
    for sgn in (-1, 1):
        lamp(L / 2 - hx, sgn * hy, hz, 0.14, ls * 1.3, ls, 0)                 # headlamps
        lamp(-L / 2 + tx, sgn * ty, tz, 0.14, ls, ls * 0.8, 1)                # tail lamps
    if taxi: lamp(-0.25, 0, H + 0.08, 0.55, 0.28, 0.18, 2, round_=False)
    for k_, bm in bms.items():
        if not bm.verts: bm.free(); continue
        me_ = bpy.data.meshes.new(f'lamps{k_}_' + key); bm.to_mesh(me_); bm.free(); me_.materials.append(M_LAMPS[k_])
        lo = bpy.data.objects.new(f'lamps{k_}_' + key, me_); sc.collection.objects.link(lo); objs = objs + [lo]
    for o in objs: o.matrix_world = Mw; o['only'] = 'd44'
for u, v, hd, key, tx in ((-5.0, -1.7, 1, 'beetle', False), (8.5, -1.7, 1, 'opel', False), (14.5, -1.7, 1, 'peugeot', False),   # parked at the kerb
                          (4.0, -4.0, 1, 'peugeot', True), (-1.5, -4.0, 1, 'beetle', False), (23.0, -4.0, 1, 'opel', False),  # near lane: a Beetle behind the taxi (v4g)
                          (11.0, -8.4, -1, 'bus', False), (3.0, -8.4, -1, 'beetle', False), (-4.0, -8.4, -1, 'opel', False), (26.0, -8.4, -1, 'peugeot', True)):  # far lane
    _veh(u, v, hd, key, tx)
log('d44 traffic placed')

# ---- 4) road markings along the real road centre line (dashes), a zebra crossing ahead of the crowd ----
#      v4i (user): paint lies flush on the asphalt (each corner on the road, no shadow), the crossing runs square across
#      the road where it actually is (the street bends), and no centre dash runs through it
M_PAINT = mat('road_paint', 0xe8e6df, 0.55)
_pb4 = bmesh.new()
def _flat(c, t, ln, wd, cell=0.25):
    """v4k: paint as a fine grid draped on the road point by point - a 4-corner plate let the road's own triangles
    poke through and hide parts of each stripe (the crossing looked C-shaped)"""
    n_ = Vector((-t.y, t.x, 0)); nl = max(1, int(math.ceil(ln / cell))); nw = max(1, int(math.ceil(wd / cell)))
    G = []
    for i in range(nl + 1):
        row = []
        for j in range(nw + 1):
            q = c + t * (-ln / 2 + ln * i / nl) + n_ * (-wd / 2 + wd * j / nw)
            row.append(_pb4.verts.new((q.x * SC, q.y * SC, (zat(q.x, q.y) + 0.02) * SC)))
        G.append(row)
    for i in range(nl):
        for j in range(nw): _pb4.faces.new((G[i][j], G[i + 1][j], G[i + 1][j + 1], G[i][j + 1]))
_UX = 19.0                                                                  # crossing station
for k_ in range(-7, 10):                                                    # a 3 m dash every 9 m, 63 m back to 81 m ahead
    u_ = k_ * 9.0
    if abs(u_ - _UX) < 4.5: continue
    P_, T_, N_ = _rframe(u_); _flat(P_, T_, 3.0, 0.15)
P_, T_, N_ = _rframe(_UX)
for k_ in range(-5, 6):
    _flat(P_ + N_ * (k_ * 1.0), T_, 3.0, 0.5)
_pm = bpy.data.meshes.new('d44_paint'); _pb4.to_mesh(_pm); _pb4.free(); _pm.materials.append(M_PAINT)
_po = bpy.data.objects.new('d44_paint', _pm); sc.collection.objects.link(_po); _po['only'] = 'd44'; _po.visible_shadow = False

# ---- 5) at render time: road lighter and less mirror-like (it read as a black slab), no tree clumps in this frame ----
def _pre_d44():
    b_ = M_ROAD.node_tree.nodes['Principled BSDF']; b_.inputs['Base Color'].default_value = lin(0x6a6e74)
    for nd in M_ROAD.node_tree.nodes:
        if nd.type == 'MAP_RANGE': nd.inputs['To Min'].default_value = 0.45; nd.inputs['To Max'].default_value = 0.8
    for o in bpy.data.objects:                                              # v4i: lamp posts are not modelled, so their lights cast no shadows
        if o.type == 'LIGHT' and o.name.startswith('d44_lamp'): o.data.use_shadow = False
    for nm in ('model_tree_crowns', 'model_tree_trunks'):
        o = bpy.data.objects.get(nm)
        if o: o.hide_render = True

# ---- debug view (2026-12-27): straight down over the crossing, d44 objects shown, stripe centres logged ----
_Pz, _Tz, _Nz = _rframe(_UX)
_ztop = camera('d44top', _mm(Vector((_Pz.x, _Pz.y, zat(_Pz.x, _Pz.y) + 45.0))), _mm(Vector((_Pz.x + 0.001, _Pz.y, zat(_Pz.x, _Pz.y)))), 35, 320.0)
def _pre_d44top():
    _pre_d44()
    for o in bpy.data.objects:
        if o.get('only') == 'd44': o.hide_render = False
def _log_stripes():
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    for k_ in range(-5, 6):
        c_ = _Pz + _Nz * k_; z_ = zat(c_.x, c_.y); w_ = Vector((c_.x * SC, c_.y * SC, z_ * SC))
        v_ = world_to_camera_view(sc, cams['d44'], w_); log('stripe', k_, 'xy', round(c_.x, 2), round(c_.y, 2), 'z', round(z_, 3), 'img', round(v_.x * 1920), round((1 - v_.y) * 1080))
_old44 = _pre_d44
def _pre_d44_log(): _old44(); _log_stripes()
PRE_RENDER = globals().setdefault('PRE_RENDER', {}); PRE_RENDER['d44'] = _pre_d44_log; PRE_RENDER['d44top'] = _pre_d44top
