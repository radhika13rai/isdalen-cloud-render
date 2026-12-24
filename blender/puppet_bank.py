# "Neon Puppeteer Over the Bank" rebuilt in Blender (user 2026-12-24): faceless green figure works a bank on strings.
# Fixes over the AI image: real hand anatomy (MakeHuman rig, 5 fingers), straight-on bank with correct perspective,
# every string runs taut from a ringed fingertip to an eye-hook on the roof.
# argv after --: OUT CHARS CACHE SAMPLES ; env PREVIEW=1 -> fast Eevee/low-res check
import bpy, os, sys, math, random
from mathutils import Vector, Matrix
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
_mr.inputs['From Min'].default_value = 0.95; _mr.inputs['From Max'].default_value = 1.6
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
BANK.location = (0, -0.95, 0.42); BANK.rotation_euler = (0, math.radians(-1.2), 0)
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
path = os.path.join(CHARS, 'detective.glb')
before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
objs = [o for o in bpy.data.objects if o not in before]; arm = next(o for o in objs if o.type == 'ARMATURE')
for o in objs:                                                       # body meshes go: the figure is rebuilt as a jointed mannequin
    if o.type == 'MESH': bpy.data.objects.remove(o)
arm.rotation_mode = 'XYZ'; FS = 2.4; arm.location = (0, 0.8, -1.85); arm.rotation_euler = (0, 0, 0); arm.scale = (FS, FS, FS)
bpy.context.view_layer.update()
mw = lambda: arm.matrix_world
def cdir(left, fwd, up): return (arm.matrix_world.to_3x3().normalized() @ Vector((left, -fwd, up))).normalized()
CHILD = {'upperarm': 'lowerarm', 'lowerarm': 'hand', 'hand': 'middle_01'}
def aim(b, d, child=None):
    bpy.context.view_layer.update()
    pb = arm.pose.bones.get(b)
    if pb is None: log('no bone', b); return
    ch = arm.pose.bones.get(child) if child else None
    tip = (mw() @ ch.head) if ch else (mw() @ pb.tail)
    cur = (tip - mw() @ pb.head).normalized(); R = mw().to_3x3().normalized()
    qa = R.inverted() @ cur.rotation_difference(d).to_matrix() @ R
    M = pb.matrix.copy(); pb.matrix = Matrix.Translation(M.to_translation()) @ (qa @ M.to_3x3()).to_4x4()
def bone_tip(b): bpy.context.view_layer.update(); return mw() @ arm.pose.bones[b].tail

POSE = dict(ua=(0.7, 0.35, -0.6), la=(0.15, 0.7, 0.75), hd=(0.0, 1.0, -0.5))   # v3: firm working hands in front, not hanging limp
FING = {'index': -0.16, 'middle': 0.0, 'ring': 0.14, 'pinky': 0.3}        # sideways spread (outward +)
for sd, sg in (('l', 1), ('r', -1)):
    aim(f'clavicle_{sd}', cdir(sg * 1.0, 0.1, 0.25), f'upperarm_{sd}')
    aim(f'upperarm_{sd}', cdir(sg * POSE['ua'][0], POSE['ua'][1], POSE['ua'][2]), f'lowerarm_{sd}')
    aim(f'lowerarm_{sd}', cdir(sg * POSE['la'][0], POSE['la'][1], POSE['la'][2]), f'hand_{sd}')
    aim(f'hand_{sd}', cdir(sg * POSE['hd'][0], POSE['hd'][1], POSE['hd'][2]), f'middle_01_{sd}')
    for f, sp in FING.items():                                         # fingers hang down, gently curled, spread
        aim(f'{f}_01_{sd}', cdir(sg * sp, 0.9, -0.45), f'{f}_02_{sd}')     # fingers reach forward, then hook down onto the strings
        aim(f'{f}_02_{sd}', cdir(sg * sp * 0.9, 0.35, -1.0), f'{f}_03_{sd}')
        aim(f'{f}_03_{sd}', cdir(sg * sp * 0.8, 0.0, -1.0))
    aim(f'thumb_01_{sd}', cdir(-sg * 0.55, 0.8, -0.25), f'thumb_02_{sd}')
    aim(f'thumb_02_{sd}', cdir(-sg * 0.45, 0.8, -0.45), f'thumb_03_{sd}')
    aim(f'thumb_03_{sd}', cdir(-sg * 0.3, 0.7, -0.6))
