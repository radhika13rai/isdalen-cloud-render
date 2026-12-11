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
def import_cast(name, loc, face_to, blue=False, drop=()):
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


# ======================= ISDAL v2 — Section C stills (shots 24-30b) =======================
# Assets agreed with the user 2026-12-10 (sheet isdal-sectionC-assets.jpg): Poly Haven CC0 models/HDRIs used as-is,
# placed and scaled only; cast from chars_v2; wig = CC BY scan in scene/props.
PROPS = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'props')
if os.environ.get('SHOTS', '').startswith('sweep-'):     # quick look-around of the photographed rooms (small, fast)
    os.environ['SHOTS'] = os.environ['SHOTS'][6:]; os.environ['SWEEP'] = '1'; os.environ['PCT'] = '30'
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['s24', 's25', 's26a', 's26b', 's28a', 's28b', 's28c', 's29a', 's29b', 's30a', 's30b']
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

# ---------- world: one HDRI per shot (swapped in SHOT_PREP) ----------
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; wn = w.node_tree
env = wn.nodes.new('ShaderNodeTexEnvironment'); wtc = wn.nodes.new('ShaderNodeTexCoord'); wmp = wn.nodes.new('ShaderNodeMapping')
wn.links.new(wtc.outputs['Generated'], wmp.inputs[0]); wn.links.new(wmp.outputs[0], env.inputs[0])
hs = wn.nodes.new('ShaderNodeHueSaturation'); wn.links.new(env.outputs[0], hs.inputs['Color'])
mixw = wn.nodes.new('ShaderNodeMix'); mixw.data_type = 'RGBA'; mixw.blend_type = 'MULTIPLY'; mixw.inputs['Factor'].default_value = 1.0
wn.links.new(hs.outputs[0], mixw.inputs[6]); mixw.inputs[7].default_value = (1, 1, 1, 1); wn.links.new(mixw.outputs[2], wn.nodes['Background'].inputs['Color'])
HDRI = {'s24': 'leadenhall_market', 's25': 'leadenhall_market', 's28a': 'reading_room', 's28b': 'old_hall', 's28c': 'entrance_hall',
        's29a': 'large_corridor', 's29b': 'lythwood_room', 's30a': 'entrance_hall', 's30b': 'entrance_hall', 's26a': 'old_hall', 's26b': 'old_hall'}
# per shot: (strength, saturation, tint, rotation deg)
WORLD = {'s24': (0.9, 0.6, 0xffffff, 180), 's25': (0.5, 0.6, 0xffffff, 180), 's28a': (0.8, 0.6, 0xffffff, 270), 's28b': (0.7, 0.55, 0xffffff, 90),
         's28c': (0.75, 0.6, 0xffffff, 180), 's29a': (0.12, 0.35, 0xffb070, 180), 's29b': (0.08, 0.5, 0xffc080, 0),
         's30a': (0.8, 0.6, 0xffffff, 90), 's30b': (0.8, 0.6, 0xffffff, 90), 's26a': (0.04, 0.3, 0xffffff, 0), 's26b': (0.04, 0.3, 0xffffff, 0)}
HD_IMG = {}
def set_world(k):
    aid = HDRI[k]
    if aid not in HD_IMG: HD_IMG[aid] = bpy.data.images.load(ph_hdri(aid, '2k'))
    env.image = HD_IMG[aid]; st, sat, tint, rot = WORLD[k]
    wn.nodes['Background'].inputs['Strength'].default_value = st; hs.inputs['Saturation'].default_value = sat
    mixw.inputs[7].default_value = (*lin(tint), 1); wmp.inputs['Rotation'].default_value = (0, 0, math.radians(rot + float(os.environ.get('HROT', '0'))))

# floor that only catches shadows, so the cast stands in the photographed rooms
bpy.ops.mesh.primitive_plane_add(size=1, location=(40, 0, 0)); catcher = bpy.context.object; catcher.scale = (120, 40, 1); catcher.is_shadow_catcher = True
T_FLOOR = ph_tex('dark_wooden_planks')

