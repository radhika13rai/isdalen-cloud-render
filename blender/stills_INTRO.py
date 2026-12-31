# ISDAL v2 — new opening (agreed 2026-12-18): February 1971, sixteen Bergen police officers at her funeral; the police
# photograph it for relatives who never came. Premium winter cemetery in low sun.
# Assets agreed with the user 2026-12-18: Poly Haven CC0 (snowy_cemetery HDRI, snow_02, winter_leaves, mossy_stone_wall,
# fir_tree_01, pine_tree_01, large_iron_gate); Sketchfab: "Tree Without Leaves 01" waffen2009 (CC BY 4.0), "Winter Tree"
# JSLGames (CC BY 4.0, far only), "St George Tombstone" galway3d (CC0), "Speed Graphic Camera" Virtual Museums of
# Małopolska (CC0); earlier props: gravestone_pack (Tardis121), tombstone_old_english (Mikhail Volkov), coffin_plain
# (h8pitts, zinc finish). All placed and scaled only. Cast: scene/chars_funeral (MakeHuman CC0 / CC BY clothes).
import os, sys
_here = os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1]))
_srcF = open(os.path.join(_here, 'stills_F.py')).read()
exec(compile(_srcF[:_srcF.index('# =================== 54')], 'stills_F_head', 'exec'))
import numpy as np

ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['i01', 'i02', 'i03', 'i04', 'i05']
CEM = ('i00a', 'i00b', 'i00c', 'i01', 'i02', 'i03', 'i04', 'i04f', 'i05')
for k in CEM: HDRI[k] = 'snowy_cemetery'
SUN_AZ = math.radians(float(os.environ.get('SUN_AZ', '125')))     # sun behind the officers, to the left: long shadows run toward camera
WORLD.update({k: (0.32, 0.35, 0xdde6f5, 0) for k in CEM})          # darker, colder, overcast (user 2026-12-18)
os.environ.setdefault('EXPO', '-0.15')
rnd = random.Random(1971)

