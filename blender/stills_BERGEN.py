# Bergen as a white architectural model, Hotel Hordaheimen (C. Sundts gate 18) picked out in warm wood (user 2026-12-19).
# Data: Kartverket / Geonorge national height model (NHM DOM + DTM, 1 m) and Matrikkelen parcel 165/49, both CC BY 4.0,
# cleaned by /root/isdal-v2/bergen/prep_bergen.py into data/bergen_model.npz (heights in dm, classes, tree crowns, hotel outline).
# Scale 1:500 (1 m -> 2 mm), so the camera, depth of field and light behave like a real table model.
import bpy, bmesh, math, os, sys, json, numpy as np
from mathutils import Vector, Matrix, Quaternion
argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]; SAMPLES = int(argv[3]) if len(argv) > 3 else 128
HERE = os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1]))
DS = int(os.environ.get('DS', '1'))                     # local tests: DS=2/4 thins the grid
def log(*a): print('[isd]', *a, flush=True)
ONLY = os.environ.get('SHOTS', 'b01').split(',')
DUSK = any(k.startswith(('h4', 'd')) for k in ONLY) or os.environ.get('DUSK') == '1'   # 2026-12-21: street shots at dusk
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; r = sc.render
SC = 0.002
D = np.load(os.path.join(HERE, 'data', 'bergen_vec.npz'))    # sharp traced city (prep_vector.py)
T = D['trees']
log('mesh', len(D['V']), 'verts', len(D['F']), 'tris', 'trees', len(T))

def lin(hexv):
    c = [((hexv >> s) & 255) / 255 for s in (16, 8, 0)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1,)