aim('neck_01', cdir(0, 0.3, 1), 'head'); aim('head', cdir(0, 0.6, 1))
bpy.context.view_layer.update()
# ---- mannequin (user 2026-12-24): an artist's jointed figure built on the posed skeleton: firm segments, ball joints, egg head ----
def P(b, end='head'): pb = arm.pose.bones[b]; return mw() @ (pb.head if end == 'head' else pb.tail)
def _fin(o):
    o.data.materials.append(M_FIG)
    for p in o.data.polygons: p.use_smooth = True
    return o
def ball(c, r): bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r * FS, location=c); return _fin(bpy.context.object)
def seg(a, b, r0, r1):                                  # tapered limb piece between two joints
    d = b - a; bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=r0 * FS, radius2=r1 * FS, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bv = o.modifiers.new('bev', 'BEVEL'); bv.width = min(r0, r1) * FS * 0.25; bv.segments = 3; return _fin(o)
def ell(c, rx, ry, rz, up=None):                       # ellipsoid, z axis along `up`
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=1, location=c); o = bpy.context.object; o.scale = (rx * FS, ry * FS, rz * FS)
    if up is not None: o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(up.normalized())
    return _fin(o)
def slab(c, X, Y, Z, w, l, t):                         # rounded block on axes X (width), Y (length), Z (thickness)
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object
    o.matrix_world = Matrix.Translation(c) @ Matrix((X.normalized(), Y.normalized(), Z.normalized())).transposed().to_4x4() @ Matrix.Diagonal((w * FS, l * FS, t * FS, 1))
    bv = o.modifiers.new('bev', 'BEVEL'); bv.width = 0.35; bv.segments = 4; bv.affect = 'EDGES'; bv.limit_method = 'NONE'
    o.modifiers.new('sub', 'SUBSURF').levels = 2; return _fin(o)
UP = Vector((0, 0, 1))
# torso hung from the shoulders so chest, yoke and neck all meet
_Sl, _Sr = P('upperarm_l'), P('upperarm_r'); _sc = (_Sl + _Sr) / 2; _sw = (_Sl - _Sr).length / FS
_ch = _sc + Vector((0, 0.05 * FS, -0.08 * FS)); ell(_ch, _sw * 0.46, 0.105, 0.13)          # broad ribcage at armpit level
_ab = _ch + Vector((0, 0.005 * FS, -0.17 * FS)); ell(_ab, 0.115, 0.09, 0.12)              # narrower abdomen below it
seg(_Sr, _Sl, 0.047, 0.047)                                                  # shoulder yoke
_pv = P('pelvis') + Vector((0, 0, 0.05 * FS)); seg(_pv, _ab, 0.1, 0.1); ell(_pv, 0.155, 0.1, 0.1)
for sd in 'lr':
    seg(P(f'thigh_{sd}'), P(f'calf_{sd}'), 0.075, 0.055); ball(P(f'thigh_{sd}'), 0.07)
# neck + egg head (no face at all)
_nk0 = _sc + Vector((0, 0.01 * FS, -0.01 * FS)); seg(_nk0, P('head'), 0.045, 0.042); ball(P('head'), 0.047)
_hd = (P('head', 'tail') - P('head')).normalized(); ell(P('head') + _hd * 0.07 * FS + cdir(0, 1, 0) * 0.012 * FS, 0.08, 0.092, 0.112, _hd)
# arms
for sd in 'lr':
    ball(P(f'upperarm_{sd}'), 0.058); seg(P(f'upperarm_{sd}'), P(f'lowerarm_{sd}'), 0.05, 0.04)
    ball(P(f'lowerarm_{sd}'), 0.042); seg(P(f'lowerarm_{sd}'), P(f'hand_{sd}'), 0.04, 0.03); ball(P(f'hand_{sd}'), 0.031)
    # palm: a firm block from wrist to knuckles
    _w, _k = P(f'hand_{sd}'), P(f'middle_01_{sd}'); _ac = P(f'index_01_{sd}') - P(f'pinky_01_{sd}'); _ln = _k - _w; _nz = _ln.cross(_ac)
    slab((_w + _k) / 2, _ac, _ln, _nz, 0.085, (_ln.length / FS) * 1.05, 0.032)
    for f in ('index', 'middle', 'ring', 'pinky'):     # three hard segments per finger, knuckle balls between
        rr = {'index': 0.0095, 'middle': 0.01, 'ring': 0.0093, 'pinky': 0.0082}[f]
        pts = [P(f'{f}_01_{sd}'), P(f'{f}_02_{sd}'), P(f'{f}_03_{sd}'), P(f'{f}_03_{sd}', 'tail')]
        for j in range(3):
            seg(pts[j], pts[j + 1], rr * (1 - 0.08 * j), rr * (0.92 - 0.08 * j)); ball(pts[j], rr * (1.05 - 0.08 * j))
        ball(pts[3], rr * 0.72)
    tp = [P(f'thumb_01_{sd}'), P(f'thumb_02_{sd}'), P(f'thumb_03_{sd}'), P(f'thumb_03_{sd}', 'tail')]
    for j in range(3): seg(tp[j], tp[j + 1], 0.013 - 0.0015 * j, 0.012 - 0.0015 * j); ball(tp[j], 0.0135 - 0.0015 * j)
    ball(tp[3], 0.009)
