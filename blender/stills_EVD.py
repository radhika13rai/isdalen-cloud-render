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


# ======================= ISDAL v2 — evidence tabletop stills (shots 6, 8, 9, 10) =======================
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
def lin(h): return tuple(((h >> s & 255) / 255) ** 2.2 for s in (16, 8, 0))
def tex_node(nt, path, cs='sRGB', mapping=None):
    n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(path); n.image.colorspace_settings.name = cs
    if mapping: nt.links.new(mapping.outputs[0], n.inputs[0])
    return n
def pbr(name, t, scale=1.0, tint=None, rough_mul=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale,) * 3; nt.links.new(tc.outputs['UV'], mp.inputs[0])
    d = tex_node(nt, t['diff'], 'sRGB', mp)
    if tint:
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1
        nt.links.new(d.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    else: nt.links.new(d.outputs[0], b.inputs['Base Color'])
    if 'rough' in t:
        r_ = tex_node(nt, t['rough'], 'Non-Color', mp); mm = nt.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = rough_mul
        nt.links.new(r_.outputs[0], mm.inputs[0]); nt.links.new(mm.outputs[0], b.inputs['Roughness'])
    if 'nor' in t:
        n = tex_node(nt, t['nor'], 'Non-Color', mp); nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(n.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])
    return m
def flat(name, rgb, rough=0.8, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    for k, v in kw.items(): b.inputs[k].default_value = v
    return m
def paper(name, base=0xd9cfb4, age=0.55):
    """aged paper: fibre noise + foxing blotches + darker edges"""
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
    bm_ = nt.nodes.new('ShaderNodeBump'); bm_.inputs['Strength'].default_value = 0.08; nt.links.new(n1.outputs[0], bm_.inputs['Height']); nt.links.new(bm_.outputs[0], b.inputs['Normal'])
    return m
FONT_T = bpy.data.fonts.load(get('https://github.com/google/fonts/raw/main/apache/specialelite/SpecialElite-Regular.ttf', f'{CACHE}/fonts/SpecialElite.ttf'))
FONT_H = bpy.data.fonts.load(get('https://github.com/google/fonts/raw/main/ofl/caveat/Caveat%5Bwght%5D.ttf', f'{CACHE}/fonts/Caveat.ttf'))
INK = flat('ink', lin(0x1c1a1e), 0.6); BLUE_INK = flat('blue_ink', lin(0x1d2a5a), 0.5); RED = flat('red', lin(0x8a1c18), 0.5)
def text(body, loc, size, font, m, rot=0.0, parent=None, align='LEFT'):
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = body; cu.font = font; cu.size = size; cu.align_x = align; cu.extrude = 0.00002
    o = bpy.data.objects.new('t', cu); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (0, 0, rot); o.data.materials.append(m)
    if parent: o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o
def card(loc, w, h, rot, m, z=0.0, curl=0.0):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(loc[0], loc[1], z)); o = bpy.context.object; o.scale = (w, h, 1); o.rotation_euler = (0, 0, rot)
    bpy.ops.object.transform_apply(scale=True)
    s = o.modifiers.new('sub', 'SUBSURF'); s.subdivision_type = 'SIMPLE'; s.levels = s.render_levels = 4
    if curl:
        d = o.modifiers.new('curl', 'SIMPLE_DEFORM'); d.deform_method = 'BEND'; d.angle = curl; d.deform_axis = 'Y'
    so = o.modifiers.new('th', 'SOLIDIFY'); so.thickness = 0.0003; o.data.materials.append(m); return o
def camera(name, loc, look, lens, focus_loc, fstop):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd); sc.collection.objects.link(co); co.location = loc
    co.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.focus_distance = (Vector(focus_loc) - Vector(loc)).length; return co
def lamp(name, loc, look, energy, size, col):
    L = bpy.data.lights.new(name, 'AREA'); L.energy = energy; L.size = size; L.color = col
    o = bpy.data.objects.new(name, L); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o

