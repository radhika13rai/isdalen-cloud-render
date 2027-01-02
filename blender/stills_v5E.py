# Isdal v5, batch E stills (2027-01-01): Bergen police office, November 1970.
#   OFF: 42 (detective at the rain window behind his desk, phone on the desk; slow push), 43 (the receiver off its cradle,
#        rain shadows sliding over the desk), 71 (papers and the coded notebook under the desk lamp, pencil; slow orbit),
#        83 (wall board: notes, calendar November 1970, red string between the days), 97 (typed report pages fanned under
#        the lamp), 98 (macro on a typed page corner, lamp light across the letters).
#   Built on stills_E.py (v2 Section E helpers). Props, used as they are: Poly Haven (CC0) metal_office_desk,
#   desk_lamp_arm_01, painted_wooden_chair_01, drawer_cabinet, wall_clock, office_notepads; textures worn_plaster_wall,
#   old_linoleum_flooring_01. Sketchfab (CC BY 4.0): "Rotary Phone" by jacques_3D, "Typewriter" by Francesco Coldesina,
#   "Cork Board" by rickmaolly. User 2027-01-01: black phone.
#   2027-01-02: desk raised to 75 cm; aged paper, darker denser type; full fern-style board (map of Europe, cities strung to
#   Bergen, alias cards to their claimed birthplaces, clippings, prints, scraps, date tags); new 73 (detective face, lamp from
#   below), 103 (SELVMORD? stamp on the case file; simple built stamp), 106 (police chief at a press table, Vintage Microphone x4).
# cycles.yml: script=stills_v5E.py shots=OFF_42_43_71_83_97_98
import os, sys, math, json, random
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = os.environ.get('SHOTS', 'OFF_42_43_71_83_97_98').replace(':', '_').replace(',', '_')
_base, *_list = _spec.split('_'); V5 = [x for x in _list if x]
from mathutils import Vector, Matrix
import bmesh

_src = open(os.path.join(HERE, 'stills_E.py')).read()
_src = _src[:_src.index('# =================== 39:')]
exec(compile(_src, 'stills_E', 'exec'), globals())
_flat0 = flat
def flat(name, rgb, rough=0.8, **kw):
    m = _flat0(name, rgb, rough); b = m.node_tree.nodes['Principled BSDF']
    for k_, v_ in kw.items(): b.inputs[k_].default_value = v_
    return m
random.seed(1970)
ONLY = ['e' + k for k in V5]
HDRI.update({k: 'lythwood_room' for k in ONLY}); WORLD.update({k: (0.05, 0.3, 0xc8d4e0, 0) for k in ONLY})
# hide whatever the v2 base built (its own rooms) so only the office renders
for o in list(sc.objects): o.hide_render = True

# ---------------- the room: 4.2 x 5 m, window in the left wall (x = -2.1), door wall behind the camera ----------------
RX, RY, RH = 2.1, 2.5, 2.9
T_WALL = ph_tex('worn_plaster_wall'); T_LINO = ph_tex('old_linoleum_flooring_01')
WALLM = pbr('off_wall', T_WALL, 2.5, lin(0x9aa79a), rough_mul=1.0); FLM = pbr('off_floor', T_LINO, 3, lin(0x7a6a58), rough_mul=0.9)
def quad(c, sx, sy, rot, m, name):
    bpy.ops.mesh.primitive_plane_add(size=1, location=c); o = bpy.context.object; o.name = name; o.scale = (sx, sy, 1); o.rotation_euler = rot
    bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m); return o
quad((0, 0, 0), 2 * RX, 2 * RY, (0, 0, 0), FLM, 'off_floor')
quad((0, 0, RH), 2 * RX, 2 * RY, (math.pi, 0, 0), flat('ceil', lin(0xcfcbc0), 0.9), 'off_ceiling')
quad((0, RY, RH / 2), 2 * RX, RH, (math.pi / 2, 0, 0), WALLM, 'wall_back')
quad((0, -RY, RH / 2), 2 * RX, RH, (-math.pi / 2, 0, 0), WALLM, 'wall_front')
quad((RX, 0, RH / 2), 2 * RY, RH, (math.pi / 2, 0, math.pi / 2), WALLM, 'wall_right')
# left wall with a window opening 1.3 x 1.4 m, sill at 0.9 m, centred at y = 0.6
WX, WW, WZ0, WZ1 = 0.6, 1.3, 0.9, 2.3
for (yc, ys, zc, zs) in (((-RY + WX - WW / 2) / 2, (WX - WW / 2) + RY, RH / 2, RH), ((RY + WX + WW / 2) / 2, RY - (WX + WW / 2), RH / 2, RH),
                         (WX, WW, WZ0 / 2, WZ0), (WX, WW, (WZ1 + RH) / 2, RH - WZ1)):
    quad((-RX, yc, zc), ys, zs, (math.pi / 2, 0, -math.pi / 2), WALLM, 'wall_left')