# ---------- cast ----------
woman = None
TINTS['coat'] = (0x3c3029, 0.5)
if need('s28a', 's28b', 's28c', 's29a', 's30a'):
    woman, wbody = import_cast('woman', (40, 0), (40, 5), False)
    arms_down(woman, 'l', 0.1, 0.12, 0.3); arms_down(woman, 'r', 0.05, 0.13, 0.25)
    W_OBJS = [o for o in bpy.data.objects if o.parent == woman or o.find_armature() == woman]
    PONY = [o for o in W_OBJS if 'ponytail' in o.name.lower()]
def put(arm, loc, face_to):
    arm.location = (loc[0], loc[1], -0.01); arm.rotation_euler = (0, 0, math.atan2(face_to[0] - loc[0], -(face_to[1] - loc[1]))); bpy.context.view_layer.update()

# wig for look A (same ready-made CC BY wig as shot 9), fitted to her crown: placed and scaled only
WIG = []
if woman is not None and need('s28a'):
    WIG = glb('wig_light_brown.glb', hide=False)
def fit_wig():
    dg = bpy.context.evaluated_depsgraph_get(); ev = wbody.evaluated_get(dg); me = ev.to_mesh(); Mw = wbody.matrix_world
    hb = woman.matrix_world @ woman.pose.bones['head'].head
    hv = [Mw @ v.co for v in me.vertices if (Mw @ v.co - hb).length < 0.3 and (Mw @ v.co).z > hb.z]
    ev.to_mesh_clear()
    htop = max(v.z for v in hv); crown = [v for v in hv if v.z > htop - 0.07]
    hax = Vector((sum(v.x for v in crown) / len(crown), sum(v.y for v in crown) / len(crown), 0))
    crownR = max((Vector((v.x, v.y, 0)) - hax).length for v in crown)
    fwd = woman.matrix_world.to_3x3() @ Vector((0, -1, 0)); fdir = Vector((fwd.x, fwd.y, 0)).normalized()
    for o in WIG: o.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()
    wv = [o.matrix_world @ v.co for o in WIG for v in o.data.vertices]
    wlo = Vector([min(v[i] for v in wv) for i in range(3)]); whi = Vector([max(v[i] for v in wv) for i in range(3)])
    wax = Vector(((wlo.x + whi.x) / 2, (wlo.y + whi.y) / 2, 0)); low = [v for v in wv if v.z < wlo.z + 0.15 * (whi.z - wlo.z)] or wv
    bdir = Vector((sum(v.x for v in low) / len(low), sum(v.y for v in low) / len(low), 0)) - wax
    wfront = (-bdir).normalized() if bdir.length > 1e-6 else Vector((0, -1, 0))
    ang = math.atan2(wfront.x * fdir.y - wfront.y * fdir.x, wfront.dot(fdir)) + math.radians(float(os.environ.get('WIGROT', '0')))
    wigR = max((Vector((v.x, v.y, 0)) - wax).length for v in wv if v.z > whi.z - 0.25 * (whi.z - wlo.z))
    sW = 1.12 * crownR / wigR
    M = Matrix.Translation(Vector((hax.x, hax.y, htop + 0.006))) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Scale(sW, 4) @ Matrix.Translation(-Vector((wax.x, wax.y, whi.z)))
    for o in WIG: o.matrix_world = M
    bpy.context.view_layer.update(); log('wig on her', round(math.degrees(ang), 1), round(sW, 4))
def look(k):
    show_wig = k == 's28a'
    for o in WIG: o.hide_render = not show_wig
    for o in PONY: o.hide_render = show_wig
    if show_wig: fit_wig()

