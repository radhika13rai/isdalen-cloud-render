# Isdal v2 Section B studio/desk stills: 15, 19, 20a-c — built on stills_EVD.py
# Isdalen Cycles test still — Blender 4.5, run headless:  blender -b -P scene.py -- OUT CHARS CACHE
import bpy, bmesh, math, random, sys, os, re, json, urllib.request
from mathutils import Vector, Matrix, Quaternion, Euler, noise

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
def ph(aid):
    cf = f'{CACHE}/ph_json/{aid}.json'
    if os.path.exists(cf): return json.load(open(cf))
    for i in range(6):
        try:
            d = json.loads(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/files/{aid}', headers=UA), timeout=60).read()); break
        except Exception as e:
            if i == 5: raise
            import time; time.sleep(10)
    os.makedirs(os.path.dirname(cf), exist_ok=True); json.dump(d, open(cf, 'w')); return d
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
CAMINFO = {}
def camera(name, loc, look, lens, focus_loc, fstop):
    CAMINFO[name] = (Vector(loc), Vector(look), lens, Vector(focus_loc))
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd); sc.collection.objects.link(co); co.location = loc
    co.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.focus_distance = (Vector(focus_loc) - Vector(loc)).length; return co
def lamp(name, loc, look, energy, size, col):
    L = bpy.data.lights.new(name, 'AREA'); L.energy = energy; L.size = size; L.color = col
    o = bpy.data.objects.new(name, L); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o

# ======================= ISDAL v2 — Section B evidence stills v2: dark slate still-life (15, 19, 20a-c) =======================
log('assets')
T_SLATE = ph_tex('concrete_floor_worn_001'); T_WOOL = ph_tex('poly_wool_herringbone'); T_SATIN = ph_tex('crepe_satin'); T_LEATH = ph_tex('brown_leather')
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.006, 0.0065, 0.008, 1)
bpy.ops.mesh.primitive_plane_add(size=1, location=(2, 0, 0)); desk = bpy.context.object; desk.scale = (14, 3, 1); bpy.ops.object.transform_apply(scale=True)
desk.data.materials.append(pbr('slate', T_SLATE, 3.0, lin(0x232427), 1.1))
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


def grit(cx, cy, rx, ry, n, name):
    """dust, wool fluff and grit specks on the slate"""
    bm_ = bmesh.new()
    for i in range(n):
        x = cx + random.uniform(-rx, rx); y = cy + random.uniform(-ry, ry); s_ = random.uniform(0.0003, 0.0012)
        r_ = bmesh.ops.create_icosphere(bm_, subdivisions=1, radius=s_)
        for v in r_['verts']: v.co += Vector((x, y, s_ * 0.4)); v.co.z *= 0.6
    me_ = bpy.data.meshes.new(name); bm_.to_mesh(me_); bm_.free(); o_ = bpy.data.objects.new(name, me_); sc.collection.objects.link(o_)
    o_.data.materials.append(flat('grit', lin(0x8a8378), 0.9)); return o_
def np_image(name, rgba, n):
    import numpy as np
    img = bpy.data.images.new(name, n, n, alpha=True, float_buffer=False); img.pixels.foreach_set(np.ascontiguousarray(rgba, dtype=np.float32).ravel()); img.pack(); return img
def knit_images(n=1024, cols=8, rows=11, rib=False):
    """stockinette (V-shaped loops) or 1x1 rib, tileable: returns (colour, height) images"""
    import numpy as np
    y, x = np.mgrid[0:n, 0:n] / n
    u, v = x * cols, y * rows; fu = u % 1.0; iu = np.floor(u); iv = np.floor(v)
    if rib:
        h = (0.5 + 0.5 * np.cos(2 * np.pi * u)) ** 0.7 * (0.75 + 0.25 * np.cos(2 * np.pi * v * 1.0) ** 2)
    else:
        fv = (v + 0.55 * np.abs(fu - 0.5)) % 1.0
        dx = (np.abs(fu - 0.5) - 0.25) / 0.21; dy = (fv - 0.5) / 0.62
        h = np.clip(1 - dx * dx - dy * dy, 0, 1) ** 0.55
    rng = np.random.default_rng(5)
    fib = rng.random((n, n)); fib = (fib + np.roll(fib, 1, 0) + np.roll(fib, 1, 1) + np.roll(fib, -1, 1)) / 4
    var = (np.sin(iu * 12.9898 + iv * 78.233) * 43758.5453) % 1.0
    hh = np.clip(h * (0.85 + 0.15 * fib), 0, 1)
    shade = 0.45 + 0.55 * hh; shade *= 0.9 + 0.12 * var
    col = np.stack([shade, shade, shade, np.ones_like(shade)], -1)
    hgt = np.stack([hh, hh, hh, np.ones_like(hh)], -1)
    return np_image('knitc' + ('r' if rib else ''), col, n), np_image('knith' + ('r' if rib else ''), hgt, n)
