# Isdal v2 Section B stills (valley) — built on stills_A.py
# Isdalen Cycles test still — Blender 4.5, run headless:  blender -b -P scene.py -- OUT CHARS CACHE
import bpy, bmesh, math, random, sys, os, re, json, urllib.request
from mathutils import Vector, Matrix, Quaternion, Euler, noise

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, CHARS, CACHE = argv[0], argv[1], argv[2]
if os.path.isdir(CHARS.rstrip('/') + '_v2') and not os.environ.get('CHARS_V1'):
    CHARS = CHARS.rstrip('/') + '_v2'      # cast v2 (2026-12-08): individual faces, no hair over faces
SKIN_DIR = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'skin')
SAMPLES = int(argv[3]) if len(argv) > 3 else 256
os.makedirs(OUT, exist_ok=True); os.makedirs(CACHE, exist_ok=True)
random.seed(1970)
UA = {'User-Agent': 'isdalen-render/1.0'}
def log(*a): print('[isd]', *a, flush=True)

# ---------- Poly Haven (CC0) ----------
def get(url, dst):
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r, open(dst, 'wb') as f: f.write(r.read())
    return dst
def ph(aid): return json.loads(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/files/{aid}', headers=UA), timeout=60).read())
def ph_hdri(aid, res='4k'): return get(ph(aid)['hdri'][res]['exr']['url'], f'{CACHE}/{aid}_{res}.exr')
def ph_tex(aid, res='2k'):
    f, out = ph(aid), {}
    for key, names in {'diff': ['Diffuse', 'diff'], 'nor': ['nor_gl'], 'rough': ['Rough', 'rough'], 'disp': ['Displacement', 'disp']}.items():
        for n in names:
            if n in f and res in f[n]:
                fmt = 'jpg' if 'jpg' in f[n][res] else list(f[n][res])[0]
                out[key] = get(f[n][res][fmt]['url'], f'{CACHE}/{aid}/{aid}_{key}_{res}.{fmt}'); break
    return out
def ph_model(aid, res='2k', join=False):
    g = ph(aid)['gltf'][res]['gltf']; d = f'{CACHE}/m_{aid}'
    path = get(g['url'], f'{d}/{os.path.basename(g["url"])}')
    for rel, inc in g.get('include', {}).items(): get(inc['url'], f'{d}/{rel}')
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]
    col = bpy.data.collections.new('src_' + aid); bpy.context.scene.collection.children.link(col)
    for o in objs:
        for c in o.users_collection: c.objects.unlink(o)
        col.objects.link(o)
    col.hide_render = True; col.hide_viewport = True
    meshes = [o for o in objs if o.type == 'MESH']
    for o in meshes:  # bake parent transforms so each mesh is standalone
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    meshes = [o for o in meshes if not re.search(r'LOD[1-9]', o.name)]   # each variant separately, full detail only
    for o in meshes:
        with bpy.context.temp_override(active_object=o, selected_editable_objects=[o], selected_objects=[o]):
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for o in meshes:
        for m in o.data.materials:
            if not m or not m.use_nodes: continue
            pb = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if not pb or pb.inputs['Alpha'].is_linked: continue
            lk = next((l for l in m.node_tree.links if l.to_socket == pb.inputs['Base Color'] and l.from_node.type == 'TEX_IMAGE'), None)
            if lk and lk.from_node.image and lk.from_node.image.channels == 4:
                m.node_tree.links.new(lk.from_node.outputs['Alpha'], pb.inputs['Alpha']); log('alpha wired', m.name)
    log('model', aid, [(o.name, tuple(round(d, 2) for d in o.dimensions)) for o in meshes])
    return meshes

# ---------- scene reset ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------- terrain ----------
def H(x, y):
    v = Vector((x * 0.035, y * 0.035, 0.3))
    h = noise.fractal(v, 1.0, 2.0, 5) * 1.1 + noise.noise(Vector((x * 0.4, y * 0.4, 7))) * 0.06
    wall = max(0.0, abs(x + 2 + 4 * math.sin(y * 0.03)) - 11)
    h += 0.022 * wall ** 2 + 0.06 * wall * (noise.noise(Vector((x * 0.08, y * 0.08, 3))) + 1)
    h += 0.0035 * max(0.0, y - 35) ** 2
    return h
bpy.ops.mesh.primitive_grid_add(x_subdivisions=240, y_subdivisions=240, size=220, location=(0, 60, 0))
ter = bpy.context.object; ter.name = 'terrain'
for v in ter.data.vertices:
    w = ter.matrix_world @ v.co; v.co.z = H(w.x, w.y)
for p in ter.data.polygons: p.use_smooth = True
ter.data.update()

def tex_node(nt, path, cs='sRGB', mapping=None):
    n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(path, check_existing=True)
    n.image.colorspace_settings.name = cs
    if mapping: nt.links.new(mapping.outputs[0], n.inputs[0])
    return n
def pbr(name, t, scale=1.0, tint=None, coord='UV', sheen=0.0, rough_mul=1.0, bump=0.4):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs[coord], mp.inputs[0])
    d = tex_node(nt, t['diff'], 'sRGB', mp)
    if tint is not None:
        bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(d.outputs[0], bw.inputs[0])
        g = nt.nodes.new('ShaderNodeMapRange'); g.inputs['To Min'].default_value = 0.55; g.inputs['To Max'].default_value = 0.95; nt.links.new(bw.outputs[0], g.inputs['Value'])
        mul = nt.nodes.new('ShaderNodeVectorMath'); mul.operation = 'SCALE'; mul.inputs[0].default_value = tint
        nt.links.new(g.outputs[0], mul.inputs['Scale']); nt.links.new(mul.outputs[0], b.inputs['Base Color'])
    else: nt.links.new(d.outputs[0], b.inputs['Base Color'])
    if 'rough' in t:
        r = tex_node(nt, t['rough'], 'Non-Color', mp)
        r.projection = 'BOX' if coord == 'Object' else 'FLAT'
        if rough_mul != 1.0:
            mm = nt.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = rough_mul; nt.links.new(r.outputs[0], mm.inputs[0]); nt.links.new(mm.outputs[0], b.inputs['Roughness'])
        else: nt.links.new(r.outputs[0], b.inputs['Roughness'])
    if 'nor' in t:
        n = tex_node(nt, t['nor'], 'Non-Color', mp); nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 1.0
        nt.links.new(n.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])
    if sheen: b.inputs['Sheen Weight'].default_value = sheen; b.inputs['Sheen Roughness'].default_value = 0.6
    if coord == 'Object':
        for n in nt.nodes:
            if n.type == 'TEX_IMAGE': n.projection = 'BOX'; n.projection_blend = 0.3
    return m

log('downloading assets')
T_GR = ph_tex('aerial_grass_rock'); T_GD = ph_tex('forest_ground_04'); T_WOOL = ph_tex('knitted_fleece'); T_HERR = ph_tex('poly_wool_herringbone')
# terrain material: two scanned grounds mixed by a noise mask
mt = bpy.data.materials.new('ground'); mt.use_nodes = True; nt = mt.node_tree; bsdf = nt.nodes['Principled BSDF']
tc = nt.nodes.new('ShaderNodeTexCoord')
def layer(t, s):
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (s, s, s); nt.links.new(tc.outputs['Object'], mp.inputs[0])
    return [tex_node(nt, t['diff'], 'sRGB', mp), tex_node(nt, t['rough'], 'Non-Color', mp), tex_node(nt, t['nor'], 'Non-Color', mp)]
A, B = layer(T_GR, 0.12), layer(T_GD, 0.33)
nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.06; nz.inputs['Detail'].default_value = 6; nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.42; ramp.color_ramp.elements[1].position = 0.6; nt.links.new(nz.outputs[0], ramp.inputs[0])
def mix(a, b, kind='RGBA'):
    m = nt.nodes.new('ShaderNodeMix'); m.data_type = kind; nt.links.new(ramp.outputs[0], m.inputs['Factor'])
    i = (6, 7) if kind == 'RGBA' else (2, 3); o = 2 if kind == 'RGBA' else 0
    nt.links.new(a, m.inputs[i[0]]); nt.links.new(b, m.inputs[i[1]]); return m.outputs[o]
col = mix(A[0].outputs[0], B[0].outputs[0])
hsv = nt.nodes.new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = 0.75; hsv.inputs['Value'].default_value = 0.85
nt.links.new(col, hsv.inputs['Color']); nt.links.new(hsv.outputs[0], bsdf.inputs['Base Color'])
nt.links.new(mix(A[1].outputs[0], B[1].outputs[0]), bsdf.inputs['Roughness'])
nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(mix(A[2].outputs[0], B[2].outputs[0]), nm.inputs['Color']); nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])
ter.data.materials.append(mt)

# ---------- world: misty HDRI + weak soft sun + volumetric mist ----------
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; wn = w.node_tree
env = wn.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(ph_hdri('misty_pines'))
wtc = wn.nodes.new('ShaderNodeTexCoord'); wmp = wn.nodes.new('ShaderNodeMapping'); wmp.inputs['Rotation'].default_value = (0, 0, math.radians(110))
wn.links.new(wtc.outputs['Generated'], wmp.inputs[0]); wn.links.new(wmp.outputs[0], env.inputs[0])
wn.links.new(env.outputs[0], wn.nodes['Background'].inputs['Color']); wn.nodes['Background'].inputs['Strength'].default_value = 0.9
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 1.2; sun.angle = math.radians(25); sun.color = (0.92, 0.95, 1.0)
so = bpy.data.objects.new('sun', sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(58), 0, math.radians(-35))
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 70, 45)); vol = bpy.context.object; vol.name = 'mist'; vol.scale = (200, 220, 110)
mv = bpy.data.materials.new('mist'); mv.use_nodes = True; vn = mv.node_tree; vn.nodes.remove(vn.nodes['Principled BSDF'])
pv = vn.nodes.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = (0.82, 0.86, 0.9, 1); pv.inputs['Anisotropy'].default_value = 0.35
# density thicker low in the valley
vtc = vn.nodes.new('ShaderNodeTexCoord'); sep = vn.nodes.new('ShaderNodeSeparateXYZ'); vn.links.new(vtc.outputs['Object'], sep.inputs[0])
dm = vn.nodes.new('ShaderNodeMapRange'); dm.inputs['From Min'].default_value = -0.5; dm.inputs['From Max'].default_value = -0.2; dm.inputs['To Min'].default_value = 0.03; dm.inputs['To Max'].default_value = 0.008
vn.links.new(sep.outputs['Z'], dm.inputs['Value']); vn.links.new(dm.outputs[0], pv.inputs['Density'])
vn.links.new(pv.outputs[0], vn.nodes['Material Output'].inputs['Volume']); vol.data.materials.append(mv)

