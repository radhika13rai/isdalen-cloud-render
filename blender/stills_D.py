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
# ======================= ISDAL v2 — Section D stills (shots 31, 33a, 36, 37) =======================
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

# =================== 31: the hidden notebook — macro on the suitcase ===================
if need('s31'):
    SX = 0.0; floor(SX, 'fl31')
    tab, tlo, thi = place(ph_model('WoodenTable_01'), (SX, 0, 0), 0, size=0.78, axis=2); TOP = thi.z
    cases = ph_model('vintage_suitcase'); var = variants(cases, r'suitcase_(\d+)'); vk = sorted(var)
    log('suitcase parts', [(m.name, tuple(round(d, 2) for d in m.dimensions)) for m in cases])
    place(var[vk[0]], (SX, 0.12, TOP), math.radians(-6), size=0.62)
    pads = ph_model('office_notepads'); log('notepad parts', [(m.name, tuple(round(d, 3) for d in m.dimensions)) for m in pads])
    small = min(pads, key=lambda m: max(m.dimensions))
    place([small], (SX + 0.05, -0.14, TOP), math.radians(18), size=0.13)
    lamp('k31', (SX - 0.7, -0.5, TOP + 0.6), (SX, -0.1, TOP), 25, 0.25, (1.0, 0.78, 0.5))
    lamp('r31', (SX + 0.8, 0.6, TOP + 0.4), (SX, 0, TOP + 0.1), 6, 0.6, (0.7, 0.8, 1.0))
    cams['s31'] = camera('s31', (SX + 0.18, -0.55, TOP + 0.2), (SX + 0.03, -0.1, TOP + 0.03), 85, (SX + 0.05, -0.14, TOP + 0.01), 2.0)

# =================== 33a: 1970 cryptographer's desk — analyst (real skin), code sheets, radio, lamp ===================
CODE = ['O 22  O 28  P 1   P 4   P 7', 'P 10  P 18  P 25  P 28  M 2', 'M 4   M 7   M 10  M 25  M 28', 'A 1   A 5   A 9   A 12  A 15',
        'G 30  G 2   G 5   G 7   G 9', 'S 3   S 6   S 16  S 19  O 21', 'B 25  B 29  O 4   O 23  N 9']
if need('s33a'):
    CX = -20.0; floor(CX, 'fl33')
    dk, dlo, dhi = place(ph_model('metal_office_desk'), (CX, 0, 0), 0, size=1.4, axis=0); DT = dhi.z
    place(ph_model('vintage_radio_transceiver'), (CX + 0.42, 0.18, DT), math.radians(-12), size=0.42, axis=0)
    lp, llo, lhi = place(ph_model('desk_lamp_arm_01'), (CX - 0.5, 0.2, DT), math.radians(30), size=0.55, axis=2)
    place(ph_model('stationery_supplies'), (CX - 0.22, 0.22, DT), math.radians(10), size=0.3)
    for i, (dx, dy, rot) in enumerate([(-0.1, -0.08, 4), (0.08, -0.12, -7), (-0.02, 0.02, 11)]):
        sheet((CX + dx, dy, DT), 0.21, 0.297, math.radians(rot), CODE[i:] + CODE[:i], 0.0085, z=0.0006 * (i + 1))
    an, _ = import_cast('cop_b', (CX + 0.05, 0.62), (CX, -1), False, drop=('trench', 'cap'))     # analyst: shirt and tie, real skin
    arms_down(an, 'l', 0.3, 0.1, 0.7); arms_down(an, 'r', 0.3, 0.1, 0.7)
    lamp('bulb33', (llo.x + 0.6 * (lhi.x - llo.x), llo.y + 0.5 * (lhi.y - llo.y), lhi.z - 0.16), (CX, 0, DT), 14, 0.03, (1.0, 0.72, 0.42), 'POINT')
    lamp('fill33', (CX + 1.6, -1.2, 2.2), (CX, 0.3, 1.2), 18, 1.5, (0.6, 0.7, 0.9))
    cams['s33a'] = camera('s33a', (CX - 1.05, -1.35, DT + 0.65), (CX + 0.05, 0.1, DT + 0.15), 40, (CX - 0.05, -0.05, DT), 2.8)

# =================== 36: grey destroyer in fog offshore ===================
if need('s36'):
    WX = 40.0
    bpy.ops.mesh.primitive_plane_add(size=1, location=(WX, 0, 0)); sea = bpy.context.object; sea.scale = (600, 600, 1)
    sm = bpy.data.materials.new('sea'); sm.use_nodes = True; nt = sm.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(0x1d2428), 1); b.inputs['Roughness'].default_value = 0.12
    tc = nt.nodes.new('ShaderNodeTexCoord'); wv = nt.nodes.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value = 0.35; wv.inputs['Distortion'].default_value = 6
    wv.inputs['Detail'].default_value = 6; nt.links.new(tc.outputs['Object'], wv.inputs[0])
    bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = 0.25; nt.links.new(wv.outputs['Fac'], bm.inputs['Height']); nt.links.new(bm.outputs[0], b.inputs['Normal'])
    sea.data.materials.append(sm)
    ship = glb('destroyer_holland.glb', hide=False)
    lo, hi = group_bbox(ship); log('destroyer bbox', tuple(round(v, 2) for v in lo), tuple(round(v, 2) for v in hi))
    sh, slo, shi = place(ship, (WX, 260, -1.6), math.radians(12), size=113, axis=None)   # Holland class: 113 m long, waterline a little below the hull bottom
    for o in ship: o.hide_render = True
    bpy.ops.mesh.primitive_cube_add(size=1, location=(WX, 200, 30)); fog = bpy.context.object; fog.scale = (900, 700, 60)
    fm = bpy.data.materials.new('fog'); fm.use_nodes = True; fn = fm.node_tree; fn.nodes.remove(fn.nodes['Principled BSDF'])
    vs = fn.nodes.new('ShaderNodeVolumePrincipled'); vs.inputs['Density'].default_value = 0.0045; vs.inputs['Color'].default_value = (*lin(0xc6ccd0), 1)
    fn.links.new(vs.outputs[0], fn.nodes['Material Output'].inputs['Volume']); fog.data.materials.append(fm)
    cams['s36'] = camera('s36', (WX - 30, -60, 6.0), (WX, 260, 6.0), 85, (WX, 260, 6), 8.0)