log('assets')
T_DESK = ph_tex('dark_wooden_planks'); T_WOOL = ph_tex('poly_wool_herringbone'); T_FELT = ph_tex('knitted_fleece')
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.012, 0.013, 0.016, 1)
# police evidence desk: dark planks with a grey felt blotter
bpy.ops.mesh.primitive_plane_add(size=1, location=(3, 0, 0)); desk = bpy.context.object; desk.scale = (12, 3, 1); bpy.ops.object.transform_apply(scale=True)
desk.data.materials.append(pbr('desk', T_DESK, 2.5, lin(0x8a7a6a), 0.8))
cams = {}; random.seed(70)

# ---- 6: coat collar opened flat on the desk, inside up: the label is gone, a cleaner rectangle and snipped stitches remain ----
WOOL = pbr('coat_wool', T_WOOL, 4, lin(0x8a6a4e), 1.0); LINING = pbr('lining', T_WOOL, 4, lin(0x9a7a5c), 1.0)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.004)); col_ = bpy.context.object; col_.scale = (0.42, 0.13, 1); bpy.ops.object.transform_apply(scale=True)
sb = col_.modifiers.new('s', 'SUBSURF'); sb.subdivision_type = 'SIMPLE'; sb.levels = sb.render_levels = 5
ct = bpy.data.textures.new('fold', 'CLOUDS'); ct.noise_scale = 0.08; cd_ = col_.modifiers.new('d', 'DISPLACE'); cd_.texture = ct; cd_.strength = 0.006
th = col_.modifiers.new('t', 'SOLIDIFY'); th.thickness = 0.006; th.offset = 1; col_.data.materials.append(LINING); col_.data.materials.append(WOOL); th.material_offset = 1
# turned-over outer wool edge along the far side
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.007, depth=0.42, location=(0, 0.068, 0.009)); rl = bpy.context.object; rl.rotation_euler = (0, math.radians(90), 0); rl.data.materials.append(WOOL)
GH = pbr('unfaded', T_WOOL, 0.67, lin(0x8f6a4a), 1.0)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0.01, 0.0106)); band = bpy.context.object; band.scale = (0.07, 0.03, 1); band.data.materials.append(GH)
STUB = flat('label_stub', lin(0xb8ab90), 0.8); THR = flat('thread', lin(0x2a2420), 0.6)
for sx in (-1, 1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(sx * 0.0343, 0.01, 0.0118)); st = bpy.context.object; st.scale = (0.0064, 0.029, 0.0004); st.data.materials.append(STUB)
    # woven-label fragment: only the edge of the first / last letters survive in the stitched strip, unreadable
    bpy.ops.mesh.primitive_cube_add(size=1, location=(sx * 0.0343, 0.01, 0.012)); clip = bpy.context.object; clip.scale = (0.0062, 0.028, 0.01); clip.hide_render = True; clip.hide_viewport = True
    for ln_, yy, sz in (('MAISON  ·  PARIS', 0.015, 0.0105), ('100 % LAINE  VIERGE', 0.002, 0.0068)):
        to = text(ln_, (0.0, yy, 0.01202), sz, FONT_T, flat(f'weave_ink{sx}', lin(0x6a2a24), 0.7), 0.0, align='CENTER')
        to.data.extrude = 0.00008; bpy.context.view_layer.objects.active = to; bpy.ops.object.select_all(action='DESELECT'); to.select_set(True); bpy.ops.object.convert(target='MESH')
        bo = to.modifiers.new('clip', 'BOOLEAN'); bo.operation = 'INTERSECT'; bo.solver = 'EXACT'; bo.object = clip
    for i in range(10):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.0003, depth=random.uniform(0.0015, 0.003), location=(sx * (0.0355 + random.uniform(-0.0025, 0.0025)), -0.004 + i * 0.003, 0.0125))
        t_ = bpy.context.object; t_.rotation_euler = (random.uniform(-0.7, 0.7), math.radians(random.uniform(30, 80)) * sx, 0); t_.data.materials.append(THR)