# ---------- snow-cap: every stone, tree and wall gets snow on its upward faces ----------
def snowcap(m, lo=0.55, hi=0.85, amt=1.0):
    b = pbsdf(m)
    if not b or m.get('capped'): return
    nt = m.node_tree; src = base_src(m, b)
    geo = nt.nodes.new('ShaderNodeNewGeometry'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(geo.outputs['Normal'], sep.inputs[0])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 18; nz.inputs['Detail'].default_value = 4
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = lo; mr.inputs['From Max'].default_value = hi
    ad = nt.nodes.new('ShaderNodeMath'); ad.operation = 'ADD'; nt.links.new(sep.outputs['Z'], ad.inputs[0])
    sh = nt.nodes.new('ShaderNodeMath'); sh.operation = 'MULTIPLY_ADD'; nt.links.new(nz.outputs['Fac'], sh.inputs[0]); sh.inputs[1].default_value = 0.3; sh.inputs[2].default_value = -0.15
    nt.links.new(sh.outputs[0], ad.inputs[1]); nt.links.new(ad.outputs[0], mr.inputs['Value'])
    fm = nt.nodes.new('ShaderNodeMath'); fm.operation = 'MULTIPLY'; fm.inputs[1].default_value = amt; nt.links.new(mr.outputs['Result'], fm.inputs[0])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; nt.links.new(fm.outputs[0], mx.inputs['Factor'])
    if src: nt.links.new(src, mx.inputs[6])
    else: mx.inputs[6].default_value = b.inputs['Base Color'].default_value[:]
    mx.inputs[7].default_value = (0.86, 0.89, 0.95, 1); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    rl = b.inputs['Roughness'].links; rm = nt.nodes.new('ShaderNodeMix'); rm.data_type = 'FLOAT'; nt.links.new(fm.outputs[0], rm.inputs['Factor'])
    if rl: nt.links.new(rl[0].from_socket, rm.inputs[2])
    else: rm.inputs[2].default_value = b.inputs['Roughness'].default_value
    rm.inputs[3].default_value = 0.75; nt.links.new(rm.outputs[0], b.inputs['Roughness']); m['capped'] = 1
def cap_all(objs, **kw):
    for o in objs:
        for m in o.data.materials: snowcap(m, **kw)

# ---------- ground: real snow with relief, trodden darker around the grave ----------
T_SNOW = ph_tex('snow_02', '2k'); T_LEAF = ph_tex('winter_leaves', '2k'); T_WALL = ph_tex('mossy_stone_wall', '2k'); T_SOIL = ph_tex('brown_mud_leaves_01', '2k')
bpy.ops.mesh.primitive_grid_add(x_subdivisions=260, y_subdivisions=260, size=70, location=(0, 8, 0)); G = bpy.context.object; G.name = 'cem_ground'
for v in G.data.vertices:
    x, y = v.co.x, v.co.y + 8
    h = 0.06 * noise.noise(Vector((x * 0.18, y * 0.18, 0.3))) + 0.025 * noise.noise(Vector((x * 0.9, y * 0.9, 1.7)))
    r = math.hypot(x / 2.2, y / 1.6)
    h *= min(1.0, max(0.0, (r - 1.0) / 1.5)) * 0.8 + 0.2                    # flatter, trodden ring round the grave
    v.co.z = h
for p in G.data.polygons: p.use_smooth = True
Mg = pbr('cem_snow', T_SNOW, 22, None, rough_mul=1.0, bump=0.5); nt = Mg.node_tree; b = pbsdf(Mg)
# trodden mask: grey-blue compacted snow with leaf litter showing near the grave and along the path
Ml = pbr('cem_leaf', T_LEAF, 22, None, rough_mul=1.0)
tc = nt.nodes.new('ShaderNodeTexCoord'); sepo = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sepo.inputs[0])
d1 = nt.nodes.new('ShaderNodeMath'); d1.operation = 'MULTIPLY'; d1.inputs[1].default_value = 1 / 2.6; nt.links.new(sepo.outputs['X'], d1.inputs[0])
d2 = nt.nodes.new('ShaderNodeMath'); d2.operation = 'ADD'; d2.inputs[1].default_value = 8.0; nt.links.new(sepo.outputs['Y'], d2.inputs[0])
d3 = nt.nodes.new('ShaderNodeMath'); d3.operation = 'MULTIPLY'; d3.inputs[1].default_value = 1 / 2.4; nt.links.new(d2.outputs[0], d3.inputs[0])
cmb = nt.nodes.new('ShaderNodeCombineXYZ'); nt.links.new(d1.outputs[0], cmb.inputs[0]); nt.links.new(d3.outputs[0], cmb.inputs[1])
ln = nt.nodes.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; nt.links.new(cmb.outputs[0], ln.inputs[0])
nz2 = nt.nodes.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 3.0; nz2.inputs['Detail'].default_value = 8; nt.links.new(tc.outputs['Object'], nz2.inputs[0])
ad2 = nt.nodes.new('ShaderNodeMath'); ad2.operation = 'MULTIPLY_ADD'; nt.links.new(nz2.outputs['Fac'], ad2.inputs[0]); ad2.inputs[1].default_value = 0.9; nt.links.new(ln.outputs[0], ad2.inputs[2])
mk = nt.nodes.new('ShaderNodeMapRange'); mk.inputs['From Min'].default_value = 1.5; mk.inputs['From Max'].default_value = 1.0; nt.links.new(ad2.outputs[0], mk.inputs['Value'])
src_s = base_src(Mg, b); leafc = base_src(Ml, pbsdf(Ml))
trod = nt.nodes.new('ShaderNodeMix'); trod.data_type = 'RGBA'; trod.inputs[7].default_value = (*lin(0xb4bac4), 1)
nt.links.new(src_s, trod.inputs[6]); nt.links.new(mk.outputs['Result'], trod.inputs['Factor'])
# leaf litter only where the trodden mask is strongest and the noise is high
lm = nt.nodes.new('ShaderNodeMath'); lm.operation = 'MULTIPLY'; nt.links.new(mk.outputs['Result'], lm.inputs[0]); nt.links.new(nz2.outputs['Fac'], lm.inputs[1])
lr = nt.nodes.new('ShaderNodeMapRange'); lr.inputs['From Min'].default_value = 0.6; lr.inputs['From Max'].default_value = 0.72; nt.links.new(lm.outputs[0], lr.inputs['Value'])
lt = tex_node(nt, T_LEAF['diff'], 'sRGB'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (22, 22, 22)
uvn = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(uvn.outputs['UV'], mp.inputs[0]); nt.links.new(mp.outputs[0], lt.inputs[0])
leaf = nt.nodes.new('ShaderNodeMix'); leaf.data_type = 'RGBA'; nt.links.new(lr.outputs['Result'], leaf.inputs['Factor']); nt.links.new(trod.outputs[2], leaf.inputs[6]); nt.links.new(lt.outputs['Color'], leaf.inputs[7])
nt.links.new(leaf.outputs[2], b.inputs['Base Color'])
b.inputs['Subsurface Weight'].default_value = 0.25; b.inputs['Subsurface Radius'].default_value = (0.9, 0.95, 1.0)
b.inputs['Coat Weight'].default_value = 0.05            # faint crystalline glint in the low sun
G.data.materials.append(Mg)

# ---------- the grave: a real cut in the ground, earth walls, the mound, planks, straps, the zinc coffin ----------
PW, PL, PD = 1.05, 2.3, 1.4
cut = bpy.data.objects.new('pitcut', bpy.data.meshes.new('pitcut')); sc.collection.objects.link(cut)
import bmesh as _bm
bm_ = _bm.new(); _bm.ops.create_cube(bm_, size=1.0); bm_.to_mesh(cut.data); bm_.free()
cut.scale = (PL, PW, PD * 2); cut.location = (0, 0, 0); cut.hide_render = True; cut.display_type = 'WIRE'
bo = G.modifiers.new('pit', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = cut; bo.solver = 'EXACT'
SOIL = pbr('cem_soil', T_SOIL, 1.5, lin(0x6a5444), rough_mul=1.0)
for (cx, cy, sx, sy) in ((0, PW / 2, PL, 0.02), (0, -PW / 2, PL, 0.02), (PL / 2, 0, 0.02, PW), (-PL / 2, 0, 0.02, PW)):
    box('pitwall', (cx, cy, -PD / 2), (sx, sy, PD), SOIL)
box('pitfloor', (0, 0, -PD + 0.01), (PL, PW, 0.02), SOIL)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(0, 1.75, -0.05)); MD = bpy.context.object; MD.name = 'mound'
MD.scale = (1.7, 0.7, 0.32)
for v in MD.data.vertices: v.co += v.co.normalized() * (0.12 * noise.noise(v.co * 2.2) + 0.05 * noise.noise(v.co * 7.0))
for p in MD.data.polygons: p.use_smooth = True
MD.data.materials.append(SOIL); snowcap(SOIL, lo=0.72, hi=0.95, amt=0.85)
PLANK = pbr('plank', ph_tex('weathered_planks', '2k'), 1.0, lin(0x8a7a66))
for dx in (-0.55, 0.55): box('plank', (dx, 0, 0.02), (0.15, PW + 0.8, 0.035), PLANK)
CF = glb('coffin_plain.glb'); exec(open(os.path.join(_here, 'zinc_mat.py')).read())
ZINC = zinc_material()     # weathered zinc: spangle, white oxide, streaks (user 2026-12-31: the plain grey read as nothing)
HANDLE = flat('handle_iron', lin(0x3a3631), 0.55); HANDLE.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1.0     # dark aged iron, not glowing pink
for o in CF:
    for i, m in enumerate(o.data.materials):
        if m: o.data.materials[i] = HANDLE if 'handle' in m.name.lower() else ZINC
cout, clo, chi = place(CF, (0, 0, 0.038), 0, size=2.0)
if chi.x - clo.x < chi.y - clo.y:
    for o in cout: o.matrix_world = Matrix.Rotation(math.radians(90), 4, 'Z') @ o.matrix_world
    bpy.context.view_layer.update(); clo, chi = group_bbox(cout)
snowcap(ZINC, lo=0.8, hi=0.97, amt=0.6)                     # a dusting of fresh snow on the lid
STRAP = flat('strap', lin(0x4a3c2c), 0.85)
for dx in (-0.6, 0.6):                                       # lowering ropes coiled on the snow at each side
    for sy in (-1, 1): box('strapend', (dx, sy * (PW / 2 + 0.3), 0.006), (0.05, 0.45, 0.008), STRAP)

# ---------- headstones: rows of varied, aged stones (pack + Victorian + scanned ledger), snow on every top ----------
GP = glb('gravestone_pack.glb'); GV = sorted(GP, key=lambda o: o.name)
TS = glb('tombstone_old_english.glb'); LG = glb('ledger_stgeorge.glb')
STONES = []
for row, yy in enumerate((-4.5, 6.0, 9.0, 12.0, 15.5, 19.0)):
    for i in range(-6, 7):
        if row == 0 and abs(i) < 3: continue                          # keep the near row open in front of the grave
        if row == 1 and abs(i) < 4: continue                          # the officers stand here
        x = i * 2.6 + rnd.uniform(-0.5, 0.5); y = yy + rnd.uniform(-0.35, 0.35)
        if rnd.random() < 0.12: continue
        z = 0.2 * noise.noise(Vector((x * 0.18, (y + 8) * 0.18, 0.3))) * 0.3
        if rnd.random() < 0.1:
            STONES += place(TS, (x, y, -0.05), math.radians(rnd.uniform(-8, 8)), size=1.1 + rnd.uniform(-0.1, 0.2), axis=2)[0]
        else:
            v = GV[rnd.randrange(len(GV))]
            o_ = place([v], (x, y, -0.06), math.radians(rnd.uniform(-7, 7)), size=0.85 + rnd.uniform(-0.15, 0.45), axis=2)[0]
            for q in o_: q.rotation_euler.x += math.radians(rnd.uniform(-3, 3))                    # old stones lean a little
            STONES += o_
STONES += place(LG, (-4.6, 1.6, -0.12), math.radians(4), size=2.2, axis=1)[0]                       # the scanned ledger stone beside her grave
cap_all(STONES, lo=0.6, hi=0.9)

# ---------- trees: bare broadleaves near the grave, spruce and pine behind ----------
TB = glb('tree_bare_waffen.glb'); TW = glb('tree_winter_jsl.glb')
TREES = []
for (x, y, h, rz) in ((-6.5, 4.5, 11.0, 20), (7.5, 7.5, 13.0, 140), (-11, 13, 12.0, 250), (12.5, 16, 10.5, 75), (-2.5, 24, 14.0, 310), (4.5, 27, 12.5, 200)):
    TREES += place(TB, (x, y, -0.1), math.radians(rz), size=h, axis=2)[0]
for (x, y, h, rz) in ((-18, 30, 9, 30), (19, 33, 10, 160), (0, 38, 8, 90)):
    TREES += place(TW, (x, y, -0.1), math.radians(rz), size=h, axis=2)[0]
FIR = ph_model('fir_tree_01', '2k'); PINE = ph_model('pine_tree_01', '2k')
fv = variants(FIR, r'(\d+)$'); pv = variants(PINE, r'(\d+)$')
for i, (x, y) in enumerate(((-16, 22), (-9, 30), (9, 31), (16, 24), (-22, 12), (23, 14), (-4, 34), (5, 36))):
    src_ = list((fv if i % 2 == 0 else pv).values())[i % max(1, len(fv if i % 2 == 0 else pv))]
    TREES += place(src_, (x, y, -0.1), math.radians(rnd.uniform(0, 360)), size=rnd.uniform(11, 16), axis=2)[0]
cap_all(TREES, lo=0.75, hi=0.95, amt=0.7)

# ---------- the old stone wall and the iron gate ----------
def wall(a, b_, h=1.15, t=0.55):
    a, b_ = Vector(a), Vector(b_); d = b_ - a; L = d.length; c = (a + b_) / 2
    w = box('wall', (c.x, c.y, h / 2 - 0.05), (L, t, h), pbr('wall', T_WALL, 1.0)); w.rotation_euler.z = math.atan2(d.y, d.x)
    bpy.ops.object.select_all(action='DESELECT'); w.select_set(True); bpy.context.view_layer.objects.active = w
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    u = w.data.uv_layers.active or w.data.uv_layers.new()
    for poly in w.data.polygons:                              # world-scale box UVs so the stones are life size
        for li in poly.loop_indices:
            co = w.data.vertices[w.data.loops[li].vertex_index].co; n = poly.normal
            u.data[li].uv = (co.y, co.z) if abs(n.x) > 0.5 else ((co.x, co.z) if abs(n.y) > 0.5 else (co.x, co.y))
    bv = w.modifiers.new('bev', 'BEVEL'); bv.width = 0.06; bv.segments = 3
    for m in w.data.materials: snowcap(m, lo=0.7, hi=0.92)
    return w
wall((-26, 26), (-3.0, 26)); wall((3.0, 26), (26, 26)); wall((-26, -12), (-26, 26)); wall((26, -12), (26, 26))
GT = ph_model('large_iron_gate', '2k'); gout = place(GT, (0, 26, 0), 0, size=6.0, axis=0)[0]

# ---------- low winter sun matched to the photographed sky ----------
def hdri_sun(aid, rot_deg):
    if aid not in HD_IMG: HD_IMG[aid] = bpy.data.images.load(ph_hdri(aid, '2k'))
    im = HD_IMG[aid]; w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    lum = px[..., 0] * 0.2126 + px[..., 1] * 0.7152 + px[..., 2] * 0.0722; j, i = np.unravel_index(np.argmax(lum), lum.shape)
    u, v = (i + 0.5) / w, (j + 0.5) / h; phi = (u - 0.5) * 2 * math.pi; th = (v - 0.5) * math.pi
    d = Vector((-math.cos(phi) * math.cos(th), math.sin(phi) * math.cos(th), math.sin(th)))
    return Matrix.Rotation(-math.radians(rot_deg), 3, 'Z') @ d, float(lum[j, i])
d0, peak = hdri_sun('snowy_cemetery', 0)
az0 = math.atan2(d0.y, d0.x); rot = math.degrees(SUN_AZ - az0)
for k in CEM: WORLD[k] = (WORLD[k][0], WORLD[k][1], WORLD[k][2], -rot)
dS, _ = hdri_sun('snowy_cemetery', -rot); log('sun dir', tuple(round(c, 3) for c in dS), 'elev', round(math.degrees(math.asin(dS.z)), 1), 'peak', peak, 'rot', round(rot, 1))
sd = bpy.data.lights.new('sun', 'SUN'); sd.energy = float(os.environ.get('SUN_E', '1.1')); sd.angle = math.radians(9.0); sd.color = (0.95, 0.9, 0.85)     # veiled sun: soft, weak shadows
so = bpy.data.objects.new('sun', sd); sc.collection.objects.link(so); so.rotation_euler = (-dS).to_track_quat('-Z', 'Y').to_euler()
# winter air: faint haze so the far trees and wall sit back
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 10, 6)); hz = bpy.context.object; hz.name = 'haze'; hz.scale = (70, 70, 14)
hm = bpy.data.materials.new('haze'); hm.use_nodes = True; hn = hm.node_tree; hn.nodes.remove(hn.nodes['Principled BSDF'])
vs = hn.nodes.new('ShaderNodeVolumePrincipled'); vs.inputs['Density'].default_value = float(os.environ.get('HAZE', '0.004')); vs.inputs['Color'].default_value = (0.75, 0.8, 0.88, 1)
hn.links.new(vs.outputs[0], hn.nodes['Material Output'].inputs['Volume']); hz.data.materials.append(hm)

