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
# 2026-12-14 street passers-by: each their own colours, none matching the woman's brown coat or the detective's trench
CHAR_TINTS = {'pa_m1': {'mens_trench_coat': (0x34363a, 0.6), 'fedora': (0x2a2622, 0.4)},
              'pa_m2': {'knitted_sweater': (0x4a5a48, 0.5), 'male_casualsuit': (0x2c3036, 0.5)},
              'pa_m3': {'sweater_fisherman': (0x6a6458, 0.5), 'male_worksuit': (0x3a3328, 0.5)},
              'pa_f1': {'coat': (0x24304a, 0.5), 'female_elegantsuit': (0x2a2a2e, 0.5), 'bob0': (0x8a6a4a, 0.4)},
              'pa_f2': {'coat': (0x5a5048, 0.5), 'female_casualsuit': (0x4a3a40, 0.5)},
              'pa_f3': {'knitted_sweater': (0x8a3a2e, 0.5), 'female_casualsuit': (0x2e3440, 0.5), 'long0': (0xb08a5a, 0.4)}}
SKIN_SAT = {'woman': 0.82}
def import_cast(name, loc, face_to, blue=False, drop=()):
    path_ = name; name = os.path.basename(name)          # '../chars_street/pa_m1' -> lookups by 'pa_m1'
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{CHARS}/{path_}.glb')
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
            for k, (c, lo) in {**TINTS, **CHAR_TINTS.get(name, {})}.items():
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
# ======================= ISDAL v2 — Section E street shots (38 hotel front, 42 she steps out, 43a taxi, 44 crowd) =======================
# Same approved rainy street as shots 11/12. New CC BY props (scene/props/CREDITS.txt): umbrellas (ivan.anton.albarracin),
# Volvo Amazon (niev). Placed and scaled only.
PROPS = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'props')
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['s38', 's42', 's43a', 's44']
def need(*ks): return any(k in ONLY for k in ks)
cy_ = None
def group_bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])
def glb_parts(fn):
    """import a Sketchfab glb; returns {top-level group name: [meshes]} with transforms baked, hidden (sources for place())"""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(PROPS, fn))
    objs = [o for o in bpy.data.objects if o not in before]; bpy.context.view_layer.update(); groups = {}
    for o in objs:
        if o.type != 'MESH': continue
        chain = []; p = o
        while p is not None: chain.append(p.name); p = p.parent
        key = next((n for n in reversed(chain) if not re.match(r'(Sketchfab_model|root|RootNode|GLTF_SceneRootNode|.*\.fbx|Object_\d+)$', n)), o.name)
        groups.setdefault(key, []).append(o)
    for o in objs:
        if o.type == 'MESH': mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw; o.hide_render = True; o.hide_viewport = True
    for o in objs:
        if o.type != 'MESH': bpy.data.objects.remove(o)
    bpy.context.view_layer.update(); log('glb', fn, {k: len(v) for k, v in groups.items()}); return groups
def place(meshes, at, rotz=0.0, size=None, axis=None):
    lo, hi = group_bbox(meshes); dims = hi - lo; s = size / (dims[axis] if axis is not None else max(dims)) if size else 1.0
    M = Matrix.Translation(Vector(at)) @ Matrix.Rotation(rotz, 4, 'Z') @ Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)))
    out = []
    for m in meshes:
        o = m.copy(); sc.collection.objects.link(o); o.matrix_world = M @ m.matrix_world; o.hide_render = False; o.hide_viewport = False; out.append(o)
    bpy.context.view_layer.update(); return out
def emis(name, rgb, st):
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree; n.nodes.remove(n.nodes['Principled BSDF'])
    e = n.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*rgb, 1); e.inputs['Strength'].default_value = st
    n.links.new(e.outputs[0], n.nodes['Material Output'].inputs['Surface']); return m
FONT_S = bpy.data.fonts.load(get('https://github.com/google/fonts/raw/main/ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf', f'{CACHE}/fonts/Playfair.ttf'))