# painted wooden window: frame, cross bars, sill; glass with rain running down it
WOODW = flat('window_paint', lin(0xe6e2d6), 0.5)
def box(c, sz, m, bev=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object; o.scale = sz; bpy.ops.object.transform_apply(scale=True)
    if bev: bv = o.modifiers.new('b', 'BEVEL'); bv.width = bev; bv.segments = 2
    o.data.materials.append(m); return o
for dz in (WZ0, WZ1): box((-RX, WX, dz), (0.12, WW + 0.1, 0.07), WOODW, 0.005)
for dy in (-WW / 2, WW / 2): box((-RX, WX + dy, (WZ0 + WZ1) / 2), (0.12, 0.07, WZ1 - WZ0), WOODW, 0.005)
box((-RX, WX, (WZ0 + WZ1) / 2), (0.06, 0.045, WZ1 - WZ0), WOODW, 0.003); box((-RX, WX, WZ0 + (WZ1 - WZ0) * 0.62), (0.06, WW, 0.045), WOODW, 0.003)
box((-RX + 0.1, WX, WZ0 - 0.02), (0.24, WW + 0.2, 0.035), WOODW, 0.004)
GL = bpy.data.materials.new('rain_glass'); GL.use_nodes = True; gn = GL.node_tree.nodes; gk = GL.node_tree.links; gb = gn['Principled BSDF']
gb.inputs['Base Color'].default_value = (0.9, 0.93, 0.95, 1); gb.inputs['Roughness'].default_value = 0.02; gb.inputs['Transmission Weight'].default_value = 1.0; gb.inputs['IOR'].default_value = 1.33
gtc = gn.new('ShaderNodeTexCoord'); gmp = gn.new('ShaderNodeMapping'); gmp.inputs['Scale'].default_value = (60, 60, 9); gk.new(gtc.outputs['Object'], gmp.inputs['Vector'])
gvo = gn.new('ShaderNodeTexVoronoi'); gvo.feature = 'SMOOTH_F1'; gvo.inputs['Randomness'].default_value = 1.0; gk.new(gmp.outputs['Vector'], gvo.inputs['Vector'])   # drops, stretched into runs
gbp = gn.new('ShaderNodeBump'); gbp.inputs['Strength'].default_value = 0.6; gbp.inputs['Distance'].default_value = 0.002; gk.new(gvo.outputs['Distance'], gbp.inputs['Height']); gk.new(gbp.outputs['Normal'], gb.inputs['Normal'])
quad((-RX, WX, (WZ0 + WZ1) / 2), WW, WZ1 - WZ0, (math.pi / 2, 0, -math.pi / 2), GL, 'window_glass')
# outside: grey Bergen rain light; a streaked screen between it and the glass throws moving rain shadows into the room
SKY = bpy.data.materials.new('outside'); SKY.use_nodes = True; sn_ = SKY.node_tree.nodes; sk_ = SKY.node_tree.links
em = sn_.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*lin(0xb7c2cc), 1); em.inputs['Strength'].default_value = 1.6
sk_.new(em.outputs[0], sn_['Material Output'].inputs['Surface']); sn_.remove(sn_['Principled BSDF'])
quad((-RX - 3.0, WX, 1.6), 8, 5, (math.pi / 2, 0, -math.pi / 2), SKY, 'outside')
RS = bpy.data.materials.new('rain_screen'); RS.use_nodes = True; rn = RS.node_tree.nodes; rk = RS.node_tree.links
rtc = rn.new('ShaderNodeTexCoord'); rmp = rn.new('ShaderNodeMapping'); rmp.inputs['Scale'].default_value = (40, 40, 2.5); rk.new(rtc.outputs['Object'], rmp.inputs['Vector'])
rnz = rn.new('ShaderNodeTexNoise'); rnz.inputs['Scale'].default_value = 3; rnz.inputs['Detail'].default_value = 2; rk.new(rmp.outputs['Vector'], rnz.inputs['Vector'])
rcr = rn.new('ShaderNodeValToRGB'); rcr.color_ramp.elements[0].position = 0.55; rcr.color_ramp.elements[1].position = 0.62; rk.new(rnz.outputs['Fac'], rcr.inputs['Fac'])
rtr = rn.new('ShaderNodeBsdfTransparent'); rdf = rn.new('ShaderNodeBsdfDiffuse'); rdf.inputs['Color'].default_value = (0.2, 0.22, 0.25, 1)
rmx = rn.new('ShaderNodeMixShader'); rk.new(rcr.outputs['Color'], rmx.inputs[0]); rk.new(rtr.outputs[0], rmx.inputs[1]); rk.new(rdf.outputs[0], rmx.inputs[2])
rk.new(rmx.outputs[0], rn['Material Output'].inputs['Surface']); rn.remove(rn['Principled BSDF'])
rsc = quad((-RX - 0.6, WX, (WZ0 + WZ1) / 2), WW + 0.6, WZ1 - WZ0 + 0.6, (math.pi / 2, 0, -math.pi / 2), RS, 'rain_screen'); rsc.visible_camera = False
lamp('window_sky', (-RX - 1.4, WX + 0.2, 2.2), (0.2, 0.4, 0.7), 900, 1.4, (0.78, 0.85, 0.95))
lamp('room_fill', (0.8, -1.8, 2.6), (0, 0.6, 0.7), 60, 1.5, (1.0, 0.9, 0.78))

# ---------------- furniture and props (ready-made, as they are) ----------------
DESK_C = (-0.55, 0.75)                      # desk side-on to the window, the detective's chair between desk and back wall
dk, dlo, dhi = place(ph_model('metal_office_desk'), (DESK_C[0], DESK_C[1], 0), math.radians(180), size=1.5, axis=0)
DCX, DCY = (dlo.x + dhi.x) / 2, (dlo.y + dhi.y) / 2
def topz(x, y, default):
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    o_ = Vector((x, y, 3.0))
    for _i in range(20):                       # skip hidden leftovers of the base scene; only the desk counts
        hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, o_, Vector((0, 0, -1)))
        if not hit: return default
        if ob.name in {d.name for d in dk}: return loc.z
        o_ = loc - Vector((0, 0, 0.0005))
    return default
DZ = topz(DCX, DCY, dhi.z); log('desk top', round(DZ, 3), 'bbox top', round(dhi.z, 3), 'centre', round(DCX, 2), round(DCY, 2))
_f = 0.75 / DZ
for o in dk:
    if o.parent not in dk: o.matrix_world = Matrix.Diagonal((1.0, 1.0, _f, 1.0)) @ o.matrix_world
DZ = topz(DCX, DCY, dhi.z * _f); dhi = Vector((dhi.x, dhi.y, dhi.z * _f)); log('desk top raised to', round(DZ, 3))
DESK_C = (DCX, DCY)
ch, _, _ = place(ph_model('painted_wooden_chair_01'), (DESK_C[0] + 0.05, DESK_C[1] + 0.62, 0), math.radians(180), size=0.92, axis=2)
for o in ch:
    for m in o.data.materials:
        b_ = pbsdf(m)
        if b_:
            tint_ = b_.inputs['Base Color']; lk = tint_.links[0].from_socket if tint_.links else None
            if lk:
                mx_ = m.node_tree.nodes.new('ShaderNodeMix'); mx_.data_type = 'RGBA'; mx_.blend_type = 'MULTIPLY'; mx_.inputs['Factor'].default_value = 1.0
                m.node_tree.links.new(lk, mx_.inputs[6]); mx_.inputs[7].default_value = (*lin(0x4a3a2c), 1); m.node_tree.links.new(mx_.outputs[2], tint_)