# police evidence tag beside the collar
TG6 = paper('tag6', 0xe0d5b4, 0.3); card((0.04, -0.03), 0.05, 0.026, math.radians(14), TG6, 0.0108)
text('BEVIS NR. 6', (0.0185, -0.028, 0.0113), 0.0052, FONT_T, INK, math.radians(14))
text('kåpe - merkelapp fjernet', (0.019, -0.037, 0.0113), 0.0046, FONT_H, BLUE_INK, math.radians(14))
bpy.ops.mesh.primitive_torus_add(major_radius=0.0018, minor_radius=0.0004, location=(0.0625, -0.0245, 0.0112)); bpy.context.object.data.materials.append(flat('eyelet', lin(0x9a8a60), 0.3, **{'Metallic': 1.0}))
cams['s06'] = camera('s06', (0.07, -0.15, 0.13), (0.0, 0.012, 0.008), 70, (0.0, 0.01, 0.012), 6.3)
lamp('k6', (-0.35, -0.3, 0.45), (0, 0, 0.01), 30, 0.25, (1.0, 0.86, 0.68)); lamp('f6', (0.4, -0.2, 0.2), (0, 0, 0.01), 6, 0.4, (0.75, 0.82, 1.0))

# ---- 8: hotel registration cards, nine names (fast run of cuts; one still per card in the film) ----
ALIASES = [('Genevieve Lancier', 'Hotel Bristol, Oslo'), ('Claudia Tielt', 'Hotel Neptun, Bergen'), ('Vera Schlosseneck', 'Hotel Rosenkrantz, Bergen'),
           ('Claudia Nielsen', 'Hotel Hordaheimen, Bergen'), ('Alexia Zarna-Merchez', 'Hotel Viking, Oslo'), ('Elisabeth Leenhouwfr', 'Hotel Bristol, Bergen'),
           ('Finella Lorck', 'Hotel Scandinavie, Trondheim'), ('Alexia Zerner-Merches', 'Hotel Hordaheimen, Bergen'), ('Jenevive Lancier', 'Hotel Rosenkrantz, Bergen')]
CX = 2.0
for i, (nm, ht) in enumerate(ALIASES[:6]):
    a = math.radians(-14 + i * 6); x, y = CX - 0.09 + i * 0.035, -0.02 + i * 0.012
    c = card((x, y), 0.148, 0.105, a, paper(f'card{i}', 0xe2d8bf, 0.4 + 0.08 * i), 0.0006 + i * 0.0005)
    ox = lambda dx, dy: (x + math.cos(a) * dx - math.sin(a) * dy, y + math.sin(a) * dx + math.cos(a) * dy, 0.0009 + i * 0.0005)
    text(ht.upper(), ox(-0.066, 0.036), 0.0072, FONT_T, INK, a)
    text('Navn / Name:', ox(-0.066, 0.012), 0.0058, FONT_T, INK, a); text(nm, ox(-0.02, 0.012), 0.0078, FONT_T, BLUE_INK if i % 2 else INK, a)
    text('Nasjonalitet:', ox(-0.066, -0.006), 0.0058, FONT_T, INK, a); text(random.choice(['Belgisk', 'Fransk', 'Sør-Afrikansk', 'Tysk']), ox(-0.012, -0.006), 0.0072, FONT_T, INK, a)
    text('Ankomst:  ' + f'{random.randint(1,28)}.{random.randint(3,11)}.70', ox(-0.066, -0.024), 0.0058, FONT_T, INK, a)
    text('Rom ' + str(random.randint(201, 512)), ox(0.03, -0.036), 0.0062, FONT_T, RED if i == 5 else INK, a)
top = ox(0, 0)
cams['s08'] = camera('s08', (top[0] + 0.05, top[1] - 0.22, 0.2), (top[0] - 0.005, top[1] + 0.005, 0.0), 75, (top[0] - 0.02, top[1] + 0.012, 0.003), 2.8)
lamp('k8', (CX - 0.4, -0.35, 0.55), (CX, 0, 0), 40, 0.3, (1.0, 0.86, 0.68)); lamp('f8', (CX + 0.5, 0.2, 0.3), (CX, 0, 0), 6, 0.5, (0.75, 0.82, 1.0))

