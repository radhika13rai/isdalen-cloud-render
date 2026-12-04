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
        if rough_mul != 1.0:
            mm = nt.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = rough_mul; nt.links.new(r.outputs[0], mm.inputs[0]); nt.links.new(mm.outputs[0], b.inputs['Roughness'])
        else: nt.links.new(r.outputs[0], b.inputs['Roughness'])
    if 'nor' in t:
        n = tex_node(nt, t['nor'], 'Non-Color', mp); nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 1.0
        nt.links.new(n.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])
    if sheen: b.inputs['Sheen Weight'].default_value = sheen; b.inputs['Sheen Roughness'].default_value = 0.6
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
grass_src = ph_model('grass_medium_01', join=True) + ph_model('grass_medium_02', join=True)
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
rs = N.new('FunctionNodeRandomValue'); rs.data_type = 'FLOAT'; rs.inputs[2].default_value = 0.55; rs.inputs[3].default_value = 1.35
ri = N.new('FunctionNodeRandomValue'); ri.data_type = 'INT'; ri.inputs[4].default_value = 0; ri.inputs[5].default_value = 99
jn = N.new('GeometryNodeJoinGeometry')
dmul = N.new('ShaderNodeMath'); dmul.operation = 'MULTIPLY'; dmul.inputs[1].default_value = 22
L.new(gi.outputs[0], dp.inputs['Mesh']); L.new(na.outputs['Attribute'], dmul.inputs[0]); L.new(dmul.outputs[0], dp.inputs['Density'])
L.new(dp.outputs['Points'], ip.inputs['Points']); L.new(ci.outputs[0], ip.inputs['Instance'])
L.new(rr.outputs[0], ip.inputs['Rotation']); L.new(rs.outputs[1], ip.inputs['Scale']); L.new(ri.outputs[2], ip.inputs['Instance Index'])
L.new(gi.outputs[0], jn.inputs[0]); L.new(ip.outputs[0], jn.inputs[0]); L.new(jn.outputs[0], go.inputs[0])
gm = ter.modifiers.new('grass', 'NODES'); gm.node_group = ng

# ---------- characters ----------
def lin(h): return tuple(((h >> s & 255) / 255) ** 2.2 for s in (16, 8, 0))
GREEN = bpy.data.materials.new('green'); GREEN.use_nodes = True; gb = GREEN.node_tree.nodes['Principled BSDF']
gb.inputs['Base Color'].default_value = (*lin(0x3a7a55), 1); gb.inputs['Roughness'].default_value = 0.42; gb.inputs['Coat Weight'].default_value = 0.35
SHOE = bpy.data.materials.new('shoe'); SHOE.use_nodes = True; sb = SHOE.node_tree.nodes['Principled BSDF']; sb.inputs['Base Color'].default_value = (*lin(0x1a1816), 1); sb.inputs['Roughness'].default_value = 0.55

def import_char(name, loc, face_to):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{CHARS}/{name}.glb')
    objs = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in objs if o.type == 'ARMATURE')
    body = next(o for o in objs if o.type == 'MESH' and 'body' in o.name.lower())
    for o in objs:
        if o.type == 'MESH':
            o.data.materials.clear(); o.data.materials.append(GREEN if o is body else SHOE)
            for p in o.data.polygons: p.use_smooth = True
    arm.location = (loc[0], loc[1], H(*loc) - 0.01)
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

