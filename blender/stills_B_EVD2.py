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

# ---- 15: schematic diorama — dark terrain model with faint contour lines, grey rocks, white markers, items pulsing red ----
X15 = 6.0
TERR = bpy.data.materials.new('terrain_schem'); TERR.use_nodes = True; tn = TERR.node_tree; tb = tn.nodes['Principled BSDF']
tb.inputs['Base Color'].default_value = (*lin(0x23272e), 1); tb.inputs['Roughness'].default_value = 0.8
tg = tn.nodes.new('ShaderNodeNewGeometry'); tsp = tn.nodes.new('ShaderNodeSeparateXYZ'); tn.links.new(tg.outputs['Position'], tsp.inputs[0])
tm1 = tn.nodes.new('ShaderNodeMath'); tm1.operation = 'MULTIPLY'; tm1.inputs[1].default_value = 260; tn.links.new(tsp.outputs['Z'], tm1.inputs[0])
tfr = tn.nodes.new('ShaderNodeMath'); tfr.operation = 'FRACT'; tn.links.new(tm1.outputs[0], tfr.inputs[0])
tlt = tn.nodes.new('ShaderNodeMath'); tlt.operation = 'LESS_THAN'; tlt.inputs[1].default_value = 0.07; tn.links.new(tfr.outputs[0], tlt.inputs[0])
tb.inputs['Emission Color'].default_value = (0.55, 0.66, 0.8, 1); tem = tn.nodes.new('ShaderNodeMath'); tem.operation = 'MULTIPLY'; tem.inputs[1].default_value = 1.2
tn.links.new(tlt.outputs[0], tem.inputs[0]); tn.links.new(tem.outputs[0], tb.inputs['Emission Strength'])
PLIN = flat('plinth', lin(0x0c0c0e), 0.5); ROCKM = flat('rock_schem', lin(0x5a5d62), 0.85); WHITE = flat('schem_white', lin(0xd8dadc), 0.6)
REDGLOW = flat('red_glow', lin(0x8a1810), 0.5, **{'Emission Color': (1.0, 0.07, 0.03, 1), 'Emission Strength': 9.0})
RING = flat('red_ring', (0, 0, 0), 0.5, **{'Emission Color': (1.0, 0.1, 0.05, 1), 'Emission Strength': 4.0})
bpy.ops.mesh.primitive_cube_add(size=1, location=(X15, 0, 0.02)); pl = bpy.context.object; pl.scale = (0.72, 0.52, 0.04); pl.data.materials.append(PLIN)
bv_ = pl.modifiers.new('b', 'BEVEL'); bv_.width = 0.003; bv_.segments = 3
bpy.ops.mesh.primitive_grid_add(x_subdivisions=200, y_subdivisions=150, size=1, location=(X15, 0, 0.041)); tr = bpy.context.object; tr.scale = (0.68, 0.48, 1)
bpy.ops.object.transform_apply(scale=True)
for v in tr.data.vertices:
    x, y = v.co.x, v.co.y; edge = min(0.34 - abs(x), 0.24 - abs(y))
    h = 0.03 * (noise.fractal(Vector((x * 6, y * 6, 0.4)), 1.0, 2.0, 5) * 0.5 + 0.5) + 0.12 * max(0, -y - 0.02) ** 1.2 + 0.05 * max(0, x - 0.12)
    v.co.z = h * min(1.0, max(0.0, edge / 0.02))
tr.data.update(); sol = tr.modifiers.new('t', 'SOLIDIFY'); sol.thickness = 0.008; tr.data.materials.append(TERR)
for p in tr.data.polygons: p.use_smooth = True
def zat(x, y):
    hit = tr.ray_cast(Vector((x, y, 1.0)), Vector((0, 0, -1)))
    return (tr.matrix_world @ hit[1]).z if hit[0] else 0.06
