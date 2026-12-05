# Isdal v2 Section B studio/desk stills: 15, 19, 20a-c — built on stills_EVD.py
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


# (helpers from stills_EVD.py)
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

# ======================= ISDAL v2 — Section B studio / desk stills (15 clay diorama, 19 fingerprint card, 20a-c garments) =======================
log('assets')
T_DESK = ph_tex('dark_wooden_planks'); T_WOOL = ph_tex('poly_wool_herringbone'); T_FELT = ph_tex('knitted_fleece')
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.012, 0.013, 0.016, 1)
bpy.ops.mesh.primitive_plane_add(size=1, location=(3, 0, 0)); desk = bpy.context.object; desk.scale = (12, 3, 1); bpy.ops.object.transform_apply(scale=True)
desk.data.materials.append(pbr('desk', T_DESK, 2.5, lin(0x8a7a6a), 0.8))
cams = {}; random.seed(71)
def disp(o, scale, strength, kind='CLOUDS', name='d'):
    t_ = bpy.data.textures.new(name, kind); t_.noise_scale = scale; d_ = o.modifiers.new(name, 'DISPLACE'); d_.texture = t_; d_.strength = strength; return d_
def subd(o, lv, simple=True):
    s_ = o.modifiers.new('s', 'SUBSURF'); s_.subdivision_type = 'SIMPLE' if simple else 'CATMULL_CLARK'; s_.levels = s_.render_levels = lv; return s_
def threads(cx, cy, z, n, spread):
    for i in range(n):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.0003, depth=random.uniform(0.0015, 0.003), location=(cx + random.uniform(-spread, spread), cy + random.uniform(-0.012, 0.012), z))
        t_ = bpy.context.object; t_.rotation_euler = (random.uniform(-0.7, 0.7), math.radians(random.uniform(30, 80)), random.uniform(0, 3)); t_.data.materials.append(THR)
def evtag(x, y, z, rot, line1, line2):
    TG = paper('tag_' + line1, 0xe0d5b4, 0.3); card((x, y), 0.05, 0.026, rot, TG, z)
    c, s = math.cos(rot), math.sin(rot)
    text(line1, (x - 0.0215 * c, y - 0.0215 * s + 0.002, z + 0.0005), 0.0052, FONT_T, INK, rot)
    text(line2, (x - 0.021 * c + 0.009 * s, y - 0.021 * s - 0.007, z + 0.0005), 0.0046, FONT_H, BLUE_INK, rot)
THR = flat('thread', lin(0x2a2420), 0.6)

# ---- 15: clay diorama of the scene (Atrium style): grey clay terrain, boulder, a schematic lying form, items glowing red ----
X15 = 6.0
CLAY = flat('clay', lin(0xb9b3a9), 0.72, **{'Subsurface Weight': 0.08}); CLAYD = flat('clay_dark', lin(0x6b6660), 0.75)
CLAYW = flat('clay_white', lin(0xe6e2da), 0.7); PLIN = flat('plinth', lin(0x1e1e22), 0.6)
REDGLOW = flat('red_glow', lin(0x8a1810), 0.5, **{'Emission Color': (1.0, 0.08, 0.04, 1), 'Emission Strength': 6.0})
bpy.ops.mesh.primitive_cube_add(size=1, location=(X15, 0, 0.02)); pl = bpy.context.object; pl.scale = (0.72, 0.52, 0.04); pl.data.materials.append(PLIN)
bv_ = pl.modifiers.new('b', 'BEVEL'); bv_.width = 0.004; bv_.segments = 3
bpy.ops.mesh.primitive_grid_add(x_subdivisions=120, y_subdivisions=90, size=1, location=(X15, 0, 0.041)); tr = bpy.context.object; tr.scale = (0.66, 0.46, 1)
bpy.ops.object.transform_apply(scale=True)
for v in tr.data.vertices:
    x, y = v.co.x, v.co.y
    edge = min(0.33 - abs(x), 0.23 - abs(y))
    h = 0.035 * (noise.fractal(Vector((x * 7, y * 7, 0.4)), 1.0, 2.0, 4) * 0.5 + 0.5) + 0.05 * max(0, -y - 0.05) * 1.5
    v.co.z = h * min(1.0, max(0.0, edge / 0.03))