def mat(name, rgb, rough=0.6, bump=0.0, sheen=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = lin(rgb); b.inputs['Roughness'].default_value = rough
    if sheen: b.inputs['Sheen Weight'].default_value = sheen
    if bump:
        n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 900; n.inputs['Detail'].default_value = 6
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.0004
        nt.links.new(n.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m
M_GRASS = mat('model_grass', 0x8a9e6c, 0.95, 0.8, 0.3)   # flocked model grass (user 2026-12-19: open ground as grass)
M_ROAD = mat('road', 0x505357, 0.8, 0.15)                 # asphalt
M_PAVE = mat('paving', 0xcbc6bc, 0.8, 0.2)                # pavements, footpaths, quays
M_BLD = mat('card_blocks', 0xf1f0ec, 0.7, 0.2)
M_WATER = mat('water_card', 0x8b9aa6, 0.45, 0.05)        # harbour: pale slate card, faint sheen
M_TREE = mat('model_trees', 0x3d6337, 0.9, 1.0)              # dark green tree clumps (London-model ref, 2026-12-20)
M_BLD2 = mat('card_blocks_grey', 0xe0e0dd, 0.7, 0.2)
M_BLD3 = mat('card_blocks_warm', 0xd8d3ca, 0.7, 0.2)
M_BASE = mat('base_edge', 0xe9e7e2, 0.8)
# hotel: warm birch ply - fine grain + soft rings
M_WOOD = bpy.data.materials.new('hotel_wood'); M_WOOD.use_nodes = True; nt = M_WOOD.node_tree; b = nt.nodes['Principled BSDF']
w = nt.nodes.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value = 140; w.inputs['Distortion'].default_value = 6; w.inputs['Detail'].default_value = 4
ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color = lin(0xb9824f); ramp.color_ramp.elements[1].color = lin(0xd9a56c)
nt.links.new(w.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.55

# ---- people (user 2026-12-21): white crayon-textured model figures walking on the hotel footpath ----
# bodies: the film's own MPFB passers-by (scene/chars_street, CC0 bodies + CC0/CC BY clothes), every surface one waxy white crayon
CHARS = argv[1] if len(argv) > 1 and os.path.isdir(argv[1]) else os.path.join(HERE, '..', 'scene', 'chars')
M_CRAY = bpy.data.materials.new('white_crayon'); M_CRAY.use_nodes = True; nt = M_CRAY.node_tree; cb = nt.nodes['Principled BSDF']
_tc = nt.nodes.new('ShaderNodeTexCoord')
# visible hand crayon (user 2026-12-21): wobbly diagonal hatching lines broken into strokes, grey paper showing between them
_hm = nt.nodes.new('ShaderNodeMapping'); _hm.inputs['Rotation'].default_value = (0.0, 0.62, 0.45); nt.links.new(_tc.outputs['Object'], _hm.inputs['Vector'])
_hw = nt.nodes.new('ShaderNodeTexWave'); _hw.wave_type = 'BANDS'; _hw.bands_direction = 'X'
_hw.inputs['Scale'].default_value = 22; _hw.inputs['Distortion'].default_value = 2.5; _hw.inputs['Detail'].default_value = 3; _hw.inputs['Detail Scale'].default_value = 2
nt.links.new(_hm.outputs['Vector'], _hw.inputs['Vector'])
_hn = nt.nodes.new('ShaderNodeTexNoise'); _hn.inputs['Scale'].default_value = 7; _hn.inputs['Detail'].default_value = 3
nt.links.new(_tc.outputs['Object'], _hn.inputs['Vector'])                                   # where the crayon pressed harder / lighter
_hr = nt.nodes.new('ShaderNodeValToRGB'); _hr.color_ramp.elements[0].position = 0.42; _hr.color_ramp.elements[1].position = 0.62
nt.links.new(_hw.outputs['Fac'], _hr.inputs['Fac'])
_hp = nt.nodes.new('ShaderNodeMath'); _hp.operation = 'MULTIPLY'; nt.links.new(_hr.outputs['Color'], _hp.inputs[0])
_hc = nt.nodes.new('ShaderNodeMapRange'); _hc.inputs['From Min'].default_value = 0.3; _hc.inputs['From Max'].default_value = 0.7
_hc.inputs['To Min'].default_value = 0.55; _hc.inputs['To Max'].default_value = 1.0; nt.links.new(_hn.outputs['Fac'], _hc.inputs['Value']); nt.links.new(_hc.outputs['Result'], _hp.inputs[1])
_gr = nt.nodes.new('ShaderNodeTexNoise'); _gr.inputs['Scale'].default_value = 600; _gr.inputs['Detail'].default_value = 4   # waxy grain
_gk = nt.nodes.new('ShaderNodeMath'); _gk.operation = 'MULTIPLY_ADD'; _gk.inputs[1].default_value = 0.25
nt.links.new(_gr.outputs['Fac'], _gk.inputs[0]); nt.links.new(_hp.outputs['Value'], _gk.inputs[2])
_cr = nt.nodes.new('ShaderNodeValToRGB'); _cr.name = 'crayon_color'; _cr.color_ramp.elements[0].position = 0.3; _cr.color_ramp.elements[1].position = 0.75
_cr.color_ramp.elements[0].color = lin(0xd2cbbd); _cr.color_ramp.elements[1].color = lin(0xfdfcf8)
nt.links.new(_gk.outputs['Value'], _cr.inputs['Fac']); nt.links.new(_cr.outputs['Color'], cb.inputs['Base Color'])
_bp = nt.nodes.new('ShaderNodeBump'); _bp.inputs['Strength'].default_value = 0.45; _bp.inputs['Distance'].default_value = 0.005
nt.links.new(_gk.outputs['Value'], _bp.inputs['Height']); nt.links.new(_bp.outputs['Normal'], cb.inputs['Normal'])
cb.inputs['Roughness'].default_value = 0.7
try: cb.inputs['Sheen Weight'].default_value = 0.25
except Exception: pass
M_RED = M_CRAY.copy(); M_RED.name = 'crimson_crayon'                 # the Isdal Woman: same crayon, muted crimson (user 2026-12-21)
_rr = M_RED.node_tree.nodes['crayon_color'].color_ramp; _rr.elements[0].color = lin(0x8c2329); _rr.elements[1].color = lin(0xd24a50)
def cdir(arm, left, fwd, up): return (arm.matrix_world.to_3x3().normalized() @ Vector((left, -fwd, up))).normalized()
CHILD = {'upperarm_l': 'lowerarm_l', 'lowerarm_l': 'hand_l', 'hand_l': 'middle_01_l', 'upperarm_r': 'lowerarm_r', 'lowerarm_r': 'hand_r', 'hand_r': 'middle_01_r',
         'thigh_l': 'calf_l', 'calf_l': 'foot_l', 'thigh_r': 'calf_r', 'calf_r': 'foot_r', 'foot_l': 'ball_l', 'foot_r': 'ball_r'}
def aim(arm, b, d):
    bpy.context.view_layer.update()
    pb = arm.pose.bones.get(b); ch = arm.pose.bones.get(CHILD.get(b, ''))
    if pb is None or ch is None: return
    mw = arm.matrix_world; cur = (mw @ ch.head - mw @ pb.head).normalized()
    R = mw.to_3x3().normalized(); qa = R.inverted() @ cur.rotation_difference(d).to_matrix() @ R
    M = pb.matrix.copy(); pb.matrix = Matrix.Translation(M.to_translation()) @ (qa @ M.to_3x3()).to_4x4()
def walk_pose(arm, k, sz=1.0):
    f, b_ = ('l', 'r') if k > 0 else ('r', 'l'); sg = {'l': 1, 'r': -1}
    aim(arm, f'thigh_{f}', cdir(arm, sg[f] * 0.04, 0.42 * sz, -1)); aim(arm, f'calf_{f}', cdir(arm, sg[f] * 0.03, 0.14 * sz, -1)); aim(arm, f'foot_{f}', cdir(arm, 0, 1, -0.45))
    aim(arm, f'thigh_{b_}', cdir(arm, sg[b_] * 0.04, -0.30 * sz, -1)); aim(arm, f'calf_{b_}', cdir(arm, sg[b_] * 0.03, -0.75 * sz, -1)); aim(arm, f'foot_{b_}', cdir(arm, 0, 0.55, -1))
    aim(arm, f'upperarm_{b_}', cdir(arm, sg[b_] * 0.13, 0.30 * sz, -1)); aim(arm, f'lowerarm_{b_}', cdir(arm, sg[b_] * 0.08, 0.65 * sz, -1)); aim(arm, f'hand_{b_}', cdir(arm, sg[b_] * 0.05, 0.55, -1))
    aim(arm, f'upperarm_{f}', cdir(arm, sg[f] * 0.13, -0.26 * sz, -1)); aim(arm, f'lowerarm_{f}', cdir(arm, sg[f] * 0.08, -0.12 * sz, -1)); aim(arm, f'hand_{f}', cdir(arm, sg[f] * 0.05, 0.0, -1))
    bpy.context.view_layer.update()
def _prim(kind, loc, scale, rot, mat, **kw):
    (bpy.ops.mesh.primitive_cube_add if kind == 'cube' else bpy.ops.mesh.primitive_cylinder_add if kind == 'cyl' else bpy.ops.mesh.primitive_cone_add)(**kw)
    o = bpy.context.object; o.location = loc; o.scale = scale; o.rotation_euler = rot; o.data.materials.append(mat)
    if kind == 'cube': b = o.modifiers.new('bev', 'BEVEL'); b.width = 0.02; b.segments = 2
    for p in o.data.polygons: p.use_smooth = kind != 'cube'
    return o
def crowd_pose(arm, pose, mat, umb=None):
    """street extras, all built here (no outside assets): umbrella, pockets, briefcase, bag, standing at a window"""
    sg = {'l': 1, 'r': -1}; mw = arm.matrix_world; rot = arm.rotation_euler.copy(); out = []
    def hand(sd): bpy.context.view_layer.update(); return arm.matrix_world @ arm.pose.bones[f'hand_{sd}'].tail
    def arm_down(sd, fwd=0.02):
        aim(arm, f'upperarm_{sd}', cdir(arm, sg[sd] * 0.16, fwd, -1)); aim(arm, f'lowerarm_{sd}', cdir(arm, sg[sd] * 0.1, fwd + 0.02, -1)); aim(arm, f'hand_{sd}', cdir(arm, sg[sd] * 0.05, 0, -1))
    def pocket(sd):
        aim(arm, f'upperarm_{sd}', cdir(arm, sg[sd] * 0.12, -0.08, -1)); aim(arm, f'lowerarm_{sd}', cdir(arm, sg[sd] * 0.12, 0.45, -0.75)); aim(arm, f'hand_{sd}', cdir(arm, sg[sd] * 0.05, 0.3, -1))
    if pose == 'umbrella':                                  # right hand up at the chest, stick up, canopy over the head
        aim(arm, 'upperarm_r', cdir(arm, -0.22, 0.3, -1)); aim(arm, 'lowerarm_r', cdir(arm, 0.25, 0.55, 0.85)); aim(arm, 'hand_r', cdir(arm, 0.05, 0.2, 1))
        pocket('l'); h = hand('r')
        out.append(_prim('cyl', h + Vector((0, 0, 0.3)), (0.016, 0.016, 0.4), (0, 0, 0), mat, vertices=8))          # handle: hand to canopy
        out.append(_prim('cone', h + Vector((0, 0, 0.62)), (0.55, 0.55, 0.3), (0, 0, rot.z), umb or mat, vertices=10, depth=1.0, radius1=1.0, radius2=0.0))   # domed canopy, rim just above the head
    elif pose == 'pockets':                                 # collar-up walker, both hands in the coat pockets
        pocket('l'); pocket('r')
    elif pose in ('briefcase', 'bag'):                      # one arm straight down carrying it
        arm_down('r'); h = hand('r')
        sx, sy, sz_ = (0.09, 0.42, 0.3) if pose == 'briefcase' else (0.12, 0.3, 0.34)
        out.append(_prim('cube', h + Vector((0, 0, -sz_ / 2 + 0.02)), (sx, sy, sz_), rot, mat, size=1))
    elif pose == 'stand':                                   # stopped, looking into a lit window, hands behind the back
        for sd in ('l', 'r'):
            aim(arm, f'thigh_{sd}', cdir(arm, sg[sd] * 0.07, 0.02, -1)); aim(arm, f'calf_{sd}', cdir(arm, sg[sd] * 0.05, 0, -1)); aim(arm, f'foot_{sd}', cdir(arm, sg[sd] * 0.15, 1, -0.5))
            aim(arm, f'upperarm_{sd}', cdir(arm, sg[sd] * 0.1, -0.25, -1)); aim(arm, f'lowerarm_{sd}', cdir(arm, -sg[sd] * 0.45, -0.45, -0.3))
    bpy.context.view_layer.update()
    for o in out: o.parent = None
    return out
proot = bpy.data.objects.new('people_root', None); sc.collection.objects.link(proot); proot.scale = (SC, SC, SC)
_GV = D['V']; _GF = D['F']; _GM = D['M']; _pv = np.isin(_GM, (4, 5)); _GC = _GV[_GF[_pv]].mean(1)
def ground_at(x, y):                                     # top of the paving / road under (x, y), from the traced city data
    d2 = (_GC[:, 0] - x) ** 2 + (_GC[:, 1] - y) ** 2; i = np.argsort(d2)[:6]
    return float(_GC[i, 2].max()) if d2[i[0]] < 4 else _HJ0['ground'] + 0.14
_HJ0 = json.load(open(os.path.join(HERE, 'data', 'hotel_hordaheimen.json')))
WALKERS = []                                             # every walker, for the motion scripts (arm, objects, heading, stride)
def walker(name, s_, d_, heading, k, mat_=None, path=None, cases=False, side=0.0, at=None, face=None, sz=None, only=None, pose='walk', scl=1.0, umb=None):
    path = path or os.path.join(CHARS, '..', 'chars_street', name + '.glb')
    if not os.path.exists(path): log('no figure', path); return
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]; arm = next(o for o in objs if o.type == 'ARMATURE'); dead = []
    for o in objs:
        if o.type != 'MESH': continue
        nm = o.name.lower()
        if nm.startswith('icosphere') or 'eyebrow' in nm or 'eyelash' in nm: dead.append(o); continue
        o.data.materials.clear(); o.data.materials.append(mat_ or M_CRAY)
        for p in o.data.polygons: p.use_smooth = True
    for o in dead: objs.remove(o); bpy.data.objects.remove(o)
    x, y = (_m0 + _t0 * s_ + _o0 * d_) if at is None else at[:2]; z = ground_at(x, y) if at is None else at[2] + 0.05
    dx, dy = (_t0 * heading + _o0 * side) if face is None else face
    arm.rotation_mode = 'XYZ'; arm.location = (x, y, z - 0.05); arm.rotation_euler = (0, 0, math.atan2(dx, -dy))
    bpy.context.view_layer.update(); walk_pose(arm, k, sz if sz is not None else (0.8 if cases else 1.0))
    arm.scale = (scl, scl, scl); bpy.context.view_layer.update()
    if pose != 'walk': objs += crowd_pose(arm, pose, mat_ or M_CRAY, umb)
    if cases:                                                   # arms down, a suitcase in each hand
        for sd in ('l', 'r'):
            sg = 1 if sd == 'l' else -1
            aim(arm, f'upperarm_{sd}', cdir(arm, sg * 0.2, 0.02, -1)); aim(arm, f'lowerarm_{sd}', cdir(arm, sg * 0.12, 0.03, -1)); aim(arm, f'hand_{sd}', cdir(arm, sg * 0.05, 0.0, -1))
        bpy.context.view_layer.update()
        for sd in ('l', 'r'):
            hb = arm.pose.bones[f'hand_{sd}']; hp = arm.matrix_world @ hb.tail
            bpy.ops.mesh.primitive_cube_add(size=1); cs = bpy.context.object; cs.name = f'suitcase_{sd}'
            cs.scale = (0.14, 0.5, 0.36); cs.rotation_euler = arm.rotation_euler.copy()
            sg = 1 if sd == 'l' else -1; side_v = arm.matrix_world.to_3x3().normalized() @ Vector((sg * 0.09, 0, 0))
            cs.location = hp + side_v * 0.2 + Vector((0, 0, -0.2)); bm_ = cs.modifiers.new('bev', 'BEVEL'); bm_.width = 0.025; bm_.segments = 3
            cs.data.materials.append(mat_ or M_CRAY); objs.append(cs)
    arm.parent = proot; arm.matrix_parent_inverse = Matrix.Identity(4)
    for o in objs:
        if o.parent is None and o is not arm: o.parent = proot
    if only:
        for o in objs: o['only'] = only
    WALKERS.append(dict(arm=arm, objs=objs, face=(dx, dy), k=k, sz=sz if sz is not None else (0.8 if cases else 1.0), only=only, name=name))
    log('walker', name, round(x, 1), round(y, 1), round(z, 2)); return objs
_PO = np.array(_HJ0['outline'])[:, :2]; _Le = [np.linalg.norm(_PO[(i + 1) % len(_PO)] - _PO[i]) for i in range(len(_PO))]; _ei = int(np.argmax(_Le))
_a0, _b0 = _PO[_ei], _PO[(_ei + 1) % len(_PO)]; _t0 = (_b0 - _a0) / np.linalg.norm(_b0 - _a0); _o0 = np.array([_t0[1], -_t0[0]])
_mid0 = (_a0 + _b0) / 2; _pp = _mid0 + _o0 * 0.5
def _inside(P, q):
    c = False; n = len(P)
    for i in range(n):
        x1, y1 = P[i]; x2, y2 = P[(i + 1) % n]
        if (y1 > q[1]) != (y2 > q[1]) and q[0] < (x2 - x1) * (q[1] - y1) / (y2 - y1) + x1: c = not c
    return c
if _inside(_PO, _pp): _o0 = -_o0
_m0 = _mid0
_L0 = float(np.linalg.norm(_b0 - _a0)); _nb = max(1, int((_L0 - 1.6) / 2.7)); _st0 = (_L0 - 1.6) / _nb
DOOR_S = float(0.8 + _st0 * (_nb // 2 + 0.5) - _L0 / 2)                 # the main door, along the long front from its middle
if os.environ.get('NOPEOPLE') != '1':
    _D0 = _m0 + _t0 * DOOR_S; _GZ = _HJ0['ground']                     # the main door, on the facade line, at floor level
    def _lob(u, v): return _D0 + _t0 * u - _o0 * v                     # lobby frame: u along the front, v into the building
    # shot 41: at the reception desk, side on, paying; the clerk behind the desk; her suitcases at her feet
    walker('woman', 0, 0, 1, 1, mat_=M_RED, path=os.path.join(CHARS, 'woman.glb'), at=(*_lob(-2.0, 3.85), _GZ), face=-_o0, sz=0.06, only='h41')
    walker('pa_m3', 0, 0, 1, 1, at=(*_lob(-2.0, 5.3), _GZ), face=_o0, sz=0.04, only='h41')
    for du in (-0.42, 0.42):
        bpy.ops.mesh.primitive_cube_add(size=1); cs = bpy.context.object; cs.name = 'desk_case'; cs['only'] = 'h41'
        q = _lob(-2.0 + du, 3.35); cs.location = (q[0], q[1], _GZ + 0.19); cs.scale = (0.5, 0.15, 0.37)
        cs.rotation_euler = (0, 0, math.atan2(_t0[1], _t0[0])); bv = cs.modifiers.new('bev', 'BEVEL'); bv.width = 0.025; bv.segments = 3
        cs.data.materials.append(M_RED); cs.parent = proot
    # shot 42: stepping out of the open main door onto the footpath with both suitcases
    walker('woman', 0, 0, 1, 1, mat_=M_RED, path=os.path.join(CHARS, 'woman.glb'), cases=True, at=(*(_D0 + _o0 * 1.0 + _t0 * 0.45), ground_at(*(_D0 + _o0 * 1.0 + _t0 * 0.45))), face=_o0 * 0.6 + _t0 * 0.8, only='h42')   # just out, clear of the open leaf
    # varied street extras (user 2026-12-23: walkers looked repetitive): each a different pose, prop, height and stride
    for nm_, s_, d_, hd, k, ps, sc_, st in (('pa_f1', 9.0, 1.5, -1, 1, 'umbrella', 0.97, 0.8), ('pa_m2', DOOR_S - 6.5, 2.2, 1, -1, 'briefcase', 1.05, 1.0),
                               ('pa_m1', DOOR_S - 3.5, 1.5, -1, -1, 'pockets', 1.0, 0.65), ('pa_f3', -3.5, 2.1, -1, 1, 'umbrella', 1.02, 0.9),
                               ('pa_m3', -8.0, 1.05, 0, 1, 'stand', 0.96, 1.0), ('pa_f2', -12.0, 1.9, -1, -1, 'bag', 0.94, 0.75),
                               ('pa_m2', DOOR_S - 15.0, 2.5, 1, 1, 'umbrella', 0.99, 0.85)):
        if ps == 'stand': walker(nm_, s_, d_, 1, k, pose=ps, scl=sc_, face=-_o0)
        else: walker(nm_, s_, d_, hd, k, pose=ps, scl=sc_, sz=st)

# ---- city: traced buildings (flat roofs, vertical walls), draped roads / kerbed pavements / grass, quay walls ----
V = D['V'] * SC; Fc = D['F']; Mi = D['M'].astype('int32')
me = bpy.data.meshes.new('bergen')
me.vertices.add(len(V)); me.vertices.foreach_set('co', V.reshape(-1))
me.loops.add(Fc.size); me.loops.foreach_set('vertex_index', Fc.reshape(-1))
me.polygons.add(len(Fc)); me.polygons.foreach_set('loop_start', np.arange(0, Fc.size, 3, dtype='int32')); me.polygons.foreach_set('loop_total', np.full(len(Fc), 3, 'int32'))
me.polygons.foreach_set('material_index', Mi)
me.update(calc_edges=True); me.validate()
for m in (M_GRASS, M_BLD, M_WATER, M_BASE, M_ROAD, M_PAVE, M_BLD2, M_BLD3): me.materials.append(m)
city = bpy.data.objects.new('bergen', me); sc.collection.objects.link(city)
x0, y0, x1, y1 = [float(v) * SC for v in D['extent']]
BZ = -0.012
bpy.ops.mesh.primitive_cube_add(size=1); wt = bpy.context.object; wt.name = 'harbour_water'
wt.scale = (x1 - x0, y1 - y0, (-1.0 - 0) * SC - BZ); wt.location = ((x0 + x1) / 2, (y0 + y1) / 2, (BZ + -1.0 * SC) / 2); wt.data.materials.append(M_WATER)
bpy.ops.mesh.primitive_cube_add(size=1); bp_ = bpy.context.object; bp_.name = 'model_base'
bp_.scale = (x1 - x0 + 0.02, y1 - y0 + 0.02, 0.03); bp_.location = ((x0 + x1) / 2, (y0 + y1) / 2, BZ - 0.015); bp_.data.materials.append(M_BASE)
log('city mesh', len(me.vertices), 'verts')

# ---- waterfront (user 2026-12-20): old-Bergen terraces - each block split into narrow gabled houses, pitched roofs,
#      gables to the water, small-paned windows, doors to the street, the odd little balcony ----
M_WIN = mat('model_windows', 0x3b4046, 0.35)
M_ROOF = mat('model_roofs', 0xcfc9c0, 0.75, 0.2)
WF = D['wf'] if 'wf' in D.files else np.zeros((0, 14), 'float32')
# 1) cut the flat traced blocks out of the city mesh where the houses go
if len(WF):
    Vr = D['V']; cen = Vr[Fc].mean(1)[:, :2]; isb = np.isin(Mi, (1, 6, 7)); kill = np.zeros(len(Fc), bool)
    for row in WF:
        cc = row[:8].reshape(4, 2); c0 = cc.mean(0); inside = isb.copy()
        for e in range(4):
            a_, b_ = cc[e], cc[(e + 1) % 4]; nrm = np.array([-(b_ - a_)[1], (b_ - a_)[0]]); nrm /= np.linalg.norm(nrm)
            if np.dot(c0 - a_, nrm) < 0: nrm = -nrm
            inside &= ((cen - a_) @ nrm) > -0.15
        kill |= inside
    bm_ = bmesh.new(); bm_.from_mesh(me); bm_.faces.ensure_lookup_table()
    bmesh.ops.delete(bm_, geom=[bm_.faces[i] for i in np.nonzero(kill)[0]], context='FACES'); bm_.to_mesh(me); bm_.free()
    log('removed flat waterfront faces', int(kill.sum()))
# 2) houses
HV, HF, HM, HL = [], [], [], []      # HL: per face, when its window lamp comes on (s); -1 = stays dark
def poly(pts, m):
    HF.append([sum(len(v) for v in HV) + i for i in range(len(pts))]); HV.append(np.asarray(pts, 'float32')); HM.append(m); HL.append(-1.0)
_cube = np.array([[x, y, z] for z in (0, 1) for y in (-.5, .5) for x in (-.5, .5)], 'float32')
_cf = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]]
def obox(o, t, n, s, d, z, w, dep, hh, m):
    c = _cube * np.array([w, dep, hh], 'float32')
    P = o[None, :2] + (s + c[:, 0:1]) * t[None] + (d + c[:, 1:2]) * n[None]
    P = np.column_stack([P, z + c[:, 2]]); base = sum(len(v) for v in HV); HV.append(P)
    lt = -1.0
    if m == 1:                                               # dusk (user 2026-12-29): windows lit at random, some already on, more come on during the shot
        q = _rl.random(); lt = 0.0 if q < 0.22 else (_rl.uniform(0.3, 5.0) if q < 0.42 else -1.0)
    for f in _cf: HF.append([base + i for i in f]); HM.append(m); HL.append(lt)
rngh = np.random.default_rng(9); nh = 0
import random as _rnd; _rl = _rnd.Random(29)
def facade(o, t, n, s0, wdt, zb, nfl, door, balc, gable_z=None):
    """windows on a wall that runs along t from s0 to s0+wdt, outward normal n"""
    ncol = max(1, int((wdt - 0.8) // 2.0)); st = wdt / ncol; mid = ncol // 2
    for ci in range(ncol):
        sx = s0 + st * (ci + 0.5)
        if door and ci == mid: obox(o, t, n, sx, 0.03, zb, 1.1, 0.12, 2.3, 1); obox(o, t, n, sx, 0.25, zb + 2.45, 1.5, 0.5, 0.1, 2)
        else: obox(o, t, n, sx, 0.03, zb + 0.9, 0.9, 0.12, 1.4, 1)
        for f in range(1, nfl):
            obox(o, t, n, sx, 0.03, zb + 0.9 + 2.9 * f, 0.9, 0.12, 1.5, 1)
    if balc and nfl >= 3:                                                    # one small balcony on the 2nd floor
        zf = zb + 2.9; obox(o, t, n, s0 + wdt / 2, 0.45, zf, 2.0, 0.9, 0.14, 0); obox(o, t, n, s0 + wdt / 2, 0.87, zf + 0.14, 2.0, 0.05, 0.9, 0)
    if gable_z is not None: obox(o, t, n, s0 + wdt / 2, 0.03, gable_z, 0.8, 0.12, 1.1, 1)   # attic window in the gable
for row in WF:
    cc = row[:8].reshape(4, 2).astype('float64'); zb = float(row[8]); hmax = float(row[9]); wat = row[10:14] > 0.5; c0 = cc.mean(0)
    L = [np.linalg.norm(cc[(e + 1) % 4] - cc[e]) for e in range(4)]
    cand = [e for e in range(4) if wat[e]] or list(range(4)); e0 = max(cand, key=lambda e: L[e])
    if max(L) / max(min(L), 0.1) > 2.2 and min(L) < 7:                         # slender block: gable at the narrow end
        e0 = min(range(4), key=lambda e: (L[e], not wat[e]))
    a = cc[e0]; b = cc[(e0 + 1) % 4]; W = L[e0]; t = (b - a) / W; n_in = np.array([-t[1], t[0]])
    if np.dot(c0 - a, n_in) < 0: n_in = -n_in
    D0 = L[(e0 + 1) % 4]
    if W < 2.5 or D0 < 2.5: continue
    # split along the front into houses 6-10 m wide
    cuts = [0.0]
    while W - cuts[-1] > 11: cuts.append(cuts[-1] + float(rngh.uniform(6.0, 10.0)))
    cuts.append(W)
    segs = [(0.0, D0)] if D0 <= 18 else [(0.0, D0 * 0.5 - 0.12), (D0 * 0.5 + 0.12, D0 - (D0 * 0.5 + 0.12))]
    for k in range(len(cuts) - 1):
        u0, u1 = cuts[k] + 0.12, cuts[k + 1] - 0.12; w = u1 - u0
        if w < 2.3: continue
        for di, (vo, Dp) in enumerate(segs):
            nreal = int(round((hmax - zb - 2.0) / 2.9))                                  # floors the scan says (roof minus pitch)
            nfl = int(np.clip(nreal + rngh.integers(-1, 1), 2, 6)); eave = zb + 0.6 + 2.9 * nfl
            ridge = eave + (w / 2) * math.tan(math.radians(rngh.uniform(38, 48)))
            P = lambda u, v, z, vo=vo: (*(a + t * u + n_in * (v + vo)), z)
            z0 = zb - 0.4; um = (u0 + u1) / 2; mt = int(rngh.choice([0, 3, 4], p=[0.6, 0.25, 0.15]))
            # walls
            poly([P(u0, 0, z0), P(u1, 0, z0), P(u1, 0, eave), P(um, 0, ridge), P(u0, 0, eave)], mt)        # front gable
            poly([P(u1, Dp, z0), P(u0, Dp, z0), P(u0, Dp, eave), P(um, Dp, ridge), P(u1, Dp, eave)], mt)    # back gable
            poly([P(u0, Dp, z0), P(u0, 0, z0), P(u0, 0, eave), P(u0, Dp, eave)], mt)
            poly([P(u1, 0, z0), P(u1, Dp, z0), P(u1, Dp, eave), P(u1, 0, eave)], mt)
            # roof with a small overhang, two slopes + thickness edge
            oh = 0.35; dz = oh * (ridge - eave) / (w / 2)
            poly([P(u0 - oh, -oh, eave - dz), P(u0 - oh, Dp + oh, eave - dz), P(um, Dp + oh, ridge + 0.05), P(um, -oh, ridge + 0.05)], 2)
            poly([P(um, -oh, ridge + 0.05), P(um, Dp + oh, ridge + 0.05), P(u1 + oh, Dp + oh, eave - dz), P(u1 + oh, -oh, eave - dz)], 2)
            poly([P(u0 - oh, -oh, eave - dz - 0.18), P(um, -oh, ridge - 0.13), P(um, -oh, ridge + 0.05), P(u0 - oh, -oh, eave - dz)], 2)
            poly([P(um, -oh, ridge - 0.13), P(u1 + oh, -oh, eave - dz - 0.18), P(u1 + oh, -oh, eave - dz), P(um, -oh, ridge + 0.05)], 2)
            # facades: front gable (water side: balcony, else door), back gable (street side: door)
            frontwat = bool(wat[e0])
            facade(a + n_in * vo, t, -n_in, u0, w, zb, nfl, door=not (frontwat and di == 0), balc=frontwat and di == 0 and rngh.random() < 0.5, gable_z=eave + 0.3)
            ob = a + n_in * (vo + Dp)
            facade(ob, t, n_in, u0, w, zb, nfl, door=True, balc=False, gable_z=eave + 0.3)
            for us_, nn_ in ((u0, -t), (u1, t)):                                     # side walls get windows too (user 2026-12-21)
                facade(a + t * us_ + n_in * vo, n_in, nn_, 0.0, Dp, zb, nfl, door=False, balc=False)
            nh += 1
if HV:
    BV = np.concatenate(HV) * SC
    fm = bpy.data.meshes.new('waterfront_houses'); fm.from_pydata(BV.tolist(), [], HF)
    for m in (M_BLD, M_WIN, M_ROOF, M_BLD2, M_BLD3): fm.materials.append(m)
    fm.polygons.foreach_set('material_index', np.array(HM, 'int32'))
    fm.attributes.new('lit_t', 'FLOAT', 'FACE').data.foreach_set('value', np.array(HL, 'float32')); fm.update(); fm.validate()
    sc.collection.objects.link(bpy.data.objects.new('waterfront_houses', fm))
log('waterfront blocks', len(WF), 'houses', nh)

# ---- Hotel Hordaheimen in detail (hotel_hordaheimen.py), built in real metres under a 1:500 parent ----
exec(open(os.path.join(HERE, 'hotel_hordaheimen.py')).read())
hcol = bpy.data.collections.new('hotel_hordaheimen'); sc.collection.children.link(hcol)
HOBJ = build_hotel(os.path.join(HERE, 'data', 'hotel_hordaheimen.json'), col=hcol)
hroot = bpy.data.objects.new('hotel_root', None); hcol.objects.link(hroot); hroot.scale = (SC, SC, SC)
for o in HOBJ: o.parent = hroot

# ---- trees (user 2026-12-20: not lollipops): thin trunk + a bushy crown of 5 jittered, leafy lobes ----
rng = np.random.default_rng(11)
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0); tv = np.array([v.co[:] for v in bm.verts], 'float32')
tf = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free()
T2 = T[::DS]; NT = len(T2); NL = 5
rad = T2[:, 4]; hgt_ = np.maximum(T2[:, 3], rad * 2.2)
base = np.stack([T2[:, 0], T2[:, 1], T2[:, 2]], 1)
hgt_ = np.minimum(hgt_, rad * 3.2)                                     # no tall sticks
cz = base[:, 2] + hgt_ * 0.58                                          # crown centre: crown fills the upper ~70%
off = rng.normal(0, 1, (NT, NL, 3)) * np.array([0.42, 0.42, 0.38]) * rad[:, None, None]
off[:, 0] = 0
lr = rad[:, None] * rng.uniform(0.6, 0.82, (NT, NL))
jit = 1 + rng.normal(0, 0.09, (NT, NL, len(tv)))                       # leafy, irregular lobe surfaces
LV = (np.stack([base[:, 0], base[:, 1], cz], 1)[:, None, None, :] + off[:, :, None, :]
      + tv[None, None, :, :] * (lr[:, :, None, None] * jit[..., None]) * np.array([1, 1, 1.05], 'float32'))
LV = (LV * SC).reshape(-1, 3)
LF = (tf[None, None] + (np.arange(NT * NL) * len(tv)).reshape(NT, NL)[:, :, None, None]).reshape(-1, 3)
tm = bpy.data.meshes.new('tree_crowns'); tm.from_pydata(LV.tolist(), [], LF.tolist()); tm.materials.append(M_TREE)
for p in tm.polygons: p.use_smooth = True
sc.collection.objects.link(bpy.data.objects.new('model_tree_crowns', tm))
# trunks: 5-sided prisms from the ground into the crown
ang = np.linspace(0, 2 * np.pi, 6)[:-1]; ring = np.stack([np.cos(ang), np.sin(ang)], 1)
tr_r = np.clip(rad * 0.09, 0.12, 0.3)
bot = base[:, None, :2] + ring[None] * tr_r[:, None, None]; top_z = cz
TVt = np.concatenate([np.concatenate([bot, np.repeat(base[:, None, 2:3], 5, 1)], 2),
                      np.concatenate([bot, np.repeat(top_z[:, None, None], 5, 1)], 2)], 1) * SC
TFt = np.array([[i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i] for i in range(5)])
TFt = (TFt[None] + (np.arange(NT) * 10)[:, None, None]).reshape(-1, 4)
M_TRUNK = mat('model_trunks', 0x5a4a3c, 0.8)
tk = bpy.data.meshes.new('tree_trunks'); tk.from_pydata(TVt.reshape(-1, 3).tolist(), [], TFt.tolist()); tk.materials.append(M_TRUNK)
sc.collection.objects.link(bpy.data.objects.new('model_tree_trunks', tk))
log('trees', NT)

# ---- table + room ----
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, BZ - 0.03)); tab = bpy.context.object; tab.name = 'table'
tab.data.materials.append(mat('table', 0x2a2522, 0.5))
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes['Background']; bg.inputs['Color'].default_value = lin(0xc9d0d6); bg.inputs['Strength'].default_value = 0.24
def lamp(name, kind, loc, rot, energy, size, col=0xffffff):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = lin(col)[:3]
    if kind == 'SUN': ld.angle = math.radians(size)
    else: ld.size = size
    o = bpy.data.objects.new(name, ld); o.location = loc; o.rotation_euler = [math.radians(x) for x in rot]; sc.collection.objects.link(o); return o
SUN = lamp('sun', 'SUN', (0, 0, 5), (58, 0, 215), 4.2, 2, 0xfff4e6)      # lower south-west sun: longer shadows show the height differences
lamp('sky_fill', 'AREA', (1.5, 2.5, 3.0), (-40, 0, 200), 120, 4, 0xdfe8f2)

# ---- dusk (film shots 42/44, user 2026-12-21): blue hour, sun gone, wet street, warm light spilling out of the hotel ----
if DUSK:
    bg.inputs['Color'].default_value = lin(0x3a5488); bg.inputs['Strength'].default_value = 1.3
    SUN.data.energy = 0.12; SUN.data.color = lin(0x8ea6d6)[:3]; SUN.data.angle = math.radians(8)
    sf = bpy.data.objects['sky_fill']; sf.data.energy = 90; sf.data.color = lin(0x6f8cc8)[:3]
    for m_, r0, r1, dk in ((M_ROAD, 0.3, 0.6, 0.6), (M_PAVE, 0.48, 0.8, 0.78)):   # damp after rain, not icy: patchy wet sheen (user: "too slippery")
        nt_ = m_.node_tree; b_ = nt_.nodes['Principled BSDF']
        b_.inputs['Base Color'].default_value = tuple(c * dk for c in b_.inputs['Base Color'].default_value[:3]) + (1,)
        nz = nt_.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 900.0; nz.inputs['Detail'].default_value = 6.0
        mr = nt_.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.38; mr.inputs['From Max'].default_value = 0.62
        mr.inputs['To Min'].default_value = r0; mr.inputs['To Max'].default_value = r1
        nt_.links.new(nz.outputs['Fac'], mr.inputs['Value']); nt_.links.new(mr.outputs['Result'], b_.inputs['Roughness'])
    lg = bpy.data.materials.get('hotel_lit_glass')
    if lg: lg.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 0.55
    nl = 0
    for cc_, out_, w_, h_, gf in HOTEL_LIT:                              # a warm lamp just inside every lit window, shining out
        ld = bpy.data.lights.new(f'win_{nl}', 'AREA'); ld.shape = 'RECTANGLE'; ld.size = w_ * 0.9 * SC; ld.size_y = h_ * 0.9 * SC
        ld.energy = (12 if gf else 5) * SC * SC; ld.color = lin(0xffb15e)[:3]; ld.spread = math.radians(120)
        ob = bpy.data.objects.new(f'win_{nl}', ld); sc.collection.objects.link(ob)
        ob.location = (cc_ - out_ * 0.08) * SC; ob.rotation_euler = out_.to_track_quat('-Z', 'Y').to_euler(); nl += 1
    # furnished rooms behind the ground-floor glass: a pendant bulb under a small shade, a table, half-drawn curtains
    M_FAB = mat('curtain', 0xb98a5a, 0.9, 0.0); M_DARK = mat('furniture', 0x3b2a1e, 0.6, 0.0)
    M_BULB = bpy.data.materials.new('bulb'); M_BULB.use_nodes = True; _bb = M_BULB.node_tree.nodes['Principled BSDF']
    _bb.inputs['Emission Color'].default_value = lin(0xffc27a); _bb.inputs['Emission Strength'].default_value = 25.0
    fb = {k: bmesh.new() for k in ('fab', 'dark', 'bulb', 'paper', 'rug')}
    def rbox(k, c, x, y, z, ax, ay):
        az = Vector((0, 0, 1)); vs = [fb[k].verts.new((c + ax * (sx * x / 2) + ay * (sy * y / 2) + az * (sz * z / 2)) * SC) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
        for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)): fb[k].faces.new([vs[i] for i in f])
    for i, (cc_, out_, t_, w_, h_, zb_) in enumerate(HOTEL_ROOMS):
        fl = Vector((cc_.x, cc_.y, zb_)); ceil_ = zb_ + h_ + 0.5
        bp = fl - out_ * 1.5 + t_ * (0.5 if i % 2 else -0.5) + Vector((0, 0, 1.45))   # low over the table, clear of the transom and mullion so it shows through the glass      # the bulb hangs in the room's middle
        rbox('dark', Vector((bp.x, bp.y, (bp.z + 0.12 + ceil_) / 2)), 0.015, 0.015, ceil_ - bp.z - 0.12, t_, out_)   # cord
        rbox('fab', bp + Vector((0, 0, 0.13)), 0.42, 0.42, 0.16, t_, out_)                     # fabric shade
        rbox('bulb', bp, 0.13, 0.13, 0.15, t_, out_)
        ld = bpy.data.lights.new(f'bulb_{i}', 'POINT'); ld.energy = 110 * SC * SC; ld.shadow_soft_size = 0.05 * SC; ld.color = lin(0xffb46b)[:3]
        ob = bpy.data.objects.new(f'bulb_{i}', ld); sc.collection.objects.link(ob); ob.location = (bp - Vector((0, 0, 0.03))) * SC
        # the same lamp throws a window-shaped pool onto the footpath outside (mullion shadows included)
        sd = bpy.data.lights.new(f'pool_{i}', 'SPOT'); sd.energy = 240 * SC * SC; sd.spot_size = math.radians(55); sd.spot_blend = 0.7
        sd.shadow_soft_size = 0.1 * SC; sd.color = lin(0xffb46b)[:3]; so = bpy.data.objects.new(f'pool_{i}', sd); sc.collection.objects.link(so)
        so.location = bp * SC; tg = Vector((cc_.x, cc_.y, _HJ0.get('ground', fl.z))) + out_ * 1.9
        so.rotation_euler = (tg - bp).to_track_quat('-Z', 'Y').to_euler()
        if zb_ > _HJ0.get('ground', 0) + 0.3 or h_ < 3.0:                                    # shops get a table; the door bay stays open (lobby)
            tc = fl - out_ * 1.6 + t_ * (0.5 if i % 2 else -0.5)
            rbox('dark', tc + Vector((0, 0, 0.74)), 0.9, 0.7, 0.04, t_, out_)
            for sx in (-1, 1):
                for sy in (-1, 1): rbox('dark', tc + t_ * (sx * 0.4) + out_ * (sy * 0.3) + Vector((0, 0, 0.37)), 0.04, 0.04, 0.74, t_, out_)
        for sx in (-1, 1):                                                                      # curtains, drawn to the sides
            rbox('fab', fl - out_ * 0.45 + t_ * (sx * (w_ / 2 - 0.12)) + Vector((0, 0, h_ / 2 + 0.1)), 0.3, 0.05, h_ + 0.2, t_, out_)
    if HOTEL_LOBBY:                                                     # reception: desk, key board, desk lamp, pendants, rug, banknotes
        LB = HOTEL_LOBBY; lt, lo = LB['t'], LB['out']
        def LP(u, v, z): return LB['door'] + lt * u - lo * v + Vector((0, 0, z))
        rbox('dark', LP(-2.0, 4.6, 0.53), 2.6, 0.6, 1.06, lt, lo); rbox('dark', LP(-2.0, 4.55, 1.09), 2.8, 0.78, 0.05, lt, lo)
        UE = -LB['w'] / 2                                                                   # the end wall the side view looks at
        rbox('dark', LP(UE + 0.03, 5.2, 1.85), 0.06, 1.7, 1.1, lt, lo)                     # key board behind the clerk
        for r_ in range(4):
            for c_ in range(7): rbox('paper', LP(UE + 0.08, 5.2 - 0.72 + c_ * 0.24, 1.45 + r_ * 0.26), 0.02, 0.05, 0.09, lt, lo)
        rbox('dark', LP(UE + 0.03, 3.3, 2.45), 0.05, 0.36, 0.36, lt, lo); rbox('paper', LP(UE + 0.06, 3.3, 2.45), 0.02, 0.3, 0.3, lt, lo)   # wall clock
        rbox('dark', LP(UE + 0.07, 3.3, 2.45), 0.02, 0.02, 0.12, lt, lo); rbox('dark', LP(UE + 0.07, 3.35, 2.45), 0.02, 0.1, 0.02, lt, lo)
        rbox('dark', LP(UE + 0.03, 1.6, 1.75), 0.05, 0.9, 0.65, lt, lo); rbox('fab', LP(UE + 0.06, 1.6, 1.75), 0.02, 0.78, 0.53, lt, lo)     # framed picture
        for (u0, v0, du_, dv_) in ((UE + 0.04, 4.0, 0.04, 7.2), (0.0, LB['d1'] - 0.04, LB['w'], 0.04)):                 # dark panelling + rail
            rbox('dark', LP(u0, v0, 0.5), du_ + 0.02, dv_, 1.0, lt, lo); rbox('dark', LP(u0, v0, 1.03), du_ + 0.06, dv_, 0.05, lt, lo)
        for j, (du, dv) in enumerate(((-0.12, 4.32), (0.0, 4.36), (0.13, 4.31))):            # banknotes on the counter
            rbox('paper', LP(-2.0 + du, dv, 1.118 + j * 0.002), 0.16, 0.08, 0.003, lt, lo)
        rbox('dark', LP(-2.95, 4.62, 1.13), 0.16, 0.16, 0.03, lt, lo); rbox('dark', LP(-2.95, 4.62, 1.3), 0.02, 0.02, 0.34, lt, lo)
        rbox('fab', LP(-2.95, 4.55, 1.48), 0.26, 0.18, 0.1, lt, lo); rbox('bulb', LP(-2.95, 4.55, 1.42), 0.06, 0.06, 0.04, lt, lo)
        rbox('rug', LP(0.2, 3.0, 0.01), 3.2, 2.2, 0.02, lt, lo)
        lamps = [(LP(-2.95, 4.55, 1.4), 22), (LP(-2.0, 4.1, 2.55), 110), (LP(1.4, 2.6, 2.55), 110), (LP(0.0, 1.6, 2.35), 200)]
        for i, (bp, en) in enumerate(lamps):
            if en > 50:
                rbox('dark', bp + Vector((0, 0, (LB['h'] - (bp.z - LB['door'].z)) / 2 + 0.1)), 0.015, 0.015, LB['h'] - (bp.z - LB['door'].z) - 0.2, lt, lo)
                rbox('fab', bp + Vector((0, 0, 0.13)), 0.42, 0.42, 0.16, lt, lo); rbox('bulb', bp, 0.13, 0.13, 0.15, lt, lo)
            ld = bpy.data.lights.new(f'lobby_{i}', 'POINT'); ld.energy = en * SC * SC; ld.shadow_soft_size = 0.05 * SC; ld.color = lin(0xffb46b)[:3]
            ob = bpy.data.objects.new(f'lobby_{i}', ld); sc.collection.objects.link(ob); ob.location = (bp - Vector((0, 0, 0.03))) * SC
        for i, du in enumerate((-LB['step'], 0.0, LB['step'])):                              # pools out of the lobby windows and the open door
            bp = LP(du, 2.0, 2.4); sd = bpy.data.lights.new(f'lpool_{i}', 'SPOT'); sd.energy = (300 if du == 0 else 240) * SC * SC
            sd.spot_size = math.radians(55); sd.spot_blend = 0.7; sd.shadow_soft_size = 0.1 * SC; sd.color = lin(0xffb46b)[:3]
            so = bpy.data.objects.new(f'lpool_{i}', sd); sc.collection.objects.link(so); so.location = bp * SC
            so.rotation_euler = (LP(du, -1.9, 0.0) - bp).to_track_quat('-Z', 'Y').to_euler()
        for sg in ():                                                                        # (lantern removed: never read in frame)
            lp = LP(0.0, -0.45, LB.get('door_top', 3.1) + 0.35)
            rbox('bulb', lp, 0.1, 0.1, 0.16, lt, lo); rbox('dark', lp + Vector((0, 0, 0.11)), 0.2, 0.2, 0.05, lt, lo)   # bulb under a cap
            rbox('dark', lp - lo * 0.24 + Vector((0, 0, 0.11)), 0.03, 0.5, 0.03, lt, lo)                                   # bracket to the wall
            ld = bpy.data.lights.new(f'lantern_{sg}', 'POINT'); ld.energy = 45 * SC * SC; ld.shadow_soft_size = 0.04 * SC; ld.color = lin(0xffb46b)[:3]
            ob = bpy.data.objects.new(f'lantern_{sg}', ld); sc.collection.objects.link(ob); ob.location = (lp + lo * 0.09 - Vector((0, 0, 0.05))) * SC
        log('dusk: lobby')
    M_PAPER = mat('paper', 0xc9cfb8, 0.8, 0.0); M_RUG = mat('rug', 0x2f4a3a, 0.95, 0.0)
    for k, m_ in (('fab', M_FAB), ('dark', M_DARK), ('bulb', M_BULB), ('paper', M_PAPER), ('rug', M_RUG)):
        me = bpy.data.meshes.new('room_' + k); fb[k].to_mesh(me); fb[k].free(); me.materials.append(m_)
        sc.collection.objects.link(bpy.data.objects.new('room_' + k, me))
    log('dusk: rooms', len(HOTEL_ROOMS))
    sc.view_settings.exposure = 0.0; log('dusk: window lamps', nl)