# ---------- scatter: scanned rocks, trees, grass, moss ----------
FAM = (1.6, 5.4)          # family position
SITE = (-7.5, 9.5)        # where the father points: the find among the boulders
CAM = (3.6, -1.8)
def far_from(x, y, pts, d): return all((x - a) ** 2 + (y - b) ** 2 > d * d for a, b in pts)
rock_src = ph_model('rock_moss_set_01') + ph_model('rock_moss_set_02') + ph_model('boulder_01')
tree_src = ph_model('fir_tree_01', join=True) + ([] if os.environ.get('LITE') else ph_model('pine_tree_01', join=True))   # LITE: phone dry-run only
grass_src = [g for g in ph_model('grass_medium_01', join=True) if re.search(r'_(large|mid|tall)_', g.name)]
moss_src = ph_model('moss_01', join=True)
scat = bpy.data.collections.new('scatter'); sc.collection.children.link(scat)
def place(src, x, y, size, sink=0.2, tilt=0.15):
    o = src.copy(); scat.objects.link(o)
    dim = max(src.dimensions) or 1; s = size / dim; zmin = min(v[2] for v in src.bound_box)
    o.scale = (s, s, s); o.rotation_euler = (random.uniform(-tilt, tilt), random.uniform(-tilt, tilt), random.uniform(0, 6.283))
    o.location = (x, y, H(x, y) - zmin * s - sink * src.dimensions.z * s); return o
for i in range(260):
    x, y = random.uniform(-28, 26), random.uniform(-4, 95)
    if not far_from(x, y, [FAM, CAM], 3.2): continue
    sz = random.choice([0.5, 0.8, 1.1, 1.6, 2.4, 3.2]) * (1.4 if abs(SITE[0] - x) + abs(SITE[1] - y) < 8 else 1)
    place(random.choice(rock_src), x, y, sz)
for i in range(12):   # boulder cluster around the find
    a, r = random.uniform(0, 6.28), random.uniform(1.8, 5)
    place(random.choice(rock_src), SITE[0] + math.cos(a) * r, SITE[1] + math.sin(a) * r, random.uniform(1.2, 3.0), 0.25)
for i in range(90):
    y = random.uniform(8, 110); side = random.choice([-1, 1]); x = -2 + side * random.uniform(10, 34)
    t = place(random.choice(tree_src), x, y, random.uniform(7, 14), 0.02, 0.05)
for i in range(30):
    x, y = random.uniform(-20, 18), random.uniform(14, 60)
    if far_from(x, y, [SITE], 5): place(random.choice(tree_src), x, y, random.uniform(5, 11), 0.02, 0.05)
gc = bpy.data.collections.new('grass_inst'); sc.collection.children.link(gc)
for g in grass_src:
    gg = g.copy(); gc.objects.link(gg); d = max(g.dimensions) or 1; s_ = (0.32 if g in grass_src else 0.3) / d
    zmin = min(v[2] for v in g.bound_box); gg.scale = (s_, s_, s_); gg.location = (0, 0, -zmin * s_ - 0.02); gg.rotation_euler = (0, 0, 0)
gc.hide_render = True
vg = ter.vertex_groups.new(name='near')
for v in ter.data.vertices:
    wv = ter.matrix_world @ v.co; d = math.hypot(wv.x - FAM[0] + 3, wv.y - FAM[1] - 4)
    burn = math.hypot(wv.x - SITE[0], wv.y - SITE[1]) < 2.1
    vg.add([v.index], 0.0 if burn else max(0.0, 1 - d / 34) ** 0.8 * 0.8, 'REPLACE')
ng = bpy.data.node_groups.new('scatter', 'GeometryNodeTree')
ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
N = ng.nodes; L = ng.links
gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
dp = N.new('GeometryNodeDistributePointsOnFaces'); dp.distribute_method = 'RANDOM'; dp.inputs['Density'].default_value = 34
na = N.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT'; na.inputs['Name'].default_value = 'near'
ci = N.new('GeometryNodeCollectionInfo'); ci.inputs['Collection'].default_value = gc; ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = False
ip = N.new('GeometryNodeInstanceOnPoints'); ip.inputs['Pick Instance'].default_value = True
rr = N.new('FunctionNodeRandomValue'); rr.data_type = 'FLOAT_VECTOR'; rr.inputs['Min'].default_value = (-0.12, -0.12, 0); rr.inputs['Max'].default_value = (0.12, 0.12, 6.283)
def _rv_in(n, name): return next(x for x in n.inputs if x.name == name and x.enabled)      # Blender 4.5 and 5.x socket layouts
def _rv_out(n): return next(x for x in n.outputs if x.enabled)
rs = N.new('FunctionNodeRandomValue'); rs.data_type = 'FLOAT'; _rv_in(rs, 'Min').default_value = 0.55; _rv_in(rs, 'Max').default_value = 1.35
ri = N.new('FunctionNodeRandomValue'); ri.data_type = 'INT'; _rv_in(ri, 'Min').default_value = 0; _rv_in(ri, 'Max').default_value = 99
jn = N.new('GeometryNodeJoinGeometry')
dmul = N.new('ShaderNodeMath'); dmul.operation = 'MULTIPLY'; dmul.inputs[1].default_value = 22
L.new(gi.outputs[0], dp.inputs['Mesh']); L.new(na.outputs['Attribute'], dmul.inputs[0]); L.new(dmul.outputs[0], dp.inputs['Density'])
L.new(dp.outputs['Points'], ip.inputs['Points']); L.new(ci.outputs[0], ip.inputs['Instance'])
L.new(_rv_out(rr), ip.inputs['Rotation']); L.new(_rv_out(rs), ip.inputs['Scale']); L.new(_rv_out(ri), ip.inputs['Instance Index'])
L.new(gi.outputs[0], jn.inputs[0]); L.new(ip.outputs[0], jn.inputs[0]); L.new(jn.outputs[0], go.inputs[0])
gm = ter.modifiers.new('grass', 'NODES'); gm.node_group = ng

# ---------- characters ----------
def lin(h): return tuple(((h >> s & 255) / 255) ** 2.2 for s in (16, 8, 0))
GREEN = bpy.data.materials.new('green'); GREEN.use_nodes = True; gb = GREEN.node_tree.nodes['Principled BSDF']
gb.inputs['Base Color'].default_value = (*lin(0x3a7a55), 1); gb.inputs['Roughness'].default_value = 0.42; gb.inputs['Coat Weight'].default_value = 0.35
SHOE = bpy.data.materials.new('shoe'); SHOE.use_nodes = True; sb = SHOE.node_tree.nodes['Principled BSDF']; sb.inputs['Base Color'].default_value = (*lin(0x2b2119), 1); sb.inputs['Roughness'].default_value = 0.45

def import_char(name, loc, face_to):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{CHARS}/{name}.glb')
    objs = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in objs if o.type == 'ARMATURE')
    body = next(o for o in objs if o.type == 'MESH' and o.name.lower().split('.')[-1].startswith('body') or (o.type == 'MESH' and o.name.lower().endswith('body')))
    for o in objs:
        if o.type == 'MESH':
            nm = o.name.lower()
            if o is body or 'eye' in nm or 'poly' in nm:
                o.data.materials.clear(); o.data.materials.append(GREEN)
            elif 'boot' in nm or 'shoe' in nm:
                o.data.materials.clear(); o.data.materials.append(SHOE)
            for p in o.data.polygons: p.use_smooth = True
            log('mesh', o.name, [m.name for m in o.data.materials if m])
    junk = [o for o in objs if o.type == 'MESH' and o.name.lower().startswith('icosphere')]
    objs = [o for o in objs if o not in junk]
    for o in junk: bpy.data.objects.remove(o)
    tops = [o for o in objs if o.type == 'MESH' and any(k in o.name.lower() for k in ('sweater', 'lusekofta', 'jacket', 'coat'))]
    pants = [o for o in objs if o.type == 'MESH' and 'pants' in o.name.lower()]
    if tops and pants:
        # trim the trouser tops just above the top garment's actual hem, so they always overlap (no skin gap at the waist)
        Ai = arm.matrix_world.inverted(); hz_ = []
        for t in tops:
            armg_ = {g.index for g in t.vertex_groups if re.match(r'(upperarm|lowerarm|hand)', g.name)}
            for v in t.data.vertices:
                if sum(g.weight for g in v.groups if g.group in armg_) < 0.3: hz_.append((Ai @ (t.matrix_world @ v.co)).z)
        hz_.sort(); hem = hz_[max(0, int(len(hz_) * 0.03))] if hz_ else arm.data.bones['pelvis'].head_local.z
        for o in pants:
            bm = bmesh.new(); bm.from_mesh(o.data); M = o.matrix_world
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if (Ai @ (M @ v.co)).z > hem + 0.06], context='VERTS'); bm.to_mesh(o.data); bm.free()
    arm.rotation_mode = 'XYZ'; arm.location = (loc[0], loc[1], H(*loc) - 0.01)
    dx, dy = face_to[0] - loc[0], face_to[1] - loc[1]; arm.rotation_euler = (0, 0, math.atan2(dx, -dy))
    bpy.context.view_layer.update()
    return arm, body

def cdir(arm, left, fwd, up): return (arm.matrix_world.to_3x3().normalized() @ Vector((left, -fwd, up))).normalized()
CHILD = {'upperarm_l': 'lowerarm_l', 'lowerarm_l': 'hand_l', 'hand_l': 'middle_01_l', 'upperarm_r': 'lowerarm_r', 'lowerarm_r': 'hand_r', 'hand_r': 'middle_01_r',
         'thigh_l': 'calf_l', 'calf_l': 'foot_l', 'thigh_r': 'calf_r', 'calf_r': 'foot_r', 'spine_03': 'neck_01', 'neck_01': 'head', 'spine_01': 'spine_02'}
