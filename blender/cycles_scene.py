# Isdalen Cycles test still — Blender 4.5, run headless:  blender -b -P scene.py -- OUT CHARS CACHE
import bpy, bmesh, math, random, sys, os, re, json, urllib.request
from mathutils import Vector, Matrix, Quaternion, noise

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, CHARS, CACHE = argv[0], argv[1], argv[2]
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
grass_src = ph_model('grass_medium_01', join=True)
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
    vg.add([v.index], max(0.0, 1 - d / 34) ** 0.8 * 0.8, 'REPLACE')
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
        pz = arm.data.bones['pelvis'].head_local.z
        for o in pants:
            bm = bmesh.new(); bm.from_mesh(o.data); M = o.matrix_world
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if (arm.matrix_world.inverted() @ (M @ v.co)).z > pz + 0.02], context='VERTS'); bm.to_mesh(o.data); bm.free()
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

def head_verts(body, thr):
    gi = body.vertex_groups['head'].index
    return {v.index: next((g.weight for g in v.groups if g.group == gi), 0) for v in body.data.vertices if any(g.group == gi and g.weight > thr for g in v.groups)}

def mannequin_head(arm, body, hat_col):
    """Keep the real skull, brow, nose, cheekbones, jaw and chin; fill eyes, mouth and nostrils so the face reads as a sculpted mannequin."""
    hv = head_verts(body, 0.3)
    bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
    sel = [bm.verts[i] for i in hv]
    for it in range(10):                      # fill concavities only: a vertex moves toward its neighbours' average only if that is outward
        bm.normal_update(); moves = []
        for v in sel:
            nb = [e.other_vert(v) for e in v.link_edges]
            if len(nb) < 3: continue
            avg = sum((n.co for n in nb), Vector()) / len(nb); d = avg - v.co
            if d.dot(v.normal) > 0: moves.append((v, d * 0.7 * min(1, hv[v.index] * 1.5)))
        for v, d in moves: v.co += d
    for it in range(3):
        bmesh.ops.smooth_vert(bm, verts=sel, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(body.data); bm.free(); body.data.update()

def knit_hat(arm, body, hat_col):
    """Beanie shaped to the real skull: cut above the brow (lower at the back), eased out, slight slouch, folded cuff, bobble."""
    hv = head_verts(body, 0.5)
    M = arm.matrix_world.inverted() @ body.matrix_world; Mi = M.inverted()
    pts = {i: M @ body.data.vertices[i].co for i in hv}
    lo = Vector((min(p.x for p in pts.values()), min(p.y for p in pts.values()), min(p.z for p in pts.values())))
    hi = Vector((max(p.x for p in pts.values()), max(p.y for p in pts.values()), max(p.z for p in pts.values())))
    ctr, size = (lo + hi) / 2, hi - lo
    def zcut(p): t = max(-1, min(1, (p.y - ctr.y) / (size.y / 2))); return lo.z + size.z * (0.55 - 0.13 * t)   # front (-Y) higher, back lower
    me = body.data.copy(); ob = bpy.data.objects.new(body.name + '_hat', me); sc.collection.objects.link(ob); ob.matrix_world = body.matrix_world.copy()
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    keep = {i for i, p in pts.items() if p.z > zcut(p)}
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context='VERTS')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    for v in bm.verts:                         # clean, level edge
        if v.is_boundary: p = M @ v.co; p.z = zcut(p); v.co = Mi @ p
    bm.normal_update()
    for v in bm.verts:
        p = M @ v.co; h = (p.z - zcut(p)) / max(0.01, hi.z - zcut(p))
        n = (M.to_3x3() @ v.normal).normalized()
        p += n * (0.011 + (0.009 if h < 0.22 else 0.0)) + Vector((0, 0.012 * h * h, 0.022 * h * h))   # cuff thicker, slouch back/up
        v.co = Mi @ p
    for it in range(4): bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(me); bm.free()
    for g in list(ob.vertex_groups): ob.vertex_groups.remove(g)
    for p in me.polygons: p.use_smooth = True
    me.materials.clear(); m = pbr(f'hat_{hat_col:x}', T_WOOL, 9, lin(hat_col), 'Object', sheen=0.15, rough_mul=1.1); me.materials.append(m)
    s = ob.modifiers.new('sol', 'SOLIDIFY'); s.thickness = 0.006; s.offset = 1
    sb = ob.modifiers.new('sub', 'SUBSURF'); sb.render_levels = 2
    top = arm.matrix_world @ Vector((ctr.x, ctr.y + size.y * 0.12, hi.z + 0.035))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=size.z * 0.14, location=top); pom = bpy.context.object
    pom.data.materials.append(m); bpy.ops.object.shade_smooth()
    d = pom.modifiers.new('fluff', 'DISPLACE'); d.texture = bpy.data.textures.new('fluff', 'CLOUDS'); d.texture.noise_scale = 0.01; d.strength = 0.012
    bpy.context.view_layer.update()
    for o in (ob, pom):
        mw = o.matrix_world.copy(); o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = 'head'; bpy.context.view_layer.update(); o.matrix_world = mw