# ---- d79 dusk harbour (user 2026-12-29): random lit windows, dark wet water, sky glow at the horizon ----
LIT_T = float(os.environ.get('LIT_T', '0'))          # seconds into the shot: windows with lit_t <= LIT_T are on
if DUSK and any(k.startswith('d79') for k in ONLY):  # kept off the approved d44 look
    nt_ = M_WIN.node_tree; b_ = nt_.nodes['Principled BSDF']
    at_ = nt_.nodes.new('ShaderNodeAttribute'); at_.attribute_type = 'GEOMETRY'; at_.attribute_name = 'lit_t'
    tv_ = nt_.nodes.new('ShaderNodeValue'); tv_.name = 'lit_now'; tv_.outputs[0].default_value = LIT_T
    ge_ = nt_.nodes.new('ShaderNodeMath'); ge_.operation = 'GREATER_THAN'; ge_.inputs[1].default_value = -0.5
    le_ = nt_.nodes.new('ShaderNodeMath'); le_.operation = 'SUBTRACT'
    on_ = nt_.nodes.new('ShaderNodeMapRange'); on_.inputs['From Min'].default_value = -0.35; on_.inputs['From Max'].default_value = 0.0   # fully on at its switch-on time, 0.35 s fade-in before it
    mu_ = nt_.nodes.new('ShaderNodeMath'); mu_.operation = 'MULTIPLY'
    nt_.links.new(at_.outputs['Fac'], ge_.inputs[0]); nt_.links.new(tv_.outputs[0], le_.inputs[0]); nt_.links.new(at_.outputs['Fac'], le_.inputs[1])
    nt_.links.new(le_.outputs[0], on_.inputs['Value']); nt_.links.new(ge_.outputs[0], mu_.inputs[0]); nt_.links.new(on_.outputs['Result'], mu_.inputs[1])
    vr_ = nt_.nodes.new('ShaderNodeTexWhiteNoise'); vr_.noise_dimensions = '1D'; nt_.links.new(at_.outputs['Fac'], vr_.inputs['W'])
    ramp_ = nt_.nodes.new('ShaderNodeValToRGB'); ramp_.color_ramp.elements[0].color = (1.0, 0.42, 0.12, 1); ramp_.color_ramp.elements[1].color = (1.0, 0.78, 0.45, 1)
    nt_.links.new(vr_.outputs['Value'], ramp_.inputs['Fac']); nt_.links.new(ramp_.outputs['Color'], b_.inputs['Emission Color'])
    k_ = nt_.nodes.new('ShaderNodeMath'); k_.operation = 'MULTIPLY'; k_.inputs[1].default_value = 6.0
    nt_.links.new(mu_.outputs[0], k_.inputs[0]); nt_.links.new(k_.outputs[0], b_.inputs['Emission Strength'])
    # harbour water: deep blue-green, glossy, small wind ripples so it carries the window reflections
    wn_ = M_WATER.node_tree; wb_ = wn_.nodes['Principled BSDF']; wb_.inputs['Base Color'].default_value = lin(0x0b1820); wb_.inputs['Roughness'].default_value = 0.12
    for n_ in [n for n in wn_.nodes if n.type in ('TEX_NOISE', 'BUMP')]: wn_.nodes.remove(n_)
    wv_ = wn_.nodes.new('ShaderNodeTexWave'); wv_.wave_type = 'BANDS'; wv_.inputs['Scale'].default_value = 60.0; wv_.inputs['Distortion'].default_value = 6.0; wv_.inputs['Detail'].default_value = 4.0
    wz_ = wn_.nodes.new('ShaderNodeTexNoise'); wz_.inputs['Scale'].default_value = 400.0; wz_.inputs['Detail'].default_value = 8.0
    wa_ = wn_.nodes.new('ShaderNodeMath'); wa_.operation = 'ADD'; wn_.links.new(wv_.outputs['Fac'], wa_.inputs[0]); wn_.links.new(wz_.outputs['Fac'], wa_.inputs[1])
    wbp_ = wn_.nodes.new('ShaderNodeBump'); wbp_.inputs['Strength'].default_value = 0.45; wbp_.inputs['Distance'].default_value = 0.0002
    wn_.links.new(wa_.outputs[0], wbp_.inputs['Height']); wn_.links.new(wbp_.outputs['Normal'], wb_.inputs['Normal'])
    # sky: deep blue overhead, a faint warm glow low on the horizon
    wt_ = wd.node_tree; tc_ = wt_.nodes.new('ShaderNodeTexCoord'); sp_ = wt_.nodes.new('ShaderNodeSeparateXYZ'); sk_ = wt_.nodes.new('ShaderNodeValToRGB')
    e_ = sk_.color_ramp.elements; e_[0].position = 0.0; e_[0].color = lin(0x8a6f78); e_[1].position = 0.35; e_[1].color = lin(0x22345e); e_.new(0.12).color = lin(0x4a5a86)
    wt_.links.new(tc_.outputs['Generated'], sp_.inputs[0]); mz_ = wt_.nodes.new('ShaderNodeMapRange'); mz_.inputs['From Min'].default_value = 0.0; mz_.inputs['From Max'].default_value = 0.6
    wt_.links.new(sp_.outputs['Z'], mz_.inputs['Value']); wt_.links.new(mz_.outputs['Result'], sk_.inputs['Fac']); wt_.links.new(sk_.outputs['Color'], bg.inputs['Color'])
    log('dusk: random lit windows at t =', LIT_T)
    # hotel stands out (user 2026-12-29): every hotel window lit bright; within 100 m every window lit the same colour and
    # strength as the hotel's, and street lamps light the walls and lanes around it
    HOT_COL, HOT_K = lin(0xffb854), 14.0
    HOT_R = float(os.environ.get('HOT_R', '5')) * SC       # user 2026-12-29: 5 m around the hotel (was 100 m), measured from its walls
    bpy.context.view_layer.update()
    hg_ = [o for o in bpy.data.objects if o.name.startswith(('hotel_lit_glass', 'hotel_glass'))]
    pts_ = [o.matrix_world @ Vector(c) for o in hg_ for c in o.bound_box]
    HC = sum(pts_, Vector()) / len(pts_); log('hotel centre', tuple(round(v, 4) for v in HC))
    _hj = json.load(open(os.path.join(HERE, 'data', 'hotel_hordaheimen.json'))); _op = np.array(_hj['outline'], float) * SC
    _ed = [(i, np.linalg.norm(_op[(i + 1) % len(_op)] - _op[i])) for i in range(len(_op)) if _hj['street'][i]]
    _i0 = max(_ed, key=lambda e: e[1])[0]; HT = _op[(_i0 + 1) % len(_op)] - _op[_i0]; HT /= np.linalg.norm(HT); HO = np.array([-HT[1], HT[0]])
    _u, _v = _op @ HT, _op @ HO; HU = ((_u.min() + _u.max()) / 2, (_u.max() - _u.min()) / 2); HVv = ((_v.min() + _v.max()) / 2, (_v.max() - _v.min()) / 2)
    def wall_dist(xy):                                     # distance from the hotel's footprint rectangle (0 inside)
        du = np.maximum(np.abs(xy @ HT - HU[0]) - HU[1], 0); dv = np.maximum(np.abs(xy @ HO - HVv[0]) - HVv[1], 0); return np.hypot(du, dv)
    lg = bpy.data.materials.get('hotel_lit_glass')
    if lg:
        lb_ = lg.node_tree.nodes['Principled BSDF']
        for l_ in list(lb_.inputs['Emission Color'].links): lg.node_tree.links.remove(l_)
        lb_.inputs['Emission Color'].default_value = HOT_COL; lb_.inputs['Emission Strength'].default_value = HOT_K
        # user 2026-12-29: about 30 % of the hotel's windows stay dark, picked at random per window (connected glass piece)
        dg_ = next((o.data.materials[0] for o in hg_ if o.name.startswith('hotel_glass') and o.data.materials), None)
        rw_ = _rnd.Random(407); n_on = n_off = 0
        for o in hg_:
            o.data.materials.clear(); o.data.materials.append(lg)
            if dg_: o.data.materials.append(dg_)
            bm_ = bmesh.new(); bm_.from_mesh(o.data); bm_.faces.ensure_lookup_table(); seen_ = set()
            for f0 in bm_.faces:
                if f0.index in seen_: continue
                isl_, st_ = [], [f0]; seen_.add(f0.index)
                while st_:
                    f = st_.pop(); isl_.append(f)
                    for e in f.edges:
                        for g in e.link_faces:
                            if g.index not in seen_: seen_.add(g.index); st_.append(g)
                off_ = dg_ is not None and rw_.random() < 0.30
                for f in isl_: f.material_index = 1 if off_ else 0
                n_off += off_; n_on += not off_
            bm_.to_mesh(o.data); bm_.free()
        log('hotel windows lit', n_on, 'dark', n_off)
    # windows near the hotel: mask by distance in the window shader
    gp_ = nt_.nodes.new('ShaderNodeNewGeometry'); ax_ = []
    for axis, (cen, half) in ((HT, HU), (HO, HVv)):
        dt_ = nt_.nodes.new('ShaderNodeVectorMath'); dt_.operation = 'DOT_PRODUCT'; dt_.inputs[1].default_value = (float(axis[0]), float(axis[1]), 0.0)
        nt_.links.new(gp_.outputs['Position'], dt_.inputs[0])
        sb_ = nt_.nodes.new('ShaderNodeMath'); sb_.operation = 'SUBTRACT'; sb_.inputs[1].default_value = float(cen); nt_.links.new(dt_.outputs['Value'], sb_.inputs[0])
        ab_ = nt_.nodes.new('ShaderNodeMath'); ab_.operation = 'ABSOLUTE'; nt_.links.new(sb_.outputs[0], ab_.inputs[0])
        s2_ = nt_.nodes.new('ShaderNodeMath'); s2_.operation = 'SUBTRACT'; s2_.inputs[1].default_value = float(half); nt_.links.new(ab_.outputs[0], s2_.inputs[0])
        mx_ = nt_.nodes.new('ShaderNodeMath'); mx_.operation = 'MAXIMUM'; mx_.inputs[1].default_value = 0.0; nt_.links.new(s2_.outputs[0], mx_.inputs[0]); ax_.append(mx_)
    cx_ = nt_.nodes.new('ShaderNodeCombineXYZ'); nt_.links.new(ax_[0].outputs[0], cx_.inputs[0]); nt_.links.new(ax_[1].outputs[0], cx_.inputs[1])
    dv_ = nt_.nodes.new('ShaderNodeVectorMath'); dv_.operation = 'LENGTH'; nt_.links.new(cx_.outputs[0], dv_.inputs[0])
    nr_ = nt_.nodes.new('ShaderNodeMath'); nr_.operation = 'LESS_THAN'; nr_.inputs[1].default_value = HOT_R; nt_.links.new(dv_.outputs['Value'], nr_.inputs[0])
    cm_ = nt_.nodes.new('ShaderNodeMix'); cm_.data_type = 'RGBA'; nt_.links.new(nr_.outputs[0], cm_.inputs[0])
    nt_.links.new(ramp_.outputs['Color'], cm_.inputs[6]); cm_.inputs[7].default_value = HOT_COL   # Mix sockets by index: names repeat per data type
    nt_.links.new(cm_.outputs[2], b_.inputs['Emission Color'])
    sm_ = nt_.nodes.new('ShaderNodeMix'); sm_.data_type = 'FLOAT'; nt_.links.new(nr_.outputs[0], sm_.inputs[0])
    nt_.links.new(k_.outputs[0], sm_.inputs[2]); sm_.inputs[3].default_value = HOT_K
    nt_.links.new(sm_.outputs[0], b_.inputs['Emission Strength'])
    # street lamps on the roads and footpaths within 100 m, about 15 m apart, 5 m up
    fc_ = V[Fc].mean(1); rd_ = np.isin(Mi, (5,) if ((Mi == 5) & (wall_dist(fc_[:, :2]) < HOT_R)).any() else (4, 5)) & (wall_dist(fc_[:, :2]) < HOT_R); LSP = min(15.0 * SC, max(4.0 * SC, HOT_R))   # footpaths first, not mid-road
    # user 2026-12-29: "too many street lamps, put only one at the front edge" - one lamp on the footpath at the hotel's front corner
    _ea, _eb = _op[_i0], _op[(_i0 + 1) % len(_op)]; _ctr = _op.mean(0); _out = HO if np.dot((_ea + _eb) / 2 - _ctr, HO) > 0 else -HO
    _tgt = _eb - HT * 1.5 * SC + _out * 2.5 * SC; _cand = fc_[np.isin(Mi, (4, 5))]
    _near = _cand[np.argmin(np.hypot(_cand[:, 0] - _tgt[0], _cand[:, 1] - _tgt[1]))]
    kept_ = [np.array([_tgt[0], _tgt[1], _near[2]])]
    M_LAMP = bpy.data.materials.new('street_lamp'); M_LAMP.use_nodes = True; _lb = M_LAMP.node_tree.nodes['Principled BSDF']
    _lb.inputs['Emission Color'].default_value = HOT_COL; _lb.inputs['Emission Strength'].default_value = 30.0
    M_POST = mat('lamp_post', 0x2b2d30, 0.5)
    for i, c_ in enumerate(kept_):
        lp_ = Vector((float(c_[0]), float(c_[1]), float(c_[2]) + 5.0 * SC))
        ld = bpy.data.lights.new(f'street_{i}', 'POINT'); ld.energy = 1400 * SC * SC; ld.shadow_soft_size = 0.3 * SC; ld.color = HOT_COL[:3]
        ob = bpy.data.objects.new(f'street_{i}', ld); sc.collection.objects.link(ob); ob.location = lp_
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35 * SC, segments=8, ring_count=6, location=lp_ + Vector((0, 0, 0.4 * SC)))
        bpy.context.object.name = f'street_bulb_{i}'; bpy.context.object.data.materials.append(M_LAMP)
        # a thin dark cast-iron post from the pavement up to the lamp, with a small cap over the bulb (user 2026-12-29)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.09 * SC, depth=5.2 * SC, location=(lp_.x, lp_.y, float(c_[2]) + 2.6 * SC))
        bpy.context.object.name = f'street_post_{i}'; bpy.context.object.data.materials.append(M_POST)
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.5 * SC, radius2=0.12 * SC, depth=0.3 * SC, location=lp_ + Vector((0, 0, 0.85 * SC)))
        bpy.context.object.name = f'street_cap_{i}'; bpy.context.object.data.materials.append(M_POST)
    for w_ in WALKERS:                                     # user 2026-12-29: remove the white figures from shot 79
        for o in w_['objs'] + [w_['arm']]: o.hide_render = True
        if w_['arm'].parent: w_['arm'].parent.hide_render = True
    log('d79: hotel windows', HOT_K, 'street lamps', len(kept_), 'walkers hidden', len(WALKERS))