def aim(arm, b, d, amt=1.0):
    bpy.context.view_layer.update()
    pb = arm.pose.bones[b]; mw = arm.matrix_world
    cur = (mw @ arm.pose.bones[CHILD[b]].head - mw @ pb.head).normalized()
    q = Quaternion().slerp(cur.rotation_difference(d), amt)
    R = mw.to_3x3().normalized(); qa = R.inverted() @ q.to_matrix() @ R
    M = pb.matrix.copy(); pb.matrix = Matrix.Translation(M.to_translation()) @ (qa @ M.to_3x3()).to_4x4()
    bpy.context.view_layer.update()
def turn(arm, b, axis_world, ang):
    bpy.context.view_layer.update(); pb = arm.pose.bones[b]; R = arm.matrix_world.to_3x3().normalized()
    qa = R.inverted() @ Quaternion(axis_world, ang).to_matrix() @ R; M = pb.matrix.copy()
    pb.matrix = Matrix.Translation(M.to_translation()) @ (qa @ M.to_3x3()).to_4x4(); bpy.context.view_layer.update()
def arms_down(arm, side, fwd=0.08, out=0.16, bend=0.25):
    s = 1 if side == 'l' else -1
    aim(arm, f'upperarm_{side}', cdir(arm, s * out, fwd, -1)); aim(arm, f'lowerarm_{side}', cdir(arm, s * out * 0.4, fwd + bend, -1)); aim(arm, f'hand_{side}', cdir(arm, s * 0.05, fwd + bend * 0.8, -1))


# ---------- v2 skin: real for main cast, light blue for everyone else ----------
def pbsdf(m): return next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m and m.use_nodes else None
def base_src(m, b):
    l = b.inputs['Base Color'].links; return l[0].from_socket if l else None
def tint_mat(m, col, lo=0.55, hi=1.0):
    b = pbsdf(m); src = base_src(m, b)
    if not b or not src: return
    nt = m.node_tree; bw = nt.nodes.new('ShaderNodeRGBToBW'); mr = nt.nodes.new('ShaderNodeMapRange'); vs = nt.nodes.new('ShaderNodeVectorMath'); vs.operation = 'SCALE'
    mr.inputs['To Min'].default_value = lo; mr.inputs['To Max'].default_value = hi
    vs.inputs[0].default_value = col
    nt.links.new(src, bw.inputs[0]); nt.links.new(bw.outputs[0], mr.inputs['Value']); nt.links.new(mr.outputs[0], vs.inputs['Scale']); nt.links.new(vs.outputs[0], b.inputs['Base Color'])
def desat(m, sat=0.15, val=1.0):
    b = pbsdf(m); src = base_src(m, b)
    if not b or not src: return
    nt = m.node_tree; hs = nt.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = sat; hs.inputs['Value'].default_value = val
    nt.links.new(src, hs.inputs['Color']); nt.links.new(hs.outputs[0], b.inputs['Base Color'])
def skin_up(m, blue=False, sat=1.0):
    b = pbsdf(m)
    if not b: return
    if blue: tint_mat(m, lin(0xa8c8ea), 0.62, 1.05)
    elif sat != 1.0: desat(m, sat, 0.97)
    b.inputs['Roughness'].default_value = 0.5
    b.inputs['Subsurface Weight'].default_value = 0.15 if not blue else 0.08
    b.inputs['Subsurface Radius'].default_value = (1.0, 0.4, 0.25); b.inputs['Subsurface Scale'].default_value = 0.006
    b.inputs['Specular IOR Level'].default_value = 0.42
    try: b.inputs['Coat Weight'].default_value = 0.0
    except Exception: pass
TINTS = {'sweater_fisherman': (0xb8ab92, 0.5), 'turtle_neck': (0x3b3a3f, 0.5), 'coat': (0x7a5a3e, 0.5), 'elvs_disco_pencilskirt1': (0x4a3f38, 0.5),
         'mens_trench_coat': (0x9a8264, 0.78), 'uniform_jacket': (0x262c3a, 0.45), 'uniform_pants': (0x262c3a, 0.45), 'uniform_cap': (0x262c3a, 0.45),
         'ponytail': (0x2a1e18, 0.3), 'bob0': (0x2a1e18, 0.3)}
DESAT = {'jacket_tie_pants': 0.12, 'knitted_hat': 0.6}
SKIN_SAT = {'woman': 0.82}
def import_cast(name, loc, face_to, blue=False):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{CHARS}/{name}.glb')
    objs = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in objs if o.type == 'ARMATURE')
    junk = [o for o in objs if o.type == 'MESH' and o.name.lower().startswith('icosphere')]
    objs = [o for o in objs if o not in junk]
    for o in junk: bpy.data.objects.remove(o)
    body = None
    for o in objs:
        if o.type != 'MESH': continue
        nm = o.name.lower(); key = nm.split('.', 1)[-1]
        for p in o.data.polygons: p.use_smooth = True
        if nm.endswith('body'):
            body = o
            for m in o.data.materials:
                skin_up(m, False, 1.0)        # base settings (roughness, SSS radius)
                try:                          # skin v2: tone, lips, flush, pores, SSS (blue extras tinted after the detail)
                    sys.path.insert(0, os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])))
                    import skin_v2 as SV
                    ok_ = SV.skin_v2(m, SKIN_DIR, tone=SV.TONES.get(name, (0.9, 0.8, 0.72)), lip=SV.LIPS.get(name, (0.6, 0.4, 0.4)), blue=(lin(0xa8c8ea) if blue else None))
                    if not ok_: skin_up(m, blue, SKIN_SAT.get(name, 1.0))
                except Exception as e_:
                    log('skin_v2 failed', name, e_); skin_up(m, blue, SKIN_SAT.get(name, 1.0))
        elif 'boot' in nm or 'shoe' in nm or 'botas' in nm:
            o.data.materials.clear(); o.data.materials.append(SHOE)
        else:
            for k, (c, lo) in TINTS.items():
                if key.startswith(k):
                    for m in o.data.materials: tint_mat(m, lin(c), lo, 1.0)
            for k, sat in DESAT.items():
                if key.startswith(k):
                    for m in o.data.materials: desat(m, sat)
        log('mesh', o.name, [(m.name, bool(pbsdf(m) and base_src(m, pbsdf(m)))) for m in o.data.materials if m])
    tops = [o for o in objs if o.type == 'MESH' and any(k in o.name.lower() for k in ('sweater', 'lusekofta', 'jacket', 'coat', 'turtle'))]
    pants = [o for o in objs if o.type == 'MESH' and ('pants' in o.name.lower() and 'jacket' not in o.name.lower())]
    if tops and pants:
        # trim the trouser tops just above the top garment's actual hem, so they always overlap (no skin gap at the waist)
        Ai = arm.matrix_world.inverted(); hz_ = []
        for t in tops:
            armg_ = {g.index for g in t.vertex_groups if re.match(r'(upperarm|lowerarm|hand)', g.name)}
            for v in t.data.vertices:
                if sum(g.weight for g in v.groups if g.group in armg_) < 0.3: hz_.append((Ai @ (t.matrix_world @ v.co)).z)
        hz_.sort(); hem = hz_[max(0, int(len(hz_) * 0.03))] if hz_ else arm.data.bones['pelvis'].head_local.z
        for o in pants:
            bm = bmesh.new(); bm.from_mesh(o.data); M = o.matrix_world
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if (Ai @ (M @ v.co)).z > hem + 0.06], context='VERTS'); bm.to_mesh(o.data); bm.free()
    bpy.context.view_layer.update()
    meshes = [o for o in objs if o.type == 'MESH']
    hats = [o for o in meshes if any(k in o.name.lower() for k in ('hat', 'cap', 'beanie'))]
    hairs = [o for o in meshes if any(k in o.name.lower() for k in ('short0', 'ponytail', 'bob0', 'braid', 'long0'))]
    if hats and body is not None:
        # seat peaked caps on the skull (they were sized over the hair volume and float once the hair is trimmed)
        btop = max((body.matrix_world @ v.co).z for v in body.data.vertices)
        for h in hats:
            if 'cap' not in h.name.lower(): continue
            hmin = min((h.matrix_world @ v.co).z for v in h.data.vertices)
            d = hmin - (btop - 0.097)
            if d > 0:
                h.data.transform(Matrix.Translation(h.matrix_world.inverted().to_3x3() @ Vector((0, 0, -d)))); h.data.update(); log('cap seated', h.name, round(d, 3))
        bpy.context.view_layer.update()
    if hats:
        hz = min((h.matrix_world @ v.co).z for h in hats for v in h.data.vertices)
        if body is not None and any('cap' in h.name.lower() for h in hats):
            bm = bmesh.new(); bm.from_mesh(body.data); M = body.matrix_world
            dead = [v for v in bm.verts if (M @ v.co).z > hz + 0.05]
            bmesh.ops.delete(bm, geom=dead, context='VERTS'); bm.to_mesh(body.data); bm.free(); log('scalp hidden under cap', len(dead))
        for o in hairs:
            bm = bmesh.new(); bm.from_mesh(o.data); M = o.matrix_world
            dead = [v for v in bm.verts if (M @ v.co).z > hz + 0.035]
            bmesh.ops.delete(bm, geom=dead, context='VERTS'); bm.to_mesh(o.data); bm.free(); log('hair trimmed', o.name, len(dead))
            if body is not None:
                sw_ = o.modifiers.new('hug_scalp', 'SHRINKWRAP'); sw_.target = body; sw_.wrap_method = 'NEAREST_SURFACEPOINT'; sw_.offset = 0.0035; sw_.wrap_mode = 'OUTSIDE_SURFACE'
    # cull body skin that sits under clothing (ray along the skin normal hits a garment within 2.5 cm) -> nothing can poke through
    skip = ('short0', 'ponytail', 'bob0', 'braid', 'long0', 'eyebrow', 'eyelash', 'eyes', 'high-poly', 'low-poly')
    cloth = [o for o in meshes if o is not body and not any(k in o.name.lower() for k in skip)]
    if body and cloth:
        from mathutils.bvhtree import BVHTree
        dg = bpy.context.evaluated_depsgraph_get(); trees = [BVHTree.FromObject(o, dg) for o in cloth]
        Mi = [o.matrix_world.inverted() for o in cloth]; M = body.matrix_world; N3 = M.to_3x3()
        bm = bmesh.new(); bm.from_mesh(body.data); bm.normal_update(); dead = []
        for v in bm.verts:
            pw = M @ v.co; nw = (N3 @ v.normal).normalized()
            for t, mi in zip(trees, Mi):
                po = mi @ (pw - nw * 0.002); no = (mi.to_3x3() @ nw).normalized()
                if t.ray_cast(po, no, 0.025)[0] is not None: dead.append(v); break
        bmesh.ops.delete(bm, geom=dead, context='VERTS'); bm.to_mesh(body.data); bm.free(); log('skin culled', name, len(dead))
    # inner garments under the coat: same test, so shirts/sweaters can't show through the coat sleeves
    outer = [o for o in cloth if any(k in o.name.lower() for k in ('trench', '.coat'))]
    if outer:
        from mathutils.bvhtree import BVHTree
        dg = bpy.context.evaluated_depsgraph_get(); ot = [(BVHTree.FromObject(c, dg), c.matrix_world.inverted()) for c in outer]
        for o in cloth:
            if o in outer or any(k in o.name.lower() for k in ('hat', 'cap', 'beanie', 'boot', 'shoe', 'botas')): continue
            M = o.matrix_world; N3 = M.to_3x3(); bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); dead = []
            armg = {g.index for g in o.vertex_groups if re.match(r'(upperarm|lowerarm|hand)', g.name)}; dl = bm.verts.layers.deform.verify()
            for v in bm.verts:
                if sum(w for gi, w in v[dl].items() if gi in armg) > 0.5: dead.append(v); continue   # inner sleeve: always under the coat sleeve
                pw = M @ v.co; nw = (N3 @ v.normal).normalized()
                if any(t.ray_cast(mi @ (pw + nw * 0.001), (mi.to_3x3() @ -nw).normalized(), 0.012)[0] is not None for t, mi in ot): dead.append(v)   # sticks out through the coat
            bmesh.ops.delete(bm, geom=dead, context='VERTS'); bm.to_mesh(o.data); bm.free(); log('layer culled', o.name, len(dead))
    if any(k in o.name.lower() for o in meshes for k in ('trench', '.coat')):
        nz = (arm.matrix_world @ arm.data.bones['neck_01'].head_local).z - 0.05   # collar stays put; only the body of the layer tucks
        for o in meshes:
            amt = next((v for k, v in (('jacket_tie', 0.008), ('sweater', 0.006), ('turtle', 0.003)) if k in o.name.lower()), 0)
            if amt:
                vg = o.vertex_groups.new(name='tuckzone'); Mo = o.matrix_world
                vg.add([v.index for v in o.data.vertices if (Mo @ v.co).z < nz], 1.0, 'REPLACE')
                d = o.modifiers.new('tuck', 'DISPLACE'); d.direction = 'NORMAL'; d.mid_level = 0.0; d.strength = -amt; d.vertex_group = 'tuckzone'
                log('tucked', o.name)
    arm.rotation_mode = 'XYZ'; arm.location = (loc[0], loc[1], H(*loc) - 0.01)
    dx, dy = face_to[0] - loc[0], face_to[1] - loc[1]; arm.rotation_euler = (0, 0, math.atan2(dx, -dy))
    bpy.context.view_layer.update()
    return arm, body


