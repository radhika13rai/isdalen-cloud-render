# "Neon Puppeteer Over the Bank" rebuilt in Blender (user 2026-12-24): faceless green figure works a bank on strings.
# Fixes over the AI image: real hand anatomy (MakeHuman rig, 5 fingers), straight-on bank with correct perspective,
# every string runs taut from a ringed fingertip to an eye-hook on the roof.
# argv after --: OUT CHARS CACHE SAMPLES ; env PREVIEW=1 -> fast Eevee/low-res check
import bpy, os, sys, math, random
from mathutils import Vector, Matrix, Quaternion
import bmesh

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else '/tmp/puppet'; CHARS = argv[1] if len(argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'scene', 'chars')
SAMPLES = int(argv[3]) if len(argv) > 3 else 128; PREVIEW = os.environ.get('PREVIEW') == '1'
HERE = os.path.dirname(os.path.abspath(__file__)); os.makedirs(OUT, exist_ok=True)
random.seed(7)
def log(*a): print('[puppet]', *a, flush=True)
def lin(h):
    c = [((h >> s) & 255) / 255 for s in (16, 8, 0)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1.0,)

bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene

# ---------------- materials ----------------
def mat(name, base, rough=0.5, emit=None, es=0.0, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = lin(base); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    if emit is not None: p.inputs['Emission Color'].default_value = lin(emit); p.inputs['Emission Strength'].default_value = es
    return m

def stone_mat():
    m = bpy.data.materials.new('stone'); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; p = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); br = N.new('ShaderNodeTexBrick'); br.offset = 0.5; br.squash = 1.0
    br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = 0.002; br.inputs['Brick Width'].default_value = 0.065; br.inputs['Row Height'].default_value = 0.026
    br.inputs['Color1'].default_value = lin(0xb3a68f); br.inputs['Color2'].default_value = lin(0x9d917c); br.inputs['Mortar'].default_value = lin(0x6e6556); br.inputs['Bias'].default_value = 0.0
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 60; nz.inputs['Detail'].default_value = 8
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 0.35
    sp = N.new('ShaderNodeSeparateXYZ'); ad = N.new('ShaderNodeMath'); ad.operation = 'ADD'; cb = N.new('ShaderNodeCombineXYZ')
    L.new(tc.outputs['Object'], sp.inputs[0]); L.new(sp.outputs['X'], ad.inputs[0]); L.new(sp.outputs['Y'], ad.inputs[1])
    L.new(ad.outputs[0], cb.inputs['X']); L.new(sp.outputs['Z'], cb.inputs['Y'])                     # courses run horizontally on every wall
    L.new(cb.outputs[0], br.inputs['Vector']); L.new(tc.outputs['Object'], nz.inputs['Vector'])
    L.new(br.outputs['Color'], mx.inputs['A']); L.new(nz.outputs['Color'], mx.inputs['B']); L.new(mx.outputs['Result'], p.inputs['Base Color'])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.6; bump.inputs['Distance'].default_value = 0.002
    L.new(br.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], p.inputs['Normal'])
    p.inputs['Roughness'].default_value = 0.8
    return m

def grime(m):
    """Weathering (user 2026-12-24): blotchy soot, rain streaks under ledges, damp darkening at the foot of the walls."""
    nt = m.node_tree; N = nt.nodes; L = nt.links; p = N['Principled BSDF']
    src = p.inputs['Base Color'].links[0].from_socket if p.inputs['Base Color'].is_linked else None
    base = N.new('ShaderNodeRGB'); base.outputs[0].default_value = p.inputs['Base Color'].default_value
    g = N.new('ShaderNodeNewGeometry')
    blot = N.new('ShaderNodeTexNoise'); blot.inputs['Scale'].default_value = 9; blot.inputs['Detail'].default_value = 10; blot.inputs['Roughness'].default_value = 0.65
    L.new(g.outputs['Position'], blot.inputs['Vector'])
    br = N.new('ShaderNodeMapRange'); br.inputs['From Min'].default_value = 0.42; br.inputs['From Max'].default_value = 0.7; br.inputs['To Min'].default_value = 0.55; br.inputs['To Max'].default_value = 1.0
    L.new(blot.outputs['Fac'], br.inputs['Value'])
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (90, 90, 2.2)        # long vertical rain streaks
    L.new(g.outputs['Position'], mp.inputs['Vector']); st = N.new('ShaderNodeTexNoise'); st.inputs['Detail'].default_value = 3; L.new(mp.outputs['Vector'], st.inputs['Vector'])
    sr = N.new('ShaderNodeMapRange'); sr.inputs['From Min'].default_value = 0.35; sr.inputs['From Max'].default_value = 0.65; sr.inputs['To Min'].default_value = 0.62; sr.inputs['To Max'].default_value = 1.0
    L.new(st.outputs['Fac'], sr.inputs['Value'])
    sx = N.new('ShaderNodeSeparateXYZ'); L.new(g.outputs['Position'], sx.inputs[0])
    fr = N.new('ShaderNodeMapRange'); fr.inputs['From Min'].default_value = 0.4; fr.inputs['From Max'].default_value = 0.62; fr.inputs['To Min'].default_value = 0.45; fr.inputs['To Max'].default_value = 1.0
    L.new(sx.outputs['Z'], fr.inputs['Value'])
    ao = N.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.05
    ar = N.new('ShaderNodeMapRange'); ar.inputs['To Min'].default_value = 0.55; L.new(ao.outputs['AO'], ar.inputs['Value'])   # dirt gathers in corners
    m1 = N.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; L.new(br.outputs[0], m1.inputs[0]); L.new(sr.outputs[0], m1.inputs[1])
    m2 = N.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; L.new(m1.outputs[0], m2.inputs[0]); L.new(fr.outputs[0], m2.inputs[1])
    m3 = N.new('ShaderNodeMath'); m3.operation = 'MULTIPLY'; L.new(m2.outputs[0], m3.inputs[0]); L.new(ar.outputs[0], m3.inputs[1])
    tint = N.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MIX'; tint.inputs['B'].default_value = lin(0x4a3f30)
    L.new(src if src else base.outputs[0], tint.inputs['A'])
    inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(m3.outputs[0], inv.inputs[1]); L.new(inv.outputs[0], tint.inputs['Factor'])
    L.new(tint.outputs['Result'], p.inputs['Base Color'])
    rr = N.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.95; rr.inputs['To Max'].default_value = 0.7; L.new(m3.outputs[0], rr.inputs['Value']); L.new(rr.outputs[0], p.inputs['Roughness'])
    if not p.inputs['Normal'].is_linked:                                                   # pitted, chipped surface
        bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.35; bp.inputs['Distance'].default_value = 0.002
        pn = N.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 260; pn.inputs['Detail'].default_value = 6; L.new(g.outputs['Position'], pn.inputs['Vector'])
        L.new(pn.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], p.inputs['Normal'])
    return m