def knit_mat(name, base_hex, rib=False, scale=10.0):
    ci, hi = knit_images(rib=rib)
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, scale); nt.links.new(tc.outputs['UV'], mp.inputs[0])
    tcol = nt.nodes.new('ShaderNodeTexImage'); tcol.image = ci; nt.links.new(mp.outputs[0], tcol.inputs[0])
    thg = nt.nodes.new('ShaderNodeTexImage'); thg.image = hi; hi.colorspace_settings.name = 'Non-Color'; nt.links.new(mp.outputs[0], thg.inputs[0])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0; nz.inputs['Detail'].default_value = 4; nt.links.new(tc.outputs['UV'], nz.inputs[0])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1
    nt.links.new(tcol.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (*lin(base_hex), 1)
    mx2 = nt.nodes.new('ShaderNodeMix'); mx2.data_type = 'RGBA'; mx2.blend_type = 'OVERLAY'; mx2.inputs['Factor'].default_value = 0.25
    nt.links.new(mx.outputs[2], mx2.inputs[6]); nt.links.new(nz.outputs[1], mx2.inputs[7]); nt.links.new(mx2.outputs[2], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.9; bp.inputs['Distance'].default_value = 0.002
    nt.links.new(thg.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.95; b.inputs['Sheen Weight'].default_value = 0.8; b.inputs['Sheen Roughness'].default_value = 0.55
    b.inputs['Sheen Tint'].default_value = (*lin(0x5a4636), 1); b.inputs['Sheen Weight'].default_value = 0.12
    return m
def planar_uv(o, s=1.0):
    uvl = o.data.uv_layers.new() if not o.data.uv_layers else o.data.uv_layers[0]
    for lp in o.data.loops:
        co = o.data.vertices[lp.vertex_index].co; uvl.data[lp.index].uv = (co.x / s, co.y / s)
def outline_mesh(name, poly, cx, cy, step=0.004, holes=()):
    """flat mesh filling a polygon (local coords), with elliptical holes (cx, cy, rx, ry)"""
    def inside(px, py, P):
        c = False; j = len(P) - 1
        for i in range(len(P)):
            xi, yi = P[i]; xj, yj = P[j]
            if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi: c = not c
            j = i
        return c
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    nx = int((max(xs) - min(xs)) / step) + 2; ny = int((max(ys) - min(ys)) / step) + 2
    bm_ = bmesh.new(); grid = {}
    for i in range(nx):
        for j in range(ny):
            px, py = min(xs) + i * step, min(ys) + j * step
            if inside(px, py, poly) and not any(((px - hx) / rx) ** 2 + ((py - hy) / ry) ** 2 < 1 for hx, hy, rx, ry in holes):
                grid[(i, j)] = bm_.verts.new((px, py, 0))
    for (i, j), v in grid.items():
        q = [grid.get(k) for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
        if all(q): bm_.faces.new(q)
    loose = [v for v in bm_.verts if not v.link_faces]; bmesh.ops.delete(bm_, geom=loose, context='VERTS')
    me_ = bpy.data.meshes.new(name); bm_.to_mesh(me_); bm_.free(); o_ = bpy.data.objects.new(name, me_); sc.collection.objects.link(o_); o_.location = (cx, cy, 0)
    for f_ in me_.polygons: f_.use_smooth = True
    return o_

# ---- 15: reconstruction model (Immersive Past look): dark blue terrain, scanned rocks and firs in matte grey,
#      a white mannequin where she lay, each item marked by a glowing ring, a pin and a label ----
X15 = 6.0
FONT_S = bpy.data.fonts.load(get('https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz,wght%5D.ttf', f'{CACHE}/fonts/Inter.ttf'))
# ground: moss, dry grass and dark earth mixed by noise (no contour lines: they read as water)
TERR = bpy.data.materials.new('terrain_moss'); TERR.use_nodes = True; tn = TERR.node_tree; tb = tn.nodes['Principled BSDF']; tb.inputs['Roughness'].default_value = 0.95
tnz = tn.nodes.new('ShaderNodeTexNoise'); tnz.inputs['Scale'].default_value = 240; tnz.inputs['Detail'].default_value = 4; tnz.inputs['Roughness'].default_value = 0.7; tnz.inputs['Distortion'].default_value = 0.0
tcr = tn.nodes.new('ShaderNodeValToRGB'); tn.links.new(tnz.outputs['Fac'], tcr.inputs['Fac']); el = tcr.color_ramp.elements
el[0].position = 0.4; el[0].color = (*lin(0x221f16), 1); el[1].position = 0.6; el[1].color = (*lin(0x5e5236), 1)
e3 = el.new(0.48); e3.color = (*lin(0x333d20), 1)
tn.links.new(tcr.outputs['Color'], tb.inputs['Base Color'])
tbm = tn.nodes.new('ShaderNodeBump'); tbm.inputs['Strength'].default_value = 0.4; tn.links.new(tnz.outputs['Fac'], tbm.inputs['Height']); tn.links.new(tbm.outputs['Normal'], tb.inputs['Normal'])
PLIN = flat('plinth', lin(0x0a0d12), 0.5); ROCKM = flat('rock_schem', lin(0x6c7a8c), 0.8); TREEM = flat('tree_schem', lin(0x34404f), 0.85)
MANN = flat('mannequin', lin(0xe8e8e6), 0.55, **{'Subsurface Weight': 0.05})
REDGLOW = flat('red_glow', lin(0x8a1810), 0.5, **{'Emission Color': (1.0, 0.08, 0.04, 1), 'Emission Strength': 7.0})
RING = flat('red_ring', (0, 0, 0), 0.5, **{'Emission Color': (1.0, 0.12, 0.06, 1), 'Emission Strength': 10.0})
PINM = flat('pin', (0, 0, 0), 0.5, **{'Emission Color': (0.9, 0.92, 0.95, 1), 'Emission Strength': 1.5})
LBLP = flat('label_plate', lin(0x0b0f16), 0.6); LBLT = flat('label_text', (0, 0, 0), 0.5, **{'Emission Color': (0.95, 0.96, 0.98, 1), 'Emission Strength': 3.0})
bpy.ops.mesh.primitive_cube_add(size=1, location=(X15, 0, 0.02)); pl = bpy.context.object; pl.scale = (0.72, 0.52, 0.04); pl.data.materials.append(PLIN)
bv_ = pl.modifiers.new('b', 'BEVEL'); bv_.width = 0.003; bv_.segments = 3
NXT, NYT = 240, 170; tverts, tfaces = [], []
for j in range(NYT + 1):
    for i in range(NXT + 1):
        x = -0.34 + 0.68 * i / NXT; y = -0.24 + 0.48 * j / NYT; edge = min(0.34 - abs(x), 0.24 - abs(y))
        h = 0.025 * (noise.fractal(Vector((x * 6, y * 6, 0.4)), 1.0, 2.0, 5) * 0.5 + 0.5) + 0.5 * max(0, -y - 0.04) ** 1.3 + 0.18 * max(0, x - 0.14) ** 1.1 + 0.006 * noise.noise(Vector((x * 60, y * 60, 2)))
        tverts.append((x, y, h * min(1.0, max(0.0, edge / 0.02))))
for j in range(NYT):
    for i in range(NXT):
        k = j * (NXT + 1) + i; tfaces.append((k, k + 1, k + NXT + 2, k + NXT + 1))
tme = bpy.data.meshes.new('terrain15'); tme.from_pydata(tverts, [], tfaces); tr = bpy.data.objects.new('terrain15', tme); sc.collection.objects.link(tr); tr.location = (X15, 0, 0.041)
tr.data.update(); sol = tr.modifiers.new('t', 'SOLIDIFY'); sol.thickness = 0.008; tr.data.materials.append(TERR)
for p_ in tr.data.polygons: p_.use_smooth = True
def zat(x, y):
    hit = tr.ray_cast(Vector((x, y, 1.0)), Vector((0, 0, -1)))
    return (tr.matrix_world @ hit[1]).z if hit[0] else 0.06
bpy.context.view_layer.update()
# scanned rocks (Poly Haven) shrunk to model scale, matte grey-blue
rock_src = ph_model('rock_moss_set_01') + ph_model('boulder_01')
def place_model(src, x, y, size, m_, rz_=None, sink=0.25):
    o_ = src.copy(); sc.collection.objects.link(o_); o_.hide_render = False; o_.hide_viewport = False
    d_ = max(src.dimensions) or 1; o_.scale = (size / d_,) * 3; o_.rotation_euler = (0, 0, random.uniform(0, 6.28) if rz_ is None else rz_)
    o_.data = src.data.copy(); o_.parent = None
    if m_: o_.data.materials.clear(); o_.data.materials.append(m_); o_.location = (0, 0, 0)
    bpy.context.view_layer.update(); zmin = min((o_.matrix_world @ Vector(c)).z for c in o_.bound_box) - o_.location.z
    o_.location = (X15 + x, y, zat(x, y) - zmin - size * sink * 0.3); return o_
place_model(rock_src[-1], 0.075, -0.035, 0.07, None, 0.4)                      # the boulder she lay beside
for i in range(26):
    rx, ry = random.uniform(-0.3, 0.3), random.uniform(-0.2, 0.2)
    if math.hypot(rx, ry) < 0.1: continue
    place_model(random.choice(rock_src), rx, ry, random.uniform(0.012, 0.04), None)
# firs (Poly Haven fir_tree_01) along the slope at the back and the right edge
try:
    fir = ph_model('fir_tree_01', join=True)[0]
    n_ = 0
    while n_ < 260:
        tx, ty = random.uniform(-0.33, 0.33), random.uniform(-0.23, 0.2)
        dcl = math.hypot(tx + 0.005, (ty - 0.03) * 1.25)
        if dcl < 0.15 or random.random() > min(1.0, (dcl - 0.15) / 0.06) * (1.0 if ty < 0.1 else 0.55): continue
        if abs(tx) > 0.33 or abs(ty) > 0.23: continue
        if ty > 0.1 and abs(tx) < 0.26: continue
        t_ = fir.copy(); sc.collection.objects.link(t_); t_.hide_render = False; t_.data = fir.data; t_.parent = None
        hgt = random.uniform(0.05, 0.11) * (1.15 if ty < -0.08 else 1.0); t_.scale = (hgt / fir.dimensions.z,) * 3; t_.rotation_euler = (random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), random.uniform(0, 6.28))
        t_.location = (X15 + tx, ty, zat(tx, ty) - 0.001); n_ += 1
except Exception as e: log('fir', e)
try:
    raise RuntimeError('grass hair disabled')
    psm = tr.modifiers.new('grass', 'PARTICLE_SYSTEM'); pss = psm.particle_system.settings
    pss.type = 'HAIR'; pss.count = 60000; pss.hair_length = 0.0045; pss.use_advanced_hair = True; pss.child_type = 'NONE'
    pss.factor_random = 0.6; pss.brownian_factor = 0.0005; pss.root_radius = 0.00025; pss.tip_radius = 0.0; pss.radius_scale = 1.0
    GRASS = flat('grass15', lin(0x5a5a30), 0.9); tr.data.materials.append(GRASS); pss.material = len(tr.data.materials)
    tr.modifiers.move(len(tr.modifiers) - 1, 0)
except Exception as e: log('grass', e)
bpy.ops.mesh.primitive_cube_add(size=1, location=(X15, 0, 0.15)); fog = bpy.context.object; fog.scale = (0.7, 0.5, 0.28); fog.display_type = 'BOUNDS'
FOGM = bpy.data.materials.new('mist15'); FOGM.use_nodes = True; fnt = FOGM.node_tree; fnt.nodes.remove(fnt.nodes['Principled BSDF'])
pv = fnt.nodes.new('ShaderNodeVolumePrincipled'); pv.inputs['Density'].default_value = 1.6; pv.inputs['Color'].default_value = (0.85, 0.9, 0.95, 1)
fog.hide_render = True
# white mannequin lying on her back beside the boulder (woman rig, clothes removed)
try:
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{CHARS}/woman.glb'); new_ = [o for o in bpy.data.objects if o not in before]
    marm = next(o for o in new_ if o.type == 'ARMATURE')
    KEEP = ('.body', 'turtle_neck', 'pencilskirt', 'botas')   # body mesh has holes under clothes: keep the fitted layers, all white
    kept_ = [o for o in new_ if o.type == 'MESH' and any(k_ in o.name for k_ in KEEP)]
    for o in new_:
        if o.type == 'MESH' and not any(k_ in o.name for k_ in KEEP): bpy.data.objects.remove(o)
        elif o.type == 'MESH':
            o.data.materials.clear(); o.data.materials.append(MANN)
            for p_ in o.data.polygons: p_.use_smooth = True
            if o.name.endswith('.body'): mbody = o
        elif o.type != 'ARMATURE': o.hide_render = True
    for b_, ang in (('upperarm_l', 38), ('upperarm_r', -38)):
        pb_ = marm.pose.bones.get(b_)
        if pb_: pb_.rotation_mode = 'XYZ'; pb_.rotation_euler = (0, 0, math.radians(ang))
    ms = 0.095 / 1.64; marm.scale = (ms, ms, ms); marm.rotation_mode = 'XYZ'; marm.parent = None; marm.rotation_euler = (math.radians(-90), 0, math.radians(100))
    bpy.context.view_layer.update(); marm.location = (X15 - 0.065, 0.03, 0)
    bpy.context.view_layer.update(); mb = mbody.evaluated_get(bpy.context.evaluated_depsgraph_get())
    wv = [mb.matrix_world @ v.co for v in mb.data.vertices]
    cxm = (min(p.x for p in wv) + max(p.x for p in wv)) / 2; cym = (min(p.y for p in wv) + max(p.y for p in wv)) / 2
    marm.location.x += (X15 - 0.02) - cxm; marm.location.y += 0.03 - cym; bpy.context.view_layer.update()
    dg_ = bpy.context.evaluated_depsgraph_get(); zmin = 1e9
    for o in kept_:
        mb = o.evaluated_get(dg_); zmin = min(zmin, min((mb.matrix_world @ v.co).z for v in mb.data.vertices))
    marm.location.z += zat(-0.02, 0.03) + 0.0015 - zmin; log('mannequin centre', cxm, cym)
except Exception as e:
    import traceback; traceback.print_exc(); log('mannequin', e)
# items: glowing ring on the ground, a thin pin, a label plate that faces the camera
cams['s15'] = camera('s15', (X15 + 0.02, 0.44, 0.38), (X15 + 0.0, -0.01, 0.06), 40, (X15, 0.03, 0.06), 8)
crot = cams['s15'].rotation_euler.to_quaternion()
RINGS15 = []; LABELS15 = []
def marker15(x, y, label, r_=0.012, h_=0.055, obj=None, left=False):
    z0 = zat(x, y)
    bpy.ops.mesh.primitive_torus_add(major_radius=r_, minor_radius=0.0007, major_segments=72, minor_segments=6, location=(X15 + x, y, z0 + 0.0015)); rm_ = RING.copy(); bpy.context.object.data.materials.append(rm_); RINGS15.append((rm_, 10.0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.00035, depth=h_, location=(X15 + x, y, z0 + h_ / 2)); bpy.context.object.data.materials.append(PINM)
    top = Vector((X15 + x, y, z0 + h_))
    cu_ = bpy.data.curves.new('lbl', 'FONT'); cu_.body = label; cu_.font = FONT_S; cu_.size = 0.011; cu_.align_x = 'RIGHT' if left else 'LEFT'; cu_.align_y = 'CENTER'
    t_ = bpy.data.objects.new('lbl', cu_); sc.collection.objects.link(t_); t_.data.materials.append(LBLT)
    sg = -1 if left else 1; o1 = Vector((sg * 0.004, 0.0, 0.001))
    t_.rotation_mode = 'QUATERNION'; t_.rotation_quaternion = crot; t_.location = top + crot @ o1
    bpy.context.view_layer.update(); wdt = t_.dimensions.x; o2 = Vector((sg * (0.004 + wdt / 2 - 0.0005), 0, 0))
    bpy.ops.mesh.primitive_plane_add(size=1); pp = bpy.context.object; pp.scale = (wdt + 0.007, 0.016, 1); pp.data.materials.append(LBLP)
    pp.rotation_mode = 'QUATERNION'; pp.rotation_quaternion = crot; pp.location = top + crot @ o2
    LABELS15.append((t_, pp, top, o1, o2))
    if obj: obj.location = (X15 + x, y, z0 + obj.dimensions.z / 2 + 0.001)
AMBER = flat('mini_amber', lin(0x9a5a1c), 0.25, **{'Transmission Weight': 0.4, 'Emission Color': (1.0, 0.6, 0.25, 1), 'Emission Strength': 0.4})
WCAP = flat('mini_cap', lin(0xe8e4dc), 0.5); PARC = flat('mini_parcel', lin(0xcfc2a2), 0.8); STR_ = flat('mini_string', lin(0x8a7a60), 0.9)
PLAS = flat('mini_plastic', lin(0xd8dde0), 0.3, **{'Transmission Weight': 0.3}); RIBM = flat('mini_ribbon', lin(0x1c3576), 0.4, **{'Emission Color': (0.2, 0.35, 0.9, 1), 'Emission Strength': 0.6})
def mini_bottle(x, y, r, h, body, cap, lie=True, rz=0.0, neck=False):
    z0 = zat(x, y); parts = []
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r, depth=h); parts.append(bpy.context.object); parts[-1].data.materials.append(body)
    if neck:
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r, radius2=r * 0.4, depth=h * 0.25, location=(0, 0, h * 0.62)); parts.append(bpy.context.object); parts[-1].data.materials.append(body)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r * (0.45 if neck else 1.08), depth=h * 0.22, location=(0, 0, h * (0.82 if neck else 0.6))); parts.append(bpy.context.object); parts[-1].data.materials.append(cap)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join(); o = bpy.context.object
    o.rotation_euler = ((math.radians(90) if lie else 0), 0, rz); o.location = (X15 + x, y, z0 + (r if lie else h / 2) + 0.0005)
    for p_ in o.data.polygons: p_.use_smooth = True
    return o
marker15(-0.075, 0.075, 'PILL BOTTLE (EMPTY)'); mini_bottle(-0.075, 0.075, 0.0048, 0.013, AMBER, WCAP, True, 0.4)
marker15(0.045, 0.085, 'PACKED LUNCH', 0.014, 0.1)
bpy.ops.mesh.primitive_cube_add(size=1); pc = bpy.context.object; pc.scale = (0.016, 0.010, 0.0055); pc.rotation_euler = (0, 0, -0.3); pc.location = (X15 + 0.045, 0.085, zat(0.045, 0.085) + 0.0029); pc.data.materials.append(PARC)
bvp = pc.modifiers.new('b', 'BEVEL'); bvp.width = 0.0012; bvp.segments = 3
for ax in (0, 1):
    bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=0.04, major_segments=48, minor_segments=6); st = bpy.context.object
    st.scale = ((0.0083, 0.0058, 0.003) if ax == 0 else (0.0053, 0.0088, 0.003)); st.rotation_euler = (math.radians(90), 0, -0.3 + ax * math.radians(90))
    st.location = pc.location; st.data.materials.append(STR_)