# ---- 9: dark wig on a foam head + fanned European banknotes ----
WX = 4.0
# wig on a wig form: two ready-made CC BY assets used as they are (scene/props/CREDITS.txt) - only placed and scaled:
# "Papier-mache Dummy-Head (for Hat-Making)" (TowerDweller.com 3D scan) and "Light brown hair wig" (pitchayut.kho)
PROPS = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'props')
def _imp(fn, only=None):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(PROPS, fn))
    objs = [o for o in bpy.data.objects if o not in before]; bpy.context.view_layer.update()
    if only:                                   # take one item out of a multi-asset pack
        for o in [o for o in objs if o.type == 'MESH' and not o.name.lower().startswith(only)]: bpy.data.objects.remove(o)
        objs = [o for o in bpy.data.objects if o not in before]
    ms = [o for o in objs if o.type == 'MESH']; pts = [o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]
    lo = Vector([min(p_[k] for p_ in pts) for k in range(3)]); hi = Vector([max(p_[k] for p_ in pts) for k in range(3)])
    roots = [o for o in objs if o.parent is None]; return objs, ms, roots, lo, hi
def _move(roots, M):
    for o in roots: o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()
hobjs, hms, hroots, lo, hi = _imp('wig_head_papiermache.glb')
sH = 0.30 / (hi.z - lo.z)                                     # real wig forms are ~30 cm tall
_move(hroots, Matrix.Translation(Vector((WX, 0.0, 0.0))) @ Matrix.Rotation(math.radians(float(os.environ.get('HEADROT', '0'))), 4, 'Z') @ Matrix.Scale(sH, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))))
# the scan carries no texture: give it a plain papier-mache paint (matte warm grey)
for o in hms: o.data.materials.clear(); o.data.materials.append(flat('papiermache', lin(0x9c948a), 0.85))
hv = [o.matrix_world @ v.co for o in hms for v in o.data.vertices]; htop = max(v.z for v in hv)
crown = [v for v in hv if v.z > htop - 0.09]
clo = Vector([min(v[k] for v in crown) for k in range(3)]); chi = Vector([max(v[k] for v in crown) for k in range(3)])
wobjs, wms, wroots, wlo, whi = _imp('wig_light_brown.glb')      # user's choice 2026-12-10 (the pack's bob had no textures)
# orientation: the head's nose is the farthest point from its vertical axis at nose height; the wig's back is where its hair
# hangs lowest. Turn the wig so its front (opposite the long back hair) faces the nose. Size it a little wider than the skull.
hax = Vector(((clo.x + chi.x) / 2, (clo.y + chi.y) / 2, 0))
nose_band = [v for v in hv if htop - 0.17 < v.z < htop - 0.10]
nose = max(nose_band, key=lambda v: (Vector((v.x, v.y, 0)) - hax).length); fdir = (Vector((nose.x, nose.y, 0)) - hax).normalized()
wv = [o.matrix_world @ v.co for o in wms for v in o.data.vertices]
wax = Vector(((wlo.x + whi.x) / 2, (wlo.y + whi.y) / 2, 0)); zlow = wlo.z + 0.15 * (whi.z - wlo.z)
low = [v for v in wv if v.z < zlow] or wv
bdir = Vector((sum(v.x for v in low) / len(low), sum(v.y for v in low) / len(low), 0)) - wax
wfront = (-bdir).normalized() if bdir.length > 1e-6 else Vector((0, -1, 0))
ang = math.atan2(wfront.x * fdir.y - wfront.y * fdir.x, wfront.dot(fdir)) + math.radians(float(os.environ.get('WIGROT', '0')))
crownR = max((Vector((v.x, v.y, 0)) - hax).length for v in crown)
wigR = max((Vector((v.x, v.y, 0)) - wax).length for v in wv if v.z > whi.z - 0.25 * (whi.z - wlo.z))
sW = 1.12 * crownR / wigR
_move(wroots, Matrix.Translation(Vector((hax.x, hax.y, htop + 0.006))) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Scale(sW, 4) @ Matrix.Translation(-Vector((wax.x, wax.y, whi.z))))
log('wig props', 'turn', round(math.degrees(ang), 1), 'head scale', round(sH, 5), 'head bbox', tuple(round(x, 3) for x in lo), tuple(round(x, 3) for x in hi), 'wig scale', round(sW, 4), 'wig bbox', tuple(round(x, 3) for x in wlo), tuple(round(x, 3) for x in whi))
NOTES = [('100', 'DEUTSCHE MARK', 0x6a7f5c), ('50', 'FRANCS', 0x8a6a8a), ('100', 'KRONER', 0x8a7a50), ('10', 'POUNDS', 0x7a5040), ('100', 'FRANKEN', 0x5a6f80), ('500', 'LIRE', 0x7a7050)]
for i, (val, cur, colr) in enumerate(NOTES):
    a = math.radians(-35 + i * 13); x, y = WX + 0.17, -0.27
    nm2 = paper(f'note{i}', colr, 0.2)
    c = card((x + math.cos(a + 1.57) * 0.03, y + math.sin(a + 1.57) * 0.03), 0.15, 0.075, a, nm2, 0.0008 + i * 0.0006)
    ox = lambda dx, dy: (x + math.cos(a + 1.57) * 0.03 + math.cos(a) * dx - math.sin(a) * dy, y + math.sin(a + 1.57) * 0.03 + math.sin(a) * dx + math.cos(a) * dy, 0.0012 + i * 0.0006)
    text(val, ox(0.045, 0.012), 0.016, FONT_T, flat(f'nv{i}', [c * 0.35 for c in lin(colr)], 0.6), a); text(cur, ox(-0.065, -0.028), 0.006, FONT_T, flat(f'nc{i}', [c * 0.35 for c in lin(colr)], 0.6), a)