M_STONE = grime(stone_mat()); M_TRIM = grime(mat('trim', 0xcdbfa4, 0.75)); M_DOOR = mat('door', 0x3a2414, 0.5)
M_GLASS = mat('window', 0xffc45a, 0.3, 0xffb43c, 9.0); M_MULL = mat('mullion', 0x2a1a0e, 0.6)
M_STR = mat('string', 0xd01818, 0.45, 0xff2020, 0.6); M_HOOK = mat('hook', 0x8a8a8a, 0.3, metal=1.0)
M_TXT = mat('letters', 0x2b2418, 0.6)
M_RED = bpy.data.materials.new('paper_red'); M_RED.use_nodes = True
_n = M_RED.node_tree.nodes; _p = _n['Principled BSDF']; _v = _n.new('ShaderNodeTexVoronoi'); _v.inputs['Scale'].default_value = 140
_r = _n.new('ShaderNodeValToRGB'); _r.color_ramp.elements[0].color = lin(0x5c0a0a); _r.color_ramp.elements[1].color = lin(0x9a1414)
M_RED.node_tree.links.new(_v.outputs['Distance'], _r.inputs['Fac']); M_RED.node_tree.links.new(_r.outputs['Color'], _p.inputs['Base Color']); _p.inputs['Roughness'].default_value = 0.9
M_PAPER = mat('paper_edge', 0xefe6d2, 0.9)
# the puppeteer: dark green skin of light, glowing rim does the rest
M_FIG = bpy.data.materials.new('neon_green'); M_FIG.use_nodes = True; _n = M_FIG.node_tree.nodes; _p = _n['Principled BSDF']
_p.inputs['Base Color'].default_value = lin(0x1f8a1a); _p.inputs['Roughness'].default_value = 0.45
_p.inputs['Subsurface Weight'].default_value = 0.25; _p.inputs['Subsurface Radius'].default_value = (0.4, 1.0, 0.3)
lw = _n.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
cr = _n.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = 0.35; cr.color_ramp.elements[0].color = (0, 0, 0, 1); cr.color_ramp.elements[1].color = lin(0x4dff3a)
M_FIG.node_tree.links.new(lw.outputs['Facing'], cr.inputs['Fac']); M_FIG.node_tree.links.new(cr.outputs['Color'], _p.inputs['Emission Color'])
_p.inputs['Emission Strength'].default_value = 2.2
# the figure dissolves into the dark below the bank, like the original's fade (no green legs under the building)
_g = _n.new('ShaderNodeNewGeometry'); _sx = _n.new('ShaderNodeSeparateXYZ'); _mr = _n.new('ShaderNodeMapRange')
_mr.inputs['From Min'].default_value = 0.6; _mr.inputs['From Max'].default_value = 1.25
_bk = _n.new('ShaderNodeEmission'); _bk.inputs['Strength'].default_value = 0.0; _mx = _n.new('ShaderNodeMixShader'); _out = _n['Material Output']
M_FIG.node_tree.links.new(_g.outputs['Position'], _sx.inputs[0]); M_FIG.node_tree.links.new(_sx.outputs['Z'], _mr.inputs['Value'])
M_FIG.node_tree.links.new(_mr.outputs['Result'], _mx.inputs['Fac']); M_FIG.node_tree.links.new(_bk.outputs[0], _mx.inputs[1])
M_FIG.node_tree.links.new(_p.outputs[0], _mx.inputs[2]); M_FIG.node_tree.links.new(_mx.outputs[0], _out.inputs['Surface'])

