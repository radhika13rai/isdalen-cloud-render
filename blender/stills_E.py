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
HANDRX = r'^(hand|index|middle|ring|pinky|thumb)_'
def import_cast(name, loc, face_to, blue=False, drop=(), hands=False):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{CHARS}/{name}.glb')
    objs = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in objs if o.type == 'MESH' and any(k in o.name.lower() for k in drop)]:
        objs.remove(o); bpy.data.objects.remove(o)
    arm = next(o for o in objs if o.type == 'ARMATURE')
    junk = [o for o in objs if o.type == 'MESH' and o.name.lower().startswith('icosphere')]
    objs = [o for o in objs if o not in junk]
    for o in junk: bpy.data.objects.remove(o)
    body = None
    for o in objs:
        if o.type != 'MESH': continue
        nm = o.name.lower(); key = nm.split('.', 1)[-1]
        for p in o.data.polygons: p.use_smooth = True
        if re.search(r'body(\.\d+)?$', nm):       # '.001' when the same character is imported again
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
        hb_ = arm.matrix_world @ arm.data.bones['head'].head_local
        crown_ = [(h.matrix_world @ v.co) for h in hats for v in h.data.vertices if ((h.matrix_world @ v.co).xy - hb_.xy).length < 0.095]
        hz = min(p.z for p in crown_) if crown_ else min((h.matrix_world @ v.co).z for h in hats for v in h.data.vertices)   # hat crown, not the brim: side hair stays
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
        hg_ = {g.index for g in body.vertex_groups if re.match(HANDRX, g.name)}; dlb = bm.verts.layers.deform.verify()
        if hands:                     # user 2026-12-14 (s41 'her hands morph'): sleeves end at the wrist, real hand skin is kept
            for o in cloth:
                hc_ = {g.index for g in o.vertex_groups if re.match(HANDRX, g.name)}; bc = bmesh.new(); bc.from_mesh(o.data); dlc = bc.verts.layers.deform.verify()
                cut_ = [v for v in bc.verts if sum(w for gi, w in v[dlc].items() if gi in hc_) > 0.25]
                bmesh.ops.delete(bc, geom=cut_, context='VERTS'); bc.to_mesh(o.data); bc.free(); log('sleeve trimmed', o.name, len(cut_))
            dg = bpy.context.evaluated_depsgraph_get(); trees = [BVHTree.FromObject(o, dg) for o in cloth]
        for v in bm.verts:
            if hands and sum(w for gi, w in v[dlb].items() if gi in hg_) > 0.3: continue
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
# ======================= ISDAL v2 — Section E stills (interiors and evidence) =======================
# Assets agreed with the user 2026-12-11: Poly Haven CC0 models/HDRIs used as-is (placed and scaled only);
# destroyer = Sketchfab "Dutch Navy Destroyer Holland" by 全斗焕, CC BY 4.0 (scene/props/destroyer_holland.glb).
PROPS = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'props')
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['s31', 's33a', 's36', 's37']
def need(*ks): return any(k in ONLY for k in ks)
cams = {}

def group_bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])
def place(meshes, at, rotz=0.0, size=None, scale=None, axis=None, name=None):
    """copy a Poly Haven model's meshes into the scene as one rigid group: base centred on `at`, turned rotz, uniform scale"""
    if name: meshes = [m for m in meshes if re.search(name, m.name)]
    lo, hi = group_bbox(meshes); dims = hi - lo
    s = scale or (size / (dims[axis] if axis is not None else max(dims)) if size else 1.0)
    M = Matrix.Translation(Vector(at)) @ Matrix.Rotation(rotz, 4, 'Z') @ Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)))
    out = []
    for m in meshes:
        o = m.copy(); sc.collection.objects.link(o); o.matrix_world = M @ m.matrix_world; o.hide_render = False; o.hide_viewport = False; out.append(o)
    bpy.context.view_layer.update(); lo2, hi2 = group_bbox(out)
    fix = Vector((at[0] - (lo2.x + hi2.x) / 2, at[1] - (lo2.y + hi2.y) / 2, at[2] - lo2.z))     # base exactly on `at`
    if fix.length > 1e-4:
        for o in out: o.matrix_world = Matrix.Translation(fix) @ o.matrix_world
        bpy.context.view_layer.update(); lo2, hi2 = group_bbox(out)
    log('placed', name or meshes[0].name, 'scale', round(s, 3), 'bbox', tuple(round(v, 2) for v in lo2), tuple(round(v, 2) for v in hi2))
    return out, lo2, hi2
def glb(fn, hide=True):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(PROPS, fn))
    objs = [o for o in bpy.data.objects if o not in before]; bpy.context.view_layer.update()
    ms = [o for o in objs if o.type == 'MESH']
    for o in ms:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    for o in objs:
        if o.type != 'MESH': bpy.data.objects.remove(o)
    if hide:
        for o in ms: o.hide_render = True; o.hide_viewport = True
    bpy.context.view_layer.update(); return ms