marker15(0.1, 0.055, 'TWO PLASTIC BOTTLES', 0.015, 0.03, left=True)
mini_bottle(0.094, 0.05, 0.0042, 0.017, PLAS, WCAP, True, 1.2, True); mini_bottle(0.108, 0.062, 0.0042, 0.017, PLAS, WCAP, True, 0.5, True)
marker15(-0.06, -0.04, 'BLUE RIBBON', 0.01, 0.09)
cv = bpy.data.curves.new('rib15', 'CURVE'); cv.dimensions = '3D'; sp = cv.splines.new('BEZIER'); sp.bezier_points.add(3)
z_r = zat(-0.06, -0.04) + 0.0008
for k_, (dx, dy) in enumerate(((-0.014, -0.004), (-0.005, 0.004), (0.005, -0.003), (0.014, 0.004))):
    bp = sp.bezier_points[k_]; bp.co = (X15 - 0.06 + dx, -0.04 + dy, z_r); bp.handle_left_type = bp.handle_right_type = 'AUTO'
cv.extrude = 0.0016; rb = bpy.data.objects.new('rib15', cv); sc.collection.objects.link(rb); rb.data.materials.append(RIBM)
marker15(-0.02, 0.03, 'BURNED BODY', 0.034, 0.09)
lamp('k15', (X15 - 0.35, 0.25, 0.7), (X15, 0, 0.05), 22, 0.9, (0.92, 0.95, 1.0)); lamp('r15', (X15 + 0.45, -0.45, 0.3), (X15, 0, 0.05), 8, 0.6, (1.0, 0.92, 0.8))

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
sb_.inputs['Base Color'].default_value = (*lin(0x3a3836), 1)
srg = sn.nodes.new('ShaderNodeTexWave'); srg.wave_type = 'RINGS'; srg.inputs['Scale'].default_value = 9; srg.inputs['Distortion'].default_value = 4; srg.inputs['Detail'].default_value = 3
sn.links.new(stc.outputs['Object'], srg.inputs[0])
sbl = sn.nodes.new('ShaderNodeMix'); sbl.data_type = 'RGBA'; sbl.blend_type = 'MULTIPLY'; sbl.inputs['Factor'].default_value = 0.45
sn.links.new(srg.outputs['Color'], sbl.inputs[7]); sbl.inputs[6].default_value = (*lin(0x4a4744), 1); sn.links.new(sbl.outputs[2], sb_.inputs['Base Color'])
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
cams['s19'] = camera('s19', (X19 + 0.03, -0.16, 0.34), (X19 - 0.005, -0.005, 0.0), 50, P(-0.02, -0.002) + (0.001,), 9.0)
grit(X19, 0, 0.3, 0.2, 260, 'grit19')
lamp('k19', (X19 - 0.35, 0.15, 0.45), (X19, 0, 0), 11, 0.18, (1.0, 0.82, 0.6)); lamp('f19', (X19 + 0.4, -0.3, 0.25), (X19, 0, 0), 1.5, 0.6, (0.7, 0.8, 1.0))