# ---- cameras (model metres; 1 m here = 500 m in Bergen) ----
cams = {}
def camera(name, loc, look, lens, fstop, focus=None):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = 36
    o = bpy.data.objects.new(name, cd); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    cd.dof.focus_distance = (Vector(focus or look) - Vector(loc)).length; cd.clip_start = 0.01; cd.clip_end = 50
    cams[name] = o; return o
HC = (0, 0, 0.02)
camera('b01', (-0.95, -1.2, 1.4), (0.08, 0.15, 0.0), 45, 4.0, HC)      # wide, high: over Nordnes towards Vågen, Bryggen and Fløyen
camera('b02', (0.36, 0.46, 0.55), (0.0, 0.0, 0.01), 50, 4.0, HC)          # closer, high three-quarter from over the harbour
camera('d79', (0.30, 0.44, 0.085), (0.0, 0.0, 0.03), 35, 5.6, (0.02, 0.03, 0.03))   # v5 shot 79: low over Vagen at dusk, the waterfront warehouses, hotel behind (2026-12-29)
# close views worked out from the hotel's longest street front (from hotel_hordaheimen.json)
_HJ = json.load(open(os.path.join(HERE, 'data', 'hotel_hordaheimen.json'))); _P = [Vector((x, y, 0)) for x, y in _HJ['outline']]; _n = len(_P)
_ar = sum(_P[i].x * _P[(i + 1) % _n].y - _P[(i + 1) % _n].x * _P[i].y for i in range(_n)) / 2
_e = max([(i, (_P[(i + 1) % _n] - _P[i]).length) for i in range(_n) if _HJ['street'][i]], key=lambda e: e[1])[0]
def _pip(q, P):
    c = False
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        if (a.y > q.y) != (b.y > q.y) and q.x < (b.x - a.x) * (q.y - a.y) / (b.y - a.y + 1e-12) + a.x: c = not c
    return c