# ---------- garments: loose pattern pieces fused into one seamless garment, then draped by cloth simulation ----------
def ring_pts(c, ax, side, rx, ry, n=28):
    up = ax.cross(side).normalized(); side = up.cross(ax).normalized()
    return [c + side * (math.cos(a) * rx) + up * (math.sin(a) * ry) for a in (i / n * 2 * math.pi for i in range(n))]
def loft(bm, rings):
    vs = [[bm.verts.new(p) for p in r] for r in rings]; n = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    for r, flip in ((vs[0], True), (vs[-1], False)):
        c = bm.verts.new(sum((v.co for v in r), Vector()) / n)
        for i in range(n):
            f = (r[i], r[(i + 1) % n], c) if not flip else (r[(i + 1) % n], r[i], c)
            bm.faces.new(f)
def limb(bm, pts, radii, side):
    rings = []
    for k in range(len(pts) - 1):
        a, b = pts[k], pts[k + 1]; ax = (b - a).normalized(); steps = max(2, int((b - a).length / 0.03))
        for s in range(steps + (1 if k == len(pts) - 2 else 0)):
            t = s / steps; r = radii[k] + (radii[k + 1] - radii[k]) * t; rings.append(ring_pts(a.lerp(b, t), ax, side, r, r))
    loft(bm, rings)

def body_A(arm, body):
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg); me = ev.to_mesh()
    M = arm.matrix_world.inverted() @ body.matrix_world; names = [g.name for g in body.vertex_groups]
    dom = [names[max(v.groups, key=lambda g: g.weight).group] if len(v.groups) else '' for v in body.data.vertices]
    pts = [(M @ v.co, dom[i]) for i, v in enumerate(me.vertices)]; ev.to_mesh_clear(); return pts
def slice_ellipse(pts, z, bones, band=0.025):
    sel = [p for p, b in pts if abs(p.z - z) < band and b.startswith(bones)]
    if len(sel) < 6: return None
    x0, x1 = min(p.x for p in sel), max(p.x for p in sel); y0, y1 = min(p.y for p in sel), max(p.y for p in sel)
    return Vector(((x0 + x1) / 2, (y0 + y1) / 2, z)), (x1 - x0) / 2, (y1 - y0) / 2
def max_r(pts, bone, a, b):
    ab = b - a; best = 0.0
    for p, bn in pts:
        if bn != bone: continue
        t = max(0, min(1, (p - a).dot(ab) / ab.length_squared)); best = max(best, (p - (a + ab * t)).length)
    return best

def finish_garment(arm, name, bm, tint, tex, tscale, pin_fn, openings):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); ob.matrix_world = arm.matrix_world.copy()
    rm = ob.modifiers.new('fuse', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = 0.014; rm.use_smooth_shade = True
    with bpy.context.temp_override(object=ob, active_object=ob): bpy.ops.object.modifier_apply(modifier='fuse')
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if any(f(v.co) for f in openings)], context='VERTS')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(ob.data); bm.free()
    for p in ob.data.polygons: p.use_smooth = True
    pg = ob.vertex_groups.new(name='pin')
    for v in ob.data.vertices: pg.add([v.index], pin_fn(v.co), 'REPLACE')
    cl = ob.modifiers.new('cloth', 'CLOTH'); cs = cl.settings
    cs.quality = 8; cs.mass = 0.3; cs.tension_stiffness = 15; cs.compression_stiffness = 15; cs.shear_stiffness = 6; cs.bending_stiffness = 1.5
    cs.air_damping = 2.0; cs.shrink_min = 0.07; cs.vertex_group_mass = 'pin'; cs.pin_stiffness = 1.5
    cl.collision_settings.distance_min = 0.006; cl.collision_settings.collision_quality = 4; cl.collision_settings.use_self_collision = True
    cl.collision_settings.self_distance_min = 0.004
    cl.point_cache.frame_start = 1; cl.point_cache.frame_end = SIMF
    so = ob.modifiers.new('sol', 'SOLIDIFY'); so.thickness = 0.007; so.offset = 1
    sb = ob.modifiers.new('sub', 'SUBSURF'); sb.levels = 1; sb.render_levels = 2
    ob.data.materials.append(pbr(name + '_m', tex, tscale, lin(tint), 'Object', sheen=0.12, rough_mul=1.15))
    log('garment', name, len(ob.data.vertices)); return ob