def wrap(o, target, off=0.0006, cuts=5):
    sd_ = o.modifiers.new('sd', 'SUBSURF'); sd_.subdivision_type = 'SIMPLE'; sd_.levels = sd_.render_levels = cuts
    w_ = o.modifiers.new('sw', 'SHRINKWRAP'); w_.target = target; w_.wrap_method = 'PROJECT'; w_.use_project_z = True
    w_.use_negative_direction = True; w_.use_positive_direction = True; w_.offset = off
def body_relief(o, amp, folds=()):
    """soft lumps + fold ridges + edges rolling down to the table"""
    import mathutils.kdtree as kdt
    bpy.context.view_layer.update(); me_ = o.data
    edge = [v for v in me_.vertices if len(v.link_edges) < 4] if False else None
    bm_ = bmesh.new(); bm_.from_mesh(me_); bm_.verts.ensure_lookup_table()
    bnd = [v.co.copy() for v in bm_.verts if v.is_boundary]; bm_.free()
    kd = kdt.KDTree(len(bnd))
    for i, c in enumerate(bnd): kd.insert(c, i)
    kd.balance()
    for v in me_.vertices:
        x, y = v.co.x, v.co.y; _, _, dist = kd.find(v.co)
        z = amp * (noise.fractal(Vector((x * 9, y * 9, 1.3)), 1.0, 2.0, 4) * 0.5 + 0.6)
        for (a, b, c, wd, hgt) in folds: z += hgt * math.exp(-((a * x + b * y + c) / wd) ** 2)
        v.co.z = z * min(1.0, (dist / 0.025) ** 0.6)
    me_.update()