# ---------------- helpers ----------------
def box(name, c, s, m, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object; o.name = name; o.scale = s; o.data.materials.append(m)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)       # so the stone pattern is in real model metres
    if parent: o.parent = parent
    return o
def cyl(name, c, r, h, m, v=24, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=h, location=c); o = bpy.context.object; o.name = name; o.data.materials.append(m)
    for p in o.data.polygons: p.use_smooth = True
    if parent: o.parent = parent
    return o
def rod(name, a, b, r, m):
    d = b - a; o = cyl(name, (a + b) / 2, r, d.length, m, v=10)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized()); return o

# ---------------- the bank (built in its own frame, 1 unit = 1 m of model, front faces -Y) ----------------
BANK = bpy.data.objects.new('BANK', None); sc.collection.objects.link(BANK)
W_C, W_W, H_B = 1.05, 0.42, 0.62           # centre block width, wing width, wall height
D = 0.55                                    # depth
# steps + plinth
for i in range(3): box(f'step{i}', (0, -0.06 - i * 0.025, 0.012 + i * 0.025 - 0.075 + 0.012), (W_C + 0.12 - i * 0.04, D + 0.2 - i * 0.05, 0.025), M_TRIM, BANK)
# centre block (set back behind portico) and wings (flush fronts, straight-on, so no side walls show)
box('core', (0, 0.12, H_B / 2), (W_C, D - 0.1, H_B), M_STONE, BANK)
for sg in (-1, 1):
    wx = sg * (W_C / 2 + W_W / 2)
    box(f'wing{sg}', (wx, 0.06, H_B * 0.44), (W_W, D - 0.05, H_B * 0.88), M_STONE, BANK)
    box(f'wing_cornice{sg}', (wx, 0.045, H_B * 0.88 + 0.012), (W_W + 0.03, D - 0.02, 0.025), M_TRIM, BANK)
    box(f'wing_parapet{sg}', (wx, 0.06, H_B * 0.88 + 0.04), (W_W, D - 0.05, 0.035), M_STONE, BANK)
    box(f'wing_base{sg}', (wx, 0.04, 0.03), (W_W + 0.02, D - 0.03, 0.06), M_TRIM, BANK)
    for j in (-1, 1):                                                   # two tall lit windows per wing
        x = wx + j * W_W * 0.24; y0 = 0.06 - (D - 0.05) / 2 - 0.002
        box(f'wwin{sg}{j}', (x, y0, H_B * 0.43), (0.085, 0.01, 0.27), M_GLASS, BANK)
        box(f'wwin_sill{sg}{j}', (x, y0 - 0.008, H_B * 0.43 - 0.145), (0.11, 0.02, 0.012), M_TRIM, BANK)
        box(f'wwin_head{sg}{j}', (x, y0 - 0.008, H_B * 0.43 + 0.145), (0.11, 0.02, 0.018), M_TRIM, BANK)
        for k in (-1, 0, 1): box(f'wm_h{sg}{j}{k}', (x, y0 - 0.006, H_B * 0.43 + k * 0.068), (0.085, 0.006, 0.006), M_MULL, BANK)
        box(f'wm_v{sg}{j}', (x, y0 - 0.006, H_B * 0.43), (0.006, 0.006, 0.27), M_MULL, BANK)
# portico: 4 columns with bases and capitals
YF = 0.12 - (D - 0.1) / 2                    # core front face
YC = YF - 0.12                               # column line
CH = H_B - 0.06
for i, x in enumerate((-0.39, -0.13, 0.13, 0.39)):
    c = cyl(f'col{i}', (x, YC, 0.03 + CH / 2), 0.034, CH - 0.04, M_TRIM, v=20, parent=BANK)
    box(f'colbase{i}', (x, YC, 0.02), (0.09, 0.09, 0.03), M_TRIM, BANK); box(f'colcap{i}', (x, YC, CH - 0.002), (0.1, 0.08, 0.03), M_TRIM, BANK)
    for sg in (-1, 1): cyl(f'volute{i}{sg}', (x + sg * 0.043, YC - 0.03, CH - 0.004), 0.014, 0.02, M_TRIM, v=16, parent=BANK).rotation_euler = (math.pi / 2, 0, 0)