def faceless(arm, body, hat_col, kind='knit'):
    hb = 'head'; gi = body.vertex_groups[hb].index; mw = body.matrix_world
    dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg); me = ev.to_mesh()
    pts = []
    for v in body.data.vertices:
        w = next((g.weight for g in v.groups if g.group == gi), 0)
        if w > 0.35: pts.append((v.index, w, mw @ me.vertices[v.index].co))
    ev.to_mesh_clear()
    lo = Vector((min(p[2].x for p in pts), min(p[2].y for p in pts), min(p[2].z for p in pts)))
    hi = Vector((max(p[2].x for p in pts), max(p[2].y for p in pts), max(p[2].z for p in pts)))
    ctr, size = (lo + hi) / 2, hi - lo
    # collapse the real face inside the mannequin head (rest-space)
    loc_ctr = mw.inverted() @ ctr
    for i, w, _ in pts: v = body.data.vertices[i]; v.co = v.co.lerp(loc_ctr, min(1, w * 1.2) * 0.35)
    r = size.z * 0.5
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1, location=ctr + Vector((0, 0, r * 0.06)))
    egg = bpy.context.object; egg.scale = (r * 0.82, r * 0.92, r * 1.0)
    bpy.ops.object.shade_smooth(); egg.data.materials.append(GREEN)
    hat = None
    if kind == 'knit':
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1, location=ctr + Vector((0, 0, r * 0.32)))
        hat = bpy.context.object; hat.scale = (r * 0.9, r * 0.99, r * 0.78)
        bm = bmesh.new(); bm.from_mesh(hat.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.15], context='VERTS'); bm.to_mesh(hat.data); bm.free()
        sol = hat.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.06
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=0.13, location=ctr + Vector((0, 0, r * 0.2)))
        brim = bpy.context.object; brim.scale = (r * 0.93, r * 1.02, r * 0.9); bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r * 0.2, location=ctr + Vector((0, 0, r * 1.15))); pom = bpy.context.object; bpy.ops.object.shade_smooth()
        hm = pbr(f'hat_{hat_col}', T_WOOL, 9, lin(hat_col), 'UV', sheen=0.6, rough_mul=1.1)
        for o in (hat, brim, pom):
            o.data.materials.append(hm); sub = o.modifiers.new('sub', 'SUBSURF'); sub.levels = 1; sub.render_levels = 2
        hat = [hat, brim, pom]
    sub = egg.modifiers.new('sub', 'SUBSURF'); sub.render_levels = 2
    bpy.context.view_layer.update()
    for o in [egg] + (hat or []):
        m = o.matrix_world.copy(); o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = 'head'; bpy.context.view_layer.update(); o.matrix_world = m