# ---------- materials / text (as the approved evidence desks) ----------
def paper(name, base=0xd9cfb4, age=0.55):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.85
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 140; n1.inputs['Detail'].default_value = 4
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 6; n2.inputs['Detail'].default_value = 8
    for n in (n1, n2): nt.links.new(tc.outputs['Object'], n.inputs[0])
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = 0.35; cr.color_ramp.elements[0].color = (*lin(base), 1)
    cr.color_ramp.elements[1].position = 0.75; cr.color_ramp.elements[1].color = (*[c * (1 - 0.45 * age) for c in lin(0xb89a62)], 1)
    nt.links.new(n2.outputs[0], cr.inputs[0])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 0.12
    nt.links.new(cr.outputs[0], mx.inputs[6]); nt.links.new(n1.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    return m
def flat(name, rgb, rough=0.8):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough; return m
FONT_T = bpy.data.fonts.load(get('https://github.com/google/fonts/raw/main/apache/specialelite/SpecialElite-Regular.ttf', f'{CACHE}/fonts/SpecialElite.ttf'))
FONT_S = bpy.data.fonts.load(get('https://github.com/google/fonts/raw/main/ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf', f'{CACHE}/fonts/Playfair.ttf'))
INK = flat('ink', lin(0x1c1a1e), 0.6); RED = flat('red', lin(0x8a1c18), 0.5)
def text(body, loc, size, font, m, rot=0.0, rx=0.0):
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = body; cu.font = font; cu.size = size; cu.extrude = 0.00002
    o = bpy.data.objects.new('t', cu); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (rx, 0, rot); o.data.materials.append(m); return o
def lamp(name, loc, look, energy, size, col, kind='AREA'):
    L = bpy.data.lights.new(name, kind); L.energy = energy; L.color = col
    if kind == 'AREA': L.size = size
    else: L.shadow_soft_size = size
    o = bpy.data.objects.new(name, L); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o


# ---------- world: one HDRI per shot ----------
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; wn = w.node_tree
env = wn.nodes.new('ShaderNodeTexEnvironment'); wtc = wn.nodes.new('ShaderNodeTexCoord'); wmp = wn.nodes.new('ShaderNodeMapping')
wn.links.new(wtc.outputs['Generated'], wmp.inputs[0]); wn.links.new(wmp.outputs[0], env.inputs[0])
hs = wn.nodes.new('ShaderNodeHueSaturation'); wn.links.new(env.outputs[0], hs.inputs['Color'])
mixw = wn.nodes.new('ShaderNodeMix'); mixw.data_type = 'RGBA'; mixw.blend_type = 'MULTIPLY'; mixw.inputs['Factor'].default_value = 1.0
wn.links.new(hs.outputs[0], mixw.inputs[6]); mixw.inputs[7].default_value = (1, 1, 1, 1); wn.links.new(mixw.outputs[2], wn.nodes['Background'].inputs['Color'])
HDRI = {'s31': 'lythwood_room', 's33a': 'lythwood_room', 's36': 'kloofendal_overcast', 's37': 'old_hall'}
WORLD = {'s31': (0.05, 0.4, 0xffc080, 0), 's33a': (0.06, 0.4, 0xffc080, 90), 's36': (0.6, 0.15, 0xc8d0d8, 0), 's37': (0.05, 0.3, 0xffffff, 0)}
HD_IMG = {}
def set_world(k):
    aid = HDRI[k]
    if aid not in HD_IMG: HD_IMG[aid] = bpy.data.images.load(ph_hdri(aid, '2k'))
    env.image = HD_IMG[aid]; st, sat, tint, rot = WORLD[k]
    wn.nodes['Background'].inputs['Strength'].default_value = st; hs.inputs['Saturation'].default_value = sat
    mixw.inputs[7].default_value = (*lin(tint), 1); wmp.inputs['Rotation'].default_value = (0, 0, math.radians(rot))
T_FLOOR = ph_tex('dark_wooden_planks')
def floor(x, name):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x, 0, 0)); fl = bpy.context.object; fl.scale = (8, 8, 1)
    fl.data.materials.append(pbr(name, T_FLOOR, 4, lin(0x5a4a3a), rough_mul=0.9)); return fl
def variants(ms, pat):
    var = {}
    for m in ms: var.setdefault((re.search(pat, m.name) or re.search('()', '')).group(1), []).append(m)
    return var
PAPER = paper('sheet', 0xe6dfcc, 0.3)
def sheet(c, w_, h_, rot, lines, size, z=0.0006, lead=None, font=None, m=None):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(c[0], c[1], c[2] + z)); p = bpy.context.object; p.scale = (w_, h_, 1)
    p.rotation_euler = (0, 0, rot); p.data.materials.append(PAPER); R = Matrix.Rotation(rot, 3, 'Z'); lead = lead or size * 1.7
    for i, ln in enumerate(lines):
        text(ln, Vector((c[0], c[1], c[2] + z + 0.0004)) + R @ Vector((-w_ / 2 + 0.012, h_ / 2 - 0.02 - i * lead, 0)), size, font or FONT_T, m or INK, rot)
    return p

# ======================= Section E (2026-12-12): assets agreed with the user =======================
# Poly Haven CC0 models/HDRIs placed and scaled only; CC BY Sketchfab props in scene/props (CREDITS.txt):
# lockers_80s (roganzu), old_key (meerschaumdigital), lungs_realistic (neshallads).
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['s39', 's40', 's41', 's43b', 's47a', 's47b', 's48b', 's50', 's51a', 's52a', 's52b']
HDRI.update({'s39': 'lythwood_room', 's40': 'large_corridor', 's41': 'entrance_hall', 's43b': 'dresden_station_night', 's50': 'leadenhall_market',
             's47a': 'lythwood_room', 's48b': 'lythwood_room', 's47b': 'lythwood_room', 's52a': 'lythwood_room', 's52b': 'lythwood_room', 's51a': 'misty_pines'})