# ======================= ISDAL v2 — SECTION A valley stills (shots 1-5) =======================
log('section A')
CAMINFO = {}
def camera(name, loc, look, lens, focus_loc, fstop):
    CAMINFO[name] = (Vector(loc), Vector(look), lens, Vector(focus_loc))
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd); sc.collection.objects.link(co); co.location = loc
    co.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.focus_distance = (Vector(focus_loc) - Vector(loc)).length; return co
def look_from(a, b): return math.atan2(b[0] - a[0], -(b[1] - a[1]))
def char(nm, loc, face, blue):
    a, b = import_cast(nm, loc, face, blue); arms_down(a, 'l', 0.1, 0.13, 0.3); arms_down(a, 'r', 0.1, 0.13, 0.3); return a
def mat(name, rgb, rough=0.9):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough; return m
# --- the find among the boulders: a blackened, half-hidden shape (never shown clearly) ---
CHAR = mat('charred', (0.012, 0.010, 0.009), 0.95)
random.seed(29)
lumps = []
for i, (dx, dy, sx, sy, sz) in enumerate(((0, 0, 0.42, 0.2, 0.09), (0.38, 0.06, 0.3, 0.17, 0.075), (-0.35, -0.04, 0.26, 0.15, 0.06), (0.1, 0.16, 0.18, 0.1, 0.05), (-0.12, -0.17, 0.2, 0.09, 0.04))):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1, location=(SITE[0] + dx, SITE[1] + dy, H(SITE[0] + dx, SITE[1] + dy) + sz * 0.3))
    l_ = bpy.context.object; l_.scale = (sx, sy, sz); l_.rotation_euler = (random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), 0.5 + random.uniform(-0.4, 0.4))
    t_ = bpy.data.textures.new(f'lump{i}', 'VORONOI'); t_.noise_scale = 0.12; d_ = l_.modifiers.new('d', 'DISPLACE'); d_.texture = t_; d_.strength = 0.05
    t2 = bpy.data.textures.new(f'grit{i}', 'CLOUDS'); t2.noise_scale = 0.03; d2 = l_.modifiers.new('g', 'DISPLACE'); d2.texture = t2; d2.strength = 0.015
    lumps.append(l_)
shape = lumps[0]
for l_ in lumps[1:]: l_.data.materials.append(CHAR)
shape.data.materials.append(CHAR)
# scorched ground disc around it: black ash fading into the heather
ASH = bpy.data.materials.new('ash'); ASH.use_nodes = True; an = ASH.node_tree; ab = an.nodes['Principled BSDF']; ab.inputs['Roughness'].default_value = 1.0
atc = an.nodes.new('ShaderNodeTexCoord'); agr = an.nodes.new('ShaderNodeTexGradient'); agr.gradient_type = 'SPHERICAL'
anz = an.nodes.new('ShaderNodeTexNoise'); anz.inputs['Scale'].default_value = 9; anz.inputs['Detail'].default_value = 8
amx = an.nodes.new('ShaderNodeMath'); amx.operation = 'MULTIPLY_ADD'; amx.inputs[1].default_value = 0.5
an.links.new(atc.outputs['Object'], agr.inputs[0]); an.links.new(atc.outputs['Object'], anz.inputs[0])
an.links.new(anz.outputs[0], amx.inputs[0]); an.links.new(agr.outputs[0], amx.inputs[2])
ar = an.nodes.new('ShaderNodeValToRGB'); ar.color_ramp.elements[0].position = 0.45; ar.color_ramp.elements[0].color = (0, 0, 0, 0)
ar.color_ramp.elements[1].position = 0.75; ar.color_ramp.elements[1].color = (1, 1, 1, 1); an.links.new(amx.outputs[0], ar.inputs[0])
acol = an.nodes.new('ShaderNodeValToRGB'); acol.color_ramp.elements[0].color = (0.006, 0.005, 0.005, 1); acol.color_ramp.elements[1].color = (0.07, 0.068, 0.065, 1); acol.color_ramp.elements[1].position = 0.85
an.links.new(anz.outputs[0], acol.inputs[0]); an.links.new(acol.outputs[0], ab.inputs['Base Color'])
tr = an.nodes.new('ShaderNodeBsdfTransparent'); msh = an.nodes.new('ShaderNodeMixShader')
an.links.new(ar.outputs[0], msh.inputs[0]); an.links.new(tr.outputs[0], msh.inputs[1]); an.links.new(ab.outputs[0], msh.inputs[2])
an.links.new(msh.outputs[0], an.nodes['Material Output'].inputs['Surface'])
bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=60, size=4.2, location=(SITE[0], SITE[1], 0))
disc = bpy.context.object
for v in disc.data.vertices:
    w_ = disc.matrix_world @ v.co; v.co.z = H(w_.x, w_.y) + 0.012
disc.data.materials.append(ASH)
# ash flecks lifted by the wind (for the macro)
FLK = mat('fleck', (0.11, 0.105, 0.1), 1.0)
for i in range(160):
    a_, r_ = random.uniform(0, 6.283), random.uniform(0, 0.8); x, y = SITE[0] + 0.7 + math.cos(a_) * r_, SITE[1] - 0.5 + math.sin(a_) * r_
    up = random.random() < 0.18
    bpy.ops.mesh.primitive_circle_add(vertices=random.randint(3, 5), radius=random.uniform(0.0015, 0.005), fill_type='NGON', location=(x, y, H(x, y) + (random.uniform(0.03, 0.25) if up else random.uniform(0.004, 0.012))))
    f = bpy.context.object; f.rotation_euler = [random.uniform(0, 6.283) for _ in range(3)] if up else (random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0, 6.283))
    f.data.materials.append(FLK)
# a near boulder that hides most of the shape from the trail
blk = place(rock_src[0], SITE[0] + 2.9, SITE[1] - 3.0, 2.3, 0.2)

cams = {}
# ================= SECTION B: THE SCENE (shots 13a–21b, valley shots + 17 ribbon + 18 items) =================
# Same valley, site, burn and boulder as the Cold Open. The family is gone; police are working the scene.
# terrain is a 0.92 m grid, so H() (analytic) can sit a few cm off the rendered surface: snap small things to the real mesh
bpy.context.view_layer.update()
def GZ(x, y):
    o = Vector((x, y, 200)) - ter.location
    hit, loc_, *_ = ter.ray_cast(o, Vector((0, 0, -1)))
    return (loc_ + ter.location).z if hit else H(x, y)
for v in disc.data.vertices:            # re-seat the burn on the real surface
    w_ = disc.matrix_world @ v.co; v.co.z = GZ(w_.x, w_.y) + 0.01
disc.data.update()
for l_ in lumps: l_.location.z = GZ(l_.location.x, l_.location.y) + l_.scale.z * 0.3
def ground_clear(pts, r):
    for o in list(scat.objects):
        if o is blk: continue
        if any(math.hypot(o.location.x - x, o.location.y - y) < r for x, y in pts): bpy.data.objects.remove(o)