place(ph_model('drawer_cabinet'), (0.95, RY - 0.25, 0), math.radians(180), size=1.9, axis=2)
place(ph_model('wall_clock'), (0.2, RY - 0.03, 2.2), 0.0, size=0.3)
LAMP, llo, lhi = place(ph_model('desk_lamp_arm_01'), (DESK_C[0] + 0.55, DESK_C[1] + 0.2, DZ), math.radians(200), size=0.55, axis=2)
def sf(fn, at, rotz, size, axis=None, drop=()):
    ms = [m for m in glb(fn) if not any(d in m.name.lower() for d in drop)]
    return place(ms, at, rotz, size=size, axis=axis)
PH, plo, phi = sf('sf_phone_rotary.glb', (DCX - 0.48, DCY + 0.08, DZ), math.radians(160), None, drop=('table', 'cable'))   # real size; its stand table and hanging cords left out
HANDSET = [o for o in PH if o.name.startswith('hand')]
HS_ON = [o.matrix_world.copy() for o in HANDSET]
_hc = sum((o.matrix_world.translation for o in HANDSET), Vector()) / max(1, len(HANDSET))
_off = Matrix.Translation(Vector((DCX - 0.36, DCY - 0.06, DZ + 0.03))) @ Matrix.Rotation(math.radians(70), 4, 'Z') @ Matrix.Rotation(math.radians(80), 4, 'X') @ Matrix.Translation(-_hc)
HS_OFF = [_off @ m for m in HS_ON]      # receiver lying on the desk beside the phone (43)
# the cord between base and receiver for the off-hook state
def set_handset(off):
    for o, a, b in zip(HANDSET, HS_ON, HS_OFF): o.matrix_world = b if off else a
    CORD.hide_render = not off
_cu = bpy.data.curves.new('cord', 'CURVE'); _cu.dimensions = '3D'; _cu.bevel_depth = 0.0028; _cu.bevel_resolution = 2
_sp = _cu.splines.new('BEZIER'); _sp.bezier_points.add(2)
for bp_, q in zip(_sp.bezier_points, ((DCX - 0.43, DCY + 0.02, DZ + 0.03), (DCX - 0.30, DCY + 0.05, DZ + 0.004), (DCX - 0.33, DCY - 0.05, DZ + 0.02))):
    bp_.co = q; bp_.handle_left_type = bp_.handle_right_type = 'AUTO'
CORD = bpy.data.objects.new('cord', _cu); sc.collection.objects.link(CORD); _cu.materials.append(flat('cordm', lin(0x111111), 0.5)); CORD.hide_render = True
TW, twlo, twhi = sf('sf_typewriter.glb', (DCX + 0.3, DCY + 0.14, DZ), math.radians(180), 0.42, axis=0)
pads = ph_model('office_notepads')
# papers: typed sheets, a manila folder, the notebook with the coded entries
# ---------------- paper documents: printed textures on soft, curling sheets (user 2027-01-01: no stiff paper, no razor text) ----------------
DOCS = os.path.join(PROPS, 'office_docs')
def _img(nt, fn, cs, vec=None):
    n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(os.path.join(DOCS, fn), check_existing=True)
    n.image.colorspace_settings.name = cs
    if vec is not None: nt.links.new(vec, n.inputs['Vector'])
    return n