def garment(glb, part, cx, cy, rz, sat=0.35, tint=None, lining=None, flat_=0.05, name='garm'):
    """take a real MakeHuman garment off a character, lay it flat on the slate (front up), soft folds; returns (obj, back-neck point)"""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{CHARS}/{glb}.glb'); new_ = [o for o in bpy.data.objects if o not in before]
    src = next(o for o in new_ if o.type == 'MESH' and part in o.name)
    dg = bpy.context.evaluated_depsgraph_get(); me_ = bpy.data.meshes.new_from_object(src.evaluated_get(dg)); me_.transform(src.matrix_world)
    mats = list(src.data.materials)
    for o in new_: bpy.data.objects.remove(o)
    o_ = bpy.data.objects.new(name, me_); sc.collection.objects.link(o_)
    vs = me_.vertices; c = Vector([(min(v.co[i] for v in vs) + max(v.co[i] for v in vs)) / 2 for i in range(3)])
    me_.transform(Matrix.Translation(-c))
    zt = max(v.co.z for v in vs); neck = [v.co.copy() for v in vs if abs(v.co.x) < 0.03 and v.co.y > 0 and v.co.z > zt - 0.08]
    nk = max(neck, key=lambda q: q.z) if neck else Vector((0, 0.05, zt))
    M = Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(math.radians(-90), 4, 'X') @ Matrix.Scale(flat_, 4, (0, 1, 0))
    me_.transform(M); nk = M @ nk
    zmin = min(v.co.z for v in vs); me_.transform(Matrix.Translation(Vector((cx, cy, -zmin + 0.002)))); nk = nk + Vector((cx, cy, -zmin + 0.002))
    for f_ in me_.polygons: f_.use_smooth = True
    ss = o_.modifiers.new('s', 'SUBSURF'); ss.levels = ss.render_levels = 2
    t1 = bpy.data.textures.new(name + 'f', 'CLOUDS'); t1.noise_scale = 0.09; d1 = o_.modifiers.new('folds', 'DISPLACE'); d1.texture = t1; d1.strength = 0.012; d1.direction = 'Z'
    t2 = bpy.data.textures.new(name + 'w', 'CLOUDS'); t2.noise_scale = 0.025; d2 = o_.modifiers.new('wrinkles', 'DISPLACE'); d2.texture = t2; d2.strength = 0.003; d2.direction = 'Z'
    so = o_.modifiers.new('t', 'SOLIDIFY'); so.thickness = 0.003
    for m in mats:
        if not m: continue
        nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        lk = next((l for l in nt.links if l.to_socket == b.inputs['Base Color']), None)
        if lk:
            hs = nt.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = sat
            nt.links.new(lk.from_socket, hs.inputs['Color']); last = hs.outputs['Color']
            if tint:
                mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1
                nt.links.new(last, mx.inputs[6]); mx.inputs[7].default_value = (*lin(tint), 1); last = mx.outputs[2]
            nt.links.new(last, b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = 0.92
        if lining:
            out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); lb = nt.nodes.new('ShaderNodeBsdfPrincipled')
            lb.inputs['Base Color'].default_value = (*lin(lining), 1); lb.inputs['Roughness'].default_value = 0.45; lb.inputs['Sheen Weight'].default_value = 0.3
            geo = nt.nodes.new('ShaderNodeNewGeometry'); mxs = nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(geo.outputs['Backfacing'], mxs.inputs[0]); nt.links.new(b.outputs[0], mxs.inputs[1]); nt.links.new(lb.outputs[0], mxs.inputs[2]); nt.links.new(mxs.outputs[0], out.inputs['Surface'])
        o_.data.materials.append(m)
    return o_, nk