# ---------- sixteen officers in two loose rows behind the grave, facing it; the photographer front right ----------
CHARS = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'chars_funeral')
VAR = [f'pol_{i}' for i in range(1, 17)]                  # sixteen different men (user 2026-12-18)
SRC = {}
def legs_together(a_):                                       # standing at attention, feet close, not the A-pose straddle
    for s_, sg in (('l', 1), ('r', -1)):
        aim(a_, f'thigh_{s_}', cdir(a_, sg * 0.035, 0.0, -1)); aim(a_, f'calf_{s_}', cdir(a_, sg * 0.01, -0.01, -1))
def officer(name, at, face_to):
    a_, _ = import_cast(name, at, face_to, False)
    arms_down(a_, 'l', 0.03, 0.06, 0.06); arms_down(a_, 'r', 0.03, 0.06, 0.06); legs_together(a_)
    for o in objs_of(a_):
        if 'trench' in o.name.lower():
            for m in o.data.materials: tint_mat(m, lin(rnd.choice((0x22252b, 0x1c2230, 0x2a2826))), 0.45, 1.0)
        for m in o.data.materials:
            if any(k in m.name.lower() for k in ('cap', 'coat', 'uniform', 'jacket')): snowcap(m, lo=0.9, hi=0.99, amt=0.25)
    return a_