# =================== 37: detective's office wall — timeline of cards and red string ===================
TL = [('19 NOV', 'Hotel Hordaheimen', 'room 407, "Fenella Lorch"'), ('20 NOV', 'stays in room', 'meals sent up'), ('21 NOV', 'seen in corridor', 'composed, careful'),
      ('22 NOV', 'stays in room', 'no visitors seen'), ('23 NOV', 'pays bill in cash', 'two suitcases'), ('23 NOV', 'taxi to station', 'left-luggage'),
      ('?', 'no trace', ''), ('29 NOV', 'found in Isdalen', 'body burned')]
if need('s37'):
    OX = -40.0; floor(OX, 'fl37')
    bpy.ops.mesh.primitive_plane_add(size=1, location=(OX, 1.2, 1.6)); wall = bpy.context.object; wall.scale = (8, 3.2, 1); wall.rotation_euler = (math.pi / 2, 0, 0)
    wall.data.materials.append(pbr('wall37', ph_tex('painted_plaster_wall'), 2, lin(0x8d8576)))
    bd, blo, bhi = place(ph_model('standing_chalkboard_01'), (OX, 1.0, 0), 0, size=1.9, axis=2)
    FZ = blo.y - 0.02                                   # just in front of the board face (board faces -Y)
    log('board bbox', tuple(round(v, 2) for v in blo), tuple(round(v, 2) for v in bhi))
    BW = bhi.x - blo.x; bz0 = blo.z + 0.45 * (bhi.z - blo.z); pins = []
    for i, (d, a, b_) in enumerate(TL):
        x = blo.x + BW * (0.1 + 0.8 * i / (len(TL) - 1)); z = bz0 + (0.16 if i % 2 else -0.06) + 0.05 * math.sin(i * 1.7)
        bpy.ops.mesh.primitive_plane_add(size=1, location=(x, FZ, z)); c = bpy.context.object; c.scale = (0.15, 0.1, 1)
        c.rotation_euler = (math.pi / 2, math.radians(random.uniform(-4, 4)), 0); c.data.materials.append(PAPER)
        for j, (s_, sz) in enumerate([(d, 0.02), (a, 0.011), (b_, 0.009)]):
            t = text(s_, (x - 0.065, FZ - 0.001, z + 0.025 - j * 0.026), sz, FONT_T, RED if j == 0 else INK, 0, math.pi / 2)
        pins.append(Vector((x, FZ - 0.004, z + 0.04)))
    cv = bpy.data.curves.new('string', 'CURVE'); cv.dimensions = '3D'; cv.bevel_depth = 0.0012; sp = cv.splines.new('POLY'); sp.points.add(len(pins) - 1)
    for i, p in enumerate(pins): sp.points[i].co = (*p, 1)
    so = bpy.data.objects.new('string', cv); sc.collection.objects.link(so); so.data.materials.append(RED)
    det, _ = import_cast('detective', (OX - 0.35, -0.55), (OX - 0.2, 1.0), False)
    arms_down(det, 'l', 0.1, 0.1, 0.3); arms_down(det, 'r', 0.1, 0.1, 0.3)
    lamp('k37', (OX + 1.2, -1.3, 2.4), (OX, 1.0, 1.2), 70, 0.6, (1.0, 0.82, 0.6)); lamp('r37', (OX - 2, -1, 2), (OX, 0, 1.5), 12, 1.5, (0.6, 0.7, 0.9))
    cams['s37'] = camera('s37', (OX - 1.4, -2.6, 1.6), (OX - 0.05, 1.0, 1.25), 45, (OX, FZ, bz0), 2.8)

def SHOT_PREP(k):
    set_world(k)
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


# camera plan D (felt moves, never handheld)
MOVES = {
    's31':  (7.8, dict(push=0.12, right0=-0.03, right=0.06, ffollow=True)),   # macro creep toward the notebook
    's33a': (3.4, dict(push=0.35)),                                           # slow push on the analyst's desk
    's36':  (3.2, dict(right=6.0)),                                           # lateral drift along the fogged ship (second half of 36)
    's37':  (4.4, dict(push=0.8)),                                            # slow push on the timeline wall
}
if os.environ.get('ANIM'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'anim_moves.py')).read())