def collide(body):
    body.modifiers.new('col', 'COLLISION'); body.collision.thickness_outer = 0.006; body.collision.cloth_friction = 10

def dress(arm, body, top_col, legs_col, hem=0.2, ease=0.035):
    collide(body); pts = body_A(arm, body); B = lambda n: arm.pose.bones[n]
    pz = B('pelvis').head.z; nz = B('neck_01').head.z; sz = max(B('upperarm_l').head.z, B('upperarm_r').head.z) + 0.035
    sideX = Vector((1, 0, 0))
    # --- jumper / anorak: straight-hanging body (no waist), yoke to a neck opening, two sleeves ---
    bm = bmesh.new(); hem_z = pz - hem; rings = []; zs = [hem_z + (sz - hem_z) * k / 16 for k in range(17)]
    ell = [slice_ellipse(pts, z, ('pelvis', 'spine', 'thigh', 'clavicle')) for z in zs]
    chest = max((e for e in ell if e), key=lambda e: e[1])
    for z, e in zip(zs, ell):
        c, rx, ry = e if e else chest
        rx = max(rx, chest[1] * 0.96) + ease; ry = max(ry, chest[2] * 0.9) + ease
        rings.append(ring_pts(Vector((c.x, c.y, z)), Vector((0, 0, 1)), sideX, rx, ry, 36))
    nk = slice_ellipse(pts, nz + 0.01, ('neck',)) or (Vector((chest[0].x, chest[0].y, nz)), 0.06, 0.06)
    for k in range(1, 5):                      # yoke over the shoulders to the neck
        t = k / 4; c0 = rings[-1]; z = sz + (nz + 0.05 - sz) * t
        rx = (chest[1] * 0.96 + ease) * (1 - t) + (nk[1] + 0.035) * t; ry = (chest[2] * 0.9 + ease) * (1 - t) + (nk[2] + 0.035) * t
        rings.append(ring_pts(Vector((nk[0].x, nk[0].y, z)), Vector((0, 0, 1)), sideX, rx, ry, 36))
    loft(bm, rings)
    wrists = []
    for s in 'lr':
        a, e, w = B(f'upperarm_{s}').head.copy(), B(f'lowerarm_{s}').head.copy(), B(f'hand_{s}').head.copy()
        ru, rl = max_r(pts, f'upperarm_{s}', a, e), max_r(pts, f'lowerarm_{s}', e, w)
        inner = a + (a - Vector((nk[0].x, nk[0].y, a.z))).normalized() * -0.05
        limb(bm, [inner, a, e, w], [ru + ease + 0.01, ru + ease + 0.01, rl + ease + 0.005, rl * 0.85 + 0.022], Vector((0, 0, 1)) if abs((w - a).normalized().z) < 0.8 else sideX)
        wrists.append((w, (w - e).normalized()))
    neck_c = Vector((nk[0].x, nk[0].y, 0))
    op = [lambda p: p.z > nz + 0.035 and (Vector((p.x, p.y, 0)) - neck_c).length < max(nk[1], nk[2]) + 0.05,
          lambda p: p.z < hem_z + 0.009 and abs(p.x - chest[0].x) < chest[1] + ease + 0.03]
    op += [lambda p, w=w, d=d: (p - w).dot(d) > -0.008 and (p - w).length < 0.065 for w, d in wrists]
    def pin_top(p):
        if p.z > sz - 0.02 and (Vector((p.x, p.y, 0)) - neck_c).length < chest[1] * 0.8: return 1.0
        return 0.5 if any((p - w).length < 0.05 for w, _ in wrists) else 0.0
    finish_garment(arm, arm.name + '_top', bm, top_col, T_WOOL, 4.5, pin_top, op)
    # --- trousers: waistband, seat, two legs to the ankle ---
    bm = bmesh.new(); wz = pz + 0.07; cz = min(B('thigh_l').head.z, B('thigh_r').head.z) - 0.07
    rings = []
    for k in range(7):
        z = wz + (cz - wz) * k / 6; e = slice_ellipse(pts, z, ('pelvis', 'spine_01', 'thigh')) or chest
        rings.append(ring_pts(Vector((e[0].x, e[0].y, z)), Vector((0, 0, -1)), sideX, e[1] + 0.02, e[2] + 0.025, 36))
    loft(bm, rings); ankles = []
    for s in 'lr':
        h, k_, f = B(f'thigh_{s}').head.copy(), B(f'calf_{s}').head.copy(), B(f'foot_{s}').head.copy()
        rt, rc = max_r(pts, f'thigh_{s}', h, k_), max_r(pts, f'calf_{s}', k_, f)
        ank = f + Vector((0, 0, 0.035))
        limb(bm, [h + Vector((0, 0, 0.04)), k_, ank], [rt + 0.025, rc + 0.03, rc * 0.7 + 0.045], sideX)
        ankles.append(ank)
    op = [lambda p: p.z > wz - 0.006] + [lambda p, a=a: p.z < a.z + 0.006 and (Vector((p.x, p.y, 0)) - Vector((a.x, a.y, 0))).length < 0.13 for a in ankles]
    pin_legs = lambda p: 1.0 if p.z > wz - 0.035 else (0.35 if any(p.z < a.z + 0.04 and (p - a).length < 0.12 for a in ankles) else 0.0)
    finish_garment(arm, arm.name + '_legs', bm, legs_col, T_HERR, 7, pin_legs, op)