def doc_mat(fn, rough=0.78):
    m = bpy.data.materials.new('doc_' + fn); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    col = _img(nt, fn, 'sRGB', tc.outputs['UV'])
    fm = nt.nodes.new('ShaderNodeMapping'); fm.inputs['Scale'].default_value = (2.5, 2.5, 1); nt.links.new(tc.outputs['UV'], fm.inputs['Vector'])
    fib = _img(nt, 'paper_col.jpg', 'Non-Color', fm.outputs['Vector'])         # real paper fibres tint the print slightly
    bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(fib.outputs['Color'], bw.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 0.9; mr.inputs['To Max'].default_value = 1.05; nt.links.new(bw.outputs[0], mr.inputs['Value'])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.0
    if fn.endswith('.png'): nt.links.new(col.outputs['Alpha'], b.inputs['Alpha'])
    nt.links.new(col.outputs['Color'], mx.inputs[6]); nt.links.new(mr.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    nor = _img(nt, 'paper_nor.jpg', 'Non-Color', fm.outputs['Vector']); nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 0.35
    nt.links.new(nor.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough; b.inputs['Sheen Weight'].default_value = 0.12; b.inputs['Sheen Roughness'].default_value = 0.5
    b.inputs['Subsurface Weight'].default_value = 0.08; b.inputs['Subsurface Radius'].default_value = (0.002, 0.002, 0.002); b.inputs['Subsurface Scale'].default_value = 0.01
    return m
_DISP = None
def doc(fn, w, h, M, curl=(), bow=0.0015, wave=0.0009, crumple=0.0007, nx=44, name='doc', rough=0.78):
    """sheet in local XY (text up = +Y, lifts toward +Z); curl = [(corner_u, corner_v, radius, lift)], corners in 0..1 UV"""
    global _DISP
    ny = max(6, int(nx * h / w)); bm = bmesh.new(); uvl = bm.loops.layers.uv.new(); vs = []
    ph1, ph2 = random.uniform(0, 6.3), random.uniform(0, 6.3)
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            u, v = i / nx, j / ny; x, y = (u - 0.5) * w, (v - 0.5) * h
            z = bow * ((2 * u - 1) ** 2) * 0.6 + bow * 0.4 * ((2 * v - 1) ** 2)
            z += wave * (0.5 + 0.5 * math.sin(u * 5.1 + ph1) * math.sin(v * 3.7 + ph2))
            for (cu, cv, r, lift) in curl:
                d = math.hypot((u - cu) * w, (v - cv) * h)
                if d < r: z += lift * (1 - d / r) ** 2.2
            row.append(bm.verts.new((x, y, z)))
        vs.append(row)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            for lp in f.loops: lp[uvl].uv = (lp.vert.co.x / w + 0.5, lp.vert.co.y / h + 0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.matrix_world = M
    for p in me.polygons: p.use_smooth = True
    if crumple:
        if _DISP is None:
            _DISP = bpy.data.textures.new('paper_disp', 'IMAGE'); _DISP.image = bpy.data.images.load(os.path.join(DOCS, 'paper_disp.jpg')); _DISP.image.colorspace_settings.name = 'Non-Color'
        sd = o.modifiers.new('s', 'SUBSURF'); sd.levels = sd.render_levels = 1
        dp = o.modifiers.new('d', 'DISPLACE'); dp.texture = _DISP; dp.texture_coords = 'UV'; dp.strength = crumple; dp.mid_level = 0.5; dp.direction = 'Z'
    sol = o.modifiers.new('t', 'SOLIDIFY'); sol.thickness = 0.00012; sol.offset = -1
    o.data.materials.append(doc_mat(fn, rough)); return o
def on_desk(c, rz): return Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, 'Z')
# report: three continuation pages under the first page, fanned, each a little lifted at a corner
PAGES = []
for i, fn in enumerate(['report_p4.jpg', 'report_p3.jpg', 'report_p2.jpg', 'report_p1.jpg']):
    c = (DCX - 0.02 + i * 0.045, DCY - 0.17 - i * 0.012, DZ + 0.0006 + i * 0.0021)
    cr = [(1.0, 0.0, 0.09, 0.010 + 0.004 * i), (0.0, 1.0, 0.06, 0.004)] if i % 2 else [(1.0, 1.0, 0.08, 0.008 + 0.003 * i)]
    PAGES.append(doc(fn, 0.21, 0.297, on_desk(c, math.radians(-14 + i * 9)), curl=cr, name=f'rep{i}'))
# notebook: dark card cover, a block of pages, the open page with the code entries
NBC = (DCX - 0.33, DCY - 0.14)
box((NBC[0], NBC[1], DZ + 0.0025), (0.108, 0.158, 0.005), flat('nb_cover', lin(0x2c2a35), 0.6), 0.0015)
box((NBC[0], NBC[1], DZ + 0.0065), (0.103, 0.153, 0.003), flat('nb_edge', lin(0xe8e2d0), 0.85), 0.0008)
NB = doc('notebook.jpg', 0.1, 0.15, on_desk((NBC[0], NBC[1], DZ + 0.0081), 0.0), curl=[(1.0, 0.0, 0.05, 0.006)], bow=0.0006, wave=0.0003, crumple=0.0003, nx=30, name='notebook')
bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0035, depth=0.17, location=(NBC[0] + 0.1, NBC[1] + 0.02, DZ + 0.0035), rotation=(0, math.pi / 2, math.radians(40)))
PEN = bpy.context.object; PEN.data.materials.append(flat('pencil', lin(0xc9a233), 0.5))
bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.0035, depth=0.02, location=(NBC[0] + 0.1 + 0.095 * math.cos(math.radians(40)), NBC[1] + 0.02 + 0.095 * math.sin(math.radians(40)), DZ + 0.0035), rotation=(0, math.pi / 2, math.radians(40)))
bpy.context.object.data.materials.append(flat('wood', lin(0xd8b98a), 0.6))
# lamp bulb light (the arm lamp is a prop; the light is ours)
lhead = Vector((DCX + 0.05, DCY - 0.05, DZ + 0.45))
bulb = lamp('desk_bulb', tuple(lhead), (DCX - 0.15, DCY - 0.15, DZ), 16, 0.05, (1.0, 0.78, 0.5), kind='SPOT')
bulb.data.spot_size = math.radians(80); bulb.data.spot_blend = 0.6

# ---------------- the evidence board on the right wall (83): real cork, everything pinned inside its frame ----------------
CB, cblo, cbhi = sf('sf_cork_board.glb', (RX - 0.02, -0.5, 1.05), math.radians(90), 1.5, axis=0)
CORK = pbr('cork', {'diff': os.path.join(DOCS, 'cork_col.jpg'), 'nor': os.path.join(DOCS, 'cork_nor.jpg'), 'rough': os.path.join(DOCS, 'cork_rough.jpg')}, 1.0, tint=(0.42, 0.26, 0.12), coord='UV')   # tan cork, the scan's grain kept
# the model's own UVs/scale smear any texture into one flat colour, so a real cork sheet with its own UVs goes over the face
_bw, _bh = cbhi.y - cblo.y, cbhi.z - cblo.z
_cme = bpy.data.meshes.new('cork_sheet')
_cme.from_pydata([(0, -_bw / 2, -_bh / 2), (0, _bw / 2, -_bh / 2), (0, _bw / 2, _bh / 2), (0, -_bw / 2, _bh / 2)], [], [(0, 3, 2, 1)])
_uv = _cme.uv_layers.new()
for li, (u_, v_) in enumerate([(0, 0), (0, 1), (1, 1), (1, 0)]): _uv.data[li].uv = (u_ * _bw / 0.35, v_ * _bh / 0.35)   # one cork tile per 35 cm
CORKS = bpy.data.objects.new('cork_sheet', _cme); sc.collection.objects.link(CORKS)
CORKS.location = (cblo.x - 0.0003, (cblo.y + cbhi.y) / 2, (cblo.z + cbhi.z) / 2)
_cme.materials.append(CORK); _cme.polygons[0].use_smooth = False
_FRM = flat('board_frame', lin(0x6b4a2e), 0.55)
for (dy, dz, sy, sz) in ((0, _bh / 2 + 0.012, _bw + 0.05, 0.025), (0, -_bh / 2 - 0.012, _bw + 0.05, 0.025), (_bw / 2 + 0.012, 0, 0.025, _bh), (-_bw / 2 - 0.012, 0, 0.025, _bh)):
    box((cblo.x - 0.006, (cblo.y + cbhi.y) / 2 + dy, (cblo.z + cbhi.z) / 2 + dz), (0.018, sy, sz), _FRM, 0.003)   # plain wooden frame
log('board', [o.name for o in CB], 'bbox', tuple(round(v, 3) for v in cblo), tuple(round(v, 3) for v in cbhi))
BX0 = cblo.x - 0.0008                                      # front face of the board
WALLROT = Matrix.Rotation(-math.pi / 2, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'X')   # local +Z into the room, +Y up, +X to viewer's right
def on_board(u, v, rz=0.0):
    """u 0..1 left to right as seen from the room, v 0..1 bottom to top, inside the board with a margin"""
    y = cbhi.y - 0.07 - u * ((cbhi.y - cblo.y) - 0.14); z = cblo.z + 0.07 + v * ((cbhi.z - cblo.z) - 0.14)
    return Vector((BX0, y, z)), Matrix.Translation(Vector((BX0, y, z))) @ WALLROT @ Matrix.Rotation(rz, 4, 'Z')
PINM = flat('pin', lin(0xb01c1c), 0.3)
def pin(p):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0065, location=tuple(p + Vector((-0.006, 0, 0)))); o = bpy.context.object; o.data.materials.append(PINM); return p
STRM = flat('red_string', lin(0x9a1010), 0.7)
def string(pts, r=0.0011):
    cu = bpy.data.curves.new('s', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 2
    sp = cu.splines.new('POLY'); full = []
    for a, b in zip(pts, pts[1:]):
        for t in range(16):
            q = a.lerp(b, t / 16); q.z -= 0.008 * math.sin(math.pi * t / 16); full.append(q)      # slight sag between pins
    full.append(pts[-1]); sp.points.add(len(full) - 1)
    for q_, p in zip(sp.points, full): q_.co = (p.x - 0.005, p.y, p.z, 1)
    o = bpy.data.objects.new('string', cu); sc.collection.objects.link(o); cu.materials.append(STRM); return o
def pinned(fn, u, v, w, h, rz=0.0, lift=0.012, layer=0, pins=1):
    c, M = on_board(u, v, rz); dx = -0.0016 * layer
    M = Matrix.Translation(Vector((dx, 0, 0))) @ M
    doc(fn, w, h, M, curl=[(0.0, 0.0, w * 0.5, lift), (1.0, 0.0, w * 0.45, lift * 0.8)], bow=0.001, wave=0.0006, crumple=0.0005, nx=28, name='pinned_' + fn)
    hy = h / 2 - 0.012
    p = pin(Vector((BX0 - 0.002 + dx, c.y - math.sin(rz) * hy, c.z + math.cos(rz) * hy)))
    if pins == 2: pin(Vector((BX0 - 0.002 + dx, c.y + math.sin(rz) * hy, c.z - math.cos(rz) * hy)))
    return p
# user 2027-01-02: "the evidence board is so empty... learn from fern and our edit grammar" (EG-ARCH-02, MAPBOARD_PLAN):
# an old map of Europe in the middle with her cities pinned and strung to Bergen, the alias hotel cards strung to the
# birthplaces they claimed, clippings, police prints of the scenes, typed cards, pencil scraps and red date tags, layered
_UW, _VH = (cbhi.y - cblo.y) - 0.14, (cbhi.z - cblo.z) - 0.14
MAPU, MAPV, MAPW, MAPH = 0.49, 0.50, 0.60, 0.45
pinned('map_europe.jpg', MAPU, MAPV, MAPW, MAPH, 0.0, 0.004, 0, 2)
CITY = {'Bergen': (0.3822, 0.2744), 'Oslo': (0.4673, 0.2978), 'Trondheim': (0.4611, 0.1487), 'Stavanger': (0.3859, 0.3347), 'Paris': (0.2963, 0.7515),
        'Brussels': (0.3428, 0.6731), 'Leuven': (0.3499, 0.6726), 'Ghent': (0.3309, 0.6633), 'Antwerp': (0.3447, 0.6577), 'Ostend': (0.3156, 0.6542), 'Ljubljana': (0.5551, 0.8775)}
def map_pin(name):
    mu, mv = CITY[name]; c, _ = on_board(MAPU + (mu - 0.5) * MAPW / _UW, MAPV + (0.5 - mv) * MAPH / _VH)
    return pin(Vector((BX0 - 0.003, c.y, c.z)))
MP = {n: map_pin(n) for n in CITY}
for n in ('Oslo', 'Trondheim', 'Stavanger', 'Paris', 'Brussels'): string([MP[n], MP['Bergen']])
# left column
C1 = pinned('clip1.jpg', 0.075, 0.70, 0.16, 0.24, math.radians(2), 0.01, 1)
P1 = pinned('pr_valley.jpg', 0.19, 0.84, 0.19, 0.113, math.radians(-3), 0.008, 2)
P2 = pinned('pr_site.jpg', 0.185, 0.47, 0.19, 0.113, math.radians(2), 0.008, 1)
pinned('scrap1.jpg', 0.07, 0.30, 0.13, 0.078, math.radians(-4), 0.01, 2)
K1 = pinned('card1.jpg', 0.19, 0.19, 0.13, 0.078, math.radians(3), 0.01, 1)
K2 = pinned('card2.jpg', 0.07, 0.08, 0.13, 0.078, math.radians(-2), 0.01, 1)
# over the map
pinned('clip3.jpg', 0.31, 0.80, 0.12, 0.147, math.radians(-3), 0.01, 2)
pinned('mb_t29.png', 0.40, 0.58, 0.12, 0.033, math.radians(-3), 0.004, 3)
pinned('mb_city_bergen.png', 0.36, 0.66, 0.075, 0.03, math.radians(2), 0.004, 3)
pinned('pr_boots.jpg', 0.33, 0.22, 0.12, 0.071, math.radians(4), 0.008, 2)
pinned('scrap2.jpg', 0.64, 0.83, 0.13, 0.078, math.radians(3), 0.01, 2)
pinned('pr_items.jpg', 0.50, 0.93, 0.15, 0.089, math.radians(-2), 0.008, 3)
K3 = pinned('card3.jpg', 0.60, 0.12, 0.13, 0.078, math.radians(-3), 0.01, 2)
pinned('mb_t23.png', 0.55, 0.30, 0.11, 0.03, math.radians(2), 0.004, 3)
# right column
C2 = pinned('clip2.jpg', 0.93, 0.74, 0.16, 0.208, math.radians(-2), 0.01, 1)
P3 = pinned('pr_suitcases.jpg', 0.80, 0.86, 0.19, 0.113, math.radians(2), 0.008, 2)
P4 = pinned('pr_glasses.jpg', 0.795, 0.52, 0.17, 0.101, math.radians(-2), 0.008, 1)
pinned('scrap3.jpg', 0.80, 0.37, 0.12, 0.072, math.radians(3), 0.01, 2)
AL = [pinned(f'mb_alias{i}.png', u_, v_, 0.13, 0.051, math.radians(r_), 0.006, 1) for i, (u_, v_, r_) in
      enumerate(((0.94, 0.47, -2), (0.94, 0.36, 1), (0.94, 0.25, -1), (0.80, 0.22, 2), (0.94, 0.14, 2), (0.80, 0.08, -2)))]
for al, city in zip(AL, ('Leuven', 'Brussels', 'Ghent', 'Ljubljana', 'Antwerp', 'Ostend')): string([al, MP[city]])
string([P3, K3]); string([C1, MP['Bergen']]); string([P2, MP['Bergen']]); string([P4, C2])
# 1970 wall calendar on a nail left of the board: binding strip, torn stubs of October, the sheet curling off the wall at the bottom
CAL_W, CAL_H = 0.30, 0.43
cy_ = cbhi.y + 0.38; cz_ = 1.42; WX0 = RX - 0.001
calM = Matrix.Translation(Vector((WX0 - 0.004, cy_, cz_))) @ WALLROT
CAL = doc('calendar_nov1970.jpg', CAL_W, CAL_H, calM, curl=[(0.0, 0.0, 0.2, 0.022), (1.0, 0.0, 0.2, 0.026)], bow=0.0, wave=0.001, crumple=0.0006, nx=36, name='calendar', rough=0.6)
box((WX0 - 0.006, cy_, cz_ + CAL_H / 2 + 0.006), (0.006, CAL_W + 0.01, 0.018), flat('cal_strip', lin(0x2a2622), 0.4, Metallic=0.6), 0.001)
for k in range(9):                                          # ragged paper stubs of the torn-off months under the strip
    box((WX0 - 0.004, cy_ - CAL_W / 2 + 0.02 + k * 0.033, cz_ + CAL_H / 2 - 0.004 + random.uniform(-0.002, 0.002)), (0.0015, 0.03, random.uniform(0.006, 0.013)), flat('stub', lin(0xeee8da), 0.8))
bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0022, depth=0.02, location=(WX0 - 0.008, cy_, cz_ + CAL_H / 2 + 0.03), rotation=(0, math.pi / 2, 0))
bpy.context.object.data.materials.append(flat('nail', lin(0x555049), 0.35, Metallic=1.0))
lamp('board_key', (0.6, -0.4, 2.3), (RX, -0.3, 1.35), 50, 0.6, (1.0, 0.88, 0.7))

