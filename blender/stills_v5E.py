# Isdal v5, batch E stills (2027-01-01): Bergen police office, November 1970.
#   OFF: 42 (detective at the rain window behind his desk, phone on the desk; slow push), 43 (the receiver off its cradle,
#        rain shadows sliding over the desk), 71 (papers and the coded notebook under the desk lamp, pencil; slow orbit),
#        83 (wall board: notes, calendar November 1970, red string between the days), 97 (typed report pages fanned under
#        the lamp), 98 (macro on a typed page corner, lamp light across the letters).
#   Built on stills_E.py (v2 Section E helpers). Props, used as they are: Poly Haven (CC0) metal_office_desk,
#   desk_lamp_arm_01, painted_wooden_chair_01, drawer_cabinet, wall_clock, office_notepads; textures worn_plaster_wall,
#   old_linoleum_flooring_01. Sketchfab (CC BY 4.0): "Rotary Phone" by jacques_3D, "Typewriter" by Francesco Coldesina,
#   "Cork Board" by rickmaolly. User 2027-01-01: black phone.
# cycles.yml: script=stills_v5E.py shots=OFF_42_43_71_83_97_98
import os, sys, math, json, random
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = os.environ.get('SHOTS', 'OFF_42_43_71_83_97_98').replace(':', '_').replace(',', '_')
_base, *_list = _spec.split('_'); V5 = [x for x in _list if x]
from mathutils import Vector, Matrix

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
FONT_T2 = FONT_T
def sheet(c, rz, lines, w=0.21, h=0.297, age=0.4, size=0.0052, name='sheet', tz=0.0032):
    bpy.ops.mesh.primitive_plane_add(size=1, location=c); s_ = bpy.context.object; s_.name = name; s_.scale = (w, h, 1); s_.rotation_euler.z = rz
    bpy.ops.object.transform_apply(scale=True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=10); bpy.ops.object.mode_set(mode='OBJECT')
    for v in s_.data.vertices: v.co.z += 0.0005 * (1 + math.sin(v.co.x * 17 + v.co.y * 9)) + 0.0006 * (v.co.y / h) ** 2
    s_.data.materials.append(paper(name + 'm', 0xe9e3d2, age)); ink = flat('ink', lin(0x1e1c1a), 0.6)
    R = Matrix.Rotation(rz, 3, 'Z'); out = [s_]
    for i, ln in enumerate(lines):
        p = Vector(c) + R @ Vector((-w / 2 + 0.022, h / 2 - 0.03 - i * size * 1.75, tz))
        t_ = text(ln, tuple(p), size, FONT_T2, ink, rz); out.append(t_)
    return out
REPORT = ['BERGEN POLITIKAMMER', '', 'OBDUKSJONSRAPPORT', 'Sak nr. 1970/2083', '', 'Avdøde: ukjent kvinne, anslått 25-40 år.',
          'Funnet i Isdalen søndag 29. november 1970.', '', 'Undersøkelsen er foretatt ved', 'Gades institutt, Bergen.', '',
          'Dødsårsak: se konklusjon side 4.', '', 'I blodet og mageinnholdet er det påvist', 'et sovemiddel (fenemal).', '',
          'Konklusjon:', 'Døden skyldes en kombinasjon av', 'forgiftning og forbrenning.', '', 'Bergen, 1970']
PAGES = []
for i in range(4):
    PAGES += sheet((DCX - 0.02 + i * 0.045, DCY - 0.17 - i * 0.012, DZ + 0.0004 + i * 0.0025), math.radians(-14 + i * 9),
                   REPORT if i == 3 else ['BERGEN POLITIKAMMER', '', f'Side {4 - i}', ''] + ['. ' * random.randint(18, 26) for _ in range(20)], name=f'rep{i}')