for _b in ('pelvis','spine_01','spine_02','spine_03','neck_01','head','clavicle_l','upperarm_l','lowerarm_l','hand_l','middle_01_l','thigh_l'): log(_b, tuple(round(v, 2) for v in P(_b)), tuple(round(v, 2) for v in P(_b, 'tail')))

# ---------------- strings: ring at each fingertip, taut line to an eye-hook ----------------
def ring(c, axis, r=0.0105):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.005, major_segments=24, minor_segments=8, location=c)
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
        ring(a + (b - a) * 0.45, ax, 0.029); tip = b + ax * 0.004
        top = eyehook(hk); rod(f'str_{f}_{sd}', tip, top, 0.0032, M_STR)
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
    outline.append((math.cos(t) * rx * j, 0.85 + math.sin(t) * rz * j))
torn('paper_red', [(x * 0.985, z) for x, z in outline], -0.42, M_RED)
torn('paper_edge', [(x * 1.0 + (random.random() - 0.5) * 0.004, z + (random.random() - 0.5) * 0.006) for x, z in outline], -0.415, M_PAPER)

# ---------------- light ----------------
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)
def area(name, loc, look, size, E, col):
    l = bpy.data.lights.new(name, 'AREA'); l.size = size; l.energy = E; l.color = lin(col)[:3]
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, -1)).rotation_difference((Vector(look) - Vector(loc)).normalized()); return o
area('rimL', (-2.8, 2.2, 3.0), (0, 0.8, 1.4), 2.0, 900, 0x39ff2e)
area('rimR', (2.8, 2.2, 3.0), (0, 0.8, 1.4), 2.0, 900, 0x39ff2e)
FIGC = bpy.data.collections.new('FIG'); sc.collection.children.link(FIGC)
for o in bpy.data.objects:
    if o.type == 'MESH' and M_FIG.name in [m.name for m in o.data.materials]: FIGC.objects.link(o)
for nm in ('rimL', 'rimR'): bpy.data.objects[nm].light_linking.receiver_collection = FIGC    # green light only on the figure
area('figfill', (0, -3.0, 3.6), (0, 0.8, 1.6), 2.0, 70, 0x5cff4a)
bpy.data.objects['figfill'].light_linking.receiver_collection = FIGC
area('bankkey', (1.2, -3.6, 0.6), (0, -0.95, 0.95), 2.0, 260, 0xffd8a0)
area('bankfill', (-1.6, -3.0, 2.0), (0, -0.95, 1.0), 1.6, 90, 0xffe6c8)

# ---------------- camera: straight on, so the bank's perspective is honest ----------------
cd = bpy.data.cameras.new('cam'); cd.lens = 42; cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, -5.6, 1.22); look = Vector((0, -0.95, 1.22))
cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = (look - cam.location).to_track_quat('-Z', 'Y')
cd.dof.use_dof = True; cd.dof.focus_object = None; cd.dof.focus_distance = (Vector((0, -0.95, 0.95)) - cam.location).length; cd.dof.aperture_fstop = 11

r = sc.render; r.resolution_x, r.resolution_y = 1920, 1080; r.resolution_percentage = 100
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Punchy'
if PREVIEW:
    r.engine = 'CYCLES'; sc.cycles.samples = 12; sc.cycles.use_denoising = True
    r.resolution_percentage = int(os.environ.get('PCT', '40'))
else:
    r.engine = 'CYCLES'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'
r.image_settings.file_format = 'PNG'; r.filepath = os.path.join(OUT, 'puppet_bank.png')
bpy.ops.render.render(write_still=True); log('wrote', r.filepath)