# ---- the hotel front on the building face (x = 2.9): door, lit sign, warm windows above ----
DOOR_Y = 9.8; FX = 2.89
WOOD = bpy.data.materials.new('doorwood'); WOOD.use_nodes = True; WOOD.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*lin(0x2a1a10), 1)
bpy.ops.mesh.primitive_cube_add(size=1, location=(FX + 0.02, DOOR_Y, 1.2)); dr = bpy.context.object; dr.scale = (0.08, 1.5, 2.4); dr.data.materials.append(WOOD)
bpy.ops.mesh.primitive_plane_add(size=1, location=(FX - 0.03, DOOR_Y, 1.25)); dg_ = bpy.context.object; dg_.scale = (1, 1.1, 1.7); dg_.rotation_euler = (0, math.radians(90), 0)
dg_.data.materials.append(emis('doorglow', (1.0, 0.66, 0.36), 1.4))
ARCH = bpy.data.materials.new('canopy'); ARCH.use_nodes = True; ARCH.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*lin(0x1a1a1c), 1)
bpy.ops.mesh.primitive_cube_add(size=1, location=(FX - 0.45, DOOR_Y, 2.55)); cnp = bpy.context.object; cnp.scale = (0.9, 2.2, 0.06); cnp.data.materials.append(ARCH)
SIGN = emis('sign', (1.0, 0.78, 0.5), 6.0)
cu = bpy.data.curves.new('sign', 'FONT'); cu.body = 'HOTEL HORDAHEIMEN'; cu.font = FONT_S; cu.size = 0.42; cu.align_x = 'CENTER'; cu.extrude = 0.01
sg = bpy.data.objects.new('sign', cu); sc.collection.objects.link(sg); sg.location = (FX - 0.05, DOOR_Y, 3.05); sg.rotation_euler = (math.pi / 2, 0, -math.pi / 2); sg.data.materials.append(SIGN)
LS = bpy.data.lights.new('signlight', 'AREA'); LS.energy = 120; LS.size = 3.5; LS.color = (1.0, 0.75, 0.45)
lso = bpy.data.objects.new('signlight', LS); sc.collection.objects.link(lso); lso.visible_camera = False; lso.location = (FX - 0.6, DOOR_Y, 3.0); lso.rotation_euler = (0, math.radians(-90), 0)
random.seed(38)
for fz in (4.3, 6.2):
    for wy in (-1.5, 1.0, 3.5, 6.0, 8.5, 11.0, 13.5):
        lit = random.random() < 0.55
        bpy.ops.mesh.primitive_plane_add(size=1, location=(FX - 0.01, wy, fz)); wp = bpy.context.object; wp.scale = (1.3, 0.9, 1); wp.rotation_euler = (0, math.radians(90), 0)
        wp.data.materials.append(emis('win%d' % random.randint(0, 9999), (1.0, 0.55, 0.25) if lit else (0.03, 0.03, 0.035), 0.35 if lit else 0.1))

# ---- 2026-12-13 hotel front v2 (user disliked the yellow plaster front): real assets, placed/scaled only ----
# BlendKit CC0 scan "brick wall with window" (scene/props/blendkit) repeated as the facade, the BlendSwap
# "neoclassical door" portal (CGBusche, CC BY 3.0) as the hotel entrance, BlendSwap Citroen Ami 8 (jgilhutton, CC BY 3.0) at the kerb.
HOTEL2 = os.environ.get('HOTEL2', '1') == '1'
def blend_src(path, maxdim=5.5):
    """append every object of a .blend, bake world transforms, keep visible meshes (hidden: sources for place())"""
    with bpy.data.libraries.load(path, link=False) as (src, dst): names = list(src.objects); dst.objects = list(names)
    for nm, o in zip(names, dst.objects):
        if o is not None: o['bs_name'] = nm          # names get suffixed on append when the scene already has one
    objs = [o for o in dst.objects if o is not None]
    for o in objs: sc.collection.objects.link(o)
    bpy.context.view_layer.update(); keep = []
    global BS_CAM
    BS_CAM = next((o.matrix_world.translation.copy() for o in objs if o.type == 'CAMERA'), None)   # the author's camera looks at the front
    for o in objs:
        if o.type == 'MESH' and not o.hide_render and not o.hide_get() and max(o.dimensions) <= maxdim: keep.append((o, o.matrix_world.copy()))
    for o, mw in keep: o.parent = None; o.matrix_world = mw
    for o in objs:
        if o.type != 'MESH' or o not in [k for k, _ in keep]: bpy.data.objects.remove(o)
    meshes = [k for k, _ in keep]
    for o in meshes: o.hide_render = True; o.hide_viewport = True
    bpy.context.view_layer.update(); log('blend', os.path.basename(path), len(meshes)); return meshes