# ---------------- detective (42): standing at the window behind the desk, his back half to us ----------------
cams = {}
POL = os.path.join(os.environ.get('USERCAST', ''), 'police', 'police')
def load_cast(fn):
    with bpy.data.libraries.load(os.path.join(POL, fn), link=False) as (src, dst):
        dst.objects = list(src.objects)
    arm = [o for o in dst.objects if o and o.type == 'ARMATURE'][0]
    for o in dst.objects:
        if o is None: continue
        if o is arm or o.parent is arm: sc.collection.objects.link(o)
        else: bpy.data.objects.remove(o)
    return arm
def aim(arm, bname, t):
    """turn one pose bone (armature space) so it points along t; children follow"""
    bpy.context.view_layer.update(); pb = arm.pose.bones.get(bname)
    if pb is None: log('no bone', bname); return
    m = pb.matrix.copy(); h = m.translation.copy(); d = (pb.tail - pb.head).normalized()
    R = d.rotation_difference(Vector(t).normalized()).to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ m; bpy.context.view_layer.update()
def bone_world(arm, bname, tail=False):
    bpy.context.view_layer.update(); pb = arm.pose.bones[bname]; return arm.matrix_world @ (pb.tail if tail else pb.head)
def arms_down(arm):
    for sd, sx in (('L', 1), ('R', -1)):
        aim(arm, f'uarm.{sd}', (0.13 * sx, 0.03, -1.0)); aim(arm, f'farm.{sd}', (0.06 * sx, -0.2, -1.0))
