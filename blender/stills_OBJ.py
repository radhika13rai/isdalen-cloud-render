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
random.seed(7)
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.004, 0.005, 0.007, 1)
T_LEA = ph_tex('brown_leather')
LEATHER = pbr('leather', T_LEA, 3.0, lin(0x5a4636), 0.9); BRASS = flat('brass', lin(0xb08a40), 0.3, **{'Metallic': 1.0})
def suitcase(loc, L=0.62, W=0.42, D=0.17, rotz=0.0, lying=True):
    """closed 1960s suitcase: rounded leather box, seam band, brass corners, two locks, handle"""
    parts = []
    bpy.ops.mesh.primitive_cube_add(size=1); b = bpy.context.object; b.scale = (L, W, D); bpy.ops.object.transform_apply(scale=True)
    bv = b.modifiers.new('bv', 'BEVEL'); bv.width = 0.03; bv.segments = 6
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.cube_project(cube_size=0.5); bpy.ops.object.mode_set(mode='OBJECT')
    b.data.materials.append(LEATHER); parts.append(b)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.012)); sm = bpy.context.object; sm.scale = (L + 0.004, W + 0.004, 0.012)
    sbv = sm.modifiers.new('bv', 'BEVEL'); sbv.width = 0.03; sbv.segments = 6; sm.data.materials.append(flat('seam', lin(0x3a2a1c), 0.6)); parts.append(sm)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                bpy.ops.mesh.primitive_uv_sphere_add(radius=0.028, location=(sx * (L / 2 - 0.012), sy * (W / 2 - 0.012), sz * (D / 2 - 0.012))); c = bpy.context.object; c.scale = (1, 1, 0.8); c.data.materials.append(BRASS); parts.append(c)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(sx * L * 0.3, W / 2 + 0.004, 0.02)); lk = bpy.context.object; lk.scale = (0.045, 0.01, 0.032); lk.data.materials.append(BRASS); parts.append(lk)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.06, minor_radius=0.012, location=(0, W / 2 + 0.02, 0.0)); h = bpy.context.object; h.rotation_euler = (0, math.radians(90), math.radians(90)); h.scale = (1, 1.6, 1)
    h.data.materials.append(flat('handle', lin(0x2a1d14), 0.5)); parts.append(h)
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = b; bpy.ops.object.convert(target='MESH'); bpy.ops.object.join()
    if not lying: b.rotation_euler = (math.radians(90), 0, 0)
    b.rotation_euler.z = rotz; b.location = loc; bpy.context.view_layer.update()
    b.location.z += loc[2] - min((b.matrix_world @ Vector(c)).z for c in b.bound_box); return b
def copy_of(src, loc, size, rot):
    o = src.copy(); sc.collection.objects.link(o); s_ = size / max(src.dimensions); o.scale = (s_,) * 3
    o.rotation_euler = rot; o.location = loc; bpy.context.view_layer.update()
    o.location.z += loc[2] - min((o.matrix_world @ Vector(c)).z for c in o.bound_box); return o
cams = {}
def keyhole(x, y, z):
    """brass lock plate with a dark keyhole (round top + slot)"""
    bpy.ops.mesh.primitive_cylinder_add(radius=0.024, depth=0.006, location=(x, y, z)); p_ = bpy.context.object; p_.rotation_euler = (math.radians(90), 0, 0); p_.data.materials.append(BRASS)
    bv_ = p_.modifiers.new('bv', 'BEVEL'); bv_.width = 0.002; bv_.segments = 3
    HOLE = flat('keyhole', (0.004, 0.004, 0.004), 0.9)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0055, depth=0.004, location=(x, y - 0.002, z + 0.004)); h_ = bpy.context.object; h_.rotation_euler = (math.radians(90), 0, 0); h_.data.materials.append(HOLE)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y - 0.002, z - 0.004)); s_ = bpy.context.object; s_.scale = (0.0045, 0.004, 0.012); s_.data.materials.append(HOLE)