# police evidence table: manila case folder, typed evidence tag on a string, rubber stamp, magnifier, pencil
MAN = paper('manila', 0xc9a86a, 0.4); card((WX - 0.2, -0.22), 0.3, 0.23, math.radians(8), MAN, 0.0006)
text('SAK 1970 / ISDALEN', (WX - 0.32, -0.15, 0.0013), 0.014, FONT_T, INK, math.radians(8))
text('BERGEN POLITIKAMMER', (WX - 0.32, -0.18, 0.0013), 0.009, FONT_T, RED, math.radians(8))
TG = paper('tag', 0xe0d5b4, 0.3); card((WX + 0.11, -0.06), 0.07, 0.035, math.radians(-18), TG, 0.0009)
text('BEVIS NR. 9', (WX + 0.083, -0.056, 0.0016), 0.0075, FONT_T, INK, math.radians(-18)); text('parykk', (WX + 0.088, -0.068, 0.0016), 0.007, FONT_H, BLUE_INK, math.radians(-18))
bpy.ops.mesh.primitive_cylinder_add(radius=0.0006, depth=0.12, location=(WX + 0.05, -0.04, 0.003)); st_ = bpy.context.object; st_.rotation_euler = (0, math.radians(90), math.radians(-30)); st_.data.materials.append(flat('string', lin(0xcdbf9a), 0.9))
WD = flat('stamp_wood', lin(0x5a3c22), 0.5)
bpy.ops.mesh.primitive_cube_add(size=1, location=(WX - 0.3, 0.12, 0.012)); sb_ = bpy.context.object; sb_.scale = (0.07, 0.035, 0.022); sb_.data.materials.append(WD)
bpy.ops.mesh.primitive_cylinder_add(radius=0.014, depth=0.06, location=(WX - 0.3, 0.12, 0.05)); bpy.context.object.data.materials.append(WD)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.02, location=(WX - 0.3, 0.12, 0.085)); bpy.context.object.data.materials.append(WD)
bpy.ops.mesh.primitive_torus_add(major_radius=0.045, minor_radius=0.004, location=(WX + 0.33, -0.05, 0.004)); bpy.context.object.data.materials.append(flat('mag_rim', lin(0x1a1a1a), 0.3, **{'Metallic': 1.0}))
bpy.ops.mesh.primitive_cylinder_add(radius=0.044, depth=0.003, location=(WX + 0.33, -0.05, 0.004)); gls = bpy.context.object
gm = bpy.data.materials.new('mag_glass'); gm.use_nodes = True; gb = gm.node_tree.nodes['Principled BSDF']; gb.inputs['Transmission Weight'].default_value = 1; gb.inputs['Roughness'].default_value = 0.02; gls.data.materials.append(gm)
bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.1, location=(WX + 0.42, -0.02, 0.006)); hd_ = bpy.context.object; hd_.rotation_euler = (0, math.radians(90), math.radians(20)); hd_.data.materials.append(WD)
bpy.ops.mesh.primitive_cylinder_add(radius=0.0035, depth=0.17, vertices=6, location=(WX - 0.08, -0.36, 0.0035)); pc_ = bpy.context.object; pc_.rotation_euler = (0, math.radians(90), math.radians(-12)); pc_.data.materials.append(flat('pencil', lin(0xc8a020), 0.5))
cams['s09'] = camera('s09', (WX + 0.58, -0.95, 0.45), (WX + 0.06, -0.12, 0.12), 42, (WX + 0.05, -0.1, 0.18), 5.6)
lamp('k9', (WX - 0.5, -0.45, 0.7), (WX, 0, 0.15), 70, 0.35, (1.0, 0.86, 0.68)); lamp('r9', (WX + 0.2, 0.6, 0.5), (WX, 0, 0.2), 30, 0.3, (0.7, 0.8, 1.0))