def crouch(arm, depth=1.0):
    """squat on the heels: thighs forward, shins back, torso leaning in, head down; then drop to the ground"""
    for s, sx in (('l', 1), ('r', -1)):
        aim(arm, f'thigh_{s}', cdir(arm, sx * 0.28, 1.0, -0.25 + 0.2 * (1 - depth)))
        aim(arm, f'calf_{s}', cdir(arm, sx * 0.05, -0.45, -1.0))
        try: aim(arm, f'foot_{s}', cdir(arm, sx * 0.05, 1.0, -0.15))
        except KeyError: pass
    aim(arm, 'spine_01', cdir(arm, 0, 0.55, 1.0)); aim(arm, 'spine_03', cdir(arm, 0, 0.35, 1.0)); aim(arm, 'neck_01', cdir(arm, 0, 0.9, 0.5))
    # forearms resting on the knees, hands hanging between them
    for s, sx in (('l', 1), ('r', -1)):
        aim(arm, f'upperarm_{s}', cdir(arm, sx * 0.25, 0.75, -0.65)); aim(arm, f'lowerarm_{s}', cdir(arm, -sx * 0.1, 0.9, -0.2)); aim(arm, f'hand_{s}', cdir(arm, -sx * 0.05, 0.4, -1.0))
    bpy.context.view_layer.update()
    mw = arm.matrix_world; low = min((mw @ arm.pose.bones[f'foot_{s}'].head).z for s in 'lr')
    gx, gy = arm.location.x, arm.location.y
    arm.location.z -= (low - H(gx, gy)) - 0.08; bpy.context.view_layer.update()
CHILD.update({'foot_l': 'ball_l', 'foot_r': 'ball_r'})
def kneel(arm, down='r', hat=False):
    """genuflect: one knee on the ground, the other foot planted in front taking the weight, forearm on the raised knee"""
    up = 'l' if down == 'r' else 'r'; su = 1 if up == 'l' else -1; sd_ = -su
    aim(arm, f'thigh_{up}', cdir(arm, su * 0.18, 1.0, -0.05))          # front thigh roughly level
    aim(arm, f'calf_{up}', cdir(arm, su * 0.02, 0.08, -1.0))            # front shin vertical, foot flat
    aim(arm, f'foot_{up}', cdir(arm, su * 0.05, 1.0, -0.12))
    aim(arm, f'thigh_{down}', cdir(arm, sd_ * 0.1, 0.18, -1.0))         # back thigh straight down to the knee
    aim(arm, f'calf_{down}', cdir(arm, sd_ * 0.03, -1.0, -0.08))        # back shin along the ground
    aim(arm, f'foot_{down}', cdir(arm, 0, -0.35, -1.0))                 # toes tucked under
    aim(arm, 'spine_01', cdir(arm, 0, 0.22, 1.0)); aim(arm, 'spine_03', cdir(arm, 0, 0.32, 1.0)); aim(arm, 'neck_01', cdir(arm, 0, 0.75, 0.6))
    # forearm resting across the raised knee, hand hanging over it
    aim(arm, f'upperarm_{up}', cdir(arm, su * 0.1, 0.45, -0.88)); aim(arm, f'lowerarm_{up}', cdir(arm, -su * 0.35, 0.93, -0.05)); aim(arm, f'hand_{up}', cdir(arm, -su * 0.1, 0.45, -1.0))
    # other arm: hand resting on the back thigh (or holding the hat low)
    aim(arm, f'upperarm_{down}', cdir(arm, sd_ * 0.12, 0.12, -1.0)); aim(arm, f'lowerarm_{down}', cdir(arm, -sd_ * 0.05, 0.75, -0.65)); aim(arm, f'hand_{down}', cdir(arm, 0, 0.3, -1.0))
    bpy.context.view_layer.update()
    mw = arm.matrix_world; pb_ = arm.pose.bones
    low = min((mw @ pb_[f'calf_{down}'].head).z, (mw @ pb_[f'foot_{up}'].head).z - 0.06, (mw @ pb_[f'ball_{down}'].head).z)
    arm.location.z -= (low - GZ(arm.location.x, arm.location.y)) - 0.05; bpy.context.view_layer.update()

# ---- police at the scene ----
fa_objs = []
DET = (SITE[0] + 1.15, SITE[1] - 1.05)            # crouched at the edge of the burn
ground_clear([SITE, DET, (SITE[0] + 3.5, SITE[1] - 2.2), (SITE[0] - 2.6, SITE[1] + 1.4)], 1.6)
det, _ = import_cast('detective', DET, SITE, False)
kneel(det, 'r')
copa, _ = import_cast('cop_a', (SITE[0] + 3.5, SITE[1] - 2.2), SITE, False); arms_down(copa, 'l', 0.1, 0.13, 0.3); arms_down(copa, 'r', 0.1, 0.13, 0.3)
copb, _ = import_cast('cop_b', (SITE[0] - 2.6, SITE[1] + 1.4), (SITE[0] + 0.5, SITE[1] - 0.6), False)
kneel(copb, 'l')                                   # kneeling to place a marker
turn(copa, 'neck_01', Vector((0, 0, 1)), math.radians(12))

# ---- numbered evidence tent markers (white card, black numerals) ----
MK = mat('marker_card', (0.78, 0.76, 0.70), 0.6); MKI = mat('marker_ink', (0.015, 0.015, 0.015), 0.5)
def marker(n, x, y, rot):
    z = GZ(x, y); o = bpy.data.objects.new(f'mk{n}', None); sc.collection.objects.link(o); o.location = (x, y, z); o.rotation_euler = (0, 0, rot)
    for side in (1, -1):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, side * 0.033, 0.067)); p_ = bpy.context.object
        p_.scale = (0.14, 0.075, 1); p_.rotation_euler = (math.radians(side * 64), 0, 0); p_.parent = o
        sol = p_.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.0015; p_.data.materials.append(MK)
        cu = bpy.data.curves.new(f'n{n}{side}', 'FONT'); cu.body = str(n); cu.size = 0.08; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = 0.0003
        t_ = bpy.data.objects.new(f'nt{n}{side}', cu); sc.collection.objects.link(t_); t_.data.materials.append(MKI); t_.parent = p_
        t_.location = (0, 0, 0.0012 * side if side > 0 else -0.0012); t_.rotation_euler = (0, 0, 0 if side > 0 else math.pi)
    return o
MARKS = [(1, SITE[0] + 0.55, SITE[1] - 0.55, 0.4), (2, SITE[0] - 0.7, SITE[1] + 0.35, 1.1), (3, SITE[0] + 0.2, SITE[1] + 0.75, -0.3),
         (4, SITE[0] - 1.4, SITE[1] - 0.6, 0.9), (5, SITE[0] + 1.5, SITE[1] + 0.4, -0.8), (6, SITE[0] - 2.2, SITE[1] + 1.0, 0.2)]
mks = [marker(*m) for m in MARKS]

# ---- 17: blue ribbon caught on a rock, one end singed ----
RB = (SITE[0] - 0.95, SITE[1] - 1.25)
rr = place(rock_src[1], RB[0], RB[1], 0.55, 0.12)
RIB = bpy.data.materials.new('ribbon'); RIB.use_nodes = True; rn = RIB.node_tree; rbd = rn.nodes['Principled BSDF']
rbd.inputs['Roughness'].default_value = 0.32; rbd.inputs['Sheen Weight'].default_value = 0.6
rco = rn.nodes.new('ShaderNodeTexCoord'); rsep = rn.nodes.new('ShaderNodeSeparateXYZ'); rn.links.new(rco.outputs['Generated'], rsep.inputs[0])
rnz = rn.nodes.new('ShaderNodeTexNoise'); rnz.inputs['Scale'].default_value = 30; rn.links.new(rco.outputs['UV'], rnz.inputs[0])
rad = rn.nodes.new('ShaderNodeMath'); rad.operation = 'MULTIPLY_ADD'; rad.inputs[1].default_value = 0.08
rn.links.new(rnz.outputs[0], rad.inputs[0]); rn.links.new(rsep.outputs['X'], rad.inputs[2])
rramp = rn.nodes.new('ShaderNodeValToRGB'); E = rramp.color_ramp.elements
E[0].position = 0.10; E[0].color = (0.01, 0.008, 0.007, 1); E[1].position = 0.24; E[1].color = (*lin(0x23407a), 1)
e2 = E.new(0.16); e2.color = (*lin(0x4a3424), 1)   # singed at the near (left) end
rn.links.new(rad.outputs[0], rramp.inputs[0]); rn.links.new(rramp.outputs[0], rbd.inputs['Base Color'])
bpy.context.view_layer.update(); dg_ = bpy.context.evaluated_depsgraph_get()
def surf(x, y):
    hit, loc_, *_ = sc.ray_cast(dg_, Vector((x, y, 50)), Vector((0, 0, -1)))
    return max(loc_.z if hit else GZ(x, y), GZ(x, y)) + 0.004
RBLUE = bpy.data.materials.new('ribbon_satin'); RBLUE.use_nodes = True; rbn = RBLUE.node_tree.nodes['Principled BSDF']
rbn.inputs['Base Color'].default_value = (*lin(0x1c3576), 1); rbn.inputs['Roughness'].default_value = 0.22
rbn.inputs['Anisotropic'].default_value = 0.85; rbn.inputs['Sheen Weight'].default_value = 0.35; rbn.inputs['Coat Weight'].default_value = 0.0
RCHAR = mat('ribbon_char', (0.01, 0.008, 0.007), 0.95); RBRN = mat('ribbon_scorch', lin(0x3e2a1c), 0.85)
# path: across the rock top, then over the near edge and down into the heather; tilt adds twists
pts_, tilts_ = [], []
for i in range(40):
    t = i / 39.0
    x = -0.10 + 0.24 * t + 0.02 * math.sin(t * 9.0)
    y = 0.03 * math.sin(t * 5.5 + 0.6) - 0.10 * max(0.0, t - 0.55) ** 1.3
    pts_.append((RB[0] + x, RB[1] + y)); tilts_.append(1.4 * math.sin(t * 7.0) + (2.6 if 0.3 < t < 0.42 else 0))