OFF = []
order = [0, 7, 2, 10, 4, 13, 6, 15, 8, 1, 11, 3, 14, 5, 9, 12]     # mix the builds along each row
spots = []
for i in range(8): spots.append((-3.5 + i * 1.0 + rnd.uniform(-0.08, 0.08), 2.75 + 0.25 * ((i - 3.5) / 3.5) ** 2 + rnd.uniform(-0.06, 0.06)))
for i in range(8): spots.append((-3.0 + i * 0.86 + rnd.uniform(-0.08, 0.08), 3.75 + 0.3 * ((i - 3.5) / 3.5) ** 2 + rnd.uniform(-0.06, 0.06)))
exec(compile(open(os.path.join(_here, 'v5_cast.py')).read(), 'v5_cast', 'exec'))
if UC:      # user's own cast (2026-12-30): 15 constables (M/1963 winter coat) and the police chief, heads bowed
    # memory: 4 posed constables, each shown 3-4 times as a collection instance (16 full copies overfill a 16 GB runner)
    CON = uc_load('constable.blend', light=True); CHF = uc_load('police_chief.blend', light=True); hr_ = random.Random(16)
    VARS = []
    for v_ in range(4):
        a_ = uc_place(CON if v_ == 0 else uc_copy(CON), (0.0, 0.0), (0.0, -5.0), f'offv{v_}')
        L_ = cdir(a_, 1, 0, 0)
        turn(a_, 'neck', L_, math.radians(hr_.uniform(6, 14))); turn(a_, 'head', L_, math.radians(hr_.uniform(4, 12)))
        turn(a_, 'head', Vector((0, 0, 1)), math.radians(hr_.uniform(-6, 6)))
        col_ = bpy.data.collections[f'offv{v_}']; bpy.context.scene.collection.children.unlink(col_); VARS.append(col_)
    for n_, (x, y) in enumerate(spots):
        if n_ == 3:
            a_ = uc_place(CHF, (x, y), (x * 0.25, -2.0), 'chief'); L_ = cdir(a_, 1, 0, 0)
            turn(a_, 'neck', L_, math.radians(8)); turn(a_, 'head', L_, math.radians(8)); OFF.append(a_); continue
        e_ = bpy.data.objects.new(f'off_{n_}', None); e_.instance_type = 'COLLECTION'; e_.instance_collection = VARS[n_ % 4]
        bpy.context.scene.collection.objects.link(e_); d_ = Vector((x * 0.25, -2.0)) - Vector((x, y))
        e_.location = (x, y, 0.0); e_.rotation_euler.z = math.atan2(d_.y, d_.x) + math.pi / 2; e_.scale = (rnd.uniform(0.97, 1.03),) * 3
    log('uc officers: 4 posed constables instanced + chief')
    PRI = uc_load('priest.blend', light=True); PRIEST = uc_place(PRI, (-1.6, 0.9), (0.0, 0.0), 'priest')     # Catholic rite: the priest at the head of the grave
    turn(PRIEST, 'head', cdir(PRIEST, 1, 0, 0), math.radians(10))