def label_ghost(nk, w, h, m_, down=0.03, name='ghost'):
    """paler rectangle + snipped threads just below the back neckline, seated on the garment surface"""
    bpy.context.view_layer.update(); dg_ = bpy.context.evaluated_depsgraph_get()
    p_ = Vector((nk.x, nk.y - down, 0.3)); hit, hp, hn, *_ = sc.ray_cast(dg_, p_, Vector((0, 0, -1)))
    z = hp.z if hit else nk.z
    bpy.ops.mesh.primitive_plane_add(size=1, location=(nk.x, nk.y - down, z + 0.0012)); g_ = bpy.context.object; g_.scale = (w, h, 1); g_.data.materials.append(m_)
    for sx_ in (-w / 2, w / 2):
        for k in range(6):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.00028, depth=random.uniform(0.002, 0.005), location=(nk.x + sx_ + random.uniform(-0.0012, 0.0012), nk.y - down + random.uniform(-h / 2, h / 2), z + 0.0018))
            t_ = bpy.context.object; t_.rotation_euler = (random.uniform(-1.2, 1.2), math.radians(random.uniform(40, 85)), random.uniform(0, 3)); t_.data.materials.append(THR)
    return Vector((nk.x, nk.y - down, z))

# ---- 20a: the fisherman's sweater (real knit garment), laid flat, recoloured dark brown; label cut from the back neck ----
X20 = 1.0
THR.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*lin(0xcfc4ae), 1)
sw, nk20 = garment('father', 'sweater', X20, 0.0, 0.0, sat=0.12, tint=0x3b2a1f, name='sweater')
GH20 = flat('knit_unfaded', lin(0x2a1c14), 0.95, **{'Sheen Weight': 0.15})
gp20 = label_ghost(nk20, 0.045, 0.02, GH20, 0.028)
grit(X20, 0.0, 0.45, 0.4, 500, 'grit20a')
evtag(X20 + 0.24, -0.2, 0.004, math.radians(-12), 'BEVIS NR. 20', 'genser - merke fjernet')
cams['s20a'] = camera('s20a', (X20 + 0.06, gp20.y - 0.3, 0.36), (X20, gp20.y - 0.04, 0.0), 45, tuple(gp20), 7.1)
lamp('k20a', (X20 - 0.35, gp20.y + 0.25, 0.5), (X20, gp20.y, 0.0), 14, 0.3, (1.0, 0.82, 0.6)); lamp('f20a', (X20 + 0.45, -0.25, 0.25), (X20, 0, 0), 2.5, 0.6, (0.7, 0.8, 1.0))
lamp('in20a', (X20, gp20.y - 0.08, 0.25), tuple(gp20), 0.8, 0.08, (1.0, 0.85, 0.65))

