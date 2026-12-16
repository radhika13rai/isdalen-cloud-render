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


# ======================= ISDAL v2 — 1970 Bergen street in rain (shots 11, 12) =======================
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
def H(x, y): return 0.0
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

def camera(name, loc, look, lens, focus_loc, fstop):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd); sc.collection.objects.link(co); co.location = loc
    co.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.focus_distance = (Vector(focus_loc) - Vector(loc)).length; return co

log('street assets')
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; wn = w.node_tree
env = wn.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(ph_hdri('cobblestone_street_night'))
wtc = wn.nodes.new('ShaderNodeTexCoord'); wmp = wn.nodes.new('ShaderNodeMapping'); wmp.inputs['Rotation'].default_value = (0, 0, math.radians(float(os.environ.get('HROT', '0'))))
wn.links.new(wtc.outputs['Generated'], wmp.inputs[0]); wn.links.new(wmp.outputs[0], env.inputs[0])
hs = wn.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = 0.55; hs.inputs['Value'].default_value = 0.9
wn.links.new(env.outputs[0], hs.inputs['Color']); wn.links.new(hs.outputs[0], wn.nodes['Background'].inputs['Color']); wn.nodes['Background'].inputs['Strength'].default_value = 1.0
# wet cobbles: scanned stone, roughness pulled down so puddles mirror the lamps
T_CB = ph_tex('cobblestone_floor_08')
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 4, 0)); gnd = bpy.context.object; gnd.scale = (14, 26, 1); bpy.ops.object.transform_apply(scale=True)
m = pbr('cobbles', T_CB, 9.0, None, rough_mul=0.35); gnd.data.materials.append(m)
b = m.node_tree.nodes['Principled BSDF']; nt = m.node_tree
pn = nt.nodes.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 0.6; tcg = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tcg.outputs['Object'], pn.inputs[0])
pr = nt.nodes.new('ShaderNodeValToRGB'); pr.color_ramp.elements[0].position = 0.5; pr.color_ramp.elements[0].color = (0.02, 0.02, 0.02, 1); pr.color_ramp.elements[1].position = 0.56; pr.color_ramp.elements[1].color = (0.35, 0.35, 0.35, 1)
nt.links.new(pn.outputs[0], pr.inputs[0]); nt.links.new(pr.outputs[0], b.inputs['Roughness'])
gm = nt.nodes.new('ShaderNodeMix'); gm.data_type = 'RGBA'; gm.blend_type = 'MULTIPLY'; gm.inputs['Factor'].default_value = 0.55
src = next(l.from_socket for l in nt.links if l.to_socket == b.inputs['Base Color']); nt.links.new(src, gm.inputs[6]); gm.inputs[7].default_value = (0.35, 0.35, 0.38, 1); nt.links.new(gm.outputs[2], b.inputs['Base Color'])
# a building face on the right with a shop window (for the reflection in 12)
T_PL = ph_tex('yellow_plaster_02')
bpy.ops.mesh.primitive_cube_add(size=1, location=(3.2, 6, 4)); bld = bpy.context.object; bld.scale = (0.6, 20, 8)
bpy.ops.object.transform_apply(scale=True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.cube_project(cube_size=3); bpy.ops.object.mode_set(mode='OBJECT')
bld.data.materials.append(pbr('plaster', T_PL, 3.5, lin(0x9a8a70)))
GLASS = bpy.data.materials.new('glass'); GLASS.use_nodes = True; gb = GLASS.node_tree.nodes['Principled BSDF']
gb.inputs['Base Color'].default_value = (0.02, 0.02, 0.025, 1); gb.inputs['Roughness'].default_value = 0.03; gb.inputs['Metallic'].default_value = 0.0; gb.inputs['Specular IOR Level'].default_value = 1.0
bpy.ops.mesh.primitive_plane_add(size=1, location=(2.88, 3.2, 1.35)); win = bpy.context.object; win.scale = (1, 2.4, 1.9); win.rotation_euler = (0, math.radians(90), 0); win.data.materials.append(GLASS)
# warm dim shop interior glimpsed behind the glass
SHOPL = bpy.data.materials.new('shop'); SHOPL.use_nodes = True; sn = SHOPL.node_tree; sn.nodes.remove(sn.nodes['Principled BSDF'])
em = sn.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (1.0, 0.62, 0.32, 1); em.inputs['Strength'].default_value = 0.6; sn.links.new(em.outputs[0], sn.nodes['Material Output'].inputs['Surface'])
bpy.ops.mesh.primitive_plane_add(size=1, location=(3.3, 3.2, 1.35)); sh = bpy.context.object; sh.scale = (1, 2.4, 1.9); sh.rotation_euler = (0, math.radians(90), 0); sh.data.materials.append(SHOPL)
FRAME = bpy.data.materials.new('frame'); FRAME.use_nodes = True; FRAME.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*lin(0x23302a), 1)
for z_ in (0.4, 2.3):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(2.86, 3.2, z_)); f_ = bpy.context.object; f_.scale = (0.08, 2.5, 0.08); f_.data.materials.append(FRAME)
# Poly Haven street lamp, sodium-warm
lamp_src = ph_model('street_lamp_01', join=True)
lp = lamp_src[0].copy(); sc.collection.objects.link(lp); s_ = 4.6 / max(lamp_src[0].dimensions); lp.scale = (s_,) * 3; lp.location = (2.2, 7.5, -min(v[2] for v in lamp_src[0].bound_box) * s_)
LB = bpy.data.lights.new('sodium', 'POINT'); LB.energy = 260; LB.color = (1.0, 0.72, 0.42); LB.shadow_soft_size = 0.15
lo = bpy.data.objects.new('sodium', LB); sc.collection.objects.link(lo); lo.location = (lp.location.x - 0.25, 7.5, 4.35)
# rain: thin streaks (they read as motion-blurred drops), denser near the lamp cone
RAIN = bpy.data.materials.new('rain'); RAIN.use_nodes = True; rn = RAIN.node_tree; rb = rn.nodes['Principled BSDF']
# (2026-12-10: user said the old 2.4 mm glass rods read as "strings of plastic": now hair-thin, faint, catching light rather than refracting)
rb.inputs['Base Color'].default_value = (0.85, 0.88, 0.92, 1); rb.inputs['Transmission Weight'].default_value = 0.0; rb.inputs['Roughness'].default_value = 0.15; rb.inputs['Alpha'].default_value = 0.3
rb.inputs['Emission Color'].default_value = (0.9, 0.85, 0.75, 1); rb.inputs['Emission Strength'].default_value = 0.35
bpy.ops.mesh.primitive_cylinder_add(vertices=4, radius=0.0005, depth=0.18, location=(0, 0, -50)); drop = bpy.context.object; drop.data.materials.append(RAIN)
drop.visible_shadow = False
random.seed(23)
for i in range(4200):
    x, y, z = random.uniform(-3, 3), random.uniform(-1, 12), random.uniform(0.1, 5.5)
    d = drop.copy(); sc.collection.objects.link(d); d.location = (x, y, z); d.rotation_euler = (random.uniform(-0.05, 0.05), 0.12, 0)