_a, _b = _P[_e], _P[(_e + 1) % _n]; _t = (_b - _a).normalized(); _o = Vector((_t.y, -_t.x, 0))
if _pip((_a + _b) / 2 + _o * 0.5, _P): _o = -_o
_G = _HJ['ground']; _m = (_a + _b) / 2
def _mm(v): return tuple(x * SC for x in v)
_c6 = _b                                                    # the hotel's north corner, where the dead-end street meets the main road
camera('b03', _mm(_m + _t * 17 + _o * 7 + Vector((0, 0, _G + 21))), _mm(_m - _t * 2 + Vector((0, 0, _G + 7))), 35, 320.0, _mm(_m + Vector((0, 0, _G + 7))))   # above the dead-end street, down onto the long front
camera('b04', _mm(_m + _t * 14 + _o * 6.5 + Vector((0, 0, _G + 1.7))), _mm(_m - _t * 12 + _o * 1.5 + Vector((0, 0, _G + 7.5))), 24, 420.0, _mm(_m - _t * 2 + Vector((0, 0, _G + 6))))  # street level in that street, a pedestrian's eye along the facade

_DV = _m + _t * DOOR_S + Vector((0, 0, _G))                   # main door, facade line, floor level
def _LV(u, v, z): return _DV + _t * u - _o * v + Vector((0, 0, z))
camera('d79b', _mm(_m + _t * 46 + _o * 8 + Vector((0, 0, _G + 22))), _mm(_m - _t * 4 + _o * 1 + Vector((0, 0, _G + 6))), 30, 160.0, _mm(_m + Vector((0, 0, _G + 8))))   # v5 shot 79, second angle (user 2026-12-29): down the street along the hotel's lit front, door and ground floor in view
camera('h41', _mm(_LV(2.6, 4.4, 1.45)), _mm(_LV(-2.0, 3.3, 1.35)), 24, 260.0, _mm(_LV(-2.0, 3.9, 1.2)))   # reception, side on: her at the desk
_W = _DV + _o * 1.0 + _t * 0.45
if DUSK:
    _sk = bpy.data.lights.new('street_sky', 'AREA'); _sk.shape = 'RECTANGLE'; _sk.size = 14 * SC; _sk.size_y = 6 * SC
    _sk.energy = 900 * SC * SC; _sk.color = lin(0x7a96d4)[:3]
    _so = bpy.data.objects.new('street_sky', _sk); sc.collection.objects.link(_so)
    _sp = _W + _t * 4 + _o * 9 + Vector((0, 0, 7)); _so.location = _mm(_sp)
    _so.rotation_euler = (_W + Vector((0, 0, 1)) - _sp).to_track_quat('-Z', 'Y').to_euler()