# ---------------- 7b: two locked suitcases in a station luggage locker ----------------
T_MET = ph_tex('green_metal_rust')
LK = pbr('locker', T_MET, 2.0, lin(0x6f7a6c), 1.0)
for i in range(3):              # a column of locker bays
    for j in range(2):
        x0, z0 = -0.75 + i * 0.75, j * 0.62
        for (sx, sy, sz, ox, oy, oz) in ((0.72, 0.62, 0.012, 0, 0, 0), (0.72, 0.62, 0.012, 0, 0, 0.6), (0.012, 0.62, 0.6, -0.36, 0, 0.3), (0.012, 0.62, 0.6, 0.36, 0, 0.3), (0.72, 0.012, 0.6, 0, 0.31, 0.3)):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x0 + ox, oy, z0 + oz)); b_ = bpy.context.object; b_.scale = (sx, sy, sz); b_.data.materials.append(LK)
        if (i, j) != (1, 0):        # closed doors with number plates
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x0, -0.315, z0 + 0.3)); d_ = bpy.context.object; d_.scale = (0.7, 0.012, 0.58); d_.data.materials.append(LK)
            text(str(140 + i + 3 * j), (x0 - 0.09, -0.34, z0 + 0.46), 0.04, FONT_T, flat(f'np{i}{j}', lin(0xd9d2bf), 0.4), 0).rotation_euler = (math.radians(90), 0, 0)
            keyhole(x0 - 0.25, -0.322, z0 + 0.3)
# the open bay: door swung out, key in the lock
bpy.ops.mesh.primitive_cube_add(size=1, location=(0.0 - 0.34, -0.66, 0.3)); dr = bpy.context.object; dr.scale = (0.012, 0.7, 0.58); dr.rotation_euler = (0, 0, math.radians(-25)); dr.data.materials.append(LK)
suitcase((0.0, 0.02, 0.012), 0.62, 0.42, 0.17, math.radians(183))
suitcase((0.02, 0.0, 0.2), 0.56, 0.38, 0.15, math.radians(174))
FL = bpy.data.lights.new('fluor', 'AREA'); FL.shape = 'RECTANGLE'; FL.size = 1.4; FL.size_y = 0.12; FL.energy = 120; FL.color = (0.86, 0.95, 1.0)
fo = bpy.data.objects.new('fluor', FL); sc.collection.objects.link(fo); fo.location = (0, -1.3, 1.9); fo.rotation_euler = (math.radians(35), 0, 0)
lamp('warm7', (1.2, -1.4, 0.6), (0, 0, 0.25), 25, 0.6, (1.0, 0.8, 0.6))
cams['s07b'] = camera('s07b', (0.75, -1.9, 0.75), (0.0, 0.0, 0.22), 40, (0.0, -0.2, 0.2), 4.0)
# ---------------- title sting: evidence floating on dark water, wireframe resolving to solid ----------------
TX = 20.0
bpy.ops.mesh.primitive_plane_add(size=1, location=(TX, 0, 0)); wat = bpy.context.object; wat.scale = (12, 12, 1); bpy.ops.object.transform_apply(scale=True)
sbw = wat.modifiers.new('s', 'SUBSURF'); sbw.subdivision_type = 'SIMPLE'; sbw.levels = sbw.render_levels = 6
wt = bpy.data.textures.new('ripple', 'CLOUDS'); wt.noise_scale = 0.35; dw = wat.modifiers.new('d', 'DISPLACE'); dw.texture = wt; dw.strength = 0.012
WM = bpy.data.materials.new('water'); WM.use_nodes = True; wb = WM.node_tree.nodes['Principled BSDF']
wb.inputs['Base Color'].default_value = (0.002, 0.003, 0.004, 1); wb.inputs['Roughness'].default_value = 0.04; wb.inputs['Specular IOR Level'].default_value = 0.8
wat.data.materials.append(WM)
WIRE = bpy.data.materials.new('wire'); WIRE.use_nodes = True; wn_ = WIRE.node_tree; wn_.nodes.remove(wn_.nodes['Principled BSDF'])
we = wn_.nodes.new('ShaderNodeEmission'); we.inputs['Color'].default_value = (0.78, 0.86, 0.95, 1); we.inputs['Strength'].default_value = 1.6
wn_.links.new(we.outputs[0], wn_.nodes['Material Output'].inputs['Surface'])
def as_wire(o):
    o.data.materials.clear(); o.data.materials.append(WIRE)
    m_ = o.modifiers.new('w', 'WIREFRAME'); m_.thickness = 0.003; m_.use_replace = True