else:
  for n_, (x, y) in enumerate(spots):
    OFF.append(officer(VAR[order[n_]], (x, y), (x * 0.25, -2.0)))
PH = None
if need('i04', 'i04f', 'i05'):
    if UC:      # the user's younger detective is the police photographer
        PH = uc_place(uc_load('detective_younger.blend'), (2.2, -3.6), (0.2, 3.0), 'photog')
        for s_ in ('L', 'R'):
            sg = 1 if s_ == 'L' else -1
            uc_aim(PH, f'uarm.{s_}', cdir(PH, sg * 0.25, 0.35, -0.9)); uc_aim(PH, f'farm.{s_}', cdir(PH, -sg * 0.35, 0.9, 0.35)); uc_aim(PH, f'hand.{s_}', cdir(PH, -sg * 0.3, 0.9, 0.2))
        SG = glb('speed_graphic.glb'); nb = uc_head(PH, 'neck')
    else:
      PH, _ = import_cast('photog', (2.2, -3.6), (0.2, 3.0), False); legs_together(PH)
      for o in objs_of(PH):
        if 'trench' in o.name.lower():
            for m in o.data.materials: tint_mat(m, lin(0x2c2a28), 0.45, 1.0)
      for s in ('l', 'r'):
        sg = 1 if s == 'l' else -1
        aim(PH, f'upperarm_{s}', cdir(PH, sg * 0.25, 0.35, -0.9)); aim(PH, f'lowerarm_{s}', cdir(PH, -sg * 0.35, 0.9, 0.35)); aim(PH, f'hand_{s}', cdir(PH, -sg * 0.3, 0.9, 0.2))
      bpy.context.view_layer.update()
      SG = glb('speed_graphic.glb'); nb = PH.matrix_world @ PH.data.bones['neck_01'].head_local
    fwd_ = (Vector((0.2, 3.0, 0)) - Vector((2.2, -3.6, 0))).normalized()
    sgo, slo, shi = place(SG, (nb.x + fwd_.x * 0.28, nb.y + fwd_.y * 0.28, nb.z - 0.42), math.atan2(fwd_.y, fwd_.x) - math.radians(90), size=0.36, axis=2)
    FLASH_AT = Vector(((slo.x + shi.x) / 2, (slo.y + shi.y) / 2, shi.z - 0.04))
    FLASH_AT = FLASH_AT + Vector((0, 0, 0.22))               # bulb reflector sits above the camera body, at head height
    fl = lamp('flash', FLASH_AT + fwd_ * 0.05, Vector((0.2, 3.2, 1.3)), 0.0, 0.08, (0.92, 0.95, 1.0), 'SPOT')
    bpy.data.lights['flash'].spot_size = math.radians(42); bpy.data.lights['flash'].spot_blend = 0.6
    LENS = Vector(((slo.x + shi.x) / 2, (slo.y + shi.y) / 2, slo.z + (shi.z - slo.z) * 0.45)) + fwd_ * 0.12