NOTE = ['E 23.10 O', 'P 30.10 Rom', 'O 25.11 ...', 'M 29.10 V', 'P 3.11 ?', 'N 11.11 Ber']   # the notebook's code style (letters + dates); public, as reported
NBC = (DCX - 0.33, DCY - 0.14)
box((NBC[0], NBC[1], DZ + 0.004), (0.108, 0.158, 0.008), flat('nb_cover', lin(0x2c2a35), 0.6), 0.002)
box((NBC[0], NBC[1], DZ + 0.0085), (0.104, 0.154, 0.001), flat('nb_edge', lin(0xe8e2d0), 0.8))
NB = sheet((NBC[0], NBC[1], DZ + 0.0095), 0.0, NOTE, w=0.1, h=0.15, age=0.6, size=0.0085, name='notebook', tz=0.006)
log('notebook text', len(NB) - 1, 'lines at', tuple(round(v, 4) for v in NB[1].location) if len(NB) > 1 else None)
bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0035, depth=0.17, location=(NBC[0] + 0.1, NBC[1] + 0.02, DZ + 0.0035), rotation=(0, math.pi / 2, math.radians(40)))
PEN = bpy.context.object; PEN.data.materials.append(flat('pencil', lin(0xc9a233), 0.5))
bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.0035, depth=0.02, location=(NBC[0] + 0.1 + 0.095 * math.cos(math.radians(40)), NBC[1] + 0.02 + 0.095 * math.sin(math.radians(40)), DZ + 0.0035), rotation=(0, math.pi / 2, math.radians(40)))
bpy.context.object.data.materials.append(flat('wood', lin(0xd8b98a), 0.6))
# lamp bulb light (the arm lamp is a prop; the light is ours)
lhead = Vector((DCX + 0.05, DCY - 0.05, DZ + 0.45))
bulb = lamp('desk_bulb', tuple(lhead), (DCX - 0.15, DCY - 0.15, DZ), 35, 0.05, (1.0, 0.78, 0.5), kind='SPOT')
bulb.data.spot_size = math.radians(80); bulb.data.spot_blend = 0.6

# ---------------- the wall board on the right wall (83) ----------------
CB, cblo, cbhi = sf('sf_cork_board.glb', (RX - 0.02, -0.5, 1.05), math.radians(90), 1.5, axis=0)
BX0 = RX - 0.045
def card(y, z, lines, w=0.17, h=0.1, rz=0.0, col=0xf1ece0):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(BX0, y, z), rotation=(math.pi / 2, rz, -math.pi / 2)); c_ = bpy.context.object; c_.scale = (w, h, 1)
    c_.data.materials.append(paper('cardm', col, 0.3)); ink = flat('ink2', lin(0x1c1c1c), 0.6)
    for i, ln in enumerate(lines): text(ln, (BX0 - 0.0015, y + w / 2 - 0.01, z + h / 2 - 0.022 - i * 0.019), 0.0135, FONT_T, ink, -math.pi / 2, math.pi / 2)
    return Vector((BX0 - 0.004, y, z + h / 2 - 0.006))
# calendar November 1970 (Norwegian, weeks start Monday; 1 Nov 1970 was a Sunday)
CAL_Y, CAL_Z = -0.5, 1.12
bpy.ops.mesh.primitive_plane_add(size=1, location=(BX0, CAL_Y, CAL_Z), rotation=(math.pi / 2, 0, -math.pi / 2)); cal = bpy.context.object; cal.scale = (0.42, 0.34, 1)
cal.data.materials.append(paper('calm', 0xf4f0e4, 0.2)); inkc = flat('inkc', lin(0x202020), 0.6); redc = flat('redc', lin(0xa01818), 0.5)
text('NOVEMBER 1970', (BX0 - 0.0015, CAL_Y + 0.12, CAL_Z + 0.135), 0.03, FONT_T, inkc, -math.pi / 2, math.pi / 2)
for j, d in enumerate(['man', 'tir', 'ons', 'tor', 'fre', 'lør', 'søn']):
    text(d, (BX0 - 0.0015, CAL_Y + 0.18 - j * 0.058, CAL_Z + 0.095), 0.013, FONT_T, redc if j == 6 else inkc, -math.pi / 2, math.pi / 2)
DAYPOS = {}
for day in range(1, 31):
    idx = day + 5; row, colw = idx // 7, idx % 7            # Nov 1 = Sunday = column 6 of row 0
    y = CAL_Y + 0.18 - colw * 0.058; z = CAL_Z + 0.055 - row * 0.045
    text(str(day), (BX0 - 0.0015, y, z), 0.016, FONT_T, redc if colw == 6 else inkc, -math.pi / 2, math.pi / 2); DAYPOS[day] = Vector((BX0 - 0.006, y - 0.012, z + 0.006))