# =================== 24 / 25: station — detective, the suitcases on a long table ===================
if need('s24', 's25'):
    TX = 0.0
    tab, tlo, thi = place(ph_model('WoodenTable_01'), (TX, 0, 0), 0, size=0.78, axis=2)
    TOP = thi.z
    cases = ph_model('vintage_suitcase')
    log('suitcase parts', [(m.name, tuple(round(d, 2) for d in m.dimensions)) for m in cases])
    var = {}
    for m in cases: var.setdefault((re.search(r'suitcase_(\d+)', m.name) or re.search('()', '')).group(1), []).append(m)
    vk = sorted(var); log('suitcase variants', {k: len(v) for k, v in var.items()})
    c1, c1lo, c1hi = place(var[vk[0]], (TX - 0.35, 0.05, TOP), math.radians(4), size=0.62)
    if len(vk) > 1: place(var[vk[1]], (TX + 0.55, 0.12, TOP), math.radians(-7), size=0.55)
    # the contents laid out beside the cases (evidence order, as the police photographed them)
    spec, _, _ = place(ph_model('round_spectacles'), (TX + 0.05, -0.17, TOP), math.radians(20), size=0.14)
    cig = ph_model('cigarette_case')
    log('cigarette parts', [(m.name, tuple(round(d, 3) for d in m.dimensions)) for m in cig])
    place(cig[:1], (TX + 0.3, -0.2, TOP), math.radians(-15), size=0.1)
    if len(cig) > 1: place(cig[1:2], (TX + 0.42, -0.16, TOP), math.radians(8), size=0.1)
    wg = glb('wig_light_brown.glb'); place(wg, (TX - 0.05, 0.2, TOP), math.radians(30), size=0.22, axis=2)
    if need('s24'):
        det, _ = import_cast('detective', (TX - 0.2, 0.62), (TX - 0.3, -2), False)
        arms_down(det, 'l', 0.2, 0.1, 0.5); arms_down(det, 'r', 0.2, 0.1, 0.5)
        ca, _ = import_cast('cop_b', (TX - 1.3, 2.3), (TX, 0), False); arms_down(ca, 'l'); arms_down(ca, 'r')
        cb, _ = import_cast('cop_a', (TX + 1.4, 2.9), (TX, 0), False); arms_down(cb, 'l'); arms_down(cb, 'r')
        cams['s24'] = camera('s24', (TX + 1.9, -2.9, 1.45), (TX - 0.1, 0.35, 1.12), 40, (TX - 0.3, 0.05, TOP + 0.15), 1.6)
    cams['s25'] = camera('s25', (TX + 0.05, -0.3, TOP + 1.0), (TX + 0.05, 0.0, TOP), 32, (TX, 0, TOP + 0.05), 5.6)
    lamp('k24', (TX - 1.0, -1.2, 2.6), (TX, 0, TOP), 120, 1.2, (1.0, 0.9, 0.75))

# =================== 26a / 26b: police records room — card-index cabinet, registration cards ===================
REG = [('HOTEL HORDAHEIMEN', 'BERGEN', 'Fenella Lorch', 'Antiquitätenhändlerin'), ('HOTEL VIKING', 'OSLO', 'Genevieve Lancier', 'Représentante'),
       ('HOTEL NEPTUN', 'BERGEN', 'Claudia Tielt', 'Antiquaire'), ('HOTEL ROSENKRANTZ', 'BERGEN', 'Vera Jarle', 'Antiquaire'),
       ('HOTEL BRISTOL', 'STAVANGER', 'Alexia Zarna-Merchez', 'Kauffrau'), ('HOTEL KNA', 'STAVANGER', 'Claudia Nielsen', 'Fotografin'),
       ('HOTEL SKANDINAVIA', 'OSLO', 'Vera Schlosseneck', 'Antiquaire'), ('HOTEL ENGLAND', 'BERGEN', 'Elizabeth Leenhouwfr', 'Antiquaire')]