# ---------- trodden path from the gate to the grave and footprints round it (user 2026-12-18) ----------
def ground_z(x, y):                                           # same relief formula as the ground grid (ignores people and stones)
    h = 0.06 * noise.noise(Vector((x * 0.18, y * 0.18, 0.3))) + 0.025 * noise.noise(Vector((x * 0.9, y * 0.9, 1.7)))
    r = math.hypot(x / 2.2, y / 1.6)
    return h * (min(1.0, max(0.0, (r - 1.0) / 1.5)) * 0.8 + 0.2)
SLUSH = bpy.data.materials.new('slush'); SLUSH.use_nodes = True; sb_ = pbsdf(SLUSH)
sb_.inputs['Base Color'].default_value = (*lin(0x8d939c), 1); sb_.inputs['Roughness'].default_value = 0.55
sb_.inputs['Subsurface Weight'].default_value = 0.1
snt = SLUSH.node_tree; bmp = snt.nodes.new('ShaderNodeBump'); bn = snt.nodes.new('ShaderNodeTexNoise'); bn.inputs['Scale'].default_value = 40; bn.inputs['Detail'].default_value = 6
snt.links.new(bn.outputs['Fac'], bmp.inputs['Height']); bmp.inputs['Strength'].default_value = 0.35; snt.links.new(bmp.outputs['Normal'], sb_.inputs['Normal'])
DENT = bpy.data.materials.new('footprint'); DENT.use_nodes = True; db_ = pbsdf(DENT)
db_.inputs['Base Color'].default_value = (*lin(0x9aa3b0), 1); db_.inputs['Roughness'].default_value = 0.7
bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1, location=(0, 0, -50)); FP = bpy.context.object; FP.name = 'fp_src'
FP.scale = (0.13, 0.055, 0.02); FP.data.materials.append(DENT)
for p_ in FP.data.polygons: p_.use_smooth = True
def footprint(x, y, ang):
    o = FP.copy(); sc.collection.objects.link(o); o.location = (x, y, ground_z(x, y) - 0.014); o.rotation_euler.z = ang