# entablature over the portico
box('architrave', (0, (YC + 0.12) / 2 - 0.02, H_B - 0.03), (W_C + 0.04, (0.12 - YC) + D - 0.1 + 0.06, 0.06), M_TRIM, BANK)
box('frieze', (0, (YC + 0.12) / 2 - 0.02, H_B + 0.02), (W_C + 0.02, (0.12 - YC) + D - 0.1 + 0.04, 0.045), M_STONE, BANK)
box('cornice', (0, (YC + 0.12) / 2 - 0.03, H_B + 0.055), (W_C + 0.1, (0.12 - YC) + D - 0.1 + 0.1, 0.025), M_TRIM, BANK)
# pediment: triangular prism + raking cornices
PH = 0.27; PW = W_C + 0.08; ZP = H_B + 0.068; YP0 = YC - 0.05
me = bpy.data.meshes.new('pediment'); bm = bmesh.new()
f_ = [bm.verts.new((-PW / 2, YP0, ZP)), bm.verts.new((PW / 2, YP0, ZP)), bm.verts.new((0, YP0, ZP + PH))]
b_ = [bm.verts.new((v.co.x, YP0 + D + 0.05, v.co.z)) for v in f_]
bm.faces.new(f_[::-1]); bm.faces.new(b_)
for i in range(3): bm.faces.new((f_[i], f_[(i + 1) % 3], b_[(i + 1) % 3], b_[i]))
bm.normal_update(); bm.to_mesh(me); po = bpy.data.objects.new('pediment', me); sc.collection.objects.link(po); po.parent = BANK; me.materials.append(M_STONE)
ang = math.atan2(PH, PW / 2); rl = math.hypot(PW / 2, PH) + 0.06
for sg in (-1, 1):
    r = box(f'rake{sg}', (sg * PW / 4, YP0 + (D + 0.05) / 2 - 0.012 - (0.003 if sg > 0 else 0), ZP + PH / 2 + 0.012), (rl, D + 0.1 + (0.006 if sg > 0 else 0), 0.03), M_TRIM, BANK); r.rotation_euler = (0, sg * ang, 0)   # one rake proud of the other: no face buried inside the overlap (it renders black)
_ap = box('apex', (0, YP0 + (D + 0.05) / 2 - 0.012 - 0.006, ZP + PH + 0.012), (0.05, D + 0.1 + 0.012, 0.05), M_TRIM, BANK); _ap.rotation_euler = (0, math.radians(45), 0)   # close the joint where the rakes meet
cyl('acroterion', (0, YP0 - 0.01, ZP + PH + 0.05), 0.014, 0.05, M_TRIM, v=12, parent=BANK)
# BANK lettering in the tympanum
fp = os.path.join(HERE, 'data', 'fonts', 'LiberationSerif-Bold.ttf')
cu = bpy.data.curves.new('bank_txt', 'FONT'); cu.body = 'BANK'; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.size = 0.15; cu.extrude = 0.004
if os.path.exists(fp): cu.font = bpy.data.fonts.load(fp)
to = bpy.data.objects.new('bank_txt', cu); sc.collection.objects.link(to); to.parent = BANK; to.location = (0, YP0 - 0.003, ZP + 0.095); to.rotation_euler = (math.pi / 2, 0, 0); cu.materials.append(M_TXT)
# centre: arched window over a double door, two lit windows either side
yw = YF - 0.002
box('door', (0, yw, 0.15), (0.13, 0.012, 0.27), M_DOOR, BANK); box('door_split', (0, yw - 0.007, 0.15), (0.004, 0.004, 0.26), M_MULL, BANK)
box('door_frame', (0, yw + 0.001, 0.155), (0.16, 0.008, 0.295), M_TRIM, BANK); box('door_head', (0, yw - 0.012, 0.31), (0.19, 0.03, 0.025), M_TRIM, BANK)
for sg in (-1, 1): cyl(f'knob{sg}', (sg * 0.012, yw - 0.01, 0.15), 0.004, 0.006, M_HOOK, v=10, parent=BANK).rotation_euler = (math.pi / 2, 0, 0)
box('fan', (0, yw, 0.42), (0.15, 0.01, 0.12), M_GLASS, BANK)
for k in (-1, 0, 1): box(f'fan_m{k}', (k * 0.05, yw - 0.006, 0.42), (0.006, 0.006, 0.12), M_MULL, BANK)
for sg in (-1, 1):
    x = sg * 0.26
    box(f'cwin{sg}', (x, yw, 0.3), (0.1, 0.01, 0.3), M_GLASS, BANK)
    box(f'cwin_frame{sg}', (x, yw + 0.001, 0.3), (0.125, 0.008, 0.325), M_TRIM, BANK)
    for k in (-1, 0, 1): box(f'cm_h{sg}{k}', (x, yw - 0.006, 0.3 + k * 0.075), (0.1, 0.006, 0.006), M_MULL, BANK)
    box(f'cm_v{sg}', (x, yw - 0.006, 0.3), (0.006, 0.006, 0.3), M_MULL, BANK)
# warm interior glow so the windows light their reveals
for x in (-0.26, 0, 0.26, -0.73, -0.63, 0.63, 0.73):
    l = bpy.data.lights.new('in', 'POINT'); l.energy = 3.0; l.color = lin(0xffb050)[:3]; l.shadow_soft_size = 0.05
    o = bpy.data.objects.new('in', l); sc.collection.objects.link(o); o.parent = BANK; o.location = (x, YF + 0.04, 0.3)

# hang the bank: in front of and below the hands, a hair of tilt so it reads as suspended
BANK.location = (0, -0.95, 0.08); BANK.rotation_euler = (0, math.radians(-1.2), 0)
bpy.context.view_layer.update()