def wire_half(o, wire): 
    if wire: as_wire(o)
s1 = suitcase((TX - 0.42, 0.25, -0.03), 0.62, 0.42, 0.17, math.radians(22)); wire_half(s1, True)
# notebook
bpy.ops.mesh.primitive_cube_add(size=1, location=(TX + 0.2, -0.05, 0.004)); nb = bpy.context.object; nb.scale = (0.15, 0.21, 0.018); nb.rotation_euler = (0, 0, math.radians(-15))
bpy.ops.object.transform_apply(scale=True); nb.data.materials.append(flat('cover', lin(0x2c3a2e), 0.6)); wire_half(nb, True)
# pill bottle
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.025, depth=0.075, location=(TX + 0.48, 0.2, 0.012)); pb_ = bpy.context.object; pb_.rotation_euler = (math.radians(90), 0, math.radians(30))
bpy.ops.object.transform_apply(rotation=True)
GL = bpy.data.materials.new('amber'); GL.use_nodes = True; gl = GL.node_tree.nodes['Principled BSDF']; gl.inputs['Base Color'].default_value = (*lin(0x7a4a14), 1)
gl.inputs['Transmission Weight'].default_value = 0.9; gl.inputs['Roughness'].default_value = 0.1; pb_.data.materials.append(GL); wire_half(pb_, False)
# teaspoon: a flattened ellipsoid bowl + thin handle
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(TX + 0.0, -0.3, 0.003)); sp = bpy.context.object; sp.scale = (0.018, 0.026, 0.004)
bpy.ops.mesh.primitive_cube_add(size=1, location=(TX + 0.0, -0.22, 0.004)); hd = bpy.context.object; hd.scale = (0.006, 0.12, 0.002)
bpy.ops.object.select_all(action='DESELECT'); sp.select_set(True); hd.select_set(True); bpy.context.view_layer.objects.active = sp; bpy.ops.object.join(); bpy.ops.object.transform_apply(scale=True)
sp.rotation_euler = (0, 0, math.radians(35)); sp.data.materials.append(flat('steel', (0.7, 0.7, 0.72), 0.2, **{'Metallic': 1.0})); wire_half(sp, False)
text('THE ISDAL WOMAN', (TX, 0.95, 0.3), 0.11, bpy.data.fonts.load(get('https://github.com/google/fonts/raw/main/ofl/oswald/Oswald%5Bwght%5D.ttf', f'{CACHE}/fonts/Oswald.ttf')), flat('title', (0.85, 0.85, 0.85), 0.5), 0, align='CENTER').rotation_euler = (math.radians(80), 0, 0)
lamp('kT', (TX - 1.2, -1.0, 1.6), (TX, 0, 0), 160, 1.2, (0.8, 0.88, 1.0)); lamp('rT', (TX + 1.0, 1.4, 0.8), (TX, 0, 0), 90, 0.8, (1.0, 0.85, 0.7))
cams['title'] = camera('title', (TX + 0.05, -1.75, 0.62), (TX, 0.3, 0.12), 40, (TX, 0.0, 0.05), 5.6)
cams['s60'] = camera('s60', (TX - 0.35, -1.45, 0.34), (TX + 0.05, 0.05, 0.04), 35, (TX + 0.05, -0.05, 0.02), 5.6)   # Section F
TITLE_TXT = [o for o in sc.objects if o.type == 'FONT' and o.data.body == 'THE ISDAL WOMAN']
for o in sc.objects:
    if o.type == 'LIGHT': o.visible_glossy = False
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
    for o in TITLE_TXT: o.hide_render = (k == 's60')
    sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)

# camera plan A (/root/isdal-v2/CAMERA_PLAN_A.md, approved 2026-12-09)
MOVES = {
    's07b': (2.8, dict(push=0.4)),                                  # continues the archive-photo push into the suitcases
    'title': (6.0, dict(orbit=30)),                                 # orbit round the floating evidence
}

if os.environ.get('ANIM'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'anim_moves.py')).read())