fr = random.Random(7)
# path: gate (0, 26) to the officers' rows; a walked strip of grey slush with prints along it
for i in range(140):
    t = i / 139.0; y = 25.0 - t * 20.0; x = 0.35 * math.sin(t * 5.0) + fr.uniform(-0.45, 0.45)
    footprint(x, y, math.radians(90 + fr.uniform(-25, 25)))
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 15.0, 0)); PA = bpy.context.object; PA.name = 'path_slush'; PA.scale = (1.3, 20.5, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
sub = PA.modifiers.new('sub', 'SUBSURF'); sub.subdivision_type = 'SIMPLE'; sub.levels = 6; sub.render_levels = 6
bpy.ops.object.modifier_apply(modifier='sub')
for v in PA.data.vertices:
    v.co.z = ground_z(v.co.x, v.co.y + 15.0) + 0.004
    v.co.x *= 1.0 + 0.35 * noise.noise(Vector((0, (v.co.y + 15) * 0.3, 2.0)))
PA.data.materials.append(SLUSH)
# prints all round the grave where people stood and walked, avoiding the pit
for i in range(260):
    a = fr.uniform(0, math.tau); r = fr.uniform(1.0, 4.2); x = 2.6 * r / 2.0 * math.cos(a); y = 1.7 * r / 1.6 * math.sin(a) + 1.2
    if abs(x) < PL / 2 + 0.25 and abs(y) < PW / 2 + 0.25: continue
    footprint(x, y, fr.uniform(0, math.tau))

# ---------- falling snow, real 3D flakes at every depth ----------
SNOWS = [snowfall('snow_far', (0, 8, 0), (40, 40, 9), 22000, 0.0055, 11), snowfall('snow_near', (0, -2, 0), (14, 9, 4), 5000, 0.0035, 12)]
for e_ in SNOWS:
    f_ = bpy.data.objects[e_.name + '_flake']; f_.modifiers.new('round', 'SUBSURF').levels = 1
    for m in f_.data.materials: pbsdf(m).inputs['Emission Strength'].default_value = 0.08

# ---------- wool: sheen and fine weave on every coat, tunic and cap ----------
def woolify(m):
    b = pbsdf(m)
    if not b or m.get('wool'): return
    nt = m.node_tree; b.inputs['Sheen Weight'].default_value = 0.35; b.inputs['Sheen Roughness'].default_value = 0.55
    b.inputs['Roughness'].default_value = max(0.8, b.inputs['Roughness'].default_value) if not b.inputs['Roughness'].links else b.inputs['Roughness'].default_value
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.12; bp.inputs['Distance'].default_value = 0.002
    tw = nt.nodes.new('ShaderNodeTexWave'); tw.inputs['Scale'].default_value = 260; tw.inputs['Distortion'].default_value = 3; tw.inputs['Detail'].default_value = 2
    tn = nt.nodes.new('ShaderNodeTexNoise'); tn.inputs['Scale'].default_value = 900; mx = nt.nodes.new('ShaderNodeMath'); mx.operation = 'ADD'
    nt.links.new(tw.outputs['Fac'], mx.inputs[0]); nt.links.new(tn.outputs['Fac'], mx.inputs[1]); nt.links.new(mx.outputs[0], bp.inputs['Height'])
    nl = b.inputs['Normal'].links
    if nl: nt.links.new(nl[0].from_socket, bp.inputs['Normal'])
    nt.links.new(bp.outputs['Normal'], b.inputs['Normal']); m['wool'] = 1
for a_ in ([] if UC else OFF + ([PH] if PH is not None else [])):     # the user's cast keeps its own fabrics
    for o in objs_of(a_):
        for m in o.data.materials:
            if m and any(k in m.name.lower() for k in ('coat', 'uniform', 'jacket', 'pants', 'cap', 'trench', 'fedora', 'tie')): woolify(m)

# ---------- heads bowed a little, each man slightly differently ----------
hr = random.Random(16)
for a_ in ([] if UC else OFF):
    L = cdir(a_, 1, 0, 0)
    turn(a_, 'neck_01', L, math.radians(hr.uniform(6, 14))); turn(a_, 'head', L, math.radians(hr.uniform(4, 12)))
    turn(a_, 'head', Vector((0, 0, 1)), math.radians(hr.uniform(-6, 6)))

# ---------- cameras ----------
OC = Vector((0, 3.2, 1.45))
cams['i01'] = camera('i01', (0.35, -8.2, 1.55), (0.0, 3.2, 1.35), 45, (0, 3.0, 1.4), 5.6)                 # front: the sixteen, the grave between us
cams['i02'] = camera('i02', (-7.6, -3.4, 0.45), (0.3, 0.8, 0.55), 85, (0, 0, 0.3), 1.4)               # low side: the grave sharp, officers soft
cams['i03'] = camera('i03', (-0.95, -1.75, 1.35), (0.05, 0.05, 0.12), 45, (0, 0, 0.25), 4.0)               # close on the grave: coffin on the planks
cams['i04'] = camera('i04', (3.6, -8.8, 1.75), (0.6, 2.6, 1.25), 35, (2.2, -3.6, 1.4), 8.0)                # wide: photographer front right, back to us
# three silent angles (user 2026-12-19), shown as a reel with black between them
cams['i00a'] = camera('i00a', (-10.0, -13.0, 10.0), (0.0, 4.0, 0.6), 35, (0, 2.0, 1.0), 8.0)           # A: high and wide over the whole snowy cemetery
cams['i00b'] = camera('i00b', (0.35, 27.3, 1.55), (0.0, 3.2, 1.2), 85, (0, 3.5, 1.2), 5.6)             # B: from outside, through the iron gate
cams['i00c'] = camera('i00c', (0.35, 5.3, 0.28), (0.15, 0.0, 0.3), 50, (0.25, 3.8, 0.15), 2.0)          # C: low behind the officers' boots, coffin soft beyond
if PH is not None:
    cams['i05'] = camera('i05', tuple(LENS), tuple(LENS + (OC - LENS).normalized() * 10), 50, tuple(OC), 11.0)   # the photograph itself
    # flash moment (user 2026-12-18): close on the Speed Graphic from beside his right shoulder, not the whole photographer
    rgt_ = Vector((fwd_.y, -fwd_.x, 0)); SGC = Vector(((slo.x + shi.x) / 2, (slo.y + shi.y) / 2, (slo.z + shi.z) / 2))
    # plain dark felt on his hat: the asset's patchy texture read as torn snow from above (user 2026-12-18)
    FELT = flat('felt', lin(0x1e1d1f), 0.85)
    for o in ([] if UC else objs_of(PH)):
        if any(t in o.name.lower() for t in ('hat', 'fedora', 'trilby')):
            o.data.materials.clear(); o.data.materials.append(FELT); woolify(FELT) if 'woolify' in globals() else None
    # over his right shoulder, looking down past it onto the camera in his hands; his body hides the hands
    HD_ = nb + Vector((0, 0, 0.12))
    cams['i04f'] = camera('i04f', tuple(HD_ + rgt_ * 0.17 - fwd_ * 0.3 + Vector((0, 0, 0.13))), tuple(SGC + fwd_ * 1.1 + Vector((0, 0, 0.27))), 28, tuple(SGC), 4.0)     # framed above his hands
    # the flash itself: a bright bulb on the camera's side gun, seen only in the flash frame; the spot light fires from there
    FBP = SGC + rgt_ * ((shi - slo).length * 0.32) + Vector((0, 0, (shi.z - slo.z) * 0.55 + 0.1))     # flash gun raised on its bar
    bpy.data.objects['flash'].location = FBP + fwd_ * 0.04
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.012, location=tuple(FBP)); FB_ = bpy.context.object; FB_.name = 'flashbulb'
    FB_.data.materials.append(emis('flashbulb', (0.95, 0.97, 1.0), 400.0))
# no flakes within 1.6 m of any lens (they read as giant blobs)
import bmesh as _bm2
CAMP = [o.matrix_world.translation.copy() for o in bpy.data.objects if o.type == 'CAMERA']
for e_ in SNOWS:
    bm = _bm2.new(); bm.from_mesh(e_.data); mw = e_.matrix_world
    _bm2.ops.delete(bm, geom=[v for v in bm.verts if min(((mw @ v.co - c) * Vector((1, 1, 0))).length for c in CAMP) < 1.6], context='VERTS')   # a clear column round each lens, so falling snow never reaches it; bm.to_mesh(e_.data); bm.free()