tr.data.update(); sol = tr.modifiers.new('t', 'SOLIDIFY'); sol.thickness = 0.01; tr.data.materials.append(CLAY)
for p in tr.data.polygons: p.use_smooth = True
def zat(x, y):   # height of the clay terrain at local x, y (ray cast)
    hit = tr.ray_cast(Vector((x, y, 1.0)), Vector((0, 0, -1)))
    return (tr.matrix_world @ hit[1]).z if hit[0] else 0.06
bpy.context.view_layer.update()
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=0.032, location=(X15 + 0.07, -0.04, zat(0.07, -0.04) + 0.015)); bo = bpy.context.object
bo.scale = (1.0, 1.35, 0.75); disp(bo, 0.02, 0.012, 'VORONOI', 'bo'); disp(bo, 0.006, 0.003, 'CLOUDS', 'bo2'); bo.data.materials.append(flat('clay_rock', lin(0x98928a), 0.75))
# schematic lying form: three smooth dark lumps, no anatomy
for dx, dy, sx, sy, sz in ((0.0, 0.0, 0.035, 0.016, 0.009), (0.034, 0.004, 0.022, 0.013, 0.008), (-0.032, -0.002, 0.02, 0.012, 0.007)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=(X15 - 0.02 + dx, 0.03 + dy, zat(-0.02 + dx, 0.03 + dy) + sz * 0.5))
    f_ = bpy.context.object; f_.scale = (sx, sy, sz); f_.rotation_euler = (0, 0, 0.35); f_.data.materials.append(CLAYD)
# items (small, glowing red): pill bottle, lunch parcel, two bottles, the ribbon
def item(prim, loc, scale, rot=(0, 0, 0)):
    getattr(bpy.ops.mesh, prim)(location=(X15 + loc[0], loc[1], zat(loc[0], loc[1]) + loc[2])); o = bpy.context.object; o.scale = scale; o.rotation_euler = rot; o.data.materials.append(REDGLOW); return o
item('primitive_cylinder_add', (-0.06, 0.07, 0.003), (0.004, 0.004, 0.009), (math.radians(90), 0, 0.4))
item('primitive_cube_add', (0.05, 0.08, 0.004), (0.016, 0.011, 0.005), (0, 0, -0.3))
item('primitive_cylinder_add', (0.08, 0.06, 0.004), (0.005, 0.005, 0.016), (math.radians(90), 0, 1.2))
item('primitive_cylinder_add', (0.095, 0.085, 0.004), (0.005, 0.005, 0.016), (math.radians(90), 0, -0.4))
item('primitive_cube_add', (-0.075, -0.02, 0.002), (0.012, 0.0015, 0.0008), (0, 0, 0.7))
# white clay markers
for i, (mx, my) in enumerate(((-0.05, 0.0), (0.02, 0.07), (0.03, -0.03), (-0.09, 0.05), (0.11, 0.02))):
    bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.006, depth=0.008, location=(X15 + mx, my, zat(mx, my) + 0.004)); bpy.context.object.data.materials.append(CLAYW)
# small clay trees at the back edge
for i in range(9):
    tx, ty = random.uniform(-0.3, 0.3), random.uniform(-0.2, -0.12)
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.014, depth=0.05, location=(X15 + tx, ty, zat(tx, ty) + 0.025)); bpy.context.object.data.materials.append(CLAY)
cams['s15'] = camera('s15', (X15 + 0.05, 0.36, 0.72), (X15, 0.0, 0.05), 45, (X15, 0.02, 0.06), 9)
lamp('k15', (X15 - 0.5, 0.3, 0.9), (X15, 0, 0.05), 140, 0.8, (1.0, 0.95, 0.9)); lamp('r15', (X15 + 0.6, -0.5, 0.35), (X15, 0, 0.05), 15, 0.4, (0.75, 0.82, 1.0))