camera('h42', _mm(_W + _t * 6.0 + _o * 2.6 + Vector((0, 0, 1.5))), _mm(_W - _t * 0.6 - _o * 0.2 + Vector((0, 0, 1.3))), 35, 260.0, _mm(_W + Vector((0, 0, 1.2))))   # street: she steps out of the main door
cams['h42'].data.clip_start = 0.0004; cams['h42'].data.shift_y = 0.07; cams['h41'].data.clip_start = 0.0004                       # ground right in front of the lens was clipped (black strip)
# ---- shots 43 / 44 (user approved the plan 2026-12-24) ----
# d43: top-down over the white city at dusk, a crimson line along the real taxi route hotel -> Bergen stasjon
#      (NVDB road network, data/route_station.json). d44: high view onto a rainy crowd near the station; she walks into it,
#      her crimson already fading towards white (the motion will finish the fade).
if any(k in ONLY for k in ('d43', 'd44')):
    _dg = bpy.context.evaluated_depsgraph_get()
    def zat(x, y):                                            # real ground height under (x, y) from the city mesh
        ok, hp, *_ = sc.ray_cast(_dg, Vector((x * SC, y * SC, 5.0)), Vector((0, 0, -1)))
        return hp.z / SC if ok else _HJ0['ground']
    _RT = json.load(open(os.path.join(HERE, 'data', 'route_station.json')))['route']
    _RP = [Vector((x, y, 0)) for x, y in _RT[::3]] + [Vector((*_RT[-1], 0))]
    for p in _RP: p.z = zat(p.x, p.y) + 1.5
    M_ROUTE = bpy.data.materials.new('route'); M_ROUTE.use_nodes = True; _pb = M_ROUTE.node_tree.nodes['Principled BSDF']
    _pb.inputs['Base Color'].default_value = lin(0xb3262e); _pb.inputs['Roughness'].default_value = 0.6
    _pb.inputs['Emission Color'].default_value = lin(0xd23a44); _pb.inputs['Emission Strength'].default_value = 1.2
    _cu = bpy.data.curves.new('route', 'CURVE'); _cu.dimensions = '3D'; _cu.bevel_depth = 3.8 * SC; _cu.bevel_resolution = 3
    _spl = _cu.splines.new('POLY'); _spl.points.add(len(_RP) - 1)
    for i, p in enumerate(_RP): _spl.points[i].co = (p.x * SC, p.y * SC, p.z * SC, 1)
    _ro = bpy.data.objects.new('route', _cu); sc.collection.objects.link(_ro); _ro.data.materials.append(M_ROUTE); _ro['only'] = 'd43'
    for nm_, p in (('pin_hotel', _RP[0]), ('pin_station', Vector((772, -641, 0)))):      # flat crimson discs at both ends
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=11 * SC, depth=1.0 * SC, location=(p.x * SC, p.y * SC, (max(zat(p.x, p.y), _HJ0['ground'] + _HJ0['top'] if nm_ == 'pin_hotel' else 0) + 1.5) * SC))   # hotel pin sits on the roof, not inside it
        o = bpy.context.object; o.name = nm_; o.data.materials.append(M_ROUTE); o['only'] = 'd43'
    _c43 = camera('d43', (386 * SC, -330 * SC, 1450 * SC), (386 * SC, -330 * SC, 0), 35, 11.0, (386 * SC, -330 * SC, 0))   # v2: model extended south, station well inside frame
    _c43.rotation_euler = (0, 0, 0); _c43.data.clip_end = 100
    # d44: ~150 m before the station along the route, on the pavement side
    _cum = [0.0]
    for a_, b_ in zip(_RT, _RT[1:]): _cum.append(_cum[-1] + math.dist(a_, b_))
    _iq = min(range(len(_RT)), key=lambda i: abs(_cum[-1] - _cum[i] - 150))
    _Q = Vector((*_RT[_iq], 0)); _dR = (Vector((*_RT[min(_iq + 8, len(_RT) - 1)], 0)) - Vector((*_RT[max(_iq - 8, 0)], 0))).normalized()
    _nR = Vector((-_dR.y, _dR.x, 0)); _Q = _Q + _nR * 6.0; _Q.z = zat(_Q.x, _Q.y)
    M_FADE = M_RED.copy(); M_FADE.name = 'crimson_fading'
    _fr = M_FADE.node_tree.nodes['crayon_color'].color_ramp; _wr = M_CRAY.node_tree.nodes['crayon_color'].color_ramp
    for e_, w_ in zip(_fr.elements, _wr.elements): e_.color = [a * 0.55 + b * 0.45 for a, b in zip(e_.color, w_.color)]
    def _at(u, v): p = _Q + _dR * u + _nR * v; return (p.x, p.y, zat(p.x, p.y))
    _hd = lambda s: (_dR.x * s, _dR.y * s)
    walker('woman', 0, 0, 1, 1, mat_=M_FADE, path=os.path.join(CHARS, 'woman.glb'), at=_at(3.0, 0.2), face=_hd(1), only='d44', sz=0.9)
    for nm_, u, v, s, k, ps, sc_ in (('pa_m1', 1.2, -0.3, 1, -1, 'umbrella', 1.0), ('pa_f3', 4.6, 1.2, 1, 1, 'walk', 0.97), ('pa_m2', 5.4, -0.1, -1, 1, 'pockets', 1.04),
                                     ('pa_f1', 7.5, 0.6, 1, -1, 'umbrella', 0.98), ('pa_m3', 2.2, 1.9, -1, -1, 'briefcase', 0.96), ('pa_f2', 9.0, 0.3, -1, 1, 'bag', 0.95),
                                     ('pa_m1', 10.5, 1.0, 1, 1, 'pockets', 1.02), ('pa_f3', -1.5, 1.5, 1, -1, 'umbrella', 1.0), ('pa_m2', 12.0, 0.5, -1, -1, 'umbrella', 0.99),
                                     ('pa_f1', 6.4, 2.4, -1, 1, 'walk', 0.96)):
        walker(nm_, 0, 0, 1, k, at=_at(u, v), face=_hd(s), only='d44', pose=ps, scl=sc_, sz=0.85)
    exec(open(os.path.join(HERE, 'd44_detail.py')).read())   # v4 (user 2026-12-25): busier crowd, coloured umbrellas, building facades, readable road
    # v2 (user 2026-12-24): crane-high end frame, ~30 m up looking down the street, so roofs, pavement and road read as a street
    _cp = _Q - _dR * 16.0 - _nR * 4.0 + Vector((0, 0, 14.0)); _lk = _Q + _dR * 7.0 + _nR * 4.0 + Vector((0, 0, 0.5))   # v4e (user 2026-12-26): ~14 m, turned toward the pavement, 8 m clear of the walls (measured: road 34%)
    camera('d44', _mm(_cp), _mm(_lk), 35, 320.0, _mm(_Q + _dR * 4.0 + Vector((0, 0, 1.0))))
    _kl4 = bpy.data.lights.new('d44_sky', 'AREA'); _kl4.size = 24 * SC; _kl4.energy = 2600 * SC * SC; _kl4.color = lin(0x8ea6dc)[:3]
    _ko4 = bpy.data.objects.new('d44_sky', _kl4); sc.collection.objects.link(_ko4); _ko4.location = _mm(_Q + Vector((0, 0, 14))); _ko4.visible_camera = False
    for j_, (u, v) in enumerate(((-2, -4.5), (9, 4.5))):                     # warm streetlight pools along the pavement
        _wl = bpy.data.lights.new(f'd44_lamp{j_}', 'POINT'); _wl.energy = 900 * SC * SC; _wl.color = lin(0xffb46b)[:3]; _wl.shadow_soft_size = 0.2 * SC
        _wo = bpy.data.objects.new(f'd44_lamp{j_}', _wl); sc.collection.objects.link(_wo); p = _at(u, v); _wo.location = _mm(Vector((p[0], p[1], p[2] + 5.5)))
    log('d44 crowd at', [round(x, 1) for x in _Q], 'dir', [round(x, 2) for x in _dR])