WORLD.update({'s39': (0.06, 0.45, 0xffc080, 0), 's40': (0.12, 0.35, 0xffb070, 180), 's41': (0.7, 0.6, 0xffffff, 90), 's43b': (float(os.environ.get('ST_STR', '0.9')), 0.55, 0xe8ecff, float(os.environ.get('ST_ROT', '90'))),
              's50': (0.04, 0.4, 0xffc080, 0), 's47a': (0.04, 0.4, 0xffc080, 0), 's48b': (0.05, 0.4, 0xffc080, 90),
              's47b': (0.0, 0.0, 0xffffff, 0), 's52a': (0.0, 0.0, 0xffffff, 0), 's52b': (0.0, 0.0, 0xffffff, 0), 's51a': (0.12, 0.35, 0xb8c8e8, 110)})
def catcher_at(x, y=0.0, sx=30, sy=30):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x, y, 0)); c = bpy.context.object; c.scale = (sx, sy, 1); c.is_shadow_catcher = True; return c
def woman_at(loc, face, hands=False):
    a, b = import_cast('woman', loc, face, False, hands=hands); arms_down(a, 'l', 0.1, 0.12, 0.3); arms_down(a, 'r', 0.05, 0.13, 0.25); return a, b
def hand_to(arm, side, target, bend=0.35):
    """reach one hand toward a world point: upper arm toward it (partly), forearm and hand straight at it"""
    sh = arm.matrix_world @ arm.pose.bones[f'upperarm_{side}'].head; d = (Vector(target) - sh).normalized()
    aim(arm, f'upperarm_{side}', (d + Vector((0, 0, -bend))).normalized())
    el = arm.matrix_world @ arm.pose.bones[f'lowerarm_{side}'].head; aim(arm, f'lowerarm_{side}', (Vector(target) - el).normalized())
    wr = arm.matrix_world @ arm.pose.bones[f'hand_{side}'].head; aim(arm, f'hand_{side}', ((Vector(target) - wr).normalized() + Vector((0, 0, -0.4))).normalized())
def curl_fingers(arm, side, deg, thumb=0.0):
    """curl each finger joint about its own X (MPFB game rig: +X curls toward the palm)"""
    for pb in arm.pose.bones:
        m = re.match(r'^(index|middle|ring|pinky|thumb)_0([123])_' + side + '$', pb.name)
        if m: pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(thumb if m.group(1) == 'thumb' else deg * (0.7 if m.group(2) == '1' else 1.0)), 4, 'X')
    bpy.context.view_layer.update()
def bone(arm, b, tail=False): return arm.matrix_world @ (arm.pose.bones[b].tail if tail else arm.pose.bones[b].head)
def figure_mat(objs, m):
    for o in objs:
        if o.type == 'MESH':
            o.data.materials.clear(); o.data.materials.append(m)
def objs_of(arm): return [o for o in bpy.data.objects if o.type == 'MESH' and o.find_armature() == arm]

# =================== 39: room 407 — she sits at the desk, lamp on, curtains drawn; from behind ===================
if need('s39'):
    HX = -60.0; floor(HX, 'fl39')
    dk, dlo, dhi = place(ph_model('ClassicConsole_01'), (HX, 0, 0), 0, size=1.3, axis=0); DT = dhi.z
    lp, llo, lhi = place(ph_model('desk_lamp_arm_01'), (HX - 0.45, 0.12, DT), math.radians(35), size=0.55, axis=2)
    place(ph_model('binder_notebook')[:1], (HX + 0.2, -0.05, DT), math.radians(-10), size=0.22)
    ch, clo, chi = place(ph_model('WoodenChair_01'), (HX + 0.02, -0.62, 0), math.pi, size=0.9, axis=2)
    # heavy drawn curtains behind the desk (a dark velvet drape)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(HX, 0.45, 1.4)); cu_ = bpy.context.object; cu_.scale = (3.0, 2.8, 1); cu_.rotation_euler = (math.pi / 2, 0, 0)
    bpy.ops.object.transform_apply(scale=True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=60); bpy.ops.object.mode_set(mode='OBJECT')
    for v in cu_.data.vertices: v.co.y += 0.05 * math.sin(v.co.x * 14) + 0.015 * math.sin(v.co.x * 37)
    VEL = flat('velvet', lin(0x3a1f1c), 0.9); VEL.node_tree.nodes['Principled BSDF'].inputs['Sheen Weight'].default_value = 0.6; cu_.data.materials.append(VEL)
    for p in cu_.data.polygons: p.use_smooth = True
    w39, _ = woman_at((HX + 0.02, -0.6), (HX + 0.02, 1))
    for s_ in 'lr':                                          # seated: thighs forward, calves down, hands on the desk
        aim(w39, f'thigh_{s_}', cdir(w39, 0.08 if s_ == 'l' else -0.08, 1, -0.08)); aim(w39, f'calf_{s_}', cdir(w39, 0, 0.12, -1))
    bpy.context.view_layer.update()
    pel = bone(w39, 'pelvis'); w39.location.z -= pel.z - (chi.z * 0.52 + 0.1); bpy.context.view_layer.update()
    hand_to(w39, 'l', (HX - 0.12, -0.12, DT + 0.03)); hand_to(w39, 'r', (HX + 0.12, -0.1, DT + 0.03))
    lamp('bulb39', (llo.x + 0.6 * (lhi.x - llo.x), llo.y + 0.5 * (lhi.y - llo.y), lhi.z - 0.16), (HX, 0, DT), 14, 0.03, (1.0, 0.72, 0.42), 'POINT')
    hz_ = bone(w39, 'head')
    cams['s39'] = camera('s39', (HX - 0.55, -2.1, 1.55), (HX, 0.1, DT + 0.25), 40, tuple(hz_), 2.8)