# ---- 19: police ten-print card, every box only a blank grey smudge; ink slab, roller, magnifier ----
X19 = 3.0
CARD = paper('tenprint', 0xe4dcc6, 0.35); card((X19, 0), 0.21, 0.13, math.radians(-6), CARD, 0.0006)
rot = math.radians(-6); c_, s_ = math.cos(rot), math.sin(rot)
def P(u, v): return (X19 + u * c_ - v * s_, u * s_ + v * c_)
text('POLITIET I BERGEN  -  FINGERAVTRYKK', (*P(-0.1, 0.05), 0.0012), 0.0075, FONT_T, INK, rot)
text('Navn: UKJENT KVINNE        Sak nr. 1970/2389', (*P(-0.1, 0.038), 0.0012), 0.0055, FONT_T, INK, rot)
LINE = flat('print_line', lin(0x2a2a30), 0.6)
labels = ['H. tommel', 'H. pekef.', 'H. langf.', 'H. ringf.', 'H. lillef.', 'V. tommel', 'V. pekef.', 'V. langf.', 'V. ringf.', 'V. lillef.']
SM = bpy.data.materials.new('smudge'); SM.use_nodes = True; sn = SM.node_tree; sb_ = sn.nodes['Principled BSDF']; sb_.inputs['Roughness'].default_value = 0.7
stc = sn.nodes.new('ShaderNodeTexCoord'); sgr = sn.nodes.new('ShaderNodeTexGradient'); sgr.gradient_type = 'SPHERICAL'; snz = sn.nodes.new('ShaderNodeTexNoise'); snz.inputs['Scale'].default_value = 3; snz.inputs['Detail'].default_value = 6
sn.links.new(stc.outputs['Object'], sgr.inputs[0]); sn.links.new(stc.outputs['Object'], snz.inputs[0])
smx = sn.nodes.new('ShaderNodeMath'); smx.operation = 'MULTIPLY'; sn.links.new(sgr.outputs[0], smx.inputs[0]); sn.links.new(snz.outputs[0], smx.inputs[1])
sramp = sn.nodes.new('ShaderNodeValToRGB'); sramp.color_ramp.elements[0].position = 0.12; sramp.color_ramp.elements[0].color = (0, 0, 0, 1); sramp.color_ramp.elements[1].position = 0.45; sramp.color_ramp.elements[1].color = (1, 1, 1, 1)
sn.links.new(smx.outputs[0], sramp.inputs[0]); stp = sn.nodes.new('ShaderNodeBsdfTransparent'); smix = sn.nodes.new('ShaderNodeMixShader')
sb_.inputs['Base Color'].default_value = (*lin(0x55524e), 1)
sn.links.new(sramp.outputs[0], smix.inputs[0]); sn.links.new(stp.outputs[0], smix.inputs[1]); sn.links.new(sb_.outputs[0], smix.inputs[2]); sn.links.new(smix.outputs[0], sn.nodes['Material Output'].inputs['Surface'])
for i in range(10):
    col, row = i % 5, i // 5; u0 = -0.1 + col * 0.04; v0 = 0.025 - row * 0.055
    for (uu, vv, ww, hh) in ((u0, v0, 0.04, 0.0006), (u0, v0 - 0.05, 0.04, 0.0006), (u0, v0 - 0.025, 0.0006, 0.05), (u0 + 0.04, v0 - 0.025, 0.0006, 0.05)):
        cx, cy = P(uu + (ww / 2 if ww > 0.001 else 0), vv if hh < 0.001 else vv)
        bpy.ops.mesh.primitive_plane_add(size=1, location=(cx, cy, 0.0011)); ln = bpy.context.object; ln.scale = (ww, hh, 1); ln.rotation_euler = (0, 0, rot); ln.data.materials.append(LINE)
    text(labels[i], (*P(u0 + 0.002, v0 - 0.006), 0.0012), 0.0035, FONT_T, INK, rot)
    sx_, sy_ = P(u0 + 0.02 + random.uniform(-0.003, 0.003), v0 - 0.028)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(sx_, sy_, 0.00115)); sm = bpy.context.object; sm.scale = (0.016, 0.024, 1); sm.rotation_euler = (0, 0, rot + random.uniform(-0.3, 0.3)); sm.data.materials.append(SM)