cu = bpy.data.curves.new('rib', 'CURVE'); cu.dimensions = '3D'; sp = cu.splines.new('NURBS'); sp.points.add(len(pts_) - 1); sp.use_endpoint_u = True; sp.order_u = 4
for i, (pt_, (x, y)) in enumerate(zip(sp.points, pts_)):
    lift = 0.006 + (0.012 if 0.3 < i / 39 < 0.42 else 0)          # a soft loop where it twists
    pt_.co = (x, y, surf(x, y) + lift, 1); pt_.tilt = tilts_[i]
rz = surf(RB[0], RB[1])
prof = bpy.data.curves.new('rib_prof', 'CURVE'); ps_ = prof.splines.new('POLY'); ps_.points.add(1)
ps_.points[0].co = (-0.0055, 0, 0, 1); ps_.points[1].co = (0.0055, 0, 0, 1)
profo = bpy.data.objects.new('rib_prof', prof); sc.collection.objects.link(profo); profo.hide_render = True
cu.bevel_mode = 'OBJECT'; cu.bevel_object = profo; cu.use_fill_caps = False; cu.twist_mode = 'MINIMUM'; cu.resolution_u = 6
rob = bpy.data.objects.new('ribbon', cu); sc.collection.objects.link(rob)
bpy.context.view_layer.objects.active = rob; bpy.ops.object.select_all(action='DESELECT'); rob.select_set(True); bpy.ops.object.convert(target='MESH')
for m_ in (RBLUE, RBRN, RCHAR): rob.data.materials.append(m_)
# burnt start: charred, brown scorch line, and a ragged, shrunken tip
x0_ = pts_[0][0]; y0_ = pts_[0][1]
for v in rob.data.vertices:
    w_ = rob.matrix_world @ v.co; d_ = math.hypot(w_.x - x0_, w_.y - y0_)
    if d_ < 0.02: v.co.z -= 0.0015 * (1 - d_ / 0.02); v.co.x += 0.0015 * math.sin(v.index * 3.1) * (1 - d_ / 0.02)
for f_ in rob.data.polygons:
    w_ = rob.matrix_world @ f_.center; d_ = math.hypot(w_.x - x0_, w_.y - y0_) + 0.004 * math.sin(f_.center.y * 1500 + f_.center.x * 700)
    f_.material_index = 2 if d_ < 0.022 else (1 if d_ < 0.034 else 0)
    f_.use_smooth = True
sol = rob.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.0005
ws = rob.modifiers.new('w', 'SUBSURF'); ws.levels = ws.render_levels = 1

# ---- 18: items in the heather, each with an evidence tag ----
IT = (SITE[0] + 2.4, SITE[1] + 1.6); ground_clear([IT], 1.2)
GLS = bpy.data.materials.new('amber_glass'); GLS.use_nodes = True; gl = GLS.node_tree.nodes['Principled BSDF']
gl.inputs['Base Color'].default_value = (*lin(0xc07a28), 1); gl.inputs['Transmission Weight'].default_value = 1.0; gl.inputs['Roughness'].default_value = 0.08; gl.inputs['IOR'].default_value = 1.5
CAP = mat('cap', (0.75, 0.74, 0.7), 0.4); PLS = mat('plastic_milky', (0.72, 0.72, 0.68), 0.35); PAP = mat('greaseproof', (0.7, 0.62, 0.48), 0.8)
TAG = mat('tag_card', (0.72, 0.66, 0.52), 0.85); STR = mat('string', (0.55, 0.48, 0.38), 0.9)
def on_ground(o, x, y, lift): o.location = (x, y, GZ(x, y) + lift)
def tag(n, x, y, rot):
    bpy.ops.mesh.primitive_plane_add(size=1); t_ = bpy.context.object; t_.scale = (0.085, 0.042, 1); on_ground(t_, x, y, 0.006); t_.rotation_euler = (0.06, -0.04, rot)
    t_.data.materials.append(TAG)
    cu_ = bpy.data.curves.new(f'tg{n}', 'FONT'); cu_.body = f'BEVIS {n}'; cu_.size = 0.016; cu_.align_x = 'CENTER'; cu_.align_y = 'CENTER'
    tt = bpy.data.objects.new(f'tgt{n}', cu_); sc.collection.objects.link(tt); tt.data.materials.append(MKI); tt.parent = t_; tt.location = (0, 0, 0.0008)
    return t_
def lathe(name, prof, m_, segs=48):
    # prof: [(r, z), ...] bottom to top; revolve about local Z
    bm_ = bmesh.new(); vs = [bm_.verts.new((r_, 0, z_)) for r_, z_ in prof]
    for i in range(len(vs) - 1): bm_.edges.new((vs[i], vs[i + 1]))
    bmesh.ops.spin(bm_, geom=bm_.verts[:] + bm_.edges[:], angle=2 * math.pi, steps=segs, axis=(0, 0, 1), cent=(0, 0, 0))
    bmesh.ops.remove_doubles(bm_, verts=bm_.verts[:], dist=1e-5)
    me_ = bpy.data.meshes.new(name); bm_.to_mesh(me_); bm_.free(); o_ = bpy.data.objects.new(name, me_); sc.collection.objects.link(o_)
    for f_ in me_.polygons: f_.use_smooth = True
    o_.data.materials.append(m_); so_ = o_.modifiers.new('t', 'SOLIDIFY'); so_.thickness = 0.0012; return o_
def lay(o_, x, y, rz_, r_):
    o_.rotation_euler = (math.radians(90), 0, rz_); o_.location = (x, y, GZ(x, y) + r_ * 0.92)
# thin the grass around the items so they read (heather stays around the edges)
for v in ter.data.vertices:
    wv = ter.matrix_world @ v.co; d_ = math.hypot(wv.x - IT[0] - 0.1, wv.y - IT[1] - 0.05)
    if d_ < 0.9:
        try: w0 = vg.weight(v.index)
        except RuntimeError: w0 = 0
        vg.add([v.index], w0 * (0.08 + 0.92 * (d_ / 0.9) ** 3), 'REPLACE')
# empty amber pill bottle on its side, white cap beside it, paper label
LBL = mat('pill_label', (0.8, 0.77, 0.68), 0.7)
pb_ = lathe('pill_bottle', [(0.0, 0.0), (0.015, 0.0), (0.0172, 0.002), (0.0172, 0.046), (0.015, 0.051), (0.0115, 0.053), (0.0115, 0.061), (0.0105, 0.061)], GLS)
lay(pb_, IT[0] - 0.25, IT[1] + 0.02, 0.6, 0.0172)
lb_ = lathe('pill_label', [(0.01745, 0.012), (0.01745, 0.038)], LBL); lb_.modifiers['t'].thickness = 0.0002; lay(lb_, IT[0] - 0.25, IT[1] + 0.02, 0.6, 0.0172)
cp_ = lathe('pill_cap', [(0.0, 0.0145), (0.0128, 0.0145), (0.0135, 0.013), (0.0135, 0.0), (0.0122, 0.0)], CAP); lay(cp_, IT[0] - 0.33, IT[1] - 0.06, 2.2, 0.0135)
# packed lunch: greaseproof paper, folded and crinkled, tied with string
PAP2 = bpy.data.materials.new('greaseproof2'); PAP2.use_nodes = True; pp = PAP2.node_tree.nodes['Principled BSDF']
pp.inputs['Base Color'].default_value = (*lin(0xcdbb96), 1); pp.inputs['Roughness'].default_value = 0.45; pp.inputs['Transmission Weight'].default_value = 0.25
pp.inputs['Subsurface Weight'].default_value = 0.2
bpy.ops.mesh.primitive_cube_add(size=1); lu = bpy.context.object; lu.scale = (0.14, 0.095, 0.045); bpy.ops.object.transform_apply(scale=True)
on_ground(lu, IT[0] + 0.05, IT[1] + 0.14, 0.022); lu.rotation_euler = (0.04, 0.03, -0.3)
bv = lu.modifiers.new('b', 'BEVEL'); bv.width = 0.008; bv.segments = 3
sbs = lu.modifiers.new('s', 'SUBSURF'); sbs.subdivision_type = 'SIMPLE'; sbs.levels = sbs.render_levels = 5
for nm_, sc_, st_ in (('cr1', 0.025, 0.004), ('cr2', 0.006, 0.0012)):
    t_ = bpy.data.textures.new(nm_, 'VORONOI'); t_.noise_scale = sc_; d_ = lu.modifiers.new(nm_, 'DISPLACE'); d_.texture = t_; d_.strength = st_; d_.mid_level = 0.6
lu.data.materials.append(PAP2)
for k_, (rx_, rz2) in enumerate(((0.074, -0.3), (0.051, -0.3 + math.pi / 2))):
    bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=0.015, major_segments=72, minor_segments=8, location=lu.location); tw = bpy.context.object
    tw.scale = (rx_, 0.026, 0.08); tw.rotation_euler = (math.radians(90), 0, rz2); tw.data.materials.append(STR)
# two milky plastic bottles with shoulders, necks and caps; one lying, one tipped against a tussock
for i, (dx, dy, rz_) in enumerate(((0.33, -0.1, 1.2), (0.46, 0.2, -0.4))):
    b_ = lathe(f'pbottle{i}', [(0.0, 0.0), (0.026, 0.0), (0.03, 0.006), (0.03, 0.12), (0.024, 0.142), (0.012, 0.158), (0.011, 0.172), (0.0, 0.172)], PLS)
    lay(b_, IT[0] + dx, IT[1] + dy, rz_, 0.03)
    c_ = lathe(f'pbcap{i}', [(0.0, 0.0), (0.0125, 0.0), (0.0125, 0.014), (0.0, 0.014)], mat(f'bcap{i}', lin(0x9a2a22) if i == 0 else lin(0xe6e2d8), 0.4))
    c_.rotation_euler = b_.rotation_euler; c_.location = b_.location + Vector((math.sin(rz_) * 0.172, -math.cos(rz_) * 0.172, 0))