# =================== 40: corridor — she stops and turns her head toward us, eyes in shadow ===================
if need('s40'):
    CX4 = 80.0; catcher_at(CX4, 4)
    w40, _ = woman_at((CX4, 2.6), (CX4 + 0.05, 12))
    turn(w40, 'spine_03', Vector((0, 0, 1)), math.radians(-22)); turn(w40, 'neck_01', Vector((0, 0, 1)), math.radians(-45)); turn(w40, 'head', Vector((0, 0, 1)), math.radians(-40))
    lamp('w40a', (CX4 - 0.6, 3.1, 2.35), (CX4, 2.6, 1.0), 70, 0.12, (1.0, 0.62, 0.32), 'POINT'); lamp('w40b', (CX4 + 0.7, 8.5, 2.2), (CX4, 8, 1.0), 35, 0.15, (1.0, 0.62, 0.32), 'POINT')
    hz_ = bone(w40, 'head')
    cams['s40'] = camera('s40', (CX4 + 0.45, -0.6, 1.5), (hz_.x, hz_.y, hz_.z - 0.1), 65, tuple(hz_), 2.0)

# =================== 41: reception, hands only — cash on the counter, her hand on the suitcase handle ===================
if need('s41'):
    RX = 30.0; catcher_at(RX, -1)
    ct, rlo, rhi = place(ph_model('ClassicConsole_01'), (RX, 0, 0), math.pi, size=1.6, axis=0); RT = rhi.z
    place(ph_model('CashRegister_01'), (RX - 0.45, 0.05, RT), math.pi + math.radians(15), size=0.42, axis=0)
    NOTE = paper('banknote', 0xb9b49a, 0.2)
    for i, (dx, dy, rot) in enumerate([(0.05, -0.18, 8), (0.09, -0.16, -5), (0.02, -0.2, 17), (0.12, -0.21, 2)]):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(RX + dx, dy, RT + 0.0006 * (i + 1))); n_ = bpy.context.object; n_.scale = (0.155, 0.078, 1)
        n_.rotation_euler = (0, 0, math.radians(rot)); n_.data.materials.append(NOTE)
        R = Matrix.Rotation(math.radians(rot), 3, 'Z')
        text('100', Vector((RX + dx, dy, RT + 0.0006 * (i + 1) + 0.0003)) + R @ Vector((0.035, 0.012, 0)), 0.022, FONT_S, INK, math.radians(rot))
        text('KRONER', Vector((RX + dx, dy, RT + 0.0006 * (i + 1) + 0.0003)) + R @ Vector((-0.065, -0.025, 0)), 0.011, FONT_T, INK, math.radians(rot))
    cases = ph_model('vintage_suitcase'); var = variants(cases, r'suitcase_(\d+)'); vk = sorted(var)
    cs_, clo_, chi_ = place(var[vk[0]], (RX - 0.42, -0.62, 0), math.radians(90), size=0.62)
    w41, _ = woman_at((RX - 0.02, -0.62), (RX, 0), hands=True)
    hand_to(w41, 'r', (RX + 0.06, -0.2, RT + 0.02))                       # her right hand leaves the notes on the counter
    hand_to(w41, 'l', ((clo_.x + chi_.x) / 2, (clo_.y + chi_.y) / 2, chi_.z + 0.04), bend=0.1)   # left hand down to the case handle
    curl_fingers(w41, 'r', 12, 5); curl_fingers(w41, 'l', 55, 25)
    cams['s41'] = camera('s41', (RX + 0.95, -0.55, RT + 0.32), (RX - 0.05, -0.32, RT - 0.05), 35, (RX + 0.06, -0.2, RT), 2.8)
    lamp('k41', (RX + 0.4, -0.9, 2.3), (RX, -0.3, RT), 40, 0.6, (1.0, 0.85, 0.65))