GLASS = flat('slab_glass', lin(0xd8e0e0), 0.05, **{'Transmission Weight': 1.0})
bpy.ops.mesh.primitive_cube_add(size=1, location=(X19 + 0.2, 0.05, 0.004)); sl = bpy.context.object; sl.scale = (0.12, 0.08, 0.008); sl.data.materials.append(GLASS)
BINK = flat('black_ink', lin(0x0a0a0c), 0.15)
bpy.ops.mesh.primitive_plane_add(size=1, location=(X19 + 0.2, 0.05, 0.0082)); ik = bpy.context.object; ik.scale = (0.09, 0.05, 1); ik.data.materials.append(BINK)
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.012, depth=0.07, location=(X19 + 0.21, -0.06, 0.012)); rl_ = bpy.context.object; rl_.rotation_euler = (0, math.radians(90), 0.3); rl_.data.materials.append(flat('rubber', lin(0x151515), 0.4))
try:
    mg = ph_model('magnifying_glass_01')
    for o in mg: o.users_collection[0].hide_render = False
    src = mg[0].users_collection[0]; src.hide_render = False; src.hide_viewport = False
    for o in mg: o.location = (X19 - 0.17, -0.05, o.dimensions.z / 2); o.rotation_euler = (0, 0, 0.9)
except Exception as e: log('magnifier', e)
evtag(X19 + 0.09, -0.085, 0.0008, math.radians(8), 'BEVIS NR. 19', 'fingeravtrykk - ingen linjer')
cams['s19'] = camera('s19', (X19 + 0.05, -0.27, 0.2), (X19 - 0.01, 0.0, 0.0), 60, P(-0.02, -0.002) + (0.001,), 4.0)
lamp('k19', (X19 - 0.4, -0.3, 0.5), (X19, 0, 0), 30, 0.3, (1.0, 0.86, 0.68)); lamp('f19', (X19 + 0.4, 0.2, 0.3), (X19, 0, 0), 6, 0.5, (0.75, 0.82, 1.0))

def wrap(o, target, off=0.0006, cuts=5):
    sd_ = o.modifiers.new('sd', 'SUBSURF'); sd_.subdivision_type = 'SIMPLE'; sd_.levels = sd_.render_levels = cuts
    w_ = o.modifiers.new('sw', 'SHRINKWRAP'); w_.target = target; w_.wrap_method = 'PROJECT'; w_.use_project_z = True
    w_.use_negative_direction = True; w_.use_positive_direction = True; w_.offset = off
# ---- 20a: sweater, back of the neck folded open: label gone, a cleaner rectangle and snipped threads ----
X20 = 1.0
KNIT = pbr('knit', T_FELT, 6, lin(0x5c6474), 1.0)
bpy.ops.mesh.primitive_plane_add(size=1, location=(X20, 0, 0.006)); sw = bpy.context.object; sw.scale = (0.36, 0.24, 1); bpy.ops.object.transform_apply(scale=True)
subd(sw, 5); disp(sw, 0.06, 0.012, name='swf'); so_ = sw.modifiers.new('t', 'SOLIDIFY'); so_.thickness = 0.012; sw.data.materials.append(KNIT)
RIBK = pbr('rib_knit', T_FELT, 10, lin(0x525a6a), 1.0)
# crew-neck collar: an elliptical ribbed band lying on the knit, dark opening inside it
NC = (X20, 0.095); bmc = bmesh.new(); ring_in, ring_out = [], []
for i in range(64):
    t = 2 * math.pi * i / 64
    ring_in.append(bmc.verts.new((NC[0] + 0.07 * math.cos(t), NC[1] + 0.034 * math.sin(t), 0.0105)))
    ring_out.append(bmc.verts.new((NC[0] + 0.088 * math.cos(t), NC[1] + 0.05 * math.sin(t), 0.0105)))
for i in range(64):
    j = (i + 1) % 64; bmc.faces.new((ring_in[i], ring_in[j], ring_out[j], ring_out[i]))