# eye-hooks on the roofline (world positions)
def bank_pt(x, y, z): return BANK.matrix_world @ Vector((x, y, z))
ZW = H_B * 0.88 + 0.058
def _hooks(sg):            # outer -> inner, matched to pinky, ring, middle, index: strings drop steeply instead of running flat
    xi = 0.24; zi = ZP + PH * (1 - xi / (PW / 2)) + 0.03
    return [bank_pt(sg * (W_C / 2 + W_W * 0.8), 0.0, ZW), bank_pt(sg * (W_C / 2 + W_W * 0.22), 0.0, ZW),
            bank_pt(sg * (W_C / 2 - 0.01), YP0 + 0.06, H_B + 0.07), bank_pt(sg * xi, YP0 + 0.12, zi)]
HOOKS_L, HOOKS_R = _hooks(-1), _hooks(1)

# ---------------- the puppeteer ----------------
path = os.path.join(CHARS, 'detective.glb')   # v4 (user 2026-12-24): like the original: a man in suit and tie, smooth near-faceless head
before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
objs = [o for o in bpy.data.objects if o not in before]; arm = next(o for o in objs if o.type == 'ARMATURE')
BODY = None
for o in objs:
    if o.type != 'MESH': continue
    nm = (o.name + ' ' + o.data.name).lower()
    if any(k in nm for k in ('hat', 'trench', 'coat', 'boot', 'eyebrow', 'eyelash', 'high-poly', 'icosphere')): bpy.data.objects.remove(o); continue
    o.data.materials.clear(); o.data.materials.append(M_FIG)
    for p in o.data.polygons: p.use_smooth = True
    if ('.body' in nm or 'base' in nm) and BODY is None: BODY = o
log('body mesh', BODY.name if BODY else None)
# face: keep the human head shape (brow, nose, cheeks, jaw) but melt away the detail, like the original's smooth dark face
# ===== v6 (user 2026-12-24 "use the pose from my original image"): measured, not guessed =====
# Reference (1671x941) read on a grid, in frame fractions (u right, v down):
REF = dict(head=(0.505, 0.10), head_w=0.17,                 # head centre, head width
           wrist_r=(0.14, 0.27), knuck_r=(0.29, 0.15),        # his right hand = screen left
           wrist_l=(0.86, 0.27), knuck_l=(0.735, 0.16),       # his left hand = screen right
           bank_base=0.91, bank_depth=3.4, head_depth_k=1.65)
CAM_F, SW = 35.0, 36.0; SH = SW * 9 / 16
_bank_front = BANK.matrix_world @ Vector((0, YF, 0))
CAM_LOC = Vector((0, _bank_front.y - REF['bank_depth'], BANK.location.z + (REF['bank_base'] - 0.5) * SH / CAM_F * REF['bank_depth']))
def ray(u, v, depth):          # camera looks straight down +Y, so depth = distance along Y
    return CAM_LOC + Vector(((u - 0.5) * SW / CAM_F * depth, depth, (0.5 - v) * SH / CAM_F * depth))
def ray_at_dist(u, v, centre, r):   # nearest point on the pixel's ray at distance r from centre
    d = Vector(((u - 0.5) * SW / CAM_F, 1.0, (0.5 - v) * SH / CAM_F)); o = CAM_LOC - centre
    a = d.dot(d); b = 2 * o.dot(d); c = o.dot(o) - r * r; disc = b * b - 4 * a * c
    t = (-b - math.sqrt(disc)) / (2 * a) if disc >= 0 else -b / (2 * a)
    return CAM_LOC + d * t, disc >= 0
# 1) real proportions, size from distance: measure the head at scale 1, then scale the whole figure uniformly
arm.rotation_mode = 'XYZ'; arm.rotation_euler = (0, 0, 0); arm.scale = (1, 1, 1); arm.location = (0, 0, 0)
bpy.context.view_layer.update()
_hg = BODY.vertex_groups['head'].index
_hx = [(BODY.matrix_world @ v.co).x for v in BODY.data.vertices if any(g.group == _hg and g.weight > 0.5 for g in v.groups)]
HEAD_W1 = max(_hx) - min(_hx)
D_HEAD = REF['bank_depth'] * REF['head_depth_k']
FS = REF['head_w'] * SW / CAM_F * D_HEAD / HEAD_W1
arm.scale = (FS, FS, FS); bpy.context.view_layer.update()
mw = lambda: arm.matrix_world
_hb = arm.pose.bones['head']; _hcen = mw() @ ((_hb.head + _hb.tail) / 2)
arm.location = ray(REF['head'][0], REF['head'][1], D_HEAD) - _hcen
bpy.context.view_layer.update()
log('figure scale', round(FS, 3), 'head width @1', round(HEAD_W1, 3), 'cam', tuple(round(c, 2) for c in CAM_LOC))
def cdir(left, fwd, up): return (arm.matrix_world.to_3x3().normalized() @ Vector((left, -fwd, up))).normalized()
def aim(b, d, child=None):
    bpy.context.view_layer.update()
    pb = arm.pose.bones.get(b)
    if pb is None: log('no bone', b); return
    ch = arm.pose.bones.get(child) if child else None
    tip = (mw() @ ch.head) if ch else (mw() @ pb.tail)
    cur = (tip - mw() @ pb.head).normalized(); R = mw().to_3x3().normalized()
    qa = R.inverted() @ cur.rotation_difference(d).to_matrix() @ R
    M = pb.matrix.copy(); pb.matrix = Matrix.Translation(M.to_translation()) @ (qa @ M.to_3x3()).to_4x4()