# =================== 43b / 50: station left-luggage lockers — a key turns ===================
if need('s43b', 's50'):
    LX = -80.0; catcher_at(LX, 0, 12, 12)          # user 2026-12-14 'show train station, suitcases': the station hall itself is the floor/background
    lk = glb('lockers_80s.glb'); L_, llo_, lhi_ = place(lk, (LX, 0, 0), 0, size=2.0, axis=2)
    log('lockers bbox', tuple(round(v, 2) for v in llo_), tuple(round(v, 2) for v in lhi_))
    KX, KZ = LX + 0.22 * (lhi_.x - llo_.x) / 2, 1.22; FY = llo_.y
    key = glb('old_key.glb'); K_, klo, khi = place(key, (KX, FY - 0.035, KZ - 0.012), math.radians(90), size=0.075, axis=None)
    for o in K_:
        for m in o.data.materials:
            b_ = pbsdf(m)
            if b_: b_.inputs['Metallic'].default_value = 1.0; b_.inputs['Roughness'].default_value = 0.35
    lamp('k43', (LX - 0.8, FY - 1.4, 2.4), (LX, FY, 1.2), 90, 0.8, (1.0, 0.92, 0.8)); lamp('r43', (LX + 1.5, FY - 1.0, 1.6), (LX, FY, 1.2), 25, 1.0, (0.7, 0.8, 1.0))
    # her at the locker, key in hand, the two suitcases at her feet; Dresden station hall (Poly Haven CC0) all round
    w43, _ = woman_at((KX - 0.05, FY - 0.42), (KX - 0.05, FY + 1))
    hand_to(w43, 'r', (KX, FY - 0.04, KZ), bend=0.15); curl_fingers(w43, 'r', 40, 20)
    cs43 = ph_model('vintage_suitcase'); v43 = variants(cs43, r'suitcase_(\d+)'); k43 = sorted(v43)
    place(v43[k43[0]], (KX + 0.42, FY - 0.42, 0), math.radians(80), size=0.62)
    if len(k43) > 1: place(v43[k43[1]], (KX + 0.40, FY - 0.82, 0), math.radians(100), size=0.55)
    lamp('st43', (KX + 1.2, FY - 2.2, 3.2), (KX, FY - 0.4, 0.9), 120, 1.5, (0.85, 0.92, 1.0))
    cams['s43b'] = camera('s43b', (KX + 1.9, FY - 2.9, 1.2), (KX - 0.1, FY - 0.2, 0.92), 50, (KX, FY - 0.42, 1.1), 2.0)   # cabinet sign (Cyrillic) kept above frame
    EX = LX + 8.0; floor(EX, 'fl50')
    tb, tblo, tbhi = place(ph_model('WoodenTable_01'), (EX, 0, 0), 0, size=0.78, axis=2); TT = tbhi.z
    K2, k2lo, k2hi = place(key, (EX, 0, TT), math.radians(25), size=0.075, axis=None)
    c2 = (k2lo + k2hi) / 2; Rx = Matrix.Translation(c2) @ Matrix.Rotation(math.radians(90), 4, cdir_axis := Vector((math.cos(math.radians(25)), math.sin(math.radians(25)), 0))) @ Matrix.Translation(-c2)
    for o in K2: o.matrix_world = Rx @ o.matrix_world
    bpy.context.view_layer.update(); k2lo, k2hi = group_bbox(K2)
    for o in K2: o.matrix_world = Matrix.Translation((0, 0, TT - k2lo.z + 0.0002)) @ o.matrix_world
    bpy.context.view_layer.update()
    for o in K2:
        for m in o.data.materials:
            b_ = pbsdf(m)
            if b_: b_.inputs['Metallic'].default_value = 1.0; b_.inputs['Roughness'].default_value = 0.35
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.016, depth=0.0015, location=(EX + 0.055, -0.03, TT + 0.0008)); tg = bpy.context.object
    tg.data.materials.append(flat('brass', lin(0xb08a3a), 0.35)); tg.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1.0
    text('45', (EX + 0.047, -0.036, TT + 0.0018), 0.013, FONT_T, INK)
    lamp('k50', (EX - 0.5, -0.4, TT + 0.55), (EX, 0, TT), 16, 0.2, (1.0, 0.8, 0.55)); lamp('r50', (EX + 0.6, 0.5, TT + 0.3), (EX, 0, TT), 4, 0.6, (0.7, 0.8, 1.0))
    cams['s50'] = camera('s50', (EX + 0.16, -0.2, TT + 0.11), (EX + 0.02, -0.01, TT), 85, (EX + 0.02, -0.01, TT), 4.0)

# =================== 47a: pills scattered on the desk, macro ===================
if need('s47a'):
    PX = -100.0; floor(PX, 'fl47')
    tab, tlo, thi = place(ph_model('WoodenTable_01'), (PX, 0, 0), 0, size=0.78, axis=2); TOP = thi.z
    sheet((PX - 0.05, 0.05, TOP), 0.21, 0.297, math.radians(-8), ['OBDUKSJONSRAPPORT', '', 'Fenobarbital (Fenemal)', '50 - 70 tabletter', 'i mageinnhold'], 0.009)
    TAB = flat('tablet', lin(0xeeeae2), 0.55); TAB.node_tree.nodes['Principled BSDF'].inputs['Subsurface Weight'].default_value = 0.1
    random.seed(47)
    for i in range(62):
        a_, r_ = random.uniform(0, 6.28), abs(random.gauss(0, 0.09))
        x, y = PX + 0.05 + math.cos(a_) * r_ * 1.4, -0.06 + math.sin(a_) * r_
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0045, depth=0.0028, location=(x, y, TOP + (0.0016 if abs(x - PX + 0.05) > 0.105 or abs(y - 0.05) > 0.15 else 0.0022)))
        t_ = bpy.context.object; bv = t_.modifiers.new('b', 'BEVEL'); bv.width = 0.0011; bv.segments = 3; t_.data.materials.append(TAB)
        t_.rotation_euler = (random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), random.uniform(0, 6.28))
        if random.random() < 0.12: t_.rotation_euler.x = math.radians(random.uniform(60, 90))
        for p in t_.data.polygons: p.use_smooth = True
    lamp('k47', (PX - 0.5, -0.4, TOP + 0.55), (PX, 0, TOP), 18, 0.2, (1.0, 0.78, 0.5)); lamp('r47', (PX + 0.7, 0.5, TOP + 0.35), (PX, 0, TOP), 4, 0.6, (0.7, 0.8, 1.0))
    cams['s47a'] = camera('s47a', (PX + 0.28, -0.32, TOP + 0.14), (PX + 0.04, -0.06, TOP), 85, (PX + 0.06, -0.07, TOP), 3.2)