def INTRO_GLARE(on):
  """Fog-glow glare in the compositor; works in Blender 4.5 (scene.node_tree) and 5.x (compositing_node_group)."""
  if bpy.app.version < (5, 0, 0):
    sc.use_nodes = on
    if on and not sc.node_tree.nodes.get('Glare'):
      nt_ = sc.node_tree; rl_ = nt_.nodes.get('Render Layers') or nt_.nodes.new('CompositorNodeRLayers'); co_ = nt_.nodes.get('Composite') or nt_.nodes.new('CompositorNodeComposite')
      gl_ = nt_.nodes.new('CompositorNodeGlare'); gl_.name = 'Glare'; gl_.glare_type = 'FOG_GLOW'; gl_.quality = 'HIGH'; gl_.size = 8; gl_.threshold = 4.0
      nt_.links.new(rl_.outputs['Image'], gl_.inputs['Image']); nt_.links.new(gl_.outputs['Image'], co_.inputs['Image'])
    return
  if not on: sc.compositing_node_group = None; return
  ng = bpy.data.node_groups.get('intro_glare')
  if ng is None:
    ng = bpy.data.node_groups.new('intro_glare', 'CompositorNodeTree'); ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl_ = ng.nodes.new('CompositorNodeRLayers'); go_ = ng.nodes.new('NodeGroupOutput'); gl_ = ng.nodes.new('CompositorNodeGlare')
    for nm, v in (('Type', 'Fog Glow'), ('Quality', 'High'), ('Threshold', 4.0), ('Size', 0.5)):
      if nm in gl_.inputs:
        try: gl_.inputs[nm].default_value = v
        except Exception as e: print('[glare]', nm, e)
    ng.links.new(rl_.outputs['Image'], gl_.inputs['Image']); ng.links.new(gl_.outputs['Image'], go_.inputs[0])
  sc.compositing_node_group = ng
def F_INTRO(k):
    if PH is not None:
        bpy.data.lights['flash'].energy = 5000.0 if k == 'i04f' else 0.0
        for o in [PH] + objs_of(PH) + list(sgo): o.hide_render = k not in ('i04', 'i04f')     # he is only in the wide shot
        FB_.hide_render = k != 'i04f'
        INTRO_GLARE(k == 'i04f')            # a real flash blooms: soft glare round the bulb in the flash frame only
_tail = _src[_src.index('def SHOT_PREP(k):'):_src.index('# camera plan E')]
_tail = _tail.replace("if 'FIG_PREP' in globals() and k in ('s47b', 's52a', 's52b'): FIG_PREP(k)", "F_INTRO(k)")
assert 'F_INTRO(k)' in _tail
if not UC: exec(compile(open(os.path.join(_here, 'v5_mannequin.py')).read(), 'v5_mannequin', 'exec'))
exec(compile(_tail, 'stills_E_tail', 'exec'))

# ---------- motion (user 2026-12-18): a different calm move per shot, cut to the Lewis voice; no zoom-only shots, no 360s ----------
CALM = True; HANDLE = 5; CAP_ORBIT = 9.0; CAP_SLIDE = 0.06
MOVES = {
    'i01':  (9.1, dict(right0=-0.5, right=1.0)),        # slow sideways dolly along the sixteen; near stones slide past
    'i02':  (5.0, dict(up=0.55)),                       # crane up from snow level; the soft officers rise into view
    'i03':  (3.2, dict(orbit=25)),                      # overhead arc round the zinc coffin
    'i04':  (2.0, dict(orbit=-10)),                     # arc round behind the photographer
    'i04f': (1.2, dict(push=0.03)),                     # the flash fires on the first frames
    'i00a': (4.0, dict(dz=-1.2)),                       # A: the crane lowers over the wall
    'i00b': (4.0, dict(right0=-0.3, right=0.6)),        # B: slow slide behind the gate bars
    'i00c': (4.0, dict(right0=-0.15, right=0.3)),       # C: slow slide along the boots
}
_SN = {}
def i_setup(k):
    if not _SN:                                         # falling snow: each box gets a stacked copy above it so the sky never empties
        for e_ in SNOWS:
            hz = max(v.co.z for v in e_.data.vertices); top = e_.copy(); top.name = e_.name + '_top'; sc.collection.objects.link(top)
            fl_ = [c for c in e_.children][0].copy(); sc.collection.objects.link(fl_); fl_.parent = top; fl_.location = (0, 0, 0)
            top.location = e_.location + Vector((0, 0, hz)); _SN[e_.name] = [(e_, e_.location.copy()), (top, top.location.copy())]
def i_hook(k, t):
    for lst in _SN.values():
        for o, l0 in lst: o.location = l0 + Vector((0.06 * t, 0.02 * t, -0.45 * t))
    if k == 'i04f' and PH is not None:                  # a real flash: full burst on the first frames, gone in a third of a second
        w = 0.0 if t < 0 else math.exp(-t / 0.09)
        bpy.data.lights['flash'].energy = 5000.0 * w; FB_.hide_render = w < 0.02
        FB_.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 400.0 * w
ANIM_SETUP = globals().get('ANIM_SETUP', []) + [i_setup]
ANIM_HOOKS = globals().get('ANIM_HOOKS', []) + [i_hook]
if os.environ.get('ANIM'):
    exec(open(os.path.join(_here, 'anim_moves.py')).read())
