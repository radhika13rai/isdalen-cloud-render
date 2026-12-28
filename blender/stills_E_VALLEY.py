# Isdalen Cycles test still — Blender 4.5, run headless:  blender -b -P scene.py -- OUT CHARS CACHE
import bpy, bmesh, math, random, sys, os, re, json, urllib.request
from mathutils import Vector, Matrix, Quaternion, noise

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
tree_src = ph_model('fir_tree_01', join=True) + ph_model('pine_tree_01', join=True)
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
    try:                                  # Poly Haven CC0 scanned fabrics on every garment (user, 2026-12-13)
        sys.path.insert(0, os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])))
        import fabric_v1 as FB; FB.apply(objs, CACHE, log)
    except Exception as e_:
        log('fabric_v1 failed', name, e_)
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
    if hats:
        hz = min((h.matrix_world @ v.co).z for h in hats for v in h.data.vertices)
        for o in hairs:
            bm = bmesh.new(); bm.from_mesh(o.data); M = o.matrix_world
            dead = [v for v in bm.verts if (M @ v.co).z > hz + 0.012]
            bmesh.ops.delete(bm, geom=dead, context='VERTS'); bm.to_mesh(o.data); bm.free(); log('hair trimmed', o.name, len(dead))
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
def camera(name, loc, look, lens, focus_loc, fstop):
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

# --- the family on the trail: father (real skin) + two girls (blue), seen from behind ---
TRAIL = (SITE[0] + 6.2, SITE[1] - 6.6)
for o in list(scat.objects):          # keep the trail itself clear of boulders
    if math.hypot(o.location.x - TRAIL[0], o.location.y - TRAIL[1]) < 2.4 and o is not blk: bpy.data.objects.remove(o)
fa = char('father', TRAIL, SITE, False)
g1 = char('girl1', (TRAIL[0] + 0.9, TRAIL[1] - 1.0), SITE, False)
g2 = char('girl2', (TRAIL[0] + 0.25, TRAIL[1] - 1.6), SITE, False)
turn(fa, 'neck_01', Vector((0, 0, 1)), math.radians(-6))
gz = H(*TRAIL); fz = (fa.matrix_world @ fa.pose.bones['head'].head).z
bk = (TRAIL[0] - SITE[0], TRAIL[1] - SITE[1]); bl_ = math.hypot(*bk); bk = (bk[0] / bl_, bk[1] / bl_)
cams = {}
# ======================= ISDAL v2 — Section E valley shots (45 family callback, 51b night valley) =======================
# Same approved Section A valley and cast; new camera angles only.
# 45  callback to shot 3 from a NEW angle: low, ahead of them and off to the side, the three coming up the trail toward the boulders
side = (-bk[1], bk[0])
p45 = (TRAIL[0] - bk[0] * 3.2 - side[0] * 3.4, TRAIL[1] - bk[1] * 3.2 - side[1] * 3.4)
for o in list(scat.objects):          # nothing between the lens and the family
    if o is not blk and math.hypot(o.location.x - (p45[0] + TRAIL[0]) / 2, o.location.y - (p45[1] + TRAIL[1]) / 2) < 2.2: bpy.data.objects.remove(o)
cams['s45'] = camera('s45', (p45[0], p45[1], H(*p45) + 1.0), (TRAIL[0] + 0.3, TRAIL[1] - 0.6, gz + 1.1), 50, (TRAIL[0], TRAIL[1], fz - 0.3), 2.8)
# 51b  the valley at night: no light anywhere, moonlit fog (same place as the aerial, lower)
cams['s51b'] = camera('s51b', (4, -6, H(4, -6) + 9), (-4, 40, 4), 32, (-4, 30, 4), 11)
FAMILY = [o for o in bpy.data.objects if any(o == a or o.parent == a or (o.type == 'MESH' and o.find_armature() == a) for a in (fa, g1, g2))]
def SHOT_PREP(k):
    night = k == 's51b'
    for o in FAMILY: o.hide_render = night
    wn.nodes['Background'].inputs['Strength'].default_value = 0.12 if night else 0.9
    sun.energy = 1.0 if night else 1.2; sun.color = (0.62, 0.72, 1.0) if night else (0.92, 0.95, 1.0)
    so.rotation_euler = (math.radians(70), 0, math.radians(150)) if night else (math.radians(58), 0, math.radians(-35))
    pv.inputs['Color'].default_value = (0.42, 0.5, 0.62, 1) if night else (0.82, 0.86, 0.9, 1)
    sc.view_settings.exposure = 1.2 if night else 0.0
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
cy.denoiser = 'OPENIMAGEDENOISE'
sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = 'AgX - Medium Low Contrast'
except Exception as e: log('look', e)
sc.view_settings.exposure = 0.0
EXPO = {'s51b': 1.2}
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['s45', 's51b']
for k in ([] if os.environ.get('ANIM') else ONLY):
    SHOT_PREP(k); sc.view_settings.exposure = EXPO.get(k, 0.0); sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
CALM = True; HANDLE = 5          # user 2026-12-13: no abrupt zooms; 5-frame handles for 10-frame dissolves at every cut
MOVES = {
    's45':  (4.2667, dict(right0=-0.3, right=0.6, ffollow=True)),     # slow lateral drift as they come up the trail
    's51b': (3.1000, dict(fwd=3.0)),                                   # creep forward into the dark valley
}
if os.environ.get('ANIM'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'anim_moves.py')).read())