# ---- 20b: her boot lying on its side; looking into the shaft: a paler patch where the maker's label was cut out ----
X20b = -0.6
try:
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{CHARS}/woman.glb'); objs = [o for o in bpy.data.objects if o not in before]
    boot = next(o for o in objs if o.type == 'MESH' and 'botas' in o.name.lower())
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(boot.evaluated_get(dg)); bt = bpy.data.objects.new('boot', me); sc.collection.objects.link(bt)
    bt.matrix_world = boot.matrix_world.copy()
    for o in objs: bpy.data.objects.remove(o)
    with bpy.context.temp_override(active_object=bt, selected_editable_objects=[bt], selected_objects=[bt]): bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bm = bmesh.new(); bm.from_mesh(bt.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < 0], context='VERTS'); bm.to_mesh(bt.data); bm.free()
    zmax = max(v.co.z for v in bt.data.vertices); top_idx = [v.index for v in bt.data.vertices if v.co.z > zmax - 0.015]
    mn = Vector([min(v.co[i] for v in bt.data.vertices) for i in range(3)]); mx_ = Vector([max(v.co[i] for v in bt.data.vertices) for i in range(3)])
    bt.data.transform(Matrix.Translation(Vector((X20b - (mn.x + mx_.x) / 2, -(mn.y + mx_.y) / 2, -mn.z)))); bt.data.update()
    for p in bt.data.polygons: p.use_smooth = True
    bt.data.materials.clear()
    BOOTM = pbr('boot_leather', T_LEATH, 3.0, lin(0x5a3c2a), 0.7); bn = BOOTM.node_tree
    out_ = bn.nodes['Material Output']; lb = bn.nodes['Principled BSDF']
    lining = bn.nodes.new('ShaderNodeBsdfPrincipled'); lining.inputs['Base Color'].default_value = (*lin(0x6e5844), 1); lining.inputs['Roughness'].default_value = 0.9
    geo = bn.nodes.new('ShaderNodeNewGeometry'); mixs = bn.nodes.new('ShaderNodeMixShader')
    bn.links.new(geo.outputs['Backfacing'], mixs.inputs[0]); bn.links.new(lb.outputs[0], mixs.inputs[1]); bn.links.new(lining.outputs[0], mixs.inputs[2]); bn.links.new(mixs.outputs[0], out_.inputs['Surface'])
    bt.data.materials.append(BOOTM)
    if not bt.data.uv_layers:
        bt.data.uv_layers.new()
    sl_ = bt.modifiers.new('t', 'SOLIDIFY'); sl_.thickness = 0.0025; sl_.offset = -1
    bt2 = bt.copy(); bt2.data = bt.data.copy(); sc.collection.objects.link(bt2)
    bt2.data.transform(Matrix.Translation(Vector((X20b - 0.135, 0.02, 0))) @ Matrix.Rotation(math.radians(8), 4, 'Z') @ Matrix.Scale(-1, 4, (1, 0, 0)) @ Matrix.Translation(Vector((-X20b, 0, 0))))
    bmf = bmesh.new(); bmf.from_mesh(bt2.data); bmesh.ops.reverse_faces(bmf, faces=bmf.faces[:]); bmf.to_mesh(bt2.data); bmf.free(); bt2.data.update()
    tops = [bt.data.vertices[i].co.copy() for i in top_idx]
    oc = sum(tops, Vector()) / len(tops); zt = max(v.z for v in tops)
    ys = [v.co.y for v in bt.data.vertices]; heel_back = 1 if abs(max(ys) - oc.y) < abs(min(ys) - oc.y) else -1   # side of the shaft the heel is on
    bpy.context.view_layer.update(); dgx = bpy.context.evaluated_depsgraph_get()
    src_ = Vector((oc.x, oc.y, zt - 0.04))
    hit, hp, hn, *_ = sc.ray_cast(dgx, src_, Vector((0, heel_back, 0)))
    log('boot patch hit', hit, tuple(round(c, 3) for c in hp))
    cam_loc = Vector((oc.x + 0.16, oc.y - heel_back * 0.42, zt + 0.32))
    if hit:
        PALE = bpy.data.materials.new('lining_pale'); PALE.use_nodes = True; pb2 = PALE.node_tree.nodes['Principled BSDF']; pb2.inputs['Base Color'].default_value = (*lin(0xa88e6c), 1); pb2.inputs['Roughness'].default_value = 0.85
        nrm = -hn if hn.dot(Vector((0, heel_back, 0))) > 0 else hn
        bpy.ops.mesh.primitive_plane_add(size=1, location=hp + nrm * 0.0035); ps = bpy.context.object; ps.scale = (0.026, 0.016, 1)
        ps.rotation_euler = nrm.to_track_quat('Z', 'Y').to_euler(); ps.data.materials.append(PALE)
        for k in range(10):
            off = (ps.matrix_world.to_3x3() @ Vector(((-0.014 if k < 5 else 0.014), random.uniform(-0.008, 0.008), 0)))
            bpy.ops.mesh.primitive_cylinder_add(radius=0.00025, depth=random.uniform(0.0015, 0.004), location=hp + off + nrm * 0.004)
            t_ = bpy.context.object; t_.rotation_euler = (random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(0, 3)); t_.data.materials.append(THR)
        cams['s20b'] = camera('s20b', tuple(cam_loc + Vector((0.02, -0.08, 0.04))), (oc.x - 0.065, oc.y, zt * 0.55), 35, tuple(hp), 9)
        lamp('in20b', (oc.x, oc.y - heel_back * 0.06, zt + 0.1), tuple(hp), 3, 0.04, (1.0, 0.86, 0.66))
    else:
        cams['s20b'] = camera('s20b', tuple(cam_loc), (oc.x, oc.y, zt * 0.6), 40, tuple(oc), 9)
    log('boot', tuple(round(c, 3) for c in oc))
except Exception as e:
    import traceback; traceback.print_exc(); log('boot failed', e); cams['s20b'] = camera('s20b', (X20b, -0.3, 0.3), (X20b, 0, 0), 50, (X20b, 0, 0), 5.6)
grit(X20b, 0, 0.35, 0.25, 300, 'grit20b')
evtag(X20b + 0.02, -0.13, 0.0008, math.radians(6), 'BEVIS NR. 21', 'sko - merke fjernet')
lamp('k20b', (X20b - 0.25, 0.25, 0.5), (X20b, 0, 0.05), 12, 0.25, (1.0, 0.82, 0.6)); lamp('f20b', (X20b + 0.5, -0.3, 0.25), (X20b, 0, 0.05), 2.5, 0.5, (0.7, 0.8, 1.0))

# ---- 20c: her coat (real garment), laid flat, satin lining inside; the label cut from the inside back neck ----
X20c = -2.2
cw, nk20c = garment('woman', 'coat', X20c, 0.0, 0.0, sat=0.3, tint=0x3d3833, lining=0x5a4434, name='coat')
GH20c = flat('coat_unfaded', lin(0x221e1b), 0.9, **{'Sheen Weight': 0.2})
gp20c = label_ghost(nk20c, 0.05, 0.022, GH20c, 0.03)
grit(X20c, 0, 0.4, 0.35, 300, 'grit20c')
evtag(X20c + 0.25, -0.22, 0.004, math.radians(-8), 'BEVIS NR. 22', 'kåpe - merke fjernet')
cams['s20c'] = camera('s20c', (X20c + 0.07, gp20c.y - 0.3, 0.36), (X20c, gp20c.y - 0.05, 0.0), 45, tuple(gp20c), 7.1)
lamp('k20c', (X20c - 0.35, gp20c.y + 0.25, 0.5), (X20c, gp20c.y, 0.0), 13, 0.3, (1.0, 0.82, 0.6)); lamp('f20c', (X20c + 0.45, -0.25, 0.2), (X20c, 0, 0.01), 2.5, 0.6, (0.7, 0.8, 1.0))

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
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception as e: log('look', e)
sc.view_settings.exposure = 0.15


sc.view_settings.exposure = -0.4
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else list(cams)
for k in ([] if os.environ.get('ANIM') else ONLY):
    sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)