# =================== 47b / 52a / 52b: the white figure of her (all fitted layers, matte white) in a dark studio ===================
if need('s47b', 's52a', 's52b'):
    FXX = -120.0
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.55, depth=0.06, location=(FXX, 0, 0.03)); pl = bpy.context.object
    pl.data.materials.append(flat('plinth', lin(0x1e1e22), 0.6))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(FXX, 0, 0)); bg = bpy.context.object; bg.scale = (40, 40, 1); bg.data.materials.append(flat('studio', lin(0x0c0c0e), 0.8))
    fig, fbody = import_cast('woman', (FXX, 0.0), (FXX, -1), False, drop=('turtle',))   # user 2026-12-14: no collar line on the neck
    arms_down(fig, 'l', 0.05, 0.12, 0.15); arms_down(fig, 'r', 0.05, 0.12, 0.15)
    fig.location.z += 0.06; bpy.context.view_layer.update()
    FIG = objs_of(fig)
    WHITE = flat('figure_white', lin(0xe6e2da), 0.62); WHITE.node_tree.nodes['Principled BSDF'].inputs['Subsurface Weight'].default_value = 0.05
    FROST = bpy.data.materials.new('figure_frost'); FROST.use_nodes = True; fb_ = FROST.node_tree.nodes['Principled BSDF']
    fb_.inputs['Base Color'].default_value = (*lin(0xe8eef2), 1); fb_.inputs['Transmission Weight'].default_value = 1.0; fb_.inputs['Roughness'].default_value = 0.42
    figure_mat(FIG, WHITE)
    # lungs inside the chest (47b only)
    LU = glb('lungs_realistic.glb'); ch3 = bone(fig, 'spine_03'); ch2 = bone(fig, 'spine_02')
    LUN, lulo, luhi = place(LU, (FXX, ch3.y - 0.01, ch3.z - 0.03), 0, size=0.24, axis=2)
    GLOW = bpy.data.materials.new('lung_glow'); GLOW.use_nodes = True; gb_ = GLOW.node_tree.nodes['Principled BSDF']
    gb_.inputs['Base Color'].default_value = (*lin(0x8a1a14), 1); gb_.inputs['Emission Color'].default_value = (1.0, 0.12, 0.06, 1); gb_.inputs['Emission Strength'].default_value = 6.0
    for o in LUN: o.data.materials.clear(); o.data.materials.append(GLOW)
    # the bruises (user 2026-12-14): small red patches on the skin of the right side of her neck, appearing one by one in 52a
    from mathutils.bvhtree import BVHTree
    nk = bone(fig, 'neck_01'); hd = bone(fig, 'head'); right = cdir(fig, -1, 0, 0); fwd_ = cdir(fig, 0, 1, 0)
    dgb = bpy.context.evaluated_depsgraph_get(); fe = fbody.evaluated_get(dgb); fm = fe.to_mesh(); fm.transform(fbody.matrix_world)
    btree = BVHTree.FromPolygons([v.co.copy() for v in fm.vertices], [tuple(p.vertices) for p in fm.polygons]); fe.to_mesh_clear()
    BR = []
    for i_, (zf, ff, r_, ar) in enumerate([(0.36, 0.9, 0.012, 1.35), (0.50, 0.6, 0.011, 1.2), (0.58, 1.1, 0.0095, 1.4), (0.44, 1.35, 0.010, 1.25)]):
        p0 = nk.lerp(hd, zf) + right * 0.09 + fwd_ * (0.01 + 0.025 * ff)
        co_, no_, _, _ = btree.find_nearest(p0)
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=10, y_subdivisions=10, size=1, location=co_ + no_ * 0.0012); pt = bpy.context.object
        pt.rotation_mode = 'QUATERNION'; pt.rotation_quaternion = no_.to_track_quat('Z', 'Y') @ Euler((0, 0, math.radians(20 * i_ - 25))).to_quaternion()
        pt.scale = (2 * r_ * ar, 2 * r_, 1)
        sw = pt.modifiers.new('sw', 'SHRINKWRAP'); sw.target = fbody; sw.wrap_method = 'NEAREST_SURFACEPOINT'; sw.wrap_mode = 'OUTSIDE_SURFACE'; sw.offset = 0.0006
        m = bpy.data.materials.new(f'bruise{i_}'); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes['Principled BSDF']
        bs.inputs['Base Color'].default_value = (*lin(0x8c1c1c), 1); bs.inputs['Roughness'].default_value = 0.6
        bs.inputs['Emission Color'].default_value = (0.9, 0.08, 0.05, 1); bs.inputs['Emission Strength'].default_value = 0.6
        tc = nt.nodes.new('ShaderNodeTexCoord'); vm = nt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'SUBTRACT'; vm.inputs[1].default_value = (0.5, 0.5, 0)
        ln_ = nt.nodes.new('ShaderNodeVectorMath'); ln_.operation = 'LENGTH'
        nz_ = nt.nodes.new('ShaderNodeTexNoise'); nz_.inputs['Scale'].default_value = 7.0; nz_.inputs['Detail'].default_value = 4.0
        ad = nt.nodes.new('ShaderNodeMath'); ad.operation = 'MULTIPLY_ADD'; ad.inputs[1].default_value = 0.22
        mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.22; mr.inputs['From Max'].default_value = 0.52
        mr.inputs['To Min'].default_value = 1.0; mr.inputs['To Max'].default_value = 0.0
        fv = nt.nodes.new('ShaderNodeValue'); fv.name = 'fade'; fv.outputs[0].default_value = 1.0
        mu = nt.nodes.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.use_clamp = True
        nt.links.new(tc.outputs['UV'], vm.inputs[0]); nt.links.new(vm.outputs[0], ln_.inputs[0])
        nt.links.new(nz_.outputs['Fac'], ad.inputs[0]); nt.links.new(ln_.outputs['Value'], ad.inputs[2])
        nt.links.new(ad.outputs[0], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], mu.inputs[0]); nt.links.new(fv.outputs[0], mu.inputs[1])
        nt.links.new(mu.outputs[0], bs.inputs['Alpha'])
        pt.data.materials.append(m); BR.append((pt, m))
    bpy.context.view_layer.update()
    for pt, m in BR: pt.visible_shadow = False
    mk = sum((pt.matrix_world.translation for pt, m in BR), Vector()) / len(BR)
    def bruise_fade(k, t):
        for i_, (pt, m) in enumerate(BR):
            u = 1.0 if k != 's52a' else min(1.0, max(0.0, (t - (0.5 + 0.8 * i_)) / 1.6)); u = u * u * (3 - 2 * u)
            m.node_tree.nodes['fade'].outputs[0].default_value = u
            m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 0.6 * u
    ANIM_HOOKS = globals().get('ANIM_HOOKS', []) + [bruise_fade]
    KEY = lamp('key_fig', (FXX - 1.6, -2.0, 2.6), (FXX, 0, 1.0), 220, 1.6, (0.9, 0.92, 1.0))
    RIM = lamp('rim_fig', (FXX + 1.4, 1.6, 2.2), (FXX, 0, 1.2), 160, 1.2, (0.8, 0.85, 1.0))
    REDF = lamp('red_front', (FXX, -1.8, 1.3), (FXX, 0, 1.0), 0.0, 1.4, (1.0, 0.08, 0.04))
    hz_ = bone(fig, 'head')
    cams['s47b'] = camera('s47b', (FXX + 0.35, -1.45, ch3.z + 0.12), (FXX, 0, ch3.z + 0.08), 50, (FXX, ch3.y, ch3.z + 0.1), 4.0)
    cams['s52a'] = camera('s52a', tuple(mk + right * 0.30 + fwd_ * 0.30 + Vector((0, 0, 0.06))), tuple(mk + Vector((0, 0, 0.012))), 85, tuple(mk), 3.2)
    cams['s52b'] = camera('s52b', (FXX - 2.4, -3.1, 1.3), (FXX, 0, 0.92), 45, (FXX, 0, 1.0), 5.6)
    def FIG_PREP(k):
        glass = k == 's47b'
        figure_mat(FIG, FROST if glass else WHITE)
        for o in LUN: o.hide_render = not glass
        for pt, m in BR: pt.hide_render = glass
        REDF.data.energy = 70.0 if k == 's52b' else 0.0
        KEY.data.energy = 25.0 if k == 's52b' else (90.0 if glass else 220.0)