PINM = flat('pin', lin(0xb01c1c), 0.3)
def pin(p):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0065, location=tuple(p + Vector((-0.004, 0, 0)))); o = bpy.context.object; o.data.materials.append(PINM); return p
STRM = flat('red_string', lin(0x9a1010), 0.7)
def string(pts, r=0.0012):
    cu = bpy.data.curves.new('s', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 2
    sp = cu.splines.new('POLY'); full = []
    for a, b in zip(pts, pts[1:]):
        for t in range(12):
            q = a.lerp(b, t / 12); q.z -= 0.006 * math.sin(math.pi * t / 12); full.append(q)      # slight sag between pins
    full.append(pts[-1]); sp.points.add(len(full) - 1)
    for q_, p in zip(sp.points, full): q_.co = (p.x - 0.003, p.y, p.z, 1)
    o = bpy.data.objects.new('string', cu); sc.collection.objects.link(o); cu.materials.append(STRM); return o
c1 = card(0.05, 1.32, ['Hotel Rosenkrantz', '19.-23. nov.']); c2 = card(0.08, 1.12, ['Hotel Hordaheimen', '23. nov.', 'rom 407'])
c3 = card(0.02, 0.9, ['Bergen stasjon', 'koffertene']); c4 = card(-1.05, 1.3, ['Isdalen', 'søndag 29. nov.'], rz=math.radians(3))
c5 = card(-1.02, 0.92, ['Fingeravtrykk', 'solbriller'], rz=math.radians(-4))
days = [pin(DAYPOS[d]) for d in (19, 23, 29)]
for cp in (c1, c2, c3, c4, c5): pin(cp)
string([c1, days[0]]); string([c2, days[1]]); string([c3, days[1]]); string([days[2], c4]); string([days[0], days[1], days[2]])
lamp('board_key', (0.6, -0.6, 2.3), (RX, -0.5, 1.1), 45, 0.6, (1.0, 0.88, 0.7))

# ---------------- detective (42): standing at the window behind the desk, his back half to us ----------------
cams = {}
if '42' in V5:
    POL = os.path.join(os.environ.get('USERCAST', ''), 'police', 'police')
    with bpy.data.libraries.load(os.path.join(POL, 'detective_older.blend'), link=False) as (src, dst):
        dst.objects = list(src.objects)
    det = [o for o in dst.objects if o and o.type == 'ARMATURE'][0]
    for o in dst.objects:
        if o is None: continue
        if o is det or o.parent is det: sc.collection.objects.link(o)
        else: bpy.data.objects.remove(o)
    det.location = (DCX - 1.0, DCY - 0.05, 0.0); det.rotation_euler = (0, 0, math.radians(-65))    # faces the window, three-quarter back to us
    log('detective_older placed', tuple(round(v, 2) for v in det.location))
    cams['e42'] = camera('e42', (1.3, -1.95, 1.5), (DCX - 0.55, DCY + 0.05, 1.1), 30, (DCX - 1.0, DCY - 0.05, 1.45), 4.0)
pc = (plo + phi) / 2
cams['e43'] = camera('e43', (pc.x + 0.36, pc.y - 0.42, DZ + 0.24), (pc.x + 0.05, pc.y - 0.06, DZ + 0.04), 45, (pc.x + 0.06, pc.y - 0.08, DZ + 0.04), 3.5)
nbc = Vector((NBC[0] + 0.05, NBC[1], DZ))
cams['e71'] = camera('e71', (nbc.x - 0.25, nbc.y - 0.42, DZ + 0.42), (nbc.x + 0.05, nbc.y, DZ), 40, tuple(nbc), 3.5)
cams['e83'] = camera('e83', (RX - 1.6, -0.45, 1.25), (RX, -0.5, 1.1), 35, (RX, -0.5, 1.12), 5.6)
rp = Vector((DCX + 0.09, DCY - 0.2, DZ))
cams['e97'] = camera('e97', (rp.x - 0.05, rp.y - 0.55, DZ + 0.38), (rp.x + 0.02, rp.y, DZ), 45, tuple(rp), 4.0)
_c3 = Vector((DCX - 0.02 + 3 * 0.045, DCY - 0.17 - 3 * 0.012, DZ)); _R3 = Matrix.Rotation(math.radians(-14 + 27), 3, 'Z')
T98 = _c3 + _R3 @ Vector((-0.105 + 0.06, 0.1485 - 0.03 - 2 * 0.0052 * 1.75, 0.0))      # the OBDUKSJONSRAPPORT line
cams['e98'] = camera('e98', tuple(T98 + Vector((0.08, -0.26, 0.17))), tuple(T98 + Vector((0.02, -0.03, 0.0))), 60, tuple(T98), 8.0)   # whole heading + first lines sharp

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
    set_handset(k == 'e43'); set_world(k); sc.camera = cams[k]; r.filepath = f'{OUT}/v5_{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