bpy.context.view_layer.update()
# boulders: displaced, faceted, matte grey
for (bx, by, br, sq) in ((0.07, -0.04, 0.03, 0.75), (-0.16, 0.1, 0.018, 0.7), (0.2, 0.12, 0.022, 0.65), (-0.22, -0.08, 0.025, 0.7), (0.15, -0.15, 0.02, 0.7), (-0.05, 0.16, 0.014, 0.7)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=br, location=(X15 + bx, by, zat(bx, by) + br * 0.35)); bo = bpy.context.object
    bo.scale = (1.0, random.uniform(1.1, 1.5), sq); bo.rotation_euler = (0, 0, random.uniform(0, 3)); disp(bo, br * 0.8, br * 0.45, 'VORONOI', 'bo'); bo.data.materials.append(ROCKM)
# schematic lying figure: smooth white low-poly form, no detail
for dx, dy, sx, sy, sz in ((0.0, 0.0, 0.03, 0.013, 0.007), (0.031, 0.003, 0.012, 0.011, 0.008), (-0.035, -0.002, 0.025, 0.009, 0.006)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1, location=(X15 - 0.02 + dx, 0.03 + dy, zat(-0.02 + dx, 0.03 + dy) + sz * 0.45))
    f_ = bpy.context.object; f_.scale = (sx, sy, sz); f_.rotation_euler = (0, 0, 0.35); f_.data.materials.append(WHITE)
# each item: a small red-lit object with a thin glowing ring on the ground
def item(prim, loc, scale, rot=(0, 0, 0), ring=0.014):
    z0 = zat(loc[0], loc[1])
    getattr(bpy.ops.mesh, prim)(location=(X15 + loc[0], loc[1], z0 + loc[2])); o = bpy.context.object; o.scale = scale; o.rotation_euler = rot; o.data.materials.append(REDGLOW)
    bpy.ops.mesh.primitive_torus_add(major_radius=ring, minor_radius=0.0006, major_segments=64, minor_segments=6, location=(X15 + loc[0], loc[1], z0 + 0.001)); bpy.context.object.data.materials.append(RING)
    return o
item('primitive_cylinder_add', (-0.06, 0.07, 0.003), (0.004, 0.004, 0.009), (math.radians(90), 0, 0.4))
item('primitive_cube_add', (0.05, 0.08, 0.004), (0.016, 0.011, 0.005), (0, 0, -0.3), 0.02)
item('primitive_cylinder_add', (0.085, 0.06, 0.004), (0.005, 0.005, 0.016), (math.radians(90), 0, 1.2))
item('primitive_cylinder_add', (0.1, 0.09, 0.004), (0.005, 0.005, 0.016), (math.radians(90), 0, -0.4))
item('primitive_cube_add', (-0.075, -0.02, 0.002), (0.012, 0.0015, 0.0008), (0, 0, 0.7))
for i, (mx, my) in enumerate(((-0.05, 0.0), (0.02, 0.07), (0.03, -0.03), (-0.09, 0.05), (0.11, 0.02))):
    bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.005, depth=0.007, location=(X15 + mx, my, zat(mx, my) + 0.0035)); bpy.context.object.data.materials.append(WHITE)
# schematic trees: thin dark spires at the back
TREE = flat('tree_schem', lin(0x3a4048), 0.8)
for i in range(22):
    tx, ty = random.uniform(-0.32, 0.32), random.uniform(-0.22, -0.1)
    if random.random() < 0.5: tx, ty = random.uniform(0.18, 0.32), random.uniform(-0.2, 0.2)
    hgt = random.uniform(0.035, 0.06)
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.008, depth=hgt, location=(X15 + tx, ty, zat(tx, ty) + hgt / 2)); bpy.context.object.data.materials.append(TREE)
cams['s15'] = camera('s15', (X15 - 0.1, 0.5, 0.62), (X15 + 0.0, 0.0, 0.05), 45, (X15, 0.03, 0.06), 9)
lamp('k15', (X15 - 0.4, 0.1, 0.9), (X15, 0, 0.05), 7, 0.6, (0.8, 0.88, 1.0)); lamp('r15', (X15 + 0.5, -0.5, 0.3), (X15, 0, 0.05), 6, 0.4, (0.7, 0.8, 1.0))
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