# ---- 10: the coded diary: letter/number travel code, shallow focus ----
NX = 6.0; PG = paper('page', 0xe6dcc2, 0.5); CV = flat('notebook_cover', lin(0x2c3a2e), 0.6)
for sx in (-1, 1):
    card((NX + sx * 0.052, 0), 0.1, 0.15, 0, PG, 0.0036)
bpy.ops.mesh.primitive_cube_add(size=1, location=(NX, 0, 0.0015)); cv = bpy.context.object; cv.scale = (0.214, 0.156, 0.003); cv.data.materials.append(CV)
random.seed(1970); L_ = 'OPLNKMB'
lines = []
for i in range(9):
    d = random.randint(1, 28); mo = random.choice([3, 4, 6, 7, 9, 10, 11])
    lines.append(f'{random.choice(L_)}{d}-{mo} {random.choice(L_)}  {d+1}-{mo} {random.choice(L_)}{random.choice(["", " O", " P"])}')
for i, ln in enumerate(lines):
    text(ln, (NX - 0.096, 0.058 - i * 0.0145, 0.0041), 0.0105, FONT_H, BLUE_INK, random.uniform(-0.02, 0.02))
for i in range(6):
    text(random.choice(lines), (NX + 0.008, 0.058 - i * 0.0145, 0.0041), 0.0105, FONT_H, BLUE_INK, random.uniform(-0.02, 0.02))
cams['s10'] = camera('s10', (NX - 0.02, -0.16, 0.15), (NX - 0.045, 0.02, 0.004), 80, (NX - 0.05, 0.025, 0.004), 5.6)

# ---- Section F (2026-12-16): the evidence laid out together at the wig table — her suitcase, nine passports, the coded notebook ----
def put(ms, at, rotz, scale, rx=0.0):
    """place a group: turned rx about X (lay it down) then rotz, uniform scale, resting on the desk at `at`"""
    pts = [m.matrix_world @ Vector(c) for m in ms for c in m.bound_box]
    lo_ = Vector([min(q[i] for q in pts) for i in range(3)]); hi_ = Vector([max(q[i] for q in pts) for i in range(3)])
    M = Matrix.Rotation(rotz, 4, 'Z') @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Scale(scale, 4) @ Matrix.Translation(-(lo_ + hi_) / 2)
    out = []
    for m in ms:
        o = m.copy(); sc.collection.objects.link(o); o.matrix_world = M @ m.matrix_world; o.hide_render = False; o.hide_viewport = False; out.append(o)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in out for c in o.bound_box]; zmin = min(q.z for q in pts)
    for o in out: o.matrix_world = Matrix.Translation(Vector((at[0], at[1], -zmin + 0.0005))) @ o.matrix_world
    bpy.context.view_layer.update(); return out
SC_ = ph_model('vintage_suitcase')
CASE1 = [m for m in SC_ if 'suitcase_01' in m.name]; CASE2 = [m for m in SC_ if 'suitcase_02' in m.name]
put(CASE1, (WX - 0.55, -0.1), math.radians(86), 0.75)                            # one standing upright, facing the room
put(CASE2, (WX - 0.25, -0.3), math.radians(64), 0.75, rx=math.radians(-90))     # the other laid flat in front of it, over the case folder
# open notebook with the travel code (same hand as shot 10)
FX_, FY_, FR_ = WX + 0.42, 0.06, math.radians(-12); Rf = Matrix.Rotation(FR_, 3, 'Z')
for sx in (-1, 1):
    c_ = Rf @ Vector((sx * 0.052, 0, 0)); card((FX_ + c_.x, FY_ + c_.y), 0.1, 0.15, FR_, PG, 0.0036)