PLS.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = 0.55; PLS.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.28
PLS.node_tree.nodes['Principled BSDF'].inputs['Subsurface Weight'].default_value = 0.3
tags = [tag(n, IT[0] + dx, IT[1] + dy, r_) for n, dx, dy, r_ in ((11, -0.25, -0.08, 0.3), (12, 0.0, 0.0, -0.2), (13, 0.3, -0.18, 0.5), (14, 0.5, 0.06, -0.6))]

# ---- 16b: footprints in wet moss climbing the slope into fog ----
WET = mat('wet_print', (0.03, 0.026, 0.02), 0.04)
FP0 = (SITE[0] - 3.4, SITE[1] + 3.2); UPH = Vector((-0.45, 1.0)).normalized()
ground_clear([(FP0[0] + UPH.x * d, FP0[1] + UPH.y * d) for d in range(-3, 14)], 1.3)
trail_pts = [(FP0[0] + UPH.x * d * 0.5, FP0[1] + UPH.y * d * 0.5) for d in range(-4, 26)]
for v in ter.data.vertices:              # trodden path: no grass along the prints
    wv = ter.matrix_world @ v.co
    if min(math.hypot(wv.x - x, wv.y - y) for x, y in trail_pts) < 1.1: vg.add([v.index], 0.0, 'REPLACE')
for i in range(16):
    d = i * 0.72; side = 0.13 if i % 2 else -0.13
    x = FP0[0] + UPH.x * d + UPH.y * side; y = FP0[1] + UPH.y * d - UPH.x * side
    ang_ = math.atan2(-UPH.x, UPH.y)
    for off, sxx, syy in ((0.045, 0.05, 0.085), (-0.085, 0.038, 0.045)):     # sole, then heel (boot print)
        bpy.ops.mesh.primitive_circle_add(vertices=24, radius=1, fill_type='NGON'); f_ = bpy.context.object
        f_.scale = (sxx, syy, 1); f_.rotation_euler = (0, 0, ang_); on_ground(f_, x + UPH.x * off, y + UPH.y * off, 0.006); f_.data.materials.append(WET)

# ---- cameras ----
sz = H(*SITE)
# 13a slow aerial, straight down over the scene: police and markers in long coats
cams['s13a'] = camera('s13a', (SITE[0] - 3.2, SITE[1] - 5.4, sz + 6.5), (SITE[0] + 0.3, SITE[1] - 0.2, sz), 32, (SITE[0], SITE[1], sz), 8)
# 13b low close-up: marker 1 beside the blackened patch, focus racks to the boulder (still: focus on the marker)
m1 = Vector((MARKS[0][1], MARKS[0][2], H(MARKS[0][1], MARKS[0][2]) + 0.05))
dB = (Vector((blk.location.x, blk.location.y, 0)) - Vector((m1.x, m1.y, 0))).normalized()
dS = (Vector((SITE[0], SITE[1], 0)) - Vector((m1.x, m1.y, 0))).normalized()
m1 = Vector((m1.x, m1.y, GZ(m1.x, m1.y) + 0.06))
sd13 = Vector((-dS.y, dS.x, 0))
cands13 = [(m1.x - dS.x * 0.55 + sg * sd13.x * 0.65, m1.y - dS.y * 0.55 + sg * sd13.y * 0.65) for sg in (1, -1)]
cx13, cy13 = max(cands13, key=lambda c: math.hypot(c[0] - DET[0], c[1] - DET[1]))   # stay clear of the crouching detective
log('13b cam', round(math.hypot(cx13 - DET[0], cy13 - DET[1]), 2))
CLR13 = [o for o in scat.objects if o is not blk and any(math.hypot(o.location.x - x, o.location.y - y) < 0.9 for x, y in ((cx13, cy13), ((cx13 + m1.x) / 2, (cy13 + m1.y) / 2)))]   # hidden only for 13b
c13 = (cx13, cy13, GZ(cx13, cy13) + 0.3)
lk13 = (SITE[0] + sd13.x * 0.25, SITE[1] + sd13.y * 0.25, GZ(*SITE) + 0.25)
cams['s13b'] = camera('s13b', c13, lk13, 35, (SITE[0], SITE[1], GZ(*SITE) + 0.1), 5.6)
# 14a wide: the detective crouched at the boulder, officers behind
dd = Vector((DET[0] - SITE[0], DET[1] - SITE[1], 0)).normalized(); sdd = Vector((-dd.y, dd.x, 0))
c14a = (SITE[0] - dd.x * 2.3 + sdd.x * 0.9, SITE[1] - dd.y * 2.3 + sdd.y * 0.9)
cams['s14a'] = camera('s14a', (c14a[0], c14a[1], GZ(*c14a) + 0.85), (DET[0], DET[1], GZ(*DET) + 0.55), 40, (DET[0], DET[1], GZ(*DET) + 0.6), 4.5)
# 14b push-in on his face as he studies the ground (low, three-quarter front)
hd = det.matrix_world @ det.pose.bones['head'].head
fw = Vector((SITE[0] - DET[0], SITE[1] - DET[1], 0)).normalized(); sd = Vector((-fw.y, fw.x, 0))
c14 = hd + fw * 0.95 + sd * 0.45 + Vector((0, 0, -0.42))
cams['s14b'] = camera('s14b', tuple(c14), tuple(hd + Vector((0, 0, -0.02))), 85, tuple(hd), 2.2)
# 16a long orbit around the boulder in fog, no people (still: 3/4 low wide)
c16 = (blk.location.x + 6.0, blk.location.y - 3.4, H(blk.location.x + 6.0, blk.location.y - 3.4) + 1.1)
cams['s16a'] = camera('s16a', c16, (blk.location.x, blk.location.y, blk.location.z + 0.7), 40, (blk.location.x, blk.location.y, blk.location.z + 0.7), 5.6)
# 16b footprints climbing into white fog
c16b = (FP0[0] - UPH.x * 1.0, FP0[1] - UPH.y * 1.0, GZ(FP0[0] - UPH.x * 1.0, FP0[1] - UPH.y * 1.0) + 1.05)
tgt = (FP0[0] + UPH.x * 4.5, FP0[1] + UPH.y * 4.5, GZ(FP0[0] + UPH.x * 4.5, FP0[1] + UPH.y * 4.5))
cams['s16b'] = camera('s16b', c16b, tgt, 32, (FP0[0] + UPH.x * 2, FP0[1] + UPH.y * 2, H(FP0[0] + UPH.x * 2, FP0[1] + UPH.y * 2)), 4.0)
# 17 macro: the ribbon on the rock
cams['s17'] = camera('s17', (RB[0] - 0.02, RB[1] - 0.36, rz + 0.16), (RB[0] + 0.015, RB[1] - 0.02, rz - 0.01), 70, (RB[0] - 0.06, RB[1] + 0.01, rz), 3.2)
# 18 items with tags, lateral dolly (still: low three-quarter)
cams['s18'] = camera('s18', (IT[0] - 0.05, IT[1] - 0.95, GZ(IT[0], IT[1] - 0.95) + 0.62), (IT[0] + 0.1, IT[1] + 0.05, GZ(*IT)), 45, (IT[0] + 0.08, IT[1] + 0.02, GZ(*IT) + 0.03), 5.6)
# 21a ground level: fog rolling over the empty boulder, markers gone
c21 = (blk.location.x - 2.6, blk.location.y - 3.6, H(blk.location.x - 2.6, blk.location.y - 3.6) + 0.18)
cams['s21a'] = camera('s21a', c21, (blk.location.x, blk.location.y, blk.location.z + 0.5), 28, (blk.location.x, blk.location.y, blk.location.z + 0.5), 5.6)
# 21b wide: the valley in fog, high and pulled back
cams['s21b'] = camera('s21b', (SITE[0] + 6, SITE[1] - 10, sz + 3.2), (SITE[0] - 1, SITE[1] + 4, sz + 1.0), 24, (SITE[0], SITE[1], sz), 11)
# ---- Section F (2026-12-16) ----
# 53: two unreadable silhouettes standing up the slope in the fog, at the top of her footprints (only in s53)
SIL = mat('silhouette', (0.008, 0.008, 0.01), 0.95); S53 = []
for nm_, d_, sd_ in (('cop_a', 9.0, -0.45), ('father', 9.5, 0.55)):
    px_ = FP0[0] + UPH.x * d_ + UPH.y * sd_; py_ = FP0[1] + UPH.y * d_ - UPH.x * sd_
    a_, _ = import_cast(nm_, (px_, py_), (FP0[0], FP0[1]), False); arms_down(a_, 'l', 0.1, 0.13, 0.3); arms_down(a_, 'r', 0.1, 0.13, 0.3)
    kids_ = [o for o in bpy.data.objects if o.parent == a_]
    for o in kids_:
        if o.type == 'MESH': o.data.materials.clear(); o.data.materials.append(SIL)
    S53 += [a_] + kids_
c53_ = (FP0[0] - UPH.x * 0.6, FP0[1] - UPH.y * 0.6); t53_ = (FP0[0] + UPH.x * 9.25, FP0[1] + UPH.y * 9.25)
cams['s53'] = camera('s53', (c53_[0], c53_[1], GZ(*c53_) + 0.45), (t53_[0], t53_[1], GZ(*t53_) + 1.0), 50, (t53_[0], t53_[1], GZ(*t53_) + 1.0), 4.0)
# 61b: the empty boulder in fog, camera pulls back (still: start of the move)
c61_ = (blk.location.x + 1.6, blk.location.y - 4.6)
cams['s61b'] = camera('s61b', (c61_[0], c61_[1], H(*c61_) + 1.3), (blk.location.x, blk.location.y, blk.location.z + 0.6), 32, (blk.location.x, blk.location.y, blk.location.z + 0.6), 5.6)
# pose check cameras (not part of the film): side and front of the kneeling detective
sdx = Vector((-fw.y, fw.x, 0))
cams['chk_det_side'] = camera('chk_det_side', (DET[0] + sdx.x * 3.6, DET[1] + sdx.y * 3.6, GZ(*DET) + 0.8), (DET[0], DET[1], GZ(*DET) + 0.6), 35, (DET[0], DET[1], GZ(*DET) + 0.5), 8)
cams['chk_det_front'] = camera('chk_det_front', (DET[0] + fw.x * 3.6, DET[1] + fw.y * 3.6, GZ(*DET) + 0.8), (DET[0], DET[1], GZ(*DET) + 0.6), 35, (DET[0], DET[1], GZ(*DET) + 0.5), 8)
for nm_, a_ in (('chk_copa', copa), ('chk_copb', copb)):
    hb_ = a_.matrix_world @ a_.pose.bones['head'].head; bk_ = a_.matrix_world.to_3x3() @ Vector((0, -1, 0))
    cams[nm_] = camera(nm_, tuple(hb_ + Vector((bk_.x * 0.55 + 0.25, bk_.y * 0.55 + 0.25, 0.08))), tuple(hb_ + Vector((0, 0, 0.05))), 50, tuple(hb_), 5.6)