# ---- 20a: brown chunky-knit sweater, flat-lay; through the neck opening, the back neck where the label was cut away ----
X20 = 1.0
KNIT = knit_mat('knit_brown', 0x35241a, scale=20.0); RIBK = knit_mat('rib_brown', 0x30201a, rib=True, scale=1.6)
KNITIN = knit_mat('knit_inside', 0x2a1c14, scale=20.0)
SW_POLY = [(-0.25, -0.42), (-0.25, 0.02), (-0.47, -0.2), (-0.53, -0.14), (-0.27, 0.19), (-0.21, 0.235), (-0.085, 0.255),
           (0.085, 0.255), (0.21, 0.235), (0.27, 0.19), (0.53, -0.14), (0.47, -0.2), (0.25, 0.02), (0.25, -0.42)]
NECK = (0.0, 0.19, 0.082, 0.062)
# back layer (seen through the neck opening), slightly lower
bk = outline_mesh('sweater_back', SW_POLY, X20, 0.0, 0.006); bk.location.z = 0.004; planar_uv(bk, 1.0); bk.data.materials.append(KNITIN)
# front layer with the neck hole
sw = outline_mesh('sweater_front', SW_POLY, X20, 0.0, 0.004, holes=[NECK]); planar_uv(sw, 1.0)
body_relief(sw, 0.006, folds=((1.0, -0.6, 0.12, 0.018, 0.009), (0.3, 1.0, 0.25, 0.02, 0.006), (-1.0, -0.2, 0.33, 0.015, 0.007)))
sw.location.z = 0.012; so_ = sw.modifiers.new('t', 'SOLIDIFY'); so_.thickness = 0.008; so_.offset = -1
cs_ = sw.modifiers.new('cs', 'SUBSURF'); cs_.levels = cs_.render_levels = 1; sw.data.materials.append(KNIT)
# ribbed crew-neck band around the opening (front half sits on the front, back half on the back layer)
bmc = bmesh.new(); uvl_ = bmc.loops.layers.uv.new(); ring_in, ring_out = [], []
for i in range(96):
    t = 2 * math.pi * i / 96; back = math.sin(t) > 0
    zb = 0.013 if back else 0.021
    ring_in.append(bmc.verts.new((X20 + NECK[0] + (NECK[2] - 0.004) * math.cos(t), NECK[1] + (NECK[3] - 0.004) * math.sin(t), zb)))
    ring_out.append(bmc.verts.new((X20 + NECK[0] + (NECK[2] + 0.022) * math.cos(t), NECK[1] + (NECK[3] + 0.022) * math.sin(t), zb + 0.001)))
for i in range(96):
    j = (i + 1) % 96; f_ = bmc.faces.new((ring_in[i], ring_in[j], ring_out[j], ring_out[i]))
    for lp, (uu, vv) in zip(f_.loops, ((i / 96 * 9, 0), ((i + 1) / 96 * 9, 0), ((i + 1) / 96 * 9, 0.26), (i / 96 * 9, 0.26))): lp[uvl_].uv = (uu, vv)