if DUSK:
    _kl = bpy.data.lights.new('her_key', 'AREA'); _kl.size = 0.9 * SC; _kl.energy = 22 * SC * SC; _kl.color = lin(0xffb46b)[:3]
    _ko = bpy.data.objects.new('her_key', _kl); sc.collection.objects.link(_ko); _kp = _W + _t * 1.4 + _o * 0.9 + Vector((0, 0, 2.4)); _ko.location = _mm(_kp)
    _ko.rotation_euler = (_W + Vector((0, 0, 1.2)) - _kp).to_track_quat('-Z', 'Y').to_euler()
    if os.environ.get('RAIN', '1') != '0':                     # light drizzle: thin streaks between the lens and the facade
        import random as _rd; _rr_ = _rd.Random(7); rb = bmesh.new(); _cp = cams['h42'].location / SC
        for _ in range(1100):
            p_ = _W + _t * _rr_.uniform(-8, 6) + _o * _rr_.uniform(0.1, 4.2) + Vector((0, 0, _rr_.uniform(0, 6)))
            if (p_ - _cp).length < 3.0: continue
            v_ = p_ - _cp; side_ = Vector((-v_.y, v_.x, 0)).normalized() * 0.0016; L_ = _rr_.uniform(0.15, 0.28)
            d_ = Vector((0.04, 0.02, -1)).normalized() * L_
            vs_ = [rb.verts.new(q * SC) for q in (p_ - side_, p_ + side_, p_ + side_ + d_, p_ - side_ + d_)]; rb.faces.new(vs_)
        M_RAIN = bpy.data.materials.new('rain'); M_RAIN.use_nodes = True; nt_ = M_RAIN.node_tree; nt_.nodes.clear()
        o_ = nt_.nodes.new('ShaderNodeOutputMaterial'); mx_ = nt_.nodes.new('ShaderNodeMixShader'); tr_ = nt_.nodes.new('ShaderNodeBsdfTransparent')
        em_ = nt_.nodes.new('ShaderNodeEmission'); em_.inputs['Color'].default_value = lin(0xdfe6f2); em_.inputs['Strength'].default_value = 0.35
        mx_.inputs['Fac'].default_value = 0.18; nt_.links.new(tr_.outputs[0], mx_.inputs[1]); nt_.links.new(em_.outputs[0], mx_.inputs[2]); nt_.links.new(mx_.outputs[0], o_.inputs['Surface'])
        me_ = bpy.data.meshes.new('rain'); rb.to_mesh(me_); rb.free(); me_.materials.append(M_RAIN); ro_ = bpy.data.objects.new('rain', me_)
        ro_.visible_shadow = False; sc.collection.objects.link(ro_); log('dusk: drizzle')