det = None
DET42 = ((DCX - 1.0, DCY - 0.05, 0.0), math.radians(-65))
DET73 = ((DCX + 0.05, dhi.y + 0.2, 0.0), 0.0)                  # behind his desk, facing the room, over the lamp
def det_at(pl):
    det.location = pl[0]; det.rotation_euler = (0, 0, pl[1]); bpy.context.view_layer.update()
if '42' in V5 or '73' in V5:
    det = load_cast('detective_older.blend'); arms_down(det)
    det_at(DET42); log('detective_older placed', tuple(round(v, 2) for v in det.location))
    cams['e42'] = camera('e42', (1.3, -1.95, 1.5), (DCX - 0.55, DCY + 0.05, 1.1), 30, (DCX - 1.0, DCY - 0.05, 1.45), 4.0)
    if '73' in V5:
        # 73: his face, lamp light from below (the desk bulb bouncing off the papers), slow push later
        det_at(DET73); hd = (bone_world(det, 'head') + bone_world(det, 'head', True)) / 2; log('head 73', tuple(round(v, 2) for v in hd))
        cams['e73'] = camera('e73', (hd.x + 0.12, hd.y - 1.25, hd.z - 0.06), (hd.x, hd.y, hd.z - 0.02), 85, (hd.x, hd.y - 0.08, hd.z), 2.8)
        UL = lamp('under_light', (hd.x, dhi.y - 0.12, DZ + 0.06), tuple(hd), 9, 0.25, (1.0, 0.74, 0.45)); UL.hide_render = True
        det_at(DET42)