mec = bpy.data.meshes.new('collar'); bmc.to_mesh(mec); bmc.free(); rib = bpy.data.objects.new('collar', mec); sc.collection.objects.link(rib)
for f_ in rib.data.polygons: f_.use_smooth = True
so2 = rib.modifiers.new('t', 'SOLIDIFY'); so2.thickness = 0.006; so2.offset = 1; bvr = rib.modifiers.new('bv', 'BEVEL'); bvr.width = 0.002; bvr.segments = 2
rib.data.materials.append(RIBK)
# where the label was: a less-faded rectangle on the inside back, a needle-hole line, and snipped thread ends
GHK = knit_mat('knit_unfaded', 0x5a4030, scale=20.0)
gy = NECK[1] + NECK[3] - 0.03
bpy.ops.mesh.primitive_plane_add(size=1, location=(X20, gy, 0.03)); g_ = bpy.context.object; g_.scale = (0.05, 0.02, 1); bpy.ops.object.transform_apply(scale=True)
planar_uv(g_, 1.0); g_.location.x += 0; g_.data.materials.append(GHK); wrap(g_, bk, 0.0007)
THR.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*lin(0xcfc4ae), 1)
for sx_ in (-0.025, 0.025):
    for k in range(6):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.00028, depth=random.uniform(0.002, 0.005), location=(X20 + sx_ + random.uniform(-0.0015, 0.0015), gy + random.uniform(-0.009, 0.009), 0.0062))
        t_ = bpy.context.object; t_.rotation_euler = (random.uniform(-1.2, 1.2), math.radians(random.uniform(40, 85)), random.uniform(0, 3)); t_.data.materials.append(THR)
grit(X20, 0.0, 0.45, 0.4, 500, 'grit20a')
evtag(X20 + 0.2, -0.22, 0.022, math.radians(-12), 'BEVIS NR. 20', 'genser - merke fjernet')
cams['s20a'] = camera('s20a', (X20 + 0.05, NECK[1] - 0.2, 0.3), (X20, NECK[1] + 0.01, 0.006), 55, (X20, gy, 0.008), 6.3)
lamp('k20a', (X20 - 0.3, NECK[1] + 0.25, 0.45), (X20, NECK[1], 0.0), 14, 0.25, (1.0, 0.82, 0.6)); lamp('f20a', (X20 + 0.4, -0.2, 0.25), (X20, NECK[1], 0), 2.5, 0.6, (0.7, 0.8, 1.0))
lamp('in20a', (X20, NECK[1] - 0.05, 0.22), (X20, gy, 0.005), 4, 0.08, (1.0, 0.85, 0.65))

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
        cams['s20b'] = camera('s20b', tuple(cam_loc), (oc.x, oc.y, zt * 0.6), 40, tuple(hp), 9)
        lamp('in20b', (oc.x, oc.y - heel_back * 0.06, zt + 0.1), tuple(hp), 3, 0.04, (1.0, 0.86, 0.66))
    else:
        cams['s20b'] = camera('s20b', tuple(cam_loc), (oc.x, oc.y, zt * 0.6), 40, tuple(oc), 9)
    log('boot', tuple(round(c, 3) for c in oc))
except Exception as e:
    import traceback; traceback.print_exc(); log('boot failed', e); cams['s20b'] = camera('s20b', (X20b, -0.3, 0.3), (X20b, 0, 0), 50, (X20b, 0, 0), 5.6)
grit(X20b, 0, 0.35, 0.25, 300, 'grit20b')
evtag(X20b + 0.02, -0.13, 0.0008, math.radians(6), 'BEVIS NR. 21', 'sko - merke fjernet')
lamp('k20b', (X20b - 0.25, 0.25, 0.5), (X20b, 0, 0.05), 12, 0.25, (1.0, 0.82, 0.6)); lamp('f20b', (X20b + 0.5, -0.3, 0.25), (X20b, 0, 0.05), 2.5, 0.5, (0.7, 0.8, 1.0))