cy = sc.cycles; r.engine = 'CYCLES'; cy.samples = SAMPLES; cy.use_denoising = True; cy.max_bounces = 6
# ---- shot 79 effects test (user 2026-12-29, from the '13 keywords' Short): aerial perspective + volumetric light ----
if DUSK and any(k.startswith('d79') for k in ONLY) and os.environ.get('FX', '1') == '1':
    def _vbox(name, c, size, dens, col, aniso):
        bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.name = name; o.scale = size; o.location = c
        m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.remove(nt.nodes['Principled BSDF'])
        pv = nt.nodes.new('ShaderNodeVolumePrincipled'); pv.inputs['Density'].default_value = dens
        pv.inputs['Color'].default_value = col; pv.inputs['Anisotropy'].default_value = aniso
        nt.links.new(pv.outputs['Volume'], nt.nodes['Material Output'].inputs['Volume']); o.data.materials.append(m)
        o.visible_shadow = False; return o
    # aerial perspective: thin blue-grey dusk haze over the whole model, about 3 km visibility (0.65 per model metre)
    _vbox('haze_city', ((x0 + x1) / 2, (y0 + y1) / 2, BZ + 0.15), (x1 - x0, y1 - y0, 0.3), 0.65, lin(0x8796b8), 0.2)
    # volumetric light: damp evening air around the hotel, denser, so its windows and the street lamps throw soft halos
    _hx = [p.x for p in pts_]; _hy = [p.y for p in pts_]
    _vbox('mist_hotel', ((min(_hx) + max(_hx)) / 2, (min(_hy) + max(_hy)) / 2, BZ + 0.035),
          (max(_hx) - min(_hx) + 80 * SC, max(_hy) - min(_hy) + 80 * SC, 0.07), 1.3, lin(0xc9cfdc), 0.45)   # user 2026-12-29: mist cut to a third
    cy.volume_bounces = 1
    for k_, v_ in (('volume_step_rate', 1.0), ('volume_max_steps', 256)):
        if hasattr(cy, k_): setattr(cy, k_, v_)
    # bloom: a soft fog glow on the brightest lights only
    _g = bpy.data.node_groups.new('d79_glow', 'CompositorNodeTree'); _g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    _rl = _g.nodes.new('CompositorNodeRLayers'); _gl = _g.nodes.new('CompositorNodeGlare'); _go = _g.nodes.new('NodeGroupOutput')
    for k_, v_ in (('Type', 'Fog Glow'), ('Quality', 'High'), ('Threshold', 1.0), ('Size', 0.5)):
        if k_ in _gl.inputs: _gl.inputs[k_].default_value = v_
    _g.links.new(_rl.outputs['Image'], _gl.inputs['Image']); _g.links.new(_gl.outputs['Image'], _go.inputs['Image'])
    sc.compositing_node_group = _g; r.compositor_device = 'CPU'
    log('d79 fx: haze + hotel mist + glow')
cy.device = 'CPU'
if os.environ.get('GPU'):                                   # Kaggle GPU runs (user 2026-12-29)
    pr_ = bpy.context.preferences.addons['cycles'].preferences
    for kind_ in ('OPTIX', 'CUDA'):
        try:
            pr_.compute_device_type = kind_; pr_.get_devices(); devs_ = [d for d in pr_.devices if d.type == kind_]
            if devs_:
                for d in pr_.devices: d.use = d.type == kind_
                cy.device = 'GPU'; log('GPU', kind_, [d.name for d in devs_]); break
        except Exception as e_: log('no', kind_, e_)
r.resolution_x, r.resolution_y = 1920, 1080; r.resolution_percentage = int(os.environ.get('PCT', '100'))
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
os.makedirs(OUT, exist_ok=True)
MOVES = {'b01': (6.0, dict(orbit=6, push=0.04)), 'b02': (5.0, dict(right0=-0.05, right=0.1)), 'b03': (5.0, dict(orbit=8)), 'b04': (5.0, dict(right0=-0.004, right=0.008))}
PRE_RENDER = globals().get('PRE_RENDER', {})
CALM = True; HANDLE = 5; CAP_ORBIT = 2.0
if os.environ.get('DBG'): exec(open(os.environ['DBG']).read()); sys.exit(0)   # local debugging hook
if os.environ.get('ANIM') and 'h4142' in ONLY:                 # shot 41 -> hidden cut -> shot 42 motion test
    exec(open(os.path.join(HERE, 'anim_h4142.py')).read())
elif os.environ.get('ANIM') and 'd44' in ONLY:                 # shot 44 motion: she walks into the crowd and fades (user approved 2026-12-27)
    exec(open(os.path.join(HERE, 'anim_d44.py')).read())
elif os.environ.get('ANIM'):
    exec(open(os.path.join(HERE, 'anim_moves.py')).read())
else:
    for k in ONLY:
        for o in bpy.data.objects:
            if 'only' in o: o.hide_render = o['only'] != k
        if k in PRE_RENDER: PRE_RENDER[k]()
        sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; bpy.ops.render.render(write_still=True); log('rendered', k)