def spin(b, axis, ang):        # rotate a bone about a world axis through its head
    bpy.context.view_layer.update(); pb = arm.pose.bones[b]; R = mw().to_3x3().normalized()
    qa = R.inverted() @ Quaternion(axis, ang).to_matrix() @ R
    M = pb.matrix.copy(); pb.matrix = Matrix.Translation(M.to_translation()) @ (qa @ M.to_3x3()).to_4x4()
def bone_tip(b): bpy.context.view_layer.update(); return mw() @ arm.pose.bones[b].tail
def W(b, end='head'): bpy.context.view_layer.update(); pb = arm.pose.bones[b]; return mw() @ (pb.head if end == 'head' else pb.tail)
# 2) arms by IK: wrist on the reference pixel's ray at a natural reach; elbows out, down and back
for sd, sg, key in (('l', 1, 'l'), ('r', -1, 'r')):
    S = W(f'upperarm_{sd}'); L = (W(f'lowerarm_{sd}') - S).length + (W(f'hand_{sd}') - W(f'lowerarm_{sd}')).length
    wt, ok = ray_at_dist(*REF[f'wrist_{key}'], S, 0.62 * L)
    tgt = bpy.data.objects.new(f'ik_{sd}', None); sc.collection.objects.link(tgt); tgt.location = wt
    pole = bpy.data.objects.new(f'pole_{sd}', None); sc.collection.objects.link(pole)
    pole.location = S + Vector((sg * 0.9 * L, 0.15 * L, -0.35 * L))
    con = arm.pose.bones[f'lowerarm_{sd}'].constraints.new('IK'); con.target = tgt; con.pole_target = pole; con.chain_count = 2
    best = None
    for a in range(-180, 180, 10):
        con.pole_angle = math.radians(a); bpy.context.view_layer.update()
        e = (W(f'lowerarm_{sd}') - pole.location).length
        if best is None or e < best[0]: best = (e, a)
    con.pole_angle = math.radians(best[1]); bpy.context.view_layer.update()
    mats = {b: arm.pose.bones[b].matrix.copy() for b in (f'upperarm_{sd}', f'lowerarm_{sd}')}
    arm.pose.bones[f'lowerarm_{sd}'].constraints.remove(con)
    for b in (f'upperarm_{sd}', f'lowerarm_{sd}'): arm.pose.bones[b].matrix = mats[b]; bpy.context.view_layer.update()
    log('arm', sd, 'reach ok', ok, 'pole', best[1], 'wrist err', round((W(f'hand_{sd}') - wt).length / FS, 3))
    # 3) hand: knuckles on the reference pixel's ray, palm turned down, thumb side inward
    H0 = W(f'hand_{sd}'); hl = (W(f'middle_01_{sd}') - H0).length
    kt, _ = ray_at_dist(*REF[f'knuck_{key}'], H0, hl)
    aim(f'hand_{sd}', (kt - H0).normalized(), f'middle_01_{sd}')
    d = (W(f'middle_01_{sd}') - W(f'hand_{sd}')).normalized()
    def palm():                # palm normal from the bones: index->pinky across the knuckles, crossed with the hand axis
        dd = (W(f'middle_01_{sd}') - W(f'hand_{sd}')).normalized(); ss = W(f'index_01_{sd}') - W(f'pinky_01_{sd}')
        return dd, (sg * dd.cross(ss)).normalized()
    d, pn = palm()
    tgt = Vector((0, 0.35, -1)); tgt = (tgt - d * tgt.dot(d)).normalized()       # palm down and a little back: we see the back of the hand, like the original
    pp = (pn - d * pn.dot(d)).normalized(); ang = pp.angle(tgt)
    if d.dot(pp.cross(tgt)) < 0: ang = -ang
    spin(f'hand_{sd}', d, ang); d, n = palm(); log('hand', sd, 'roll fix deg', round(math.degrees(ang)), 'palm', tuple(round(c, 2) for c in n))
    sx = W(f'index_01_{sd}') - W(f'pinky_01_{sd}'); sx = (sx - d * sx.dot(d)).normalized()   # toward the thumb
    def fd(a, spread): v = d * math.cos(math.radians(a)) + n * math.sin(math.radians(a)) - sx * spread; return v.normalized()
    for f, sp in {'index': -0.06, 'middle': 0.0, 'ring': 0.06, 'pinky': 0.13}.items():
        aim(f'{f}_01_{sd}', fd(40, sp), f'{f}_02_{sd}'); aim(f'{f}_02_{sd}', fd(80, sp * 0.6), f'{f}_03_{sd}'); aim(f'{f}_03_{sd}', fd(100, sp * 0.4))
    aim(f'thumb_01_{sd}', (d * 0.5 + sx * 0.8 + n * 0.25).normalized(), f'thumb_02_{sd}')     # thumb tucked in under the palm, out of sight like the original
    aim(f'thumb_02_{sd}', (d * 0.35 + sx * 0.85 + n * 0.4).normalized(), f'thumb_03_{sd}')
    aim(f'thumb_03_{sd}', (d * 0.15 + sx * 0.8 + n * 0.55).normalized())