# =================== 48b: the detective closes the case file under the desk lamp ===================
if need('s48b'):
    DX = -140.0; floor(DX, 'fl48')
    dk, dlo, dhi = place(ph_model('metal_office_desk'), (DX, 0, 0), 0, size=0.75, axis=2); DT = dhi.z
    lp, llo, lhi = place(ph_model('desk_lamp_arm_01'), (DX - 0.5, 0.2, DT), math.radians(30), size=0.55, axis=2)
    BY = min(0.08, dhi.y - 0.2)
    BF, blo, bhi = place(ph_model('binder_notebook')[:1], (DX + 0.02, BY, DT), math.radians(4), size=0.32)
    sheet((DX + 0.02, BY, bhi.z), 0.12, 0.05, math.radians(4), ['SAK: ISDALEN 1970', 'HENLAGT'], 0.008, z=0.0004)
    if os.environ.get('DET48', '0') == '1':        # user 2026-12-14 hands feedback: no hands in 48b, the closed file alone under the lamp
        det, _ = import_cast('detective', (DX + 0.02, 0.36), (DX, -1), False, drop=('hat',), hands=True)
        turn(det, 'spine_01', Vector((1, 0, 0)), math.radians(14)); turn(det, 'spine_02', Vector((1, 0, 0)), math.radians(12))   # leans over the desk
        hand_to(det, 'l', (DX - 0.08, BY - 0.02, bhi.z + 0.012), bend=0.1); hand_to(det, 'r', (DX + 0.12, BY + 0.02, bhi.z + 0.012), bend=0.1)
        curl_fingers(det, 'l', 8, 4); curl_fingers(det, 'r', 8, 4); log('48b reach', tuple(round(v, 3) for v in bone(det, 'hand_l')), tuple(round(v, 3) for v in bone(det, 'hand_r')), 'target z', round(bhi.z, 3), 'BY', round(BY, 3))
    lamp('bulb48', (llo.x + 0.6 * (lhi.x - llo.x), llo.y + 0.5 * (lhi.y - llo.y), lhi.z - 0.16), (DX, 0, DT), 16, 0.03, (1.0, 0.72, 0.42), 'POINT')
    cams['s48b'] = camera('s48b', (DX + 0.75, BY - 1.27, DT + 0.62), (DX + 0.0, BY + 0.12, DT + 0.12), 40, (DX + 0.02, BY, bhi.z), 2.8)