# ---- 20c: coat turned open: herringbone wool facing, satin lining, inside welt pocket; label ghost and snipped stitches above it ----
X20c = -2.2
WOOLC = pbr('coat_wool', T_WOOL, 6, lin(0x3a322c), 1.8)
LIN = pbr('lining_satin', T_SATIN, 5, lin(0x4a3a2e), 1.3); lbsdf = LIN.node_tree.nodes['Principled BSDF']; lbsdf.inputs['Anisotropic'].default_value = 0.3; lbsdf.inputs['Sheen Weight'].default_value = 0.15
LINU = pbr('lining_unfaded', T_SATIN, 5, lin(0x5c4836), 1.3)
CP = [(-0.2, -0.22), (0.24, -0.22), (0.24, 0.2), (-0.2, 0.2)]
cw = outline_mesh('coat_wool', [(-0.24, -0.25), (0.28, -0.25), (0.28, 0.23), (-0.24, 0.23)], X20c, 0.0, 0.006); planar_uv(cw, 1.0)
body_relief(cw, 0.004, folds=((1.0, 0.1, 0.2, 0.02, 0.006),)); cw.data.materials.append(WOOLC)
sw_ = cw.modifiers.new('t', 'SOLIDIFY'); sw_.thickness = 0.006
lc = outline_mesh('coat_lining', [(-0.15, -0.25), (0.28, -0.25), (0.28, 0.23), (-0.15, 0.23)], X20c, 0.0, 0.004); planar_uv(lc, 1.0)
body_relief(lc, 0.005, folds=((1.0, 0.25, -0.02, 0.012, 0.007), (0.2, 1.0, 0.12, 0.015, 0.005), (1.0, -0.4, -0.18, 0.01, 0.004)))
lc.location.z = 0.008; lc.data.materials.append(LIN); sl2 = lc.modifiers.new('t', 'SOLIDIFY'); sl2.thickness = 0.0015
# welt pocket: two satin-piped lips with a dark slit between them
WELT = pbr('welt_piping', T_SATIN, 8, lin(0x3e2e22), 1.2)
for dy_ in (0.0035, -0.0035):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.0035, depth=0.13, location=(X20c + 0.04, -0.04 + dy_, 0.03)); wl = bpy.context.object
    wl.rotation_euler = (0, math.radians(90), 0); wl.data.materials.append(WELT); bpy.ops.object.transform_apply(rotation=True)
    sk = wl.modifiers.new('sw', 'SHRINKWRAP'); sk.target = lc; sk.wrap_method = 'PROJECT'; sk.use_project_z = True; sk.use_negative_direction = True; sk.offset = 0.0035
bpy.ops.mesh.primitive_plane_add(size=1, location=(X20c + 0.04, -0.04, 0.03)); sl_ = bpy.context.object; sl_.scale = (0.128, 0.0016, 1); bpy.ops.object.transform_apply(scale=True)
sl_.data.materials.append(flat('slit', (0.004, 0.003, 0.003), 0.9)); wrap(sl_, lc, 0.0045, 4)
# label ghost + needle holes + snipped threads
bpy.ops.mesh.primitive_plane_add(size=1, location=(X20c + 0.04, 0.02, 0.04)); gc = bpy.context.object; gc.scale = (0.055, 0.024, 1); bpy.ops.object.transform_apply(scale=True)
planar_uv(gc, 1.0); gc.data.materials.append(LINU); wrap(gc, lc, 0.0004)
for sx_ in (-0.0275, 0.0275):
    for k in range(7):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.00028, depth=random.uniform(0.002, 0.005), location=(X20c + 0.04 + sx_ + random.uniform(-0.001, 0.001), 0.02 + random.uniform(-0.011, 0.011), 0.0)); t_ = bpy.context.object
        t_.rotation_euler = (random.uniform(-1.2, 1.2), math.radians(random.uniform(40, 85)), random.uniform(0, 3)); t_.data.materials.append(THR)
        t_.location.z = 0.008 + 0.0065
grit(X20c, 0, 0.35, 0.3, 300, 'grit20c')
evtag(X20c + 0.17, -0.17, 0.016, math.radians(-8), 'BEVIS NR. 22', 'kåpe - merke fjernet')
cams['s20c'] = camera('s20c', (X20c + 0.1, -0.27, 0.3), (X20c + 0.03, -0.01, 0.01), 50, (X20c + 0.04, 0.0, 0.012), 8)
lamp('k20c', (X20c - 0.3, 0.25, 0.45), (X20c, 0, 0.01), 11, 0.22, (1.0, 0.82, 0.6)); lamp('f20c', (X20c + 0.4, -0.25, 0.2), (X20c, 0, 0.01), 2.5, 0.6, (0.7, 0.8, 1.0))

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
for k in ONLY:
    sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