SIMF = 2

log('scatter done'); log('characters')
father, fb = import_char('father', FAM, SITE)
g1, b1 = import_char('girl1', (FAM[0] + 0.95, FAM[1] + 0.85), SITE)
g2, b2 = import_char('girl2', (FAM[0] + 1.0, FAM[1] - 0.75), (SITE[0], SITE[1] - 3))
# poses
arms_down(father, 'l'); aim(father, 'upperarm_r', cdir(father, -0.12, 1, 0.22)); aim(father, 'lowerarm_r', cdir(father, -0.1, 1, 0.26)); aim(father, 'hand_r', cdir(father, -0.1, 1, 0.24))
turn(father, 'spine_02', Vector((0, 0, 1)), math.radians(-6))
for a in (g1, g2):
    arms_down(a, 'l', 0.14, 0.12, 0.45); arms_down(a, 'r', 0.14, 0.12, 0.45)
aim(g2, 'neck_01', cdir(g2, 0.25, 0.4, 1)); aim(g1, 'thigh_l', cdir(g1, 0.05, 0.22, -1)); aim(g1, 'calf_l', cdir(g1, 0.05, 0.05, -1))

log('dressed'); log('cloth sim')
sc.frame_start, sc.frame_end = 1, SIMF
for f in range(1, SIMF + 1): sc.frame_set(f)

# ---------- cameras, render ----------
def camera(name, loc, look, lens, focus_obj_loc, fstop):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd); sc.collection.objects.link(co); co.location = loc
    co.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.focus_distance = (Vector(focus_obj_loc) - Vector(loc)).length; return co
fz = H(*FAM)
cams = {'wide': camera('wide', (FAM[0] + 4.2, FAM[1] - 4.6, H(FAM[0] + 4.2, FAM[1] - 4.6) + 1.75), (SITE[0] + 2, SITE[1] + 2, H(*SITE) + 0.6), 32, (FAM[0], FAM[1], fz + 1.2), 5.6),
        'close': camera('close', (FAM[0] - 3.2, FAM[1] - 2.4, fz + 1.45), (FAM[0] + 0.3, FAM[1] + 0.1, fz + 1.15), 45, (FAM[0], FAM[1], fz + 1.3), 2.4)}
hz = (father.matrix_world @ father.pose.bones['head'].head)
cams['face'] = camera('face', (hz.x - 1.5, hz.y - 0.9, hz.z + 0.02), (hz.x, hz.y, hz.z + 0.06), 85, (hz.x, hz.y, hz.z), 2.8)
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
sc.view_settings.exposure = 0.15
for k, c in cams.items():
    sc.camera = c; r.filepath = f'{OUT}/isdalen_cycles_{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