def rot_about(objs, ang):
    lo, hi = group_bbox(objs); c = (lo + hi) / 2
    R = Matrix.Translation(c) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Translation(-c)
    for o in objs: o.matrix_world = R @ o.matrix_world
    bpy.context.view_layer.update()
def face_street(objs, front_world):
    """turn a group so its front (unit vector in world, horizontal) points to -x, toward the street"""
    a = math.atan2(-0.0, -1.0) - math.atan2(front_world.y, front_world.x); rot_about(objs, a)
def scan_front(objs):
    s = Vector((0, 0, 0))
    for o in objs:
        M = o.matrix_world.to_3x3()
        for p in o.data.polygons: s += (M @ p.normal) * p.area
    s.z = 0; return s.normalized()
if HOTEL2:
    for o in (bld,):
        o.location.x += 2.2; o.data.materials.clear(); o.data.materials.append(pbr('plaster', T_PL, 3.5, lin(0x3a2a24)))   # dark backing, never seen through the scans
    for o in (win, sh, dr, dg_, cnp) + tuple(o for o in bpy.data.objects if o.name.startswith('Plane') and o.data.materials and o.data.materials[0].name.startswith('win')):
        o.hide_render = True; o.hide_viewport = True
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and o.data.materials and o.data.materials[0] is FRAME]: o.hide_render = True
    BKW = sum(glb_parts('blendkit/brick_windows.glb').values(), [])
    fw = scan_front(BKW); log('brick_windows front', tuple(round(v, 2) for v in fw))
    POR = blend_src(os.path.join(PROPS, 'blendswap', 'neoclassical_door.blend'))
    st_ = next((o for o in POR if o.name.startswith('doorstep')), None)
    pl_, ph_ = group_bbox(POR); pc_ = (pl_ + ph_) / 2; dims_ = ph_ - pl_
    ax_ = 0 if dims_.x < dims_.y else 1
    if BS_CAM is not None: sgn = 1 if BS_CAM[ax_] > pc_[ax_] else -1
    elif st_:
        sl_, sh_ = group_bbox([st_]); sgn = 1 if ((sl_ + sh_) / 2)[ax_] > pc_[ax_] else -1
    else: sgn = 1
    fp = Vector((sgn, 0, 0)) if ax_ == 0 else Vector((0, sgn, 0)); log('portal dims', tuple(round(v, 2) for v in dims_), 'front', tuple(fp))
    # portal at the hotel door, scaled so its cream wall ('Plane', 5.04 m in the file) stands 4.4 m: a believable hotel entrance
    iref = next(i for i, o in enumerate(POR) if o.get('bs_name') == 'Plane')
    rl, rh = group_bbox([POR[iref]]); gl, gh = group_bbox(POR); k_ = 4.4 / (rh.z - rl.z)
    tmp = place(POR, (0, 0, 0), size=(gh.z - gl.z) * k_, axis=2); face_street(tmp, fp)
    lo, hi = group_bbox([tmp[iref]]); PW = hi.y - lo.y
    glo, ghi = group_bbox(tmp)
    for o in tmp: o.matrix_world = Matrix.Translation(Vector((FX - hi.x + 0.02, DOOR_Y - (lo.y + hi.y) / 2, -glo.z))) @ o.matrix_world
    bpy.context.view_layer.update(); PORTAL = tmp; glo, ghi = group_bbox(tmp); PH = ghi.z
    log('portal wall width', round(PW, 2), 'top', round(PH, 2), 'group', tuple(round(v, 2) for v in glo), tuple(round(v, 2) for v in ghi))
    # brick facade modules, three floors, both sides of the portal and above it
    def module(y, z):
        m = place(BKW, (0, 0, 0)); face_street(m, fw); l_, h_ = group_bbox(m)
        for o in m: o.matrix_world = Matrix.Translation(Vector((FX - h_.x + 0.02, y - (l_.y + h_.y) / 2, z - l_.z))) @ o.matrix_world
        bpy.context.view_layer.update(); return m, h_.y - l_.y, h_.z - l_.z
    _, MW, MH = module(-50, 0)
    for o in _: o.hide_render = True
    random.seed(380); ROOM = []
    def room(y, z, lit):   # warm room / dark room behind each window opening
        bpy.ops.mesh.primitive_plane_add(size=1, location=(FX + 1.4, y, z + MH * 0.5)); p = bpy.context.object
        p.scale = (MW * 0.95, MH * 0.9, 1); p.rotation_euler = (0, math.radians(90), 0)
        p.data.materials.append(emis('room%d' % len(ROOM), (1.0, 0.45, 0.16) if lit else (0.015, 0.015, 0.017), 0.55 if lit else 0.03)); ROOM.append(p)
    ys = [DOOR_Y - PW / 2 - MW / 2 - k * MW for k in range(5)] + [DOOR_Y + PW / 2 + MW / 2 + k * MW for k in range(2)]
    for y in ys:
        for fl in range(3):
            module(y, fl * MH); room(y, fl * MH, fl > 0 and random.random() < 0.35)
    for fl in range(2):
        module(DOOR_Y, PH + fl * MH); room(DOOR_Y, PH + fl * MH, random.random() < 0.4)
    # the lit sign on the brick above the portal, lamp over the doors
    sg.location = (FX - 0.25, DOOR_Y, PH + 0.3); lso.location = (FX - 0.8, DOOR_Y, PH + 0.35); LS.energy = 55
    lp.location.y = DOOR_Y - PW / 2 - 1.6; bpy.data.objects['sodium'].location.y = lp.location.y
    LD = bpy.data.lights.new('doorlamp', 'POINT'); LD.energy = 18; LD.color = (1.0, 0.7, 0.4); LD.shadow_soft_size = 0.2
    ldo = bpy.data.objects.new('doorlamp', LD); sc.collection.objects.link(ldo); ldo.location = (FX - 1.6, DOOR_Y - 0.8, PH - 0.4)
    # Citroen Ami 8 parked at the kerb in front of the hotel, plate blanked (off: rig breaks on append; HOTEL2_CAR=1 to try)