pc = (plo + phi) / 2
cams['e43'] = camera('e43', (pc.x + 0.36, pc.y - 0.42, DZ + 0.24), (pc.x + 0.05, pc.y - 0.06, DZ + 0.04), 45, (pc.x + 0.06, pc.y - 0.08, DZ + 0.04), 3.5)
nbc = Vector((NBC[0] + 0.05, NBC[1], DZ))
cams['e71'] = camera('e71', (nbc.x - 0.25, nbc.y - 0.42, DZ + 0.42), (nbc.x + 0.05, nbc.y, DZ), 40, tuple(nbc), 3.5)
cams['e83'] = camera('e83', (RX - 1.6, 0.05, 1.42), (RX, -0.12, 1.4), 28, (RX, -0.12, 1.4), 5.6)   # board and the calendar beside it
rp = Vector((DCX + 0.09, DCY - 0.2, DZ))
cams['e97'] = camera('e97', (rp.x - 0.05, rp.y - 0.55, DZ + 0.38), (rp.x + 0.02, rp.y, DZ), 45, tuple(rp), 4.0)
_c3 = Vector((DCX - 0.02 + 3 * 0.045, DCY - 0.17 - 3 * 0.012, DZ)); _R3 = Matrix.Rotation(math.radians(-14 + 27), 3, 'Z')
T98 = _c3 + _R3 @ Vector(((0.32 - 0.5) * 0.21, (0.5 - 0.121) * 0.297, 0.0))      # the OBDUKSJONSRAPPORT heading on the texture
cams['e98'] = camera('e98', tuple(T98 + Vector((0.06, -0.24, 0.16))), tuple(T98 + Vector((0.01, -0.03, 0.0))), 65, tuple(T98), 11.0)

# ---------------- 103: the stamp comes down on the file: SELVMORD? ----------------
if '103' in V5:
    FC = Vector((DCX - 0.13, DCY + 0.17, DZ)); frz = math.radians(-6)
    doc('folder_manila.jpg', 0.245, 0.325, on_desk((FC.x, FC.y, DZ + 0.0008), frz), curl=[(1.0, 1.0, 0.06, 0.004)], bow=0.0008, wave=0.0004, crumple=0.0004, name='folder', rough=0.7)
    prz = frz + math.radians(3)
    doc('file_selvmord.jpg', 0.21, 0.297, on_desk((FC.x + 0.005, FC.y - 0.004, DZ + 0.0032), prz), curl=[(1.0, 0.0, 0.07, 0.007)], bow=0.0008, wave=0.0005, crumple=0.0005, nx=50, name='file_page')
    IMP = FC + Matrix.Rotation(prz, 3, 'Z') @ Vector((0.0, 0.014, 0.0))           # centre of the red impression on the page
    # a plain 1970 office stamp: turned wooden knob, neck, wooden mount, black rubber (simple built prop)
    WOOD = flat('stamp_wood', lin(0x6a4326), 0.45); RUB = flat('stamp_rubber', lin(0x1a1614), 0.8); INKR = flat('stamp_ink', lin(0x6e0f0e), 0.55)
    SP = IMP + Vector((0.035, 0.075, 0.07)); srot = Matrix.Rotation(frz, 4, 'Z') @ Matrix.Rotation(math.radians(-12), 4, 'X')
    parts = []
    parts.append(box(tuple(SP), (0.14, 0.045, 0.022), WOOD, 0.003))
    parts.append(box(tuple(SP - Vector((0, 0, 0.014))), (0.136, 0.042, 0.006), RUB, 0.001))
    parts.append(box(tuple(SP - Vector((0, 0, 0.0175))), (0.13, 0.038, 0.0012), INKR, 0.0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.009, depth=0.05, location=tuple(SP + Vector((0, 0, 0.035)))); parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.021, location=tuple(SP + Vector((0, 0, 0.068)))); k_ = bpy.context.object; k_.scale = (1, 1, 0.8); parts.append(k_)
    for o in parts:
        if o is None: continue
        if not o.data.materials: o.data.materials.append(WOOD)
        o.matrix_world = Matrix.Translation(SP) @ srot @ Matrix.Translation(-SP) @ o.matrix_world
        for pg in o.data.polygons: pg.use_smooth = True
    box((FC.x + 0.2, FC.y + 0.06, DZ + 0.007), (0.11, 0.075, 0.014), flat('pad_tin', lin(0x3a3a3c), 0.35, Metallic=0.8), 0.002)   # ink pad
    box((FC.x + 0.2, FC.y + 0.06, DZ + 0.0142), (0.095, 0.06, 0.001), flat('pad_felt', lin(0x3a0c0c), 0.9), 0.0)
    cams['e103'] = camera('e103', tuple(IMP + Vector((-0.06, -0.36, 0.2))), tuple(IMP + Vector((0.01, 0.03, 0.02))), 50, tuple(IMP), 5.6)