# =================== 51a: her pair of smooth-soled boots on wet, icy rock (low macro) ===================
if need('s51a'):
    BX = -160.0
    rk = ph_model('rock_moss_set_01') + ph_model('boulder_01')
    slab = max(rk, key=lambda o: o.dimensions.x * o.dimensions.y)
    R_, rlo, rhi = place([slab], (BX, 0, -0.9), 0, size=3.2, axis=0)
    for o in R_:                                    # wet and frosted: lower roughness, a cold sheen layer on top
        for m in o.data.materials:
            b_ = pbsdf(m)
            if b_: b_.inputs['Coat Weight'].default_value = 0.8; b_.inputs['Coat Roughness'].default_value = 0.08; b_.inputs['Coat Tint'].default_value = (0.85, 0.9, 1.0, 1)
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get(); tr_ = BVHTree.FromObject(R_[0], dg); Mi = R_[0].matrix_world.inverted()
    hit = tr_.ray_cast(Mi @ Vector((BX, 0, 10)), Vector((0, 0, -1)))
    gz_ = (R_[0].matrix_world @ hit[0]).z if hit[0] is not None else 0.0
    w51, _ = woman_at((BX, 0.0), (BX + 1, -0.3))
    w51.location.z = gz_ + 0.005; bpy.context.view_layer.update()
    fl_ = bone(w51, 'foot_l')
    lamp('moon51', (BX + 2.0, 2.5, gz_ + 3.0), (BX, 0, gz_), 60, 2.0, (0.65, 0.75, 1.0)); lamp('k51', (BX - 1.2, -1.0, gz_ + 0.6), (BX, 0, gz_ + 0.1), 12, 0.6, (0.8, 0.85, 1.0))
    cams['s51a'] = camera('s51a', (BX + 0.55, -0.65, gz_ + 0.12), (BX, 0.0, gz_ + 0.08), 60, (fl_.x, fl_.y, gz_ + 0.06), 2.8)

def SHOT_PREP(k):
    set_world(k)
    if 'FIG_PREP' in globals() and k in ('s47b', 's52a', 's52b'): FIG_PREP(k)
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
sc.view_settings.exposure = float(os.environ.get('EXPO', '0.2'))
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
for k in ([] if os.environ.get('ANIM') else ONLY):
    if k not in cams: log('skip (not built)', k); continue
    SHOT_PREP(k); sc.camera = cams[k]
    r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)

# camera plan E (felt moves, never handheld)
NO_BREATH = ('s41', 's48b', 's43b', 's52a')   # user 2026-12-14: hands resting on things must not slide/morph
CALM = True; HANDLE = 5          # user 2026-12-13: no abrupt zooms; 5-frame handles for 10-frame dissolves at every cut
MOVES = {
    's39':  (2.5000, dict(push=0.3)),                                  # slow push on her back at the desk
    's40':  (6.3667, dict(push=0.4)),                                  # she turns; we close in
    's41':  (4.9333, dict(right0=-0.05, right=0.12, ffollow=True)),     # slide along the counter: cash, then the case
    's43b': (2.3667, dict(push=0.25)),                                 # station hall: slow push on her at the locker, cases at her feet
    's47a': (7.0000, dict(right0=-0.04, right=0.08, ffollow=True)),     # macro slide across the tablets
    's47b': (4.9667, dict(orbit=10)),                                  # slow arc round the glowing lungs
    's48b': (7.9333, dict(push=0.3)),                                  # slow push on his hands on the closed file
    's50':  (6.2667, dict(push=0.05)),                                 # the key, close
    's51a': (6.1000, dict(right0=-0.05, right=0.1, ffollow=True)),      # low slide past the boot soles on the icy rock
    's52a': (6.0000, dict(push=0.12)),                                 # creep in on the mark on her neck
    's52b': (5.8333, dict(orbit=40)),                                  # slow orbit: front lit red, back grey
}
if os.environ.get('ANIM'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'anim_moves.py')).read())