mec = bpy.data.meshes.new('collar'); bmc.to_mesh(mec); bmc.free(); rib = bpy.data.objects.new('collar', mec); sc.collection.objects.link(rib)
for f_ in rib.data.polygons: f_.use_smooth = True
rib.data.uv_layers.new(); so2 = rib.modifiers.new('t', 'SOLIDIFY'); so2.thickness = 0.007; so2.offset = 1; rib.data.materials.append(RIBK)
bv = rib.modifiers.new('bv', 'BEVEL'); bv.width = 0.0025; bv.segments = 3
bpy.ops.mesh.primitive_circle_add(vertices=64, radius=1, fill_type='NGON', location=(NC[0], NC[1], 0.0102)); nh = bpy.context.object
nh.scale = (0.071, 0.035, 1); nh.data.uv_layers.new() if not nh.data.uv_layers else None
NI = pbr('neck_inside', T_FELT, 6, lin(0x1c1f26), 1.0); NI.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = 0.1; nh.data.materials.append(NI)
GHK = pbr('knit_unfaded', T_FELT, 6, lin(0x6a7488), 1.0)
GHK = pbr('knit_unfaded2', T_FELT, 6, lin(0xa8b4cc), 1.0)
bpy.ops.mesh.primitive_plane_add(size=1, location=(X20, 0.04, 0.03)); g_ = bpy.context.object; g_.scale = (0.045, 0.02, 1); g_.data.materials.append(GHK); wrap(g_, sw, 0.0008)
threads(X20 - 0.022, 0.04, 0.021, 7, 0.002); threads(X20 + 0.022, 0.04, 0.021, 7, 0.002)
evtag(X20 + 0.12, -0.07, 0.0108, math.radians(-10), 'BEVIS NR. 20', 'genser - merke fjernet')
cams['s20a'] = camera('s20a', (X20 + 0.06, -0.2, 0.22), (X20, 0.06, 0.01), 45, (X20, 0.04, 0.01), 7.1)
lamp('k20a', (X20 - 0.35, -0.3, 0.45), (X20, 0, 0.01), 55, 0.25, (1.0, 0.86, 0.68)); lamp('f20a', (X20 + 0.4, -0.2, 0.2), (X20, 0, 0.01), 5, 0.4, (0.75, 0.82, 1.0))

# ---- 20b: her ankle boot, looking into the heel: a paler patch where the maker's label was cut out ----
X20b = -0.6
try:
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{CHARS}/woman.glb'); objs = [o for o in bpy.data.objects if o not in before]
    boot = next(o for o in objs if o.type == 'MESH' and 'botas' in o.name.lower())
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(boot.evaluated_get(dg)); bt = bpy.data.objects.new('boot', me); sc.collection.objects.link(bt)
    bt.matrix_world = boot.matrix_world.copy()
    for o in objs: bpy.data.objects.remove(o)
    # keep only the left boot (x > 0 half), set it on the desk
    bm = bmesh.new(); bm.from_mesh(bt.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if (bt.matrix_world @ v.co).x < 0], context='VERTS'); bm.to_mesh(bt.data); bm.free()
    bpy.context.view_layer.update(); bb = [bt.matrix_world @ Vector(c) for c in bt.bound_box]
    mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb))); mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    bt.location += Vector((X20b - (mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z)); bt.data.materials.clear()
    LEATHER = flat('leather', lin(0x3a2418), 0.42); bt.data.materials.append(LEATHER)
    for p in bt.data.polygons: p.use_smooth = True
    bpy.context.view_layer.update(); bb = [bt.matrix_world @ Vector(c) for c in bt.bound_box]
    ymax = max(v.y for v in bb); ymin = min(v.y for v in bb); zmax = max(v.z for v in bb)
    heel_y = ymax if abs(ymax) > abs(ymin) else ymin; sgn = 1 if heel_y > 0 else -1
    top = [bt.matrix_world @ v.co for v in bt.data.vertices if (bt.matrix_world @ v.co).z > zmax - 0.02]
    cxs = sum(v.x for v in top) / len(top); cys = sum(v.y for v in top) / len(top)
    rad = sum(math.hypot(v.x - cxs, v.y - cys) for v in top) / len(top)
    PALE = flat('lining_pale', lin(0xa88a6a), 0.7)
    pz = zmax - 0.03; back = sgn
    bpy.context.view_layer.update(); mi = bt.matrix_world.inverted()
    hit, lp, ln, _ = bt.ray_cast(mi @ Vector((cxs, cys, pz)), (mi.to_3x3() @ Vector((0, back, 0))).normalized())
    wy = (bt.matrix_world @ lp).y if hit else cys + back * (rad - 0.004)
    rad = abs(wy - cys) + 0.0035; log('boot wall', hit, round(wy, 3))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(cxs, cys + back * (rad - 0.006), pz)); ps = bpy.context.object
    ps.scale = (0.024, 0.014, 1); ps.rotation_euler = (math.radians(90), 0, 0); ps.data.materials.append(PALE)
    threads(cxs - 0.012, cys + back * (rad - 0.007), pz, 5, 0.001); threads(cxs + 0.012, cys + back * (rad - 0.007), pz, 5, 0.001)
    hp = Vector((cxs, cys + back * (rad - 0.006), pz))
    cams['s20b'] = camera('s20b', (cxs + 0.4, cys - back * 0.6, zmax + 0.42), (cxs, cys, zmax * 0.55), 35, tuple(hp), 8)
    lamp('in20b', (cxs, cys - back * 0.05, zmax + 0.12), tuple(hp), 8, 0.05, (1.0, 0.9, 0.75))
    log('boot', round(zmax, 3), round(heel_y, 3))