if HOTEL2 and os.environ.get('HOTEL2_CAR') == '1':
    AMI = blend_src(os.path.join(PROPS, 'blendswap', 'citroen_ami8.blend'))
    for o in AMI:
        for m in o.data.materials:
            if m and m.name.startswith('Patente') and m.use_nodes:
                b_ = pbsdf(m)
                if b_:
                    for l in list(b_.inputs['Base Color'].links): m.node_tree.links.remove(l)
                    b_.inputs['Base Color'].default_value = (0.015, 0.015, 0.018, 1)
    al, ah = group_bbox(AMI); car_ = place(AMI, (FX - 1.55, DOOR_Y - 3.6, 0))
    al, ah = group_bbox(car_)
    if (ah.x - al.x) > (ah.y - al.y): rot_about(car_, math.pi / 2)        # long axis along the street
    al, ah = group_bbox(car_)
    for o in car_: o.matrix_world = Matrix.Translation(Vector((0, 0, -al.z))) @ o.matrix_world
    bpy.context.view_layer.update(); AMI_CAR = car_; log('ami bbox', tuple(round(v, 2) for v in al), tuple(round(v, 2) for v in ah))

# ---- umbrellas and passers-by (blue extras: distant only) ----
UMB = glb_parts('umbrellas_classic.glb'); UOPEN = next(v for k, v in UMB.items() if 'opened' in k)
def with_umbrella(arm):
    aim(arm, 'upperarm_r', cdir(arm, -0.08, 0.35, -1)); aim(arm, 'lowerarm_r', cdir(arm, -0.02, 1.0, 0.55)); aim(arm, 'hand_r', cdir(arm, 0, 1, 0.9))
    bpy.context.view_layer.update()                     # pose must be evaluated, or the umbrella lands where the hand was
    hp = arm.matrix_world @ arm.pose.bones['hand_r'].tail
    place(UOPEN, (hp.x, hp.y, hp.z - 0.06), random.uniform(0, 6.28), size=0.95, axis=2)
EXTRAS = []; EXTRA_OBJS = []
def extra(nm, loc, face, drop=(), blue=False):      # 2026-12-14: distinct passers-by with real skin (scene/chars_street)
    a, b = import_cast(nm if '/' in nm or not nm.startswith('pa_') else '../chars_street/' + nm, loc, face, blue, drop=drop); arms_down(a, 'l', 0.1, 0.12, 0.3); arms_down(a, 'r', 0.05, 0.13, 0.25)
    EXTRAS.append(a); return a                      # user 2026-12-14: no umbrellas on passers-by (they floated); hats instead
def collect_extras():
    EXTRA_OBJS[:] = [o for o in bpy.data.objects if (o.type == 'MESH' and o.find_armature() in EXTRAS) or (o.type == 'MESH' and o.data.materials and any(m and m.name.startswith('paraigues') for m in o.data.materials) and o.hide_render is False)]