# the woman: real skin, smart coat; walking away down the street
wa, wb = import_cast('woman', (0.6, 4.2), (0.9, 12), False)
arms_down(wa, 'l', 0.12, 0.12, 0.35); arms_down(wa, 'r', 0.05, 0.13, 0.25)
hz = wa.matrix_world @ wa.pose.bones['head'].head
cams = {}
# 11a: from behind, low, rain between us and her
cams['s11a'] = camera('s11a', (0.1, 0.4, 1.25), (0.8, 9, 1.4), 40, (0.6, 4.2, 1.2), 2.4)
# 11b: profile under the lamp, face half in shadow
S11B_AT = (1.5, 6.5, 0)   # lamp (x 1.95, y 7.5) behind her and on the far side from the camera   # lamp (y 7.5) behind her: face in shadow, rim light only (motion plan)
wa.location = S11B_AT; wa.rotation_euler = (0, 0, 0); bpy.context.view_layer.update(); hz = wa.matrix_world @ wa.pose.bones['head'].head

_dup = None

cams['s11b'] = camera('s11b', (hz.x - 2.4, hz.y + 0.2, hz.z - 0.05), (hz.x, hz.y + 0.1, hz.z - 0.1), 85, (hz.x, hz.y, hz.z + 0.05), 2.0)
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


sc.view_settings.exposure = float(os.environ.get('EXPO', '0.3'))
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
cy.volume_step_rate = 1
def shot(k):
    if k == 's12':   # her reflection in the wet shop window as she passes
        # she walks along the shop front just out of frame; the glass catches her profile
        wa.location = (1.2, 5.7, 0); wa.rotation_euler = (0, 0, math.pi)   # behind the camera: only her reflection shows; bpy.context.view_layer.update()
        cams['s12'] = camera('s12', (1.75, 2.0, 1.45), (2.88, 3.3, 1.4), 70, (2.88, 3.3, 1.45), 2.8)
    if k == 's58b':  # Section F: under the lamp, turned three-quarters toward us, face half in shadow
        wa.location = S11B_AT; wa.rotation_euler = (0, 0, math.radians(-60)); bpy.context.view_layer.update()
        h_ = wa.matrix_world @ wa.pose.bones['head'].head
        cams['s58b'] = camera('s58b', (h_.x - 1.9, h_.y - 0.75, h_.z - 0.02), (h_.x, h_.y, h_.z + 0.02), 85, (h_.x, h_.y, h_.z + 0.05), 2.0)
    return cams[k]
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['s11a', 's11b', 's12']
def SHOT_PREP(k):
    # 11b: sky fill down so the lamp behind her leaves her face in shadow with a rim of light (motion plan)
    wn.nodes['Background'].inputs['Strength'].default_value = 0.12 if k in ('s11b', 's58b') else 1.0
    if k == 's11a': wa.location = (0.6, 4.2, 0); wa.rotation_euler = (0, 0, math.atan2(0.3, -7.8)); bpy.context.view_layer.update()
    if k == 's11b': wa.location = S11B_AT; wa.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
    shot(k)
for k in ([] if os.environ.get('ANIM') else ONLY):
    SHOT_PREP(k)
    sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
# camera plan A (/root/isdal-v2/CAMERA_PLAN_A.md, approved 2026-12-09)
MOVES = {
    's58b': (43 / 30, dict(push=0.06)),                 # Section F: she has turned to us under the lamp
    's11a': (4.2, dict(fwd=1.2)),                                   # follow behind her down the street
    's11b': (3.5, dict(orbit0=35, orbit=-35)),                      # arc from behind round to her profile (face in shadow)
    's12':  (7.2, dict(push=0.35)),                                 # slow push on the shop window
}


if any(k_ in ('s58b', 's60', 's61a') for k_ in ONLY): CALM = True; HANDLE = 5     # Section F: calm moves + dissolve handles
if os.environ.get('ANIM') and not os.environ.get('NOPASS2'):
    ANIM_HOOKS = []; ANIM_SETUP = []
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'pass2_A.py')).read())
if os.environ.get('ANIM'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'anim_moves.py')).read())