aim('head', cdir(0, 0.15, 1))
bpy.context.view_layer.update()
def P(b, end='head'): pb = arm.pose.bones[b]; return mw() @ (pb.head if end == 'head' else pb.tail)

# face (user 2026-12-24 "a bit human like"): the face sinks into dark green shadow; brow, nose and cheekbones still catch a faint rim
_hb = arm.pose.bones['head']; _hc = mw() @ (_hb.head + (_hb.tail - _hb.head) * 0.45)
_fc = _hc + cdir(0, 1, 0) * (0.07 * FS) + Vector((0, 0, -0.03 * FS))
_n = M_FIG.node_tree.nodes; _L = M_FIG.node_tree.links; _out = _n['Material Output']; _prev = _out.inputs['Surface'].links[0].from_socket
_g2 = _n.new('ShaderNodeNewGeometry'); _vd = _n.new('ShaderNodeVectorMath'); _vd.operation = 'DISTANCE'; _vd.inputs[1].default_value = _fc
_L.new(_g2.outputs['Position'], _vd.inputs[0])
_fm = _n.new('ShaderNodeMapRange'); _fm.inputs['From Min'].default_value = 0.08 * FS; _fm.inputs['From Max'].default_value = 0.15 * FS
_fm.inputs['To Min'].default_value = 0.97; _fm.inputs['To Max'].default_value = 0.0; _L.new(_vd.outputs['Value'], _fm.inputs['Value'])
_lw2 = _n.new('ShaderNodeLayerWeight'); _lw2.inputs['Blend'].default_value = 0.25
_rr = _n.new('ShaderNodeValToRGB'); _rr.color_ramp.elements[0].position = 0.45; _rr.color_ramp.elements[0].color = lin(0x063006); _rr.color_ramp.elements[1].color = lin(0x3ee830)
_L.new(_lw2.outputs['Facing'], _rr.inputs['Fac'])
_em = _n.new('ShaderNodeEmission'); _em.inputs['Strength'].default_value = 0.55; _L.new(_rr.outputs['Color'], _em.inputs['Color'])
_dk = _n.new('ShaderNodeBsdfDiffuse'); _dk.inputs['Color'].default_value = lin(0x041804)
_ad = _n.new('ShaderNodeAddShader'); _L.new(_em.outputs[0], _ad.inputs[0]); _L.new(_dk.outputs[0], _ad.inputs[1])
_mf = _n.new('ShaderNodeMixShader'); _L.new(_fm.outputs['Result'], _mf.inputs['Fac']); _L.new(_prev, _mf.inputs[1]); _L.new(_ad.outputs[0], _mf.inputs[2])
_L.new(_mf.outputs[0], _out.inputs['Surface'])

# ---------------- strings: ring at each fingertip, taut line to an eye-hook ----------------
def ring(c, axis, r=0.0105):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.0019 * FS, major_segments=24, minor_segments=8, location=c)
    o = bpy.context.object; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(axis); o.data.materials.append(M_STR)
    for p in o.data.polygons: p.use_smooth = True
def eyehook(p):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.012, minor_radius=0.0025, major_segments=20, minor_segments=8, location=p + Vector((0, 0, 0.014)))
    o = bpy.context.object; o.rotation_euler = (math.pi / 2, 0, 0); o.data.materials.append(M_HOOK)
    cyl('hookstem', p + Vector((0, 0, 0.0)), 0.003, 0.012, M_HOOK, v=8)
    return p + Vector((0, 0, 0.026))
for sd, hooks in (('l', HOOKS_R), ('r', HOOKS_L)):          # his left hand is on screen right (he faces us)
    # outermost finger -> outermost hook
    for f, hk in zip(('pinky', 'ring', 'middle', 'index'), hooks):
        pb = arm.pose.bones[f'{f}_03_{sd}']; a = mw() @ pb.head; b = mw() @ pb.tail; ax = (b - a).normalized()
        ring(a + (b - a) * 0.45, ax, 0.0105 * FS); tip = b + ax * 0.004
        top = eyehook(hk); rod(f'str_{f}_{sd}', tip, top, 0.0011 * FS, M_STR)