CARD = paper('regcard', 0xe4dcc6, 0.35)
def regcard(cx, cy_, cz, rot, i, tilt=0.0):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(cx, cy_, cz)); c = bpy.context.object; c.scale = (0.148, 0.105, 1); c.rotation_euler = (tilt, 0, rot)
    bpy.ops.object.transform_apply(scale=True); so = c.modifiers.new('th', 'SOLIDIFY'); so.thickness = 0.0004; c.data.materials.append(CARD)
    h, city, nm, job = REG[i % len(REG)]; R = Matrix.Rotation(rot, 3, 'Z') @ Matrix.Rotation(tilt, 3, 'X')
    for j, (s, dy, sz, f, m) in enumerate([(h, 0.035, 0.0085, FONT_T, INK), (city, 0.022, 0.006, FONT_T, INK), ('Navn / Name:  ' + nm, 0.0, 0.0068, FONT_T, INK),
                                           ('Yrke / Profession:  ' + job, -0.015, 0.0058, FONT_T, INK), ('Betalt kontant', -0.034, 0.0058, FONT_T, RED)]):
        p = Vector((cx, cy_, cz)) + R @ Vector((-0.064, dy, 0.0006)); t = text(s, p, sz, f, m, rot, tilt)
    return c
if need('s26a', 's26b'):
    DX = -20.0
    bpy.ops.mesh.primitive_plane_add(size=1, location=(DX, 1.0, 0)); fl = bpy.context.object; fl.scale = (8, 8, 1); fl.data.materials.append(pbr('floor', T_FLOOR, 4, lin(0x6a5a4a), rough_mul=0.9))
    cab_src = ph_model('vintage_wooden_drawer_01'); log('cabinet parts', [(m.name, tuple(round(d, 2) for d in m.dimensions)) for m in cab_src])
    cab, clo, chi = place(cab_src, (DX, 0, 0), 0, size=1.1, axis=0)
    # one drawer pulled open (a separate part of the model, moved out along the front)
    drawers = sorted([o for o in cab if re.search('drawer', o.name, re.I) and o.dimensions.x < 0.8 * (chi.x - clo.x)], key=lambda o: (-o.matrix_world.translation.z, o.matrix_world.translation.x))
    if drawers: drawers[0].location.y -= 0.22; log('opened', drawers[0].name)
    CT = chi.z
    for i in range(6): regcard(DX - 0.25 + i * 0.012, -0.05 + i * 0.03, CT + 0.0006 + i * 0.0008, math.radians(-12 + 7 * i), i)
    cams['s26a'] = camera('s26a', (DX + 0.55, -1.15, 1.25), (DX - 0.05, -0.1, 0.75), 45, (DX - 0.1, -0.2, 0.85), 2.8)
    cams['s26b'] = camera('s26b', (DX - 0.05, -0.42, CT + 0.42), (DX - 0.2, 0.02, CT), 50, (DX - 0.2, 0.02, CT), 4.0)
    lamp('k26', (DX - 0.9, -0.8, 1.9), (DX, 0, CT), 60, 0.5, (1.0, 0.85, 0.65)); lamp('r26', (DX + 1.2, 0.8, 1.6), (DX, 0, 0.8), 15, 1.0, (0.7, 0.8, 1.0))