# ---------------- 106: the police chief at a press table, microphones, 1970 ----------------
if '106' in V5:
    O = Vector((40.0, 0.0, 0.0))
    quad(tuple(O + Vector((0, 0, 0))), 8, 8, (0, 0, 0), FLM, 'press_floor')
    PW = pbr('press_wall', T_WALL, 2.0, lin(0x7d7466), rough_mul=1.0)
    quad(tuple(O + Vector((0, 1.6, 1.5))), 8, 3, (math.pi / 2, 0, 0), PW, 'press_wall')
    for xx in (-2.4, -0.8, 0.8, 2.4):                                           # wood wainscot panels on the wall
        box(tuple(O + Vector((xx, 1.58, 0.55))), (1.5, 0.03, 1.1), flat('wainscot', lin(0x4a3322), 0.5), 0.01)
    chief = load_cast('police_chief.blend'); arms_down(chief)
    chief.location = O + Vector((0, 0.45, 0)); chief.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
    # seated behind the table: thighs forward, shins down, lowered so the pelvis sits on a chair seat
    for sd in ('L', 'R'):
        aim(chief, f'thigh.{sd}', (0.0, -1.0, -0.08)); aim(chief, f'shin.{sd}', (0.0, 0.08, -1.0))
    hz = bone_world(chief, 'hips').z; chief.location.z -= (hz - 0.53); bpy.context.view_layer.update()
    for sd, sx in (('L', 1), ('R', -1)):                                        # forearms on the table
        aim(chief, f'uarm.{sd}', (0.12 * sx, -0.45, -1.0)); aim(chief, f'farm.{sd}', (-0.28 * sx, -1.0, 0.02))
    ez = min(bone_world(chief, 'farm.L').z, bone_world(chief, 'farm.R').z); TZ = max(0.68, min(0.8, ez - 0.03)); log('press table top', round(TZ, 3))
    hd6 = (bone_world(chief, 'head') + bone_world(chief, 'head', True)) / 2
    TBL = flat('table_wood', lin(0x3b2a1c), 0.4)
    box(tuple(O + Vector((0, -0.05, TZ - 0.02))), (2.6, 0.7, 0.04), TBL, 0.004)
    box(tuple(O + Vector((0, -0.39, (TZ - 0.03) / 2))), (2.62, 0.02, TZ - 0.03), flat('table_cloth', lin(0x2d3a2f), 0.95), 0.0)   # green baize front
    MIC = []
    for i, (dx, rz_) in enumerate(((-0.26, 20), (-0.09, 5), (0.08, -8), (0.24, -22))):
        MIC += sf('sf_press_mic.glb', tuple(O + Vector((dx, -0.16 + 0.04 * (i % 2), TZ))), math.radians(180 + rz_), 0.3 + 0.04 * (i % 2), axis=2)[0]
    doc('report_p2.jpg', 0.21, 0.297, on_desk(tuple(O + Vector((0.05, 0.05, TZ + 0.001))), math.radians(8)), curl=[(1.0, 0.0, 0.07, 0.006)], name='press_notes')
    # Norwegian flag on a stand at his side, cloth hanging in folds
    fl = bpy.data.images.new('flag_no', 330, 240); px_ = []
    for yy in range(240):
        for xx in range(330):
            c = (0.73, 0.05, 0.13)
            if 90 <= xx < 150 or 90 <= yy < 150: c = (1, 1, 1)
            if 105 <= xx < 135 or 105 <= yy < 135: c = (0.0, 0.13, 0.36)
            px_ += [*c, 1]
    fl.pixels = px_; fl.file_format = 'PNG'; fl.filepath_raw = os.path.join(OUT, 'flag_no.png'); fl.save()
    import shutil; shutil.copy(os.path.join(OUT, 'flag_no.png'), os.path.join(DOCS, 'flag_no.png'))
    fM = Matrix.Translation(O + Vector((-0.95, 1.2, 1.55))) @ Matrix.Rotation(math.pi / 2, 4, 'X')
    doc('flag_no.png', 0.9, 0.66, fM, bow=0.0, wave=0.04, crumple=0.0, nx=40, name='flag', rough=0.7)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.012, depth=2.2, location=tuple(O + Vector((-1.42, 1.2, 1.1)))); bpy.context.object.data.materials.append(flat('pole', lin(0x8a6a3a), 0.4))
    SG = sf('speed_graphic.glb', tuple(O + Vector((0.55, -0.75, TZ - 0.02))), math.radians(200), 0.2)             # a press camera in the soft foreground
    box(tuple(O + Vector((0.55, -0.75, (TZ - 0.03) / 2))), (0.5, 0.4, TZ - 0.03), flat('fg_table', lin(0x2a2520), 0.5), 0.004)
    lamp('press_key', tuple(O + Vector((-1.2, -1.8, 2.2))), tuple(hd6), 160, 1.4, (1.0, 0.9, 0.78))
    lamp('press_fill', tuple(O + Vector((1.6, -1.5, 1.6))), tuple(hd6), 35, 2.0, (0.85, 0.9, 1.0))
    lamp('press_rim', tuple(O + Vector((0.9, 1.4, 2.4))), tuple(hd6), 60, 0.6, (1.0, 0.85, 0.7))
    cams['e106'] = camera('e106', tuple(O + Vector((0.2, -2.3, 1.2))), tuple(hd6 - Vector((0, 0, 0.25))), 50, tuple(hd6), 4.0)
def focus_ray(cam, target):
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); o_ = cam.location.copy(); d_ = (Vector(target) - o_).normalized()
    hit, loc, *_ = sc.ray_cast(dg, o_, d_)
    if hit: cam.data.dof.focus_distance = (loc - o_).length
    log('focus', cam.name, hit, round(cam.data.dof.focus_distance, 4))
focus_ray(cams['e98'], T98)

# ---------------- render ----------------
r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y = 1920, 1080
cy = sc.cycles; cy.samples = SAMPLES; cy.use_denoising = True; cy.use_adaptive_sampling = True; cy.max_bounces = 10
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception as e: log('denoiser', e); cy.use_denoising = False
prefs = bpy.context.preferences.addons['cycles'].preferences; dev = None
for t in ('OPTIX', 'CUDA'):
    try:
        prefs.compute_device_type = t; prefs.get_devices()
        if any(d.type == t for d in prefs.devices): dev = t; break
    except Exception as e: log('no', t, e)
for d in prefs.devices: d.use = d.type != 'CPU'
cy.device = 'GPU' if dev else 'CPU'
sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception as e: log('look', e)
sc.view_settings.exposure = float(os.environ.get('EXPO', '0.0'))
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
for k in ONLY:
    if k not in cams: log('skip', k); continue
    set_handset(k == 'e43')
    if det: det_at(DET73 if k == 'e73' else DET42)
    if 'under_light' in bpy.data.objects: bpy.data.objects['under_light'].hide_render = k != 'e73'
    for o in ch: o.hide_render = k == 'e73'
    set_world(k); sc.camera = cams[k]; r.filepath = f'{OUT}/v5_{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