# ---- the woman (real skin, smart coat) ----
wa, wb = import_cast('woman', (2.25, DOOR_Y), (0.5, DOOR_Y + 3), False)
arms_down(wa, 'l', 0.12, 0.12, 0.35); arms_down(wa, 'r', 0.05, 0.13, 0.25)
cams = {}
if need('s38'):
    if HOTEL2: cams['s38'] = camera('s38', (-3.4, 3.6, 1.4), (FX, DOOR_Y + 0.3, 3.5), 28, (FX, DOOR_Y, 2.6), 5.6)
    else: cams['s38'] = camera('s38', (-2.4, 4.2, 1.35), (FX, DOOR_Y + 0.4, 2.6), 35, (FX, DOOR_Y, 2.6), 4.0)
if need('s42', 's44'):
    extra('pa_m1', (0.9, 7.5), (1.0, 14))
    extra('pa_f1', (-0.6, 12.0), (-0.7, 2))
    extra('pa_m2', (1.2, 13.5), (1.0, 20))
    extra('pa_f2', (-1.4, 11.0), (-1.5, 2))
if need('s42'):
    cams['s42'] = camera('s42', (-3.0, 3.8, 1.55), (FX, DOOR_Y + 0.6, 1.4), 32, (2.25, DOOR_Y, 1.3), 5.6)
if need('s44'):
    extra('pa_m3', (0.0, 9.5), (0.1, 20)); extra('pa_f3', (1.1, 10.8), (1.1, 20))
    cams['s44'] = camera('s44', (0.2, 1.2, 1.5), (0.5, 12, 1.4), 45, (0.4, 7.0, 1.3), 3.2)
collect_extras()
CAR = []
if need('s43a'):
    VOL = glb_parts('volvo_amazon.glb'); key = next((k for k in VOL if 'coupe' in k.lower()), list(VOL)[0])
    CAR = place(VOL[key], (0.3, 6.5, 0), 0, size=4.45, axis=None)
    lo, hi = group_bbox(CAR); ctr = (lo + hi) / 2
    reds = [o for o in CAR if any(m and 'red' in m.name.lower() for m in o.data.materials)]
    if reds:
        rl, rh = group_bbox(reds)
        if (rl.y + rh.y) / 2 > ctr.y:                         # tail lights must face the camera (car driving away from us)
            R = Matrix.Translation(ctr) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation(-ctr)
            for o in CAR: o.matrix_world = R @ o.matrix_world
            bpy.context.view_layer.update()
        for o in reds:
            for m in o.data.materials:
                b_ = m.node_tree.nodes.get('Principled BSDF') if m and m.use_nodes else None
                if b_: b_.inputs['Emission Color'].default_value = (1.0, 0.05, 0.02, 1); b_.inputs['Emission Strength'].default_value = 25
    for o in CAR:
        for m in o.data.materials:
            b_ = m.node_tree.nodes.get('Principled BSDF') if m and m.use_nodes else None
            if not b_ or 'glass' in m.name.lower(): continue
            for l in list(b_.inputs['Alpha'].links): m.node_tree.links.remove(l)
            b_.inputs['Alpha'].default_value = 1.0; b_.inputs['Transmission Weight'].default_value = 0.0
            try: m.blend_method = 'OPAQUE'; m.surface_render_method = 'DITHERED'
            except Exception: pass
    PZ = 0.45; PX_ = None
    for o in CAR:                                    # the model's own number plate carries the maker's watermark: swap in a 1970 Norwegian plate
        names = ' '.join([m.name.lower() for m in o.data.materials if m] + [n.image.name.lower() for m in o.data.materials if m and m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image])
        if re.search('plat|licen|number|humster|logo', names):
            l_, h_ = group_bbox([o]); log('plate mesh hidden', o.name, names[:80])
            if (h_.z - l_.z) < 0.3: PZ = (l_.z + h_.z) / 2; PX_ = (l_.x + h_.x) / 2
            o.hide_render = True; o.hide_viewport = True
    CAR = [o for o in CAR if not o.hide_viewport]
    lo, hi = group_bbox(CAR); log('car bbox', tuple(round(v, 2) for v in lo), tuple(round(v, 2) for v in hi))
    bpy.ops.mesh.primitive_cube_add(size=1, location=((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z + 0.08)); tx = bpy.context.object; tx.scale = (0.38, 0.14, 0.14)
    tx.data.materials.append(emis('taxisign', (1.0, 0.78, 0.4), 0.8))
    LR = bpy.data.lights.new('tail', 'AREA'); LR.energy = 30; LR.size = 1.4; LR.color = (1.0, 0.08, 0.04)
    lro = bpy.data.objects.new('tail', LR); sc.collection.objects.link(lro); lro.visible_camera = False; lro.location = ((lo.x + hi.x) / 2, lo.y - 0.05, 0.75); lro.rotation_euler = (math.radians(90), 0, math.pi)
    lo, hi = group_bbox(CAR); px_ = PX_ if PX_ is not None else (lo.x + hi.x) / 2
    dg_e = bpy.context.evaluated_depsgraph_get(); PY_ = lo.y
    for z_try in (0.645, 0.64, 0.65, 0.635):                # find the original plate on the boot lid from behind and cover it exactly
        ok_, hp_, *_ = sc.ray_cast(dg_e, Vector((px_, lo.y - 2.0, z_try)), Vector((0, 1, 0)))
        if ok_ and hp_.y < (lo.y + hi.y) / 2: PZ, PY_ = z_try, hp_.y; break
    log('plate cover at', round(PZ, 3), round(PY_, 3))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(px_, PY_ - 0.006, PZ)); pl_ = bpy.context.object; pl_.scale = (0.6, 0.17, 1); pl_.rotation_euler = (math.pi / 2, 0, 0)
    PLM = bpy.data.materials.new('plate70'); PLM.use_nodes = True; PLM.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.015, 0.015, 0.018, 1); PLM.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.4
    pl_.data.materials.append(PLM)
    cu2 = bpy.data.curves.new('pt', 'FONT'); cu2.body = 'P-41207'; cu2.size = 0.08; cu2.align_x = 'CENTER'; cu2.align_y = 'CENTER'
    pt_ = bpy.data.objects.new('pt', cu2); sc.collection.objects.link(pt_); pt_.location = (px_, PY_ - 0.009, PZ); pt_.rotation_euler = (math.pi / 2, 0, 0)
    pt_.data.materials.append(emis('platetext', (0.85, 0.85, 0.82), 0.6)); CAR += [pl_, pt_]
    cams['s43a'] = camera('s43a', (-0.9, 1.6, 0.85), ((lo.x + hi.x) / 2, hi.y, 0.7), 50, ((lo.x + hi.x) / 2, lo.y, 0.8), 2.4)