_SZ = W('upperarm_l').z; _mr.inputs['From Min'].default_value = _SZ - 0.42 * FS; _mr.inputs['From Max'].default_value = _SZ - 0.12 * FS
# outer arms sink into the dark like the original: full light up to just past the wrists, gone toward the frame edge
_xa = abs(W('hand_l').x); _ab = _n.new('ShaderNodeMath'); _ab.operation = 'ABSOLUTE'; _L.new(_sx.outputs['X'], _ab.inputs[0])
_xr = _n.new('ShaderNodeMapRange'); _xr.inputs['From Min'].default_value = _xa + 0.02; _xr.inputs['From Max'].default_value = _xa + 0.5
_xr.inputs['To Min'].default_value = 1.0; _xr.inputs['To Max'].default_value = 0.0; _L.new(_ab.outputs[0], _xr.inputs['Value'])
_mu = _n.new('ShaderNodeMath'); _mu.operation = 'MULTIPLY'; _L.new(_mr.outputs['Result'], _mu.inputs[0]); _L.new(_xr.outputs['Result'], _mu.inputs[1])
_L.new(_mu.outputs[0], _mx.inputs['Fac'])
log('fingertips', [tuple(round(v, 2) for v in bone_tip(f'index_03_{s}')) for s in 'lr'])

# ---------------- torn red paper behind the bank ----------------
def torn(name, pts_xz, y, m, z_off=0):
    bm = bmesh.new(); vs = [bm.verts.new((x, y, z)) for x, z in pts_xz]; bm.faces.new(vs); me = bpy.data.meshes.new(name); bm.to_mesh(me)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(m); return o
outline = []
N_ = 220
for i in range(N_):
    t = i / N_ * 2 * math.pi
    rx, rz = 1.25, 0.42 + 0.08 * math.sin(3 * t + 0.6)
    j = 1 + 0.035 * (random.random() - 0.5) + 0.03 * math.sin(17 * t)
    outline.append((math.cos(t) * rx * j, 0.51 + math.sin(t) * rz * j))
torn('paper_red', [(x * 0.985, z) for x, z in outline], -0.42, M_RED)
torn('paper_edge', [(x * 1.0 + (random.random() - 0.5) * 0.004, z + (random.random() - 0.5) * 0.006) for x, z in outline], -0.415, M_PAPER)

# ---------------- light ----------------
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)
def area(name, loc, look, size, E, col):
    l = bpy.data.lights.new(name, 'AREA'); l.size = size; l.energy = E; l.color = lin(col)[:3]
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, -1)).rotation_difference((Vector(look) - Vector(loc)).normalized()); return o
_HC = W('head'); area('rimL', tuple(_HC + Vector((-3.8, 1.9, 1.5))), tuple(_HC - Vector((0, 0, 0.6))), 2.6, 1700, 0x39ff2e)
area('rimR', tuple(_HC + Vector((3.8, 1.9, 1.5))), tuple(_HC - Vector((0, 0, 0.6))), 2.6, 1700, 0x39ff2e)
FIGC = bpy.data.collections.new('FIG'); sc.collection.children.link(FIGC)
for o in bpy.data.objects:
    if o.type == 'MESH' and M_FIG.name in [m.name for m in o.data.materials]: FIGC.objects.link(o)
for nm in ('rimL', 'rimR'): bpy.data.objects[nm].light_linking.receiver_collection = FIGC    # green light only on the figure
area('figfill', tuple(_HC + Vector((0, -4.0, 2.4))), tuple(_HC - Vector((0, 0, 0.4))), 2.4, 160, 0x5cff4a)
bpy.data.objects['figfill'].light_linking.receiver_collection = FIGC
area('bankkey', (1.2, -3.6, 0.6), (0, -0.95, 0.6), 2.0, 260, 0xffd8a0)
area('bankfill', (-1.6, -3.0, 2.0), (0, -0.95, 0.65), 1.6, 90, 0xffe6c8)

# ---------------- camera: straight on, so the bank's perspective is honest ----------------
cd = bpy.data.cameras.new('cam'); cd.lens = CAM_F; cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = CAM_LOC; look = CAM_LOC + Vector((0, 1, 0))
cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = (look - cam.location).to_track_quat('-Z', 'Y')
cd.dof.use_dof = True; cd.dof.focus_object = None; cd.dof.focus_distance = (Vector((0, -0.95, 0.6)) - cam.location).length; cd.dof.aperture_fstop = 11

r = sc.render; r.resolution_x, r.resolution_y = 1920, 1080; r.resolution_percentage = 100
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Punchy'
if PREVIEW:
    r.engine = 'CYCLES'; sc.cycles.samples = 12; sc.cycles.use_denoising = True
    r.resolution_percentage = int(os.environ.get('PCT', '40'))
else:
    r.engine = 'CYCLES'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'
r.image_settings.file_format = 'PNG'; r.filepath = os.path.join(OUT, 'puppet_bank.png')
bpy.ops.render.render(write_still=True); log('wrote', r.filepath)
if os.environ.get('SIDE'):     # pose check from the side (memory: front AND side)
    _mid = (CAM_LOC + W('head')) / 2; cam.location = _mid + Vector((9.0, 0, 0)); cd.lens = 35; cd.dof.use_dof = False
    cam.rotation_quaternion = (_mid - cam.location).to_track_quat('-Z', 'Y'); r.filepath = os.path.join(OUT, 'puppet_side.png')
    bpy.ops.render.render(write_still=True); log('wrote', r.filepath)