# =================== 29b: her hotel desk — lamp, notebook, four newspapers ===================
if need('s29b'):
    HX = -30.0
    bpy.ops.mesh.primitive_plane_add(size=1, location=(HX, 0, 0)); fl = bpy.context.object; fl.scale = (8, 8, 1); fl.data.materials.append(pbr('floor2', T_FLOOR, 4, lin(0x5a4a3a), rough_mul=0.9))
    dk, dlo, dhi = place(ph_model('ClassicConsole_01'), (HX, 0, 0), 0, size=1.3, axis=0); DT = dhi.z
    lp, llo, lhi = place(ph_model('desk_lamp_arm_01'), (HX - 0.45, 0.12, DT), math.radians(35), size=0.55, axis=2)
    place(ph_model('binder_notebook')[:1], (HX + 0.25, -0.02, DT), math.radians(-10), size=0.22)
    NP = flat('newsprint', lin(0xd9d4c7), 0.9)
    BODY = [['Le gouvernement annonce de nouvelles', 'mesures pour les exportations vers', "l'Europe du Nord. Les négociations"],
            ['Die Bundesregierung berät über den', 'neuen Haushalt. In Bonn erwartet man', 'eine längere Debatte im Bundestag'],
            ['The Prime Minister will meet NATO', 'ministers in Brussels next week to', 'discuss the northern flank'],
            ['Het kabinet bespreekt vandaag de', 'nieuwe begroting. In Den Haag wordt', 'een lang debat verwacht']]
    for i, (mast, cx, cy_, rot) in enumerate([('Le Monde', -0.2, -0.05, 6), ('Frankfurter Allgemeine', 0.02, 0.06, -9), ('The Times', 0.12, -0.12, 14), ('De Telegraaf', -0.05, 0.16, -3)]):
        z = DT + 0.0008 * (i + 1)
        bpy.ops.mesh.primitive_plane_add(size=1, location=(HX + cx, cy_, z)); p = bpy.context.object; p.scale = (0.29, 0.2, 1); p.rotation_euler = (0, 0, math.radians(rot)); p.data.materials.append(NP)
        R = Matrix.Rotation(math.radians(rot), 3, 'Z'); text(mast, Vector((HX + cx, cy_, z + 0.0005)) + R @ Vector((-0.13, 0.07, 0)), 0.026, FONT_S, INK, math.radians(rot))
        body = BODY[i]
        for ln in range(7):
            text(body[ln % len(body)], Vector((HX + cx, cy_, z + 0.0005)) + R @ Vector((-0.13, 0.035 - ln * 0.014, 0)), 0.0062, FONT_S, INK, math.radians(rot))
    # the lamp's own bulb: a small warm light inside the shade
    lamp('bulb', (llo.x + 0.6 * (lhi.x - llo.x), llo.y + 0.5 * (lhi.y - llo.y), lhi.z - 0.16), (HX, 0, DT), 12, 0.03, (1.0, 0.72, 0.42), 'POINT')
    cams['s29b'] = camera('s29b', (HX + 1.0, -1.25, DT + 0.7), (HX - 0.15, 0.05, DT + 0.18), 40, (HX - 0.05, 0, DT), 2.8)

# =================== 30a / 30b: hotel reception — clerk (blue) behind the counter ===================
if need('s30a', 's30b'):
    RX = 30.0
    ct, rlo, rhi = place(ph_model('ClassicConsole_01'), (RX, 0, 0), math.pi, size=1.6, axis=0); RT = rhi.z
    place(ph_model('CashRegister_01'), (RX - 0.45, 0.05, RT), math.pi + math.radians(15), size=0.42, axis=0)
    place(ph_model('mantel_clock_01'), (RX + 0.55, 0.12, RT), math.pi, size=0.32, axis=0)
    place(ph_model('book_encyclopedia_set_01'), (RX + 0.15, 0.2, RT), math.pi, size=0.35, axis=0)
    clerk, _ = import_cast('cop_a', (RX + 0.05, 0.55), (RX, -2), False, drop=('trench', 'cap'))    # jacket and tie only: a hotel clerk; real skin (user 2026-12-10: blue looked odd up close)
    arms_down(clerk, 'l', 0.25, 0.1, 0.6); arms_down(clerk, 'r', 0.25, 0.1, 0.6)
    hc = clerk.matrix_world @ clerk.pose.bones['head'].head
    cams['s30a'] = camera('s30a', (RX - 0.55, -2.1, 1.55), (RX, 0.4, hc.z - 0.05), 55, (hc.x, hc.y, hc.z), 2.2)
    cams['s30b'] = camera('s30b', (RX + 1.15, 1.9, 1.6), (RX - 0.45, -1.8, 1.05), 35, (RX, -0.35, RT), 2.8)