# per-shot visibility: people only in 13a-14b; markers only in 13a/13b/14a; items/ribbon everywhere (small)
PEOPLE = [o for o in bpy.data.objects if o.parent in (det, copa, copb)] + [det, copa, copb]
MARKOBJ = [o for o in bpy.data.objects if o.name.startswith(('mk', 'nt'))] + [o for o in bpy.data.objects if o.parent in mks]
VIS = {'chk_copa': (True, False), 'chk_copb': (True, False), 'chk_det_side': (True, False), 'chk_det_front': (True, False), 's13a': (True, True), 's13b': (True, True), 's14a': (True, True), 's14b': (True, True),
       's16a': (False, False), 's16b': (False, False), 's17': (False, False), 's18': (False, True), 's21a': (False, False), 's21b': (False, False), 's53': (False, False), 's61b': (False, False)}

r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y = 1920, 1080; r.film_transparent = False
cy = sc.cycles; cy.samples = SAMPLES; cy.use_denoising = True; cy.volume_step_rate = 4; cy.max_bounces = 8
cy.use_adaptive_sampling = True; r.use_persistent_data = False; cy.debug_use_spatial_splits = False
prefs = bpy.context.preferences.addons['cycles'].preferences; dev = None
for t in ('OPTIX', 'CUDA'):
    try:
        prefs.compute_device_type = t; prefs.get_devices()
        if any(d.type == t for d in prefs.devices): dev = t; break
    except Exception as e: log('no', t, e)
for d in prefs.devices: d.use = d.type != 'CPU'
cy.device = 'GPU' if dev else 'CPU'; log('device', dev, [d.name for d in prefs.devices if d.use])
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception as e: log('denoiser', e); cy.use_denoising = False
sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = 'AgX - Medium Low Contrast'
except Exception as e: log('look', e)
sc.view_settings.exposure = 0.15


sc.view_settings.exposure = 0.0
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else [k for k in cams if not k.startswith('chk_')]
def prep_shot(k):
    ppl, mkv = VIS.get(k, (True, True))
    for o in PEOPLE: o.hide_render = not ppl
    for o in MARKOBJ: o.hide_render = not mkv
    for o in CLR13: o.hide_render = (k == 's13b')
    for o in S53: o.hide_render = (k != 's53')
for k in ([] if os.environ.get('ANIM') else ONLY):
    prep_shot(k)
    sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)

ANIM_HOOKS = []; ANIM_SETUP = []
if os.environ.get('ANIM') and not os.environ.get('NOPASS2'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'pass2_valley.py')).read())
# ================= ANIMATION (MOTION_PLAN_AB.md, approved 2026-12-06) =================
# ANIM=1 renders PNG sequences OUT/<shot>/0001.png...; FRAMES=a-b limits the frame range (1-based, inclusive)
if os.environ.get('ANIM'):
    FPS = 30; sc.render.fps = FPS; r.use_persistent_data = True
    if not os.environ.get('PCT'): r.resolution_percentage = 100
    # shot: (seconds, move dict). Offsets in metres; 'fwd'/'right'/'up' are camera-relative, 'dz' world vertical,
    # 'orbit' degrees about the look point (positive = clockwise seen from above), 'tilt' raises the look point (degrees),
    # 'rack' = (time_s, focus point) changes focus from the start point to that point around that time
    def _v(k, i): return CAMINFO[k][i]
    # camera plan v2 (/root/isdal-v2/CAMERA_PLAN_B.md, approved 2026-12-08): moves sized to be felt, valley travels left -> right
    MOVES = {
        's13a': (4.6, dict(push=2.6, orbit=20)),                     # overhead crane down + turn
        's13b': (1.8, dict(right0=-0.35, right=0.35, rack=(1.0, 'SITE'))),   # low slide L->R ending at the old (clear) position
        's14a': (3.7, dict(right=1.0, push=0.4)),                     # low tracking dolly past the boulder edge
        's14b': (7.0, dict(push=0.32, orbit=8)),                       # slow push-in with a small arc: the tension shot
        's15':  (4.3, dict(orbit=30, push=0.05)),
        's16a': (6.1, dict(orbit=60, dz=-0.4)),                       # low orbit round the boulder
        's16b': (2.8, dict(fwd=1.2, tilt=25)),                        # along the footprints, tilt up into the fog
        's17':  (5.4, dict(right=0.1, up=-0.045, ffollow=True)),      # macro slide down along the ribbon
        's18':  (7.2, dict(right0=-0.5, right=1.0, ffollow=True)),    # items pass through frame left -> right
        's19':  (2.8, dict(push=0.06)),
        's20a': (2.2, dict(push=0.15)),
        's20b': (2.2, dict(right=0.15, ffollow=True)),
        's20c': (2.2, dict(push=0.13, tilt=-6)),
        's21a': (3.2, dict(fwd=1.0)),                                 # ground-level dolly toward the boulder
        's21b': (3.0, dict(fwd=-8.0, dz=5.0)),                        # big crane back and up: the release
        's53':  (132 / 30, dict(push=0.35)),                              # F: slow push on the two silhouettes in the fog
        's61b': (198 / 30, dict(fwd=-1.2, dz=0.5)),                       # F: pull back from the empty boulder
    }
    def ease(s, dur, T=0.4):
        d = (lambda x: x * x / (2 * T) if x < T else x - T / 2)
        return d(min(max(s, 0), dur)) / d(dur)
    BONES = []
    for a_ in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
        for bn in ('spine_03', 'spine_02', 'neck_01'):
            pb_ = a_.pose.bones.get(bn)
            if pb_: BONES.append((pb_, pb_.matrix_basis.copy(), {'spine_03': 1.2, 'spine_02': 0.7, 'neck_01': -0.6}[bn], random.uniform(0, 6.28), random.uniform(0.26, 0.32)))
    RINGS_A = globals().get('RINGS15', [])
    for k in ONLY:
        if k not in MOVES: log('no move for', k); continue
        dur, mv = MOVES[k]; HF = 5 if k in ('s53', 's61b') else 0; nf = int(round(dur * FPS)) + 2 * HF     # Section F: 5-frame handles
        fa, fb = 1, nf
        if os.environ.get('FRAMES'): fa, fb = [int(x) for x in os.environ['FRAMES'].split('-')]; fb = min(fb, nf)
        if 'prep_shot' in globals(): prep_shot(k)
        for h_ in ANIM_SETUP: h_(k)
        cam = cams[k]; sc.camera = cam; L0, K0, lens0, F0 = CAMINFO[k]
        fwd = (K0 - L0).normalized(); rgt = fwd.cross(Vector((0, 0, 1))).normalized(); upv = rgt.cross(fwd).normalized()
        F1 = F0
        if 'rack' in mv: F1 = Vector((SITE[0], SITE[1], GZ(*SITE) + 0.1)) if mv['rack'][1] == 'SITE' else Vector(mv['rack'][1])
        os.makedirs(f'{OUT}/{k}', exist_ok=True)
        for f in range(fa, fb + 1):
            t = (f - 1 - HF) / FPS; u = t / dur if HF else ease(t, dur)          # Section F: constant speed
            sl = mv.get('right0', 0) + mv.get('right', 0) * u          # lateral slide (start offset + travel)
            loc = L0 + fwd * (mv.get('fwd', 0) * u + mv.get('push', 0) * u) + rgt * sl + upv * mv.get('up', 0) * u + Vector((0, 0, mv.get('dz', 0) * u))
            look = K0 + upv * mv.get('up', 0) * u + rgt * sl + fwd * mv.get('fwd', 0) * u   # 'push' moves only the camera
            if mv.get('orbit'):
                rot = Matrix.Rotation(math.radians(-mv['orbit'] * u), 4, 'Z'); loc = look + rot @ (loc - look)
            if mv.get('tilt'):
                dist = (look - loc).length; look = look + Vector((0, 0, math.tan(math.radians(mv['tilt'] * u)) * dist))
            q = (look - loc).to_track_quat('-Z', 'Y')
            br = Euler((math.radians(0.15) * math.sin(2 * math.pi * 0.2 * t + 0.7), math.radians(0.12) * math.sin(2 * math.pi * 0.17 * t + 2.1), math.radians(0.08) * math.sin(2 * math.pi * 0.23 * t))).to_quaternion()
            cam.location = loc; cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = q @ br
            if 'rack' in mv:
                tr0 = mv['rack'][0]; w = min(1, max(0, (t - (tr0 - 0.3)) / 0.6)); w = w * w * (3 - 2 * w)
                cam.data.dof.focus_distance = ((F0.lerp(F1, w)) - loc).length
            elif mv.get('ffollow'): cam.data.dof.focus_distance = ((F0 + rgt * sl) - loc).length   # focus travels with the slide
            else: cam.data.dof.focus_distance = (F0 - loc).length
            for pb_, base, amp, ph_, fr in BONES: pb_.matrix_basis = base.copy()
            for h_ in ANIM_HOOKS: h_(k, t)
            for pb_, base, amp, ph_, fr in BONES:
                pb_.matrix_basis = pb_.matrix_basis @ Matrix.Rotation(math.radians(amp) * math.sin(2 * math.pi * fr * t + ph_), 4, 'X')
            for i_, (mt, e0) in enumerate(RINGS_A):
                ti = 0.3 + 0.7 * i_; x_ = t - ti
                lvl = 0.25 if x_ < 0 else (1.0 + 2.5 * math.exp(-x_ * 3.0))
                mt.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = e0 * lvl
            r.filepath = f'{OUT}/{k}/{f:04d}.png'; bpy.ops.render.render(write_still=True); log('frame', k, f, '/', nf)
        log('done', k)