# garment = the posed body's region, inflated & smoothed, then cloth-simulated over the body
def garment(arm, body, name, keep, tint, tex, pin, push=0.025, smooth=12, tex_scale=7):
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(body.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.materials.clear()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); ob.matrix_world = body.matrix_world.copy()
    names = [g.name for g in body.vertex_groups]
    DOM = [names[max(v.groups, key=lambda g: g.weight).group] if len(v.groups) else '' for v in body.data.vertices]
    assert len(DOM) == len(me.vertices), (len(DOM), len(me.vertices))
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    mw = ob.matrix_world
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not keep(DOM[v.index], mw @ v.co)], context='VERTS')
    # drop tiny islands / loose bits
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    for it in range(3):
        bm.normal_update()
        for v in bm.verts: v.co += v.normal * (push / 3)
        for k in range(max(1, smooth // 3)): bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.6, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    pg = ob.vertex_groups.new(name='pin')
    for v in me.vertices: pg.add([v.index], 1.0 if pin(mw @ v.co) else 0.55, 'REPLACE')
    cl = ob.modifiers.new('cloth', 'CLOTH'); cs = cl.settings
    cs.quality = 10; cs.mass = 0.25; cs.tension_stiffness = 30; cs.compression_stiffness = 30; cs.shear_stiffness = 12; cs.bending_stiffness = 4; cs.shrink_min = 0.04
    cs.air_damping = 3.0; cs.vertex_group_mass = 'pin'; cs.pin_stiffness = 1.0
    cl.collision_settings.distance_min = 0.006; cl.collision_settings.collision_quality = 4; cl.collision_settings.use_self_collision = False
    cl.point_cache.frame_start = 1; cl.point_cache.frame_end = 14
    so = ob.modifiers.new('sol', 'SOLIDIFY'); so.thickness = 0.008; so.offset = 1
    sb = ob.modifiers.new('sub', 'SUBSURF'); sb.levels = 1; sb.render_levels = 2
    ob.data.materials.append(pbr(name + '_m', tex, tex_scale, lin(tint), 'UV', sheen=0.12, rough_mul=1.15))
    return ob

def collide(body):
    c = body.modifiers.new('col', 'COLLISION'); body.collision.thickness_outer = 0.008; body.collision.cloth_friction = 8

TORSO = ('pelvis', 'spine', 'clavicle', 'upperarm', 'lowerarm')
def dress(arm, body, top, legs):
    bpy.context.view_layer.update(); mw = arm.matrix_world
    pz = (mw @ arm.pose.bones['pelvis'].head).z; nz = (mw @ arm.pose.bones['neck_01'].head).z
    az = (mw @ arm.pose.bones['foot_l'].head).z
    wr = [mw @ arm.pose.bones[f'hand_{s}'].head for s in 'lr']
    cuff = lambda p: min((p - w).length for w in wr) < 0.07
    collide(body)
    garment(arm, body, arm.name + '_top', lambda b, p: (b.startswith(TORSO) and p.z > pz - 0.16) or (b == 'neck_01' and p.z < nz + 0.03) or (b.startswith('thigh') and p.z > pz - 0.13),
            top, T_WOOL, lambda p: p.z > nz - 0.1 or cuff(p) or p.z < pz - 0.06, push=0.028)
    garment(arm, body, arm.name + '_legs', lambda b, p: (b.startswith(('thigh', 'calf')) or (b.startswith(('pelvis', 'spine_01')) and p.z < pz + 0.1)) and p.z > az + 0.05,
            legs, T_HERR, lambda p: p.z > pz - 0.04 or p.z < az + 0.12, push=0.022, smooth=21, tex_scale=10)

log('scatter done'); log('characters')
father, fb = import_char('father', FAM, SITE)
g1, b1 = import_char('girl1', (FAM[0] + 0.95, FAM[1] + 0.85), SITE)
g2, b2 = import_char('girl2', (FAM[0] + 1.0, FAM[1] - 0.75), (SITE[0], SITE[1] - 3))
for a, b, hc in ((father, fb, 0xb7ae9c), (g1, b1, 0xb7ae9c), (g2, b2, 0xa8452e)): faceless(a, b, hc)
# poses
arms_down(father, 'l'); aim(father, 'upperarm_r', cdir(father, -0.12, 1, 0.22)); aim(father, 'lowerarm_r', cdir(father, -0.1, 1, 0.26)); aim(father, 'hand_r', cdir(father, -0.1, 1, 0.24))
turn(father, 'spine_02', Vector((0, 0, 1)), math.radians(-6))
for a in (g1, g2):
    arms_down(a, 'l', 0.14, 0.12, 0.45); arms_down(a, 'r', 0.14, 0.12, 0.45)
aim(g2, 'neck_01', cdir(g2, 0.25, 0.4, 1)); aim(g1, 'thigh_l', cdir(g1, 0.05, 0.22, -1)); aim(g1, 'calf_l', cdir(g1, 0.05, 0.05, -1))
dress(father, fb, 0x4b5a46, 0x3a3630); dress(g1, b1, 0x7a4f34, 0x2f3442); dress(g2, b2, 0x5f6440, 0x3b3a44)

log('dressed'); log('cloth sim')
sc.frame_start, sc.frame_end = 1, 14
for f in range(1, 15): sc.frame_set(f)

# ---------- cameras, render ----------
def camera(name, loc, look, lens, focus_obj_loc, fstop):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd); sc.collection.objects.link(co); co.location = loc
    co.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.focus_distance = (Vector(focus_obj_loc) - Vector(loc)).length; return co
fz = H(*FAM)
cams = {'wide': camera('wide', (FAM[0] + 4.2, FAM[1] - 4.6, H(FAM[0] + 4.2, FAM[1] - 4.6) + 1.75), (SITE[0] + 2, SITE[1] + 2, H(*SITE) + 0.6), 32, (FAM[0], FAM[1], fz + 1.2), 5.6),
        'close': camera('close', (FAM[0] - 3.2, FAM[1] - 2.4, fz + 1.45), (FAM[0] + 0.3, FAM[1] + 0.1, fz + 1.15), 45, (FAM[0], FAM[1], fz + 1.3), 2.4)}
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