def SHOT_PREP(k):
    wn.nodes['Background'].inputs['Strength'].default_value = 1.0
    for o in CAR: o.hide_render = k != 's43a'
    if 'tx' in globals(): tx.hide_render = k != 's43a'
    for o in EXTRA_OBJS: o.hide_render = k in ('s38', 's43a')
    if k == 's38': wa.location = (200, 200, 0)                                        # the building alone
    elif k == 's42': wa.location = (2.25, DOOR_Y, 0); wa.rotation_euler = (0, 0, math.atan2(-1.6, -(3.0)))   # stepping out, turning up the street
    elif k == 's44': wa.location = (0.55, 7.6, 0); wa.rotation_euler = (0, 0, math.atan2(0.1, -10))            # among them, walking away
    elif k == 's43a': wa.location = (200, 200, 0)
    bpy.context.view_layer.update()
r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y = 1920, 1080; r.film_transparent = False
cy = sc.cycles; cy.samples = SAMPLES; cy.use_denoising = True; cy.volume_step_rate = 1; cy.max_bounces = 8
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
sc.view_settings.exposure = float(os.environ.get('EXPO', '0.3'))
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
for k in ([] if os.environ.get('ANIM') else ONLY):
    if k not in cams: log('skip', k); continue
    SHOT_PREP(k); sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
CALM = True; HANDLE = 5          # user 2026-12-13: no abrupt zooms; 5-frame handles for 10-frame dissolves at every cut
MOVES = {
    's38':  (4.4667, dict(push=1.2, tilt=4)),                          # slow push up toward the lit hotel sign (stamp added in the edit)
    's42':  (2.3667, dict(right=0.5)),                                 # drift across the street as she steps out
    's43a': (2.0000, dict(push=0.5)),                                  # tail lights pull away in the rain
    's44':  (2.2667, dict(fwd=0.8)),                                   # follow into the crowd: she is gone
}
if os.environ.get('ANIM'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'anim_moves.py')).read())