# =================== 28 (three lobbies) / 29a (corridor) / 30a: her ===================
if woman is not None:
    LOB = {'s28a': ((50, 0), (50.6, 3.0)), 's28b': ((60, 0), (59.2, 3.0)), 's28c': ((70, 0), (70.3, 4.0)), 's29a': ((80, 2.4), (80.1, 12)), 's30a': ((30.1, -0.85), (30.05, 0.6))}
    if need('s28a'):
        place(ph_model('ArmChair_01'), (49.1, -0.6, 0), math.radians(60), size=0.95, axis=2)
        cams['s28a'] = camera('s28a', (48.6, -2.4, 1.45), (50.2, 0.6, 1.3), 50, (50, 0, 1.4), 2.0)
    if need('s28b'):
        place(ph_model('Sofa_01'), (61.0, -0.9, 0), math.radians(-25), size=1.9, axis=0)
        cams['s28b'] = camera('s28b', (61.8, -2.6, 1.3), (59.9, 0.5, 1.35), 50, (60, 0, 1.45), 2.0)
        ch, _, _ = place(ph_model('Chandelier_01'), (60.4, 0.8, 2.3), 0, size=0.7, axis=2)
    if need('s28c'):
        cams['s28c'] = camera('s28c', (69.6, -2.3, 1.6), (70.2, 0.8, 1.45), 60, (70, 0, 1.5), 2.0)
    if need('s29a'):
        lamp('wall1', (79.2, 3.0, 2.2), (80, 2.4, 1.0), 75, 0.15, (1.0, 0.62, 0.32), 'POINT'); lamp('wall2', (80.8, 8.5, 2.2), (80, 8, 1.0), 35, 0.15, (1.0, 0.62, 0.32), 'POINT')
        cams['s29a'] = camera('s29a', (80.35, -0.9, 1.45), (80.0, 5.0, 1.2), 40, (80, 2.4, 1.2), 2.4)

def SHOT_PREP(k):
    set_world(k)
    catcher.hide_render = k in ('s26a', 's26b', 's29b')
    if woman is not None:
        if k in LOB:
            at, ft = LOB[k]; put(woman, at, ft)
        else: put(woman, (200, 200), (200, 210))
        if k == 's30b': put(woman, (200, 200), (200, 210))   # she has already gone
        look(k)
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


sc.view_settings.exposure = float(os.environ.get('EXPO', '0.2'))
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
for k in ([] if os.environ.get('ANIM') else ONLY):
    if k not in cams: log('skip (not built)', k); continue
    SHOT_PREP(k)
    sc.camera = cams[k]
    if os.environ.get('SWEEP'):
        base = WORLD[k][3]
        for rot in (0, 90, 180, 270):
            WORLD[k] = (*WORLD[k][:3], rot); set_world(k); r.filepath = f'{OUT}/{k}_r{rot}.png'; bpy.ops.render.render(write_still=True)
        WORLD[k] = (*WORLD[k][:3], base); continue
    r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)

# camera plan C (moves sized to be felt, never handheld; every sentence ends on a cut) - shots 24-30b
MOVES = {
    's24':  (4.6, dict(push=1.3)),                                  # dolly in on the detective and the two suitcases
    's25':  (8.7, dict(right0=-0.35, right=0.7, ffollow=True)),      # slow top-down track across the contents
    's26a': (2.1, dict(push=0.45)),                                  # push into the open drawer
    's26b': (7.4, dict(right0=0.05, right=-0.12, push=0.1, ffollow=True)),        # drift along the registration cards
    's28a': (2.9, dict(orbit=8, push=0.15)),                         # three lobbies, three looks: each a short move
    's28b': (2.9, dict(right=0.4)),
    's28c': (2.8, dict(push=0.45)),
    's29a': (5.4, dict(fwd=1.4)),                                    # follow her down the night corridor
    's29b': (3.9, dict(right=0.3, ffollow=True)),                    # slide along the desk: four languages
    's30a': (2.8, dict(push=0.35)),                                  # the clerk looks up
    's30b': (3.7, dict(orbit=-6, push=0.1)),                         # reverse: she has already gone
}
if os.environ.get('ANIM'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'anim_moves.py')).read())