bpy.ops.mesh.primitive_cube_add(size=1, location=(FX_, FY_, 0.0015)); cvF = bpy.context.object; cvF.scale = (0.214, 0.156, 0.003); cvF.rotation_euler = (0, 0, FR_); cvF.data.materials.append(CV)
for i, ln in enumerate(lines[:9]):
    for sx, ofs in ((-1, -0.096), (1, 0.008)):
        if sx == 1 and i > 5: continue
        q = Rf @ Vector((ofs, 0.058 - i * 0.0145, 0)); text(ln if sx < 0 else lines[(i + 3) % 9], (FX_ + q.x, FY_ + q.y, 0.0041), 0.0105, FONT_H, BLUE_INK, FR_ + random.uniform(-0.02, 0.02))
# nine passports fanned out: nine identities
PCOL = (0x5a1f24, 0x1f3a2c, 0x1d2840, 0x2a2622, 0x4a1c1c, 0x23324a, 0x3a2a1a, 0x1c2c26, 0x50242a)
GOLD_ = flat('gold_emb', lin(0xc9a050), 0.3)
for i, c_ in enumerate(PCOL):
    a_ = math.radians(-48 + i * 12); px = WX + 0.5 + math.sin(a_) * 0.09; py = -0.27 + math.cos(a_) * 0.09 - 0.09
    bpy.ops.mesh.primitive_cube_add(size=1, location=(px, py, 0.003 + i * 0.0052)); pp_ = bpy.context.object; pp_.scale = (0.088, 0.125, 0.005); pp_.rotation_euler = (0, 0, -a_)
    pp_.data.materials.append(flat(f'pcov{i}', lin(c_), 0.65))
    q = Matrix.Rotation(-a_, 3, 'Z') @ Vector((-0.028, 0.04, 0)); text('PASS', (px + q.x, py + q.y, 0.0058 + i * 0.0052), 0.013, FONT_T, GOLD_, -a_)
lamp('kF', (WX + 0.35, -0.45, 0.95), (WX + 0.2, -0.05, 0.0), 30, 0.5, (1.0, 0.9, 0.78))
cams['s60'] = camera('s60', (WX + 0.78, -0.78, 0.55), (WX + 0.38, -0.08, 0.02), 40, (WX + 0.48, -0.2, 0.02), 4.0)
cams['s61a'] = camera('s61a', (WX + 0.95, -0.6, 0.26), (WX - 0.35, 0.05, 0.22), 28, (WX - 0.1, -0.05, 0.15), 5.6)
lamp('k10', (NX - 0.35, -0.2, 0.4), (NX, 0, 0), 25, 0.2, (1.0, 0.86, 0.68)); lamp('f10', (NX + 0.4, 0.3, 0.3), (NX, 0, 0), 4, 0.5, (0.75, 0.82, 1.0))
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


sc.view_settings.exposure = 0.0
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else list(cams)
for k in ([] if os.environ.get('ANIM') else ONLY):
    sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)

# camera plan A (/root/isdal-v2/CAMERA_PLAN_A.md, approved 2026-12-09)
MOVES = {
    's60':  (177 / 30, dict(push=0.12)),                # Section F: passports and the coded notebook
    's61a': (139 / 30, dict(right0=-0.05, right=0.12, ffollow=True)),   # Section F: low pass across the desk
    's06': (3.9, dict(push=0.05)),                                  # macro push along the collar to the cut label
    's08': (2.2, dict(cuts=(5, 0.03))),                             # five hard cuts, each card drifting its own way
    's09': (2.7, dict(right0=-0.17, right=0.35, ffollow=True)),    # track from the wig to the banknotes
    's10': (2.4, dict(push=0.07)),                                  # macro push down the diary page
}

if any(k_ in ('s58b', 's60', 's61a') for k_ in ONLY): CALM = True; HANDLE = 5     # Section F: calm moves + dissolve handles
if os.environ.get('ANIM'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'anim_moves.py')).read())