ANIM_HOOKS = []; ANIM_SETUP = []
if os.environ.get('ANIM') and not os.environ.get('NOPASS2'):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1])), 'pass2_desk.py')).read())
# ================= ANIMATION (MOTION_PLAN_AB.md, approved 2026-12-06) =================
# ANIM=1 renders PNG sequences OUT/<shot>/0001.png...; FRAMES=a-b limits the frame range (1-based, inclusive)
if os.environ.get('ANIM'):
    FPS = 30; sc.render.fps = FPS; r.use_persistent_data = True
    if not os.environ.get('PCT'): r.resolution_percentage = 100
    # shot: (seconds, move dict). Offsets in metres; 'fwd'/'right'/'up' are camera-relative, 'dz' world vertical,
    # 'orbit' degrees about the look point (positive = clockwise seen from above), 'tilt' raises the look point (degrees),
    # 'rack' = (time_s, focus point) changes focus from the start point to that point around that time
    def _v(k, i): return CAMINFO[k][i]
    MOVES = {
        's13a': (4.6, dict(fwd=0.0, up=0.55, orbit=6, dz=-0.5)),
        's13b': (1.8, dict(fwd=0.15, rack=(1.2, 'SITE'))),
        's14a': (3.7, dict(right=0.3)),
        's14b': (7.0, dict(fwd=0.3)),
        's15':  (4.3, dict(orbit=40, push=0.15)),
        's16a': (6.1, dict(orbit=25)),
        's16b': (2.8, dict(fwd=0.5, tilt=12)),
        's17':  (5.4, dict(right=0.06)),
        's18':  (7.2, dict(right=0.8)),
        's19':  (2.8, dict(push=0.06)),
        's20a': (2.2, dict(push=0.15)),
        's20b': (2.2, dict(right=0.15, ffollow=True)),
        's20c': (2.2, dict(push=0.18, tilt=-6)),
        's21a': (3.2, dict(fwd=0.4)),
        's21b': (3.0, dict(fwd=-1.5, dz=1.0)),
    }
    def ease(s, dur, T=0.4):
        d = (lambda x: x * x / (2 * T) if x < T else x - T / 2)
        return d(min(max(s, 0), dur)) / d(dur)
    BONES = []
    for a_ in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
        for bn in ('spine_03', 'spine_02', 'neck_01'):
            pb_ = a_.pose.bones.get(bn)
            if pb_: BONES.append((pb_, pb_.matrix_basis.copy(), {'spine_03': 1.2, 'spine_02': 0.7, 'neck_01': -0.6}[bn], random.uniform(0, 6.28), random.uniform(0.26, 0.32)))
    RINGS_A = globals().get('RINGS15', [])
    for k in ONLY:
        if k not in MOVES: log('no move for', k); continue
        dur, mv = MOVES[k]; nf = int(round(dur * FPS))
        fa, fb = 1, nf
        if os.environ.get('FRAMES'): fa, fb = [int(x) for x in os.environ['FRAMES'].split('-')]; fb = min(fb, nf)
        if 'prep_shot' in globals(): prep_shot(k)
        for h_ in ANIM_SETUP: h_(k)
        cam = cams[k]; sc.camera = cam; L0, K0, lens0, F0 = CAMINFO[k]
        fwd = (K0 - L0).normalized(); rgt = fwd.cross(Vector((0, 0, 1))).normalized(); upv = rgt.cross(fwd).normalized()
        F1 = F0
        if 'rack' in mv: F1 = Vector((SITE[0], SITE[1], GZ(*SITE) + 0.1)) if mv['rack'][1] == 'SITE' else Vector(mv['rack'][1])
        os.makedirs(f'{OUT}/{k}', exist_ok=True)
        for f in range(fa, fb + 1):
            t = (f - 1) / FPS; u = ease(t, dur)
            sl = mv.get('right0', 0) + mv.get('right', 0) * u          # lateral slide (start offset + travel)
            loc = L0 + fwd * (mv.get('fwd', 0) * u + mv.get('push', 0) * u) + rgt * sl + upv * mv.get('up', 0) * u + Vector((0, 0, mv.get('dz', 0) * u))
            look = K0 + upv * mv.get('up', 0) * u + rgt * sl + fwd * mv.get('fwd', 0) * u   # 'push' moves only the camera
            if mv.get('orbit'):
                rot = Matrix.Rotation(math.radians(-mv['orbit'] * u), 4, 'Z'); loc = look + rot @ (loc - look)
            if mv.get('tilt'):
                dist = (look - loc).length; look = look + Vector((0, 0, math.tan(math.radians(mv['tilt'] * u)) * dist))
            q = (look - loc).to_track_quat('-Z', 'Y')
            br = Euler((math.radians(0.15) * math.sin(2 * math.pi * 0.2 * t + 0.7), math.radians(0.12) * math.sin(2 * math.pi * 0.17 * t + 2.1), math.radians(0.08) * math.sin(2 * math.pi * 0.23 * t))).to_quaternion()
            cam.location = loc; cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = q @ br
            if 'rack' in mv:
                tr0 = mv['rack'][0]; w = min(1, max(0, (t - (tr0 - 0.3)) / 0.6)); w = w * w * (3 - 2 * w)
                cam.data.dof.focus_distance = ((F0.lerp(F1, w)) - loc).length
            elif mv.get('ffollow'): cam.data.dof.focus_distance = ((F0 + rgt * sl) - loc).length   # focus travels with the slide
            else: cam.data.dof.focus_distance = (F0 - loc).length
            for pb_, base, amp, ph_, fr in BONES: pb_.matrix_basis = base.copy()
            for h_ in ANIM_HOOKS: h_(k, t)
            for pb_, base, amp, ph_, fr in BONES:
                pb_.matrix_basis = pb_.matrix_basis @ Matrix.Rotation(math.radians(amp) * math.sin(2 * math.pi * fr * t + ph_), 4, 'X')
            for i_, (mt, e0) in enumerate(RINGS_A):
                ti = 0.3 + 0.7 * i_; x_ = t - ti
                lvl = 0.25 if x_ < 0 else (1.0 + 2.5 * math.exp(-x_ * 3.0))
                mt.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = e0 * lvl
            for t_, pp_, top_, o1, o2 in globals().get('LABELS15', []) if k == 's15' else []:
                cq = cam.rotation_quaternion; t_.rotation_quaternion = cq; pp_.rotation_quaternion = cq
                t_.location = top_ + cq @ o1; pp_.location = top_ + cq @ o2
            r.filepath = f'{OUT}/{k}/{f:04d}.png'; bpy.ops.render.render(write_still=True); log('frame', k, f, '/', nf)
        log('done', k)