except Exception as e:
    log('boot failed', e); cams['s20b'] = camera('s20b', (X20b, -0.3, 0.3), (X20b, 0, 0), 50, (X20b, 0, 0), 5.6)
evtag(X20b + 0.12, -0.09, 0.0008, math.radians(6), 'BEVIS NR. 21', 'sko - merke fjernet')
lamp('k20b', (X20b - 0.3, -0.35, 0.5), (X20b, 0, 0.05), 30, 0.25, (1.0, 0.86, 0.68)); lamp('f20b', (X20b + 0.4, -0.2, 0.25), (X20b, 0, 0.05), 6, 0.4, (0.75, 0.82, 1.0))

# ---- 20c: coat lining, inside breast pocket: snipped stitches where the label was ----
X20c = -2.2
LIN = pbr('lining_satin', T_WOOL, 9, lin(0x8a6650), 0.5)
bpy.ops.mesh.primitive_plane_add(size=1, location=(X20c, 0, 0.004)); lc = bpy.context.object; lc.scale = (0.34, 0.24, 1); bpy.ops.object.transform_apply(scale=True)
subd(lc, 5); disp(lc, 0.07, 0.008, name='lcf'); lc.data.materials.append(LIN)
bpy.ops.mesh.primitive_cube_add(size=1, location=(X20c, -0.03, 0.009)); wl = bpy.context.object; wl.scale = (0.12, 0.012, 0.004); wl.data.materials.append(flat('welt', lin(0x2a1e18), 0.5))
bpy.ops.mesh.primitive_plane_add(size=1, location=(X20c, 0.03, 0.03)); gc = bpy.context.object; gc.scale = (0.05, 0.022, 1); gc.data.materials.append(pbr('lining_unfaded', T_WOOL, 9, lin(0xa47a5e), 0.5)); wrap(gc, lc, 0.0006)
threads(X20c - 0.025, 0.03, 0.0108, 8, 0.002); threads(X20c + 0.025, 0.03, 0.0108, 8, 0.002)
evtag(X20c + 0.12, -0.08, 0.009, math.radians(-8), 'BEVIS NR. 22', 'kåpe - merke fjernet')
cams['s20c'] = camera('s20c', (X20c + 0.07, -0.16, 0.12), (X20c + 0.005, 0.01, 0.006), 55, (X20c, 0.02, 0.01), 5.6)
lamp('k20c', (X20c - 0.35, -0.3, 0.45), (X20c, 0, 0.01), 28, 0.25, (1.0, 0.86, 0.68)); lamp('f20c', (X20c + 0.4, -0.2, 0.2), (X20c, 0, 0.01), 5, 0.4, (0.75, 0.82, 1.0))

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
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else list(cams)
for k in ONLY:
    sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
