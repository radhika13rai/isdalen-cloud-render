# ISDAL v2 — Section F stills (shots 54–59b): archive, cemetery in snow, lab, jaw, 1940s street, DNA screen.
# Reuses the Section E base (helpers, cast import, render settings) from stills_E.py.
# Assets agreed with the user 2026-12-16: Poly Haven CC0 models/HDRIs placed and scaled only; Sketchfab CC BY 4.0
# props in scene/props (CREDITS.txt): jaw_mandible (jagake; gold crowns/fillings painted to match the case photo),
# gravestone_pack (Tardis121), tombstone_old_english (Mikhail Volkov), coffin_plain (h8pitts; zinc finish),
# crucifix_standing (The Hunt Museum), tooth_molar (University of Dundee, School of Dentistry).
import os, sys
_here = os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1]))
_src = open(os.path.join(_here, 'stills_E.py')).read()
exec(compile(_src[:_src.index('# =================== 39:')], 'stills_E_head', 'exec'))
import numpy as np

ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['s54', 's55a', 's55b', 's55c', 's56a', 's56b', 's57a', 's58a', 's58c', 's59a', 's59b']
HDRI.update({'s54': 'abandoned_workshop', 's55a': 'abandoned_workshop', 's56a': 'abandoned_workshop',
             's55b': 'snowy_cemetery', 's55c': 'snowy_cemetery', 's59b': 'snowy_cemetery',
             's56b': 'machine_shop_02', 's57a': 'machine_shop_02', 's58a': 'machine_shop_02', 's58c': 'blaubeuren_church_square', 's59a': 'machine_shop_02'})
WORLD.update({'s54': (0.03, 0.3, 0xc8d8ff, 0), 's55a': (0.03, 0.3, 0xc8d8ff, 0), 's56a': (0.03, 0.3, 0xc8d8ff, 0),
              's55b': (0.8, 0.45, 0xe0e8ff, 0), 's55c': (0.45, 0.45, 0xe0e8ff, 40), 's59b': (0.6, 0.45, 0xe0e8ff, 200),
              's56b': (0.02, 0.2, 0xd0e0ff, 0), 's57a': (0.02, 0.2, 0xd0e0ff, 0), 's58a': (0.0, 0.0, 0xffffff, 0),
              's58c': (0.7, 0.35, 0xd8e0f0, 110), 's59a': (0.003, 0.2, 0xd0e0ff, 0)})

def emis(name, rgb, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Emission Color'].default_value = (*rgb, 1); b.inputs['Emission Strength'].default_value = strength; return m
def metal(name, rgb, rough):
    m = flat(name, rgb, rough); m.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1.0; return m
def noisy(name, rgb, dark, rough, scale=30.0, amt=0.35):
    m = flat(name, rgb, rough); nt = m.node_tree; b = nt.nodes['Principled BSDF']
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 6
    tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], n.inputs[0])
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = 0.3; cr.color_ramp.elements[0].color = (*rgb, 1)
    cr.color_ramp.elements[1].position = 0.75; cr.color_ramp.elements[1].color = (*[a * (1 - amt) + d * amt for a, d in zip(rgb, dark)], 1)
    nt.links.new(n.outputs[0], cr.inputs[0]); nt.links.new(cr.outputs[0], b.inputs['Base Color']); return m
def box(name, c, dims, m, rotz=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object; o.name = name; o.scale = dims; o.rotation_euler = (0, 0, rotz)
    o.data.materials.append(m); return o
def snowfall(name, c, size, n, r, seed=7):
    """falling snow: tiny emissive-white spheres instanced on random verts in a box (the box drops slowly in the motion pass)"""
    rnd = random.Random(seed); me = bpy.data.meshes.new(name)
    me.from_pydata([(rnd.uniform(-size[0] / 2, size[0] / 2), rnd.uniform(-size[1] / 2, size[1] / 2), rnd.uniform(0, size[2])) for _ in range(n)], [], [])
    em = bpy.data.objects.new(name, me); sc.collection.objects.link(em); em.location = c; em.instance_type = 'VERTS'
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=c); fl = bpy.context.object; fl.name = name + '_flake'
    fm = flat('snowflake', (0.92, 0.94, 1.0), 0.6); fm.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (1, 1, 1, 1)
    fm.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 0.25; fl.data.materials.append(fm); fl.parent = em
    fl.location = (0, 0, 0); return em
SNOW_T = ph_tex('snow_02')
def snow_ground(x, y, s, name):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x, y, 0)); g = bpy.context.object; g.scale = (s, s, 1); g.name = name
    g.data.materials.append(pbr(name, SNOW_T, s / 3, None, rough_mul=1.0)); return g
def dark_figure(arm):
    for o in objs_of(arm):
        if 'body' in o.name.lower() or 'eye' in o.name.lower() or 'brow' in o.name.lower() or 'hair' in o.name.lower(): continue
        for m in o.data.materials:
            if m: tint_mat(m, lin(0x18181c), 0.4, 0.9)

# =================== 54 / 56a: the archive — steel shelving, cardboard boxes, one box labelled ISDAL 1970 ===================
if need('s54', 's56a', 's55a'):
    SH = ph_model('steel_frame_shelves_01', '2k'); BX = ph_model('cardboard_box_01', '2k')
    T_CON = ph_tex('concrete_floor_02')
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 2, 0)); fl = bpy.context.object; fl.scale = (14, 14, 1)
    fl.data.materials.append(pbr('arch_floor', T_CON, 5, lin(0x8a8a88)))
    HSH = 2.2; LV = [f * HSH for f in (0.049, 0.287, 0.526, 0.759)]
    rnd = random.Random(54); hero = None
    for side, xs in (('l', -0.78), ('r', 0.78)):
        for i in range(6):
            yc = -0.6 + i * 1.15
            place(SH, (xs, yc, 0), math.radians(90), size=HSH, axis=2)
            for li, z in enumerate(LV):
                for j in range(3):
                    is_hero = side == 'l' and i == 2 and li == 2 and j == 1
                    if rnd.random() < 0.2 and not is_hero: continue
                    yb = yc - 0.36 + j * 0.36 + rnd.uniform(-0.03, 0.03)
                    out, lo_, hi_ = place(BX, (xs + rnd.uniform(-0.02, 0.02), yb, z + 0.012), math.radians(90 + (0 if is_hero else rnd.uniform(-4, 4))), size=0.3, axis=2)
                    if is_hero: hero = (out, lo_, hi_)
    _, lo_, hi_ = hero; HX = hi_.x + 0.0015; HYc = (lo_.y + hi_.y) / 2; HZc = (lo_.z + hi_.z) / 2
    def label(x, y, z, face_rot, txt_big, txt_small):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(x, y, z)); p = bpy.context.object; p.scale = (0.21, 0.13, 1)
        p.rotation_euler = (math.radians(90), 0, face_rot); p.data.materials.append(PAPER)
        R = p.rotation_euler.to_matrix(); nrm = R @ Vector((0, 0, 1))
        t1 = text(txt_big, Vector((x, y, z)) + R @ Vector((-0.088, 0.005, 0)) + nrm * 0.0008, 0.042, FONT_T, INK, face_rot, math.radians(90))
        t2 = text(txt_small, Vector((x, y, z)) + R @ Vector((-0.088, -0.04, 0)) + nrm * 0.0008, 0.0135, FONT_T, INK, face_rot, math.radians(90))
        return p
    label(HX, HYc, HZc, math.radians(90), 'ISDAL 1970', 'BERGEN POLITIKAMMER  ·  SAK 2/70')
    # cold practical lights over the aisle + thin dust in the air
    for i in range(3):
        lamp(f'aisle{i}', (0, -0.2 + i * 2.4, 2.75), (0, -0.2 + i * 2.4, 0), 22, 0.5, (0.82, 0.9, 1.0))
    lamp('arch_key', (0.3, 1.3, 2.3), (HX, HYc, HZc), 14, 0.3, (0.95, 0.92, 0.85), 'SPOT').data.spot_size = math.radians(35)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.4, 1.5)); du = bpy.context.object; du.scale = (3.2, 8.5, 3.0); du.name = 'dust'
    vm = bpy.data.materials.new('dust'); vm.use_nodes = True; vn = vm.node_tree; vn.nodes.remove(vn.nodes['Principled BSDF'])
    vs = vn.nodes.new('ShaderNodeVolumePrincipled'); vs.inputs['Density'].default_value = 0.035; vs.inputs['Color'].default_value = (0.8, 0.85, 0.95, 1)
    vn.links.new(vs.outputs[0], vn.nodes['Material Output'].inputs['Volume']); du.data.materials.append(vm)
    cams['s54'] = camera('s54', (0.4, HYc - 0.95, 1.42), (HX, HYc, HZc - 0.02), 50, (HX, HYc, HZc), 2.8)
    # 56a: the same box lifted out onto a steel desk at the end of the aisle, under one lamp
    if need('s56a'):
        DK = ph_model('metal_office_desk', '2k'); _, dlo, dhi = place(DK, (0, 6.9, 0), 0, scale=1.0)
        out56, blo, bhi = place(BX, (0.05, 6.85, dhi.z + 0.002), math.radians(-12), size=0.3, axis=2)
        R56 = Matrix.Rotation(math.radians(-12), 3, 'Z'); fy = R56 @ Vector((0, -1, 0))
        cbx = Vector(((blo.x + bhi.x) / 2, (blo.y + bhi.y) / 2, (blo.z + bhi.z) / 2))
        lc = cbx + fy * 0.2245; label(lc.x, lc.y, cbx.z, math.radians(-12), 'ISDAL 1970', 'BERGEN POLITIKAMMER  ·  SAK 2/70')
        lamp('k56', (0.05, 6.4, 2.1), (0.05, 6.85, dhi.z), 60, 0.25, (0.95, 0.92, 0.85), 'SPOT').data.spot_size = math.radians(50)
    # 55a: the drawer cabinet in the side room: top drawer open, folders stamped SECRET tied with string
    if need('s55a'):
        DC = ph_model('drawer_cabinet', '2k'); CX = 4.0
        body_ = [m for m in DC if not m.name.endswith('drawer_01')]; dr = [m for m in DC if m.name.endswith('drawer_01')]
        place(body_, (CX, 0, 0), 0, scale=1.0)
        dout, dlo, dhi = place(dr, (CX, -0.025 - 0.30, 0.95), 0, scale=1.0)
        MAN = noisy('manila', lin(0xc9a66b), lin(0x7a5a30), 0.8, 18, 0.4); STR = flat('twine', lin(0xd8cdb4), 0.9)
        for i in range(5):
            zf = dhi.z - 0.055 + i * 0.008; rz = math.radians(random.uniform(-6, 6))
            f_ = box(f'folder{i}', (CX + random.uniform(-0.25, 0.25) * (i > 0) + (-0.12 if i == 4 else 0), dlo.y + 0.2 + random.uniform(-0.02, 0.02), zf), (0.25, 0.33, 0.006), MAN, rz)
        top = f_; TZ = top.location.z + 0.0032
        R_ = Matrix.Rotation(top.rotation_euler.z, 3, 'Z')
        st = text('SECRET', top.location + R_ @ Vector((-0.085, 0.05, 0)) + Vector((0, 0, TZ - top.location.z + 0.0004)), 0.045, FONT_T, RED, top.rotation_euler.z - math.radians(8))
        text('ISDAL  1970', top.location + R_ @ Vector((-0.085, -0.03, 0)) + Vector((0, 0, TZ - top.location.z + 0.0004)), 0.022, FONT_T, INK, top.rotation_euler.z)
        for d in ((1, 0), (0, 1)):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.0015, depth=0.36 if d[1] else 0.28, location=top.location + Vector((0, 0, 0.0045)))
            s_ = bpy.context.object; s_.rotation_euler = (math.radians(90) * d[1], math.radians(90) * d[0], top.rotation_euler.z); s_.data.materials.append(STR)
        lamp('k55a', (CX + 0.5, -1.0, 2.0), (CX, dlo.y + 0.2, 1.05), 40, 0.3, (0.95, 0.92, 0.85), 'SPOT').data.spot_size = math.radians(40)
        cams['s55a'] = camera('s55a', (CX + 0.28, -1.05, 1.62), (CX - 0.05, dlo.y + 0.2, 1.04), 45, (CX - 0.05, dlo.y + 0.2, 1.06), 3.5)
    if need('s56a'):
        cams['s56a'] = camera('s56a', (0.55, 5.85, 1.05), (cbx.x, cbx.y, cbx.z - 0.02), 40, (cbx.x, cbx.y - 0.12, cbx.z), 2.8)

# =================== 55b / 55c / 59b: Bergen cemetery in snow ===================
if need('s55b', 's55c', 's59b'):
    X = 100.0
    snow_ground(X, 10, 90, 'cem_snow')
    GP = glb('gravestone_pack.glb'); GV = sorted(GP, key=lambda o: o.name)
    rnd = random.Random(55)
    for r_ in range(3):
        for c_ in range(7):
            v = GV[rnd.randrange(len(GV))]
            place([v], (X - 9 + c_ * 3.0 + rnd.uniform(-0.4, 0.4), 6 + r_ * 4.0 + rnd.uniform(-0.3, 0.3), -0.04), math.radians(rnd.uniform(-6, 6)), size=1.0 + rnd.uniform(-0.15, 0.3), axis=2)
    CF = glb('coffin_plain.glb'); ZINC = noisy('zinc', (0.16, 0.17, 0.18), (0.07, 0.07, 0.08), 0.62, 4, 0.55)
    ZINC.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 0.85
    for o in CF:
        for i, m in enumerate(o.data.materials):
            if m and 'handle' not in m.name.lower(): o.data.materials[i] = ZINC
    cout, clo, chi = place(CF, (X, 0, 0.32), 0, size=2.0)
    if chi.x - clo.x < chi.y - clo.y:    # long side along x
        for o in cout: o.matrix_world = Matrix.Translation(Vector((X, 0, 0))) @ Matrix.Rotation(math.radians(90), 4, 'Z') @ Matrix.Translation(-Vector((X, 0, 0))) @ o.matrix_world
        bpy.context.view_layer.update(); clo, chi = group_bbox(cout)
    WOOD = flat('trestle', lin(0x2a2018), 0.7)
    for dx in (-0.6, 0.6): box('trestle', (X + dx, 0, 0.16), (0.08, 0.75, 0.32), WOOD)
    box('grave_pit', (X, 1.15, 0.002), (2.2, 0.95, 0.004), flat('pit', lin(0x0c0907), 1.0))
    box('earth', (X, 2.1, 0.12), (2.4, 0.6, 0.24), noisy('earth', lin(0x3a2c22), lin(0x15100c), 0.95, 8, 0.6))
    # the funeral: a priest in black and a few mourners (distant, blue skin) in a half circle
    pr, _ = import_cast('detective', (X - 1.6, -0.2), (X, 0, 0), False); dark_figure(pr); arms_down(pr, 'l', 0.15, 0.1, 0.4); arms_down(pr, 'r', 0.15, 0.1, 0.4)
    FIG55_ = [pr] + objs_of(pr)
    for nm, p in (('cop_a', (X + 1.7, -0.9)), ('cop_b', (X + 2.3, 0.4)), ('father', (X + 0.6, -1.5))):
        a_, _ = import_cast(nm, p, (X, 0, 0), True); arms_down(a_, 'l'); arms_down(a_, 'r'); FIG55_ += [a_] + objs_of(a_)
    lamp('cem_sky', (X - 6, -10, 12), (X, 0, 0), 200, 8, (0.85, 0.9, 1.0))
    snowfall('snow55b', (X + 2, -2, 0), (24, 18, 8), 9000, 0.012, 1)
    cams['s55b'] = camera('s55b', (X + 7.5, -11.0, 2.3), (X + 0.3, 0.6, 0.6), 50, (X, 0, 0.8), 5.6)
    # 55c: candle and crucifix at the head of the zinc coffin, snow falling
    if need('s55c'):
        CH = ph_model('brass_candleholders', '2k')
        hy = (clo.y + chi.y) / 2
        place([m for m in CH if m.name.endswith('_03')], (clo.x - 0.05, hy - 0.62, 0.0), 0, scale=1.0)
        for m in bpy.data.materials:
            if 'flame' in m.name: m.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (1.0, 0.55, 0.18, 1); m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 25
        lamp('flame55c', (clo.x - 0.05, hy - 0.62, 0.9), (clo.x, hy, 0), 8, 0.02, (1.0, 0.6, 0.25), 'POINT')
        CR = glb('crucifix_standing.glb'); place(CR, (clo.x + 0.22, hy, chi.z), math.radians(90), size=0.5, axis=2)
        snowfall('snow55c', (clo.x + 0.2, hy - 1.5, 0), (3.5, 3.5, 2.5), 2500, 0.004, 2)
        cams['s55c'] = camera('s55c', (clo.x - 0.95, hy - 1.35, 1.1), (clo.x + 0.3, hy - 0.1, chi.z + 0.12), 50, (clo.x + 0.22, hy, chi.z + 0.2), 2.8)
    # 59b: her grave, unmarked weathered stone, camera low across the snow
    if need('s59b'):
        TS = glb('tombstone_old_english.glb'); tout, tlo, thi = place(TS, (X + 18, 8, -0.03), 0, size=1.0, axis=2)
        snowfall('snow59b', (X + 18, 6.5, 0), (5, 5, 3), 3500, 0.005, 3)
        cams['s59b'] = camera('s59b', (X + 18.9, 5.6, 0.32), (X + 18, (tlo.y + thi.y) / 2, 0.5), 35, (X + 18, tlo.y, 0.5), 2.8)

# =================== 56b / 57a: modern lab — tooth sample on a tray, microscope, a glowing instrument ===================
if need('s56b', 's57a'):
    X = 200.0
    DK = ph_model('metal_office_desk', '2k'); _, dlo, dhi = place(DK, (X, 0, 0), 0, scale=1.0); DZ = dhi.z
    bpy.ops.mesh.primitive_plane_add(size=1, location=(X, 0, 0)); fl = bpy.context.object; fl.scale = (12, 12, 1); fl.data.materials.append(flat('labfloor', lin(0x9aa0a6), 0.4))
    place(ph_model('industrial_microscope', '2k'), (X - 0.5, 0.12, DZ), math.radians(25), scale=1.0)
    CS = ph_model('chemistry_set', '2k'); place([m for m in CS if 'beaker' in m.name or 'test_tube' in m.name], (X + 0.62, 0.22, DZ), math.radians(-10), scale=0.8)
    box('tray', (X, -0.1, DZ + 0.002), (0.3, 0.22, 0.004), flat('tray', (0.85, 0.87, 0.9), 0.35))
    GL = flat('glass', (0.85, 0.92, 1.0), 0.0); GL.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = 1.0
    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.012, location=(X, -0.1, DZ + 0.01)); dish = bpy.context.object; dish.data.materials.append(GL)
    bm = bmesh.new(); bm.from_mesh(dish.data); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > 0.9], context='FACES'); bm.to_mesh(dish.data); bm.free()
    sm = dish.modifiers.new('sol', 'SOLIDIFY'); sm.thickness = 0.0012
    TT = glb('tooth_molar.glb')
    for o in TT: o.data.materials.clear(); o.data.materials.append(noisy('enamel', lin(0xe8dcc2), lin(0xb59a6a), 0.35, 60, 0.35))
    tout, tlo, thi = place(TT, (X, -0.1, DZ + 0.006), math.radians(30), size=0.02)
    for o in tout:    # lay the tooth on its side in the dish
        o.matrix_world = Matrix.Translation(Vector((X, -0.1, DZ + 0.016))) @ Matrix.Rotation(math.radians(80), 4, 'X') @ Matrix.Translation(-Vector((X, -0.1, (tlo.z + thi.z) / 2))) @ o.matrix_world
    bpy.context.view_layer.update(); tlo, thi = group_bbox(tout)
    for o in tout: o.location.z += DZ + 0.0065 - tlo.z
    bpy.context.view_layer.update(); tlo, thi = group_bbox(tout); TC = (tlo + thi) / 2
    # the instrument behind: a tall grey cabinet with a blue status panel and LEDs
    box('ms_cab', (X + 0.15, 0.85, 0.9), (0.9, 0.6, 1.8), flat('mscab', lin(0xb8bcc2), 0.35))
    box('ms_panel', (X - 0.05, 0.548, 1.25), (0.42, 0.004, 0.22), emis('ms_glow', (0.25, 0.55, 1.0), 6))
    for i in range(6): box(f'led{i}', (X + 0.3 + i * 0.03, 0.548, 1.05), (0.008, 0.004, 0.008), emis(f'led{i}', (0.2, 1.0, 0.5) if i % 3 else (1.0, 0.4, 0.1), 15))
    # her passports, stacked behind the dish
    cols = (0x5a1f24, 0x1f3a2c, 0x1d2840, 0x2a2622, 0x4a1c1c)
    for i, c_ in enumerate(cols):
        p_ = box(f'pass{i}', (X - 0.075 + random.uniform(-0.012, 0.012), 0.09 + random.uniform(-0.01, 0.01), DZ + 0.003 + i * 0.0055), (0.088, 0.125, 0.005), noisy(f'pcov{i}', lin(c_), lin(0x0a0808), 0.7, 40, 0.3), math.radians(random.uniform(-9, 9)))
    Rp = Matrix.Rotation(p_.rotation_euler.z, 3, 'Z'); text('PASS', p_.location + Rp @ Vector((-0.028, 0.025, 0)) + Vector((0, 0, 0.0029)), 0.016, FONT_S, metal('gold_emb', lin(0xc9a050), 0.3), p_.rotation_euler.z)
    lamp('lab_top', (X + 0.1, -0.25, DZ + 0.9), (X, -0.1, DZ), 14, 0.35, (0.85, 0.92, 1.0), 'SPOT').data.spot_size = math.radians(45)
    lamp('lab_rim', (X - 0.5, 0.5, DZ + 0.35), (X, -0.1, DZ), 9, 0.3, (0.55, 0.75, 1.0))
    fl.data.materials[0] = flat('labfloor', lin(0x3a3f45), 0.4)
    cams['s56b'] = camera('s56b', (X + 0.22, -0.55, DZ + 0.17), (X - 0.03, 0.2, DZ + 0.17), 28, TC, 4.0)
    cams['s57a'] = camera('s57a', (X + 0.05, -0.26, DZ + 0.075), (TC.x - 0.004, TC.y + 0.025, TC.z + 0.002), 85, TC, 11)

# =================== 58a: her lower jaw — gold crowns and bridge catching the light (as the Kripos photo) ===================
if need('s58a'):
    X = 230.0
    JW = glb('jaw_mandible.glb')
    BONE = noisy('bone', lin(0xc2a26a), lin(0x7a5a30), 0.65, 45, 0.5); EN = noisy('enamel_j', lin(0xeee4cc), lin(0xc4ab7c), 0.32, 80, 0.25)
    GOLD = metal('gold', lin(0xf0c060), 0.2); STEEL = metal('steel_crown', (0.42, 0.42, 0.44), 0.28)
    # tooth centres (scan mm, measured from a top-down height map), crown tops, and what the photo shows on each
    TEETH = {'LM2': (-22.5, -43.8, -38.6, 'g'), 'LM1': (-19.0, -54.6, -40.4, 'g'), 'LPM2': (-16.2, -65.1, -41.4, 'g'), 'LPM1': (-13.6, -71.8, -41.2, 's'),
             'LC': (-10.9, -75.8, -40.2, 'e'), 'I1': (-4.9, -80.6, -40.1, 'e'), 'I2': (3.0, -81.8, -39.8, 'e'), 'I3': (9.5, -80.7, -39.0, 'e'),
             'RC': (17.4, -74.7, -39.1, 'e'), 'RPM1': (20.2, -70.0, -40.5, 'g'), 'RPM2': (22.4, -62.9, -40.2, 's'), 'RM1': (24.9, -53.4, -39.2, 'g'), 'RM2': (28.3, -42.9, -37.5, 's')}
    BRIDGE = ['LM2', 'LM1', 'LPM2']
    def seg_d(p, a, b):
        a, b = Vector(a), Vector(b); ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared)); return (p - (a + ab * t)).length
    for o in JW:
        o.data.materials.clear()
        for m in (BONE, EN, GOLD, STEEL): o.data.materials.append(m)
        mw = o.matrix_world; idx = []
        for f in o.data.polygons:
            c = mw @ f.center; c2 = Vector((c.x, c.y)); mi = 0
            for k, (tx, ty, tz, kind) in TEETH.items():
                if c.z > tz - 7.0 and (c2 - Vector((tx, ty))).length < 4.9:
                    mi = {'g': 2, 's': 3, 'e': 1}[kind]; break
            if mi == 0 and c.z > -48.5:
                pts = [(TEETH[k][0], TEETH[k][1]) for k in BRIDGE]
                if min(seg_d(c2, pts[i], pts[i + 1]) for i in range(2)) < 3.2 and c.z > -45.5: mi = 2
            idx.append(mi)
        o.data.polygons.foreach_set('material_index', idx); log('jaw faces', o.name, {i: idx.count(i) for i in range(4)})
    jout, jlo, jhi = place(JW, (X, 0, 0), 0, scale=0.001)
    T_ = jout[0].matrix_world @ JW[0].matrix_world.inverted()
    def tw(k): return T_ @ Vector((TEETH[k][0], TEETH[k][1], TEETH[k][2]))
    tgt = (tw('LM1') + tw('LPM2')) / 2
    bpy.ops.mesh.primitive_plane_add(size=1, location=(X, 0, 0)); cl = bpy.context.object; cl.scale = (2, 2, 1)
    VEL = flat('velvet', lin(0x1a1a1e), 0.95); VEL.node_tree.nodes['Principled BSDF'].inputs['Sheen Weight'].default_value = 0.6; cl.data.materials.append(VEL)
    lamp('jaw_key', (tgt.x - 0.35, tgt.y + 0.25, tgt.z + 0.22), tgt, 9, 0.12, (1.0, 0.93, 0.82))
    lamp('jaw_fill', (tgt.x - 0.1, tgt.y - 0.5, tgt.z + 0.2), tgt, 2.5, 0.5, (0.8, 0.88, 1.0))
    lamp('jaw_glint', (tgt.x - 0.25, tgt.y - 0.12, tgt.z + 0.12), tgt, 3, 0.03, (1.0, 0.95, 0.85))
    cams['s58a'] = camera('s58a', (tgt.x - 0.115, tgt.y - 0.105, tgt.z + 0.07), tgt, 100, tgt, 6.3)

# =================== 58c: imagined 1940s German street in winter, a little girl (blue) seen from behind ===================
if need('s58c', 's58cA', 's58cB'):
    X = 300.0
    catcher_at(X, 0, 40, 40)
    g_, _ = import_cast('girl1', (X, 3.2), (X + 0.1, 12, 0), True); arms_down(g_, 'l', 0.05, 0.1, 0.2); arms_down(g_, 'r', 0.05, 0.1, 0.2)
    lamp('st_sun', (X + 4, -3, 6), (X, 3.2, 0.6), 80, 3, (0.85, 0.9, 1.0))
    snowfall('snow58c', (X, 3, 0), (8, 10, 5), 6000, 0.006, 4)
    cams['s58c'] = camera('s58c', (X + 0.25, -0.6, 0.95), (X, 3.2, 0.72), 35, (X, 3.2, 0.7), 2.0)
    for v_, rot_ in (('s58cA', 110), ('s58cB', 250)):
        HDRI[v_] = HDRI['s58c']; WORLD[v_] = WORLD['s58c'][:3] + (rot_,); cams[v_] = cams['s58c']

# =================== 59a: a DNA profile on a computer screen in a dark room ===================
if need('s59a'):
    X = 400.0
    DK = ph_model('metal_office_desk', '2k'); _, dlo, dhi = place(DK, (X, 0, 0), 0, scale=1.0); DZ = dhi.z
    LT = ph_model('classic_laptop', '2k'); lout, llo, lhi = place(LT, (X, 0.05, DZ), 0, size=0.42)
    # electropherogram: four dye channels of peaks on a dark UI (generic, not anyone's real profile)
    W_, H_ = 1280, 900; img = np.zeros((H_, W_, 4), np.float32); img[..., :3] = (0.015, 0.02, 0.03); img[..., 3] = 1
    img[:52, :, :3] = (0.05, 0.08, 0.12)
    rnd = random.Random(59); cols = [(0.3, 0.55, 1.0), (0.3, 1.0, 0.5), (1.0, 0.85, 0.2), (1.0, 0.3, 0.3)]
    xs = np.arange(W_)
    for ch, col in enumerate(cols):
        top = 70 + ch * 205; base = top + 180
        img[top:base, 60:W_ - 30, :3] = (0.03, 0.04, 0.06)
        for gx in range(60, W_ - 30, 80): img[top:base, gx, :3] = (0.07, 0.09, 0.12)
        y = np.zeros(W_)
        for _ in range(7):
            mu = rnd.uniform(110, W_ - 80); h = rnd.uniform(40, 165); y += h * np.exp(-0.5 * ((xs - mu) / rnd.uniform(2.5, 4.5)) ** 2)
            bx = int(mu) - 22; img[base + 4:base + 18, max(bx, 0):bx + 44, :3] = (0.55, 0.6, 0.68)
        y += np.abs(np.random.default_rng(ch).normal(0, 1.2, W_))
        for x in range(61, W_ - 31):
            y0, y1 = int(base - min(y[x - 1], 175)), int(base - min(y[x], 175))
            a, b = min(y0, y1), max(y0, y1) + 2; img[a:b, x, :3] = col
        img[base, 60:W_ - 30, :3] = (0.25, 0.28, 0.32)
    im = bpy.data.images.new('dna_profile', W_, H_, alpha=False); im.pixels.foreach_set(img[::-1].ravel())
    SCR = emis('dna_screen', (1, 1, 1), 1.0); nt = SCR.node_tree; b = nt.nodes['Principled BSDF']
    ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = im; nt.links.new(ti.outputs[0], b.inputs['Emission Color']); nt.links.new(ti.outputs[0], b.inputs['Base Color'])
    b.inputs['Emission Strength'].default_value = 2.2; b.inputs['Roughness'].default_value = 0.15
    for o in lout:
        for i, m in enumerate(o.data.materials):
            if m and m.name.startswith('classic_laptop_screen'): o.data.materials[i] = SCR; log('screen material replaced on', o.name)
    sc_c = Vector(((llo.x + lhi.x) / 2, lhi.y - 0.03, (DZ + lhi.z) / 2 + 0.03))
    lamp('dna_rim', (X - 0.8, 0.9, DZ + 0.8), sc_c, 4, 0.5, (0.4, 0.55, 1.0))
    cams['s59a'] = camera('s59a', (X + 0.28, -0.72, DZ + 0.36), sc_c, 50, sc_c, 2.8)

def F_PREP(k):
    for o in FIG55: o.hide_render = (k == 's55c')       # the funeral figures stay out of the candle close-up
FIG55 = globals().get('FIG55_', [])
_tail = _src[_src.index('def SHOT_PREP(k):'):_src.index('# camera plan E')]
_tail = _tail.replace("if 'FIG_PREP' in globals() and k in ('s47b', 's52a', 's52b'): FIG_PREP(k)", "F_PREP(k)")
assert 'F_PREP(k)' in _tail
exec(compile(_tail, 'stills_E_tail', 'exec'))

# camera plan F (calm, constant speed; 5-frame handles for the 10-frame dissolves)
NO_BREATH = ('s55b',)
CALM = True; HANDLE = 5
MOVES = {
    's54':  (103 / 30, dict(push=0.35)),            # creep down the aisle to the ISDAL 1970 box
    's55a': (129 / 30, dict(push=0.15)),            # over the SECRET folders (drawer slides shut in the motion pass)
    's55b': (161 / 30, dict(right0=-0.3, right=0.6)),   # long wide, slow slide past the funeral
    's55c': (151 / 30, dict(push=0.2)),             # candle and crucifix, snow falling
    's56a': (202 / 30, dict(orbit=12)),             # slow arc round the box on the desk
    's56b': (131 / 30, dict(push=0.2)),             # the lab, push to the tooth
    's57a': (167 / 30, dict(right0=-0.02, right=0.04, ffollow=True)),   # macro slide on the tooth, passports soft behind
    's58a': (115 / 30, dict(right0=-0.015, right=0.03, ffollow=True)),  # macro slide along the gold bridge
    's58c': (215 / 30, dict(push=0.5)),             # follow the girl down the snowy street
    's59a': (176 / 30, dict(push=0.25)),            # slow push on the screen
    's59b': (113 / 30, dict(right0=-0.4, right=0.8)),   # low drift across the snow to the stone
}
# motion-pass life: the drawer in 55a slides slowly shut (folders ride inside it); snow keeps falling (a stacked copy refills the top)
SNOW_OF = {'s55b': 'snow55b', 's55c': 'snow55c', 's59b': 'snow59b', 's58c': 'snow58c'}
_LIFE = {}
def f_setup(k):
    if k == 's55a' and 'dout' in globals():
        bpy.context.view_layer.update(); x0, y0, z0 = dlo.x - 0.01, dlo.y - 0.01, dlo.z - 0.01; x1, y1 = dhi.x + 0.01, dhi.y + 0.01
        ride = list(dout)
        for o in bpy.data.objects:
            if o in ride or o.type not in ('MESH', 'CURVE', 'FONT') or o.parent: continue
            c = o.matrix_world.to_translation()
            if x0 < c.x < x1 and y0 < c.y < y1 and z0 < c.z < dhi.z + 0.08: ride.append(o)
        _LIFE['drawer'] = [(o, o.location.copy()) for o in ride if not o.parent]; log('drawer rides', len(_LIFE['drawer']))
    em = bpy.data.objects.get(SNOW_OF.get(k, ''))
    if em:
        hz = max(v.co.z for v in em.data.vertices)
        if not bpy.data.objects.get(em.name + '_top'):
            top = em.copy(); top.name = em.name + '_top'; sc.collection.objects.link(top)
            fl = [c for c in em.children][0].copy(); sc.collection.objects.link(fl); fl.parent = top; fl.location = (0, 0, 0)
        top = bpy.data.objects[em.name + '_top']
        _LIFE['snow'] = [(em, em.location.copy()), (top, em.location.copy() + Vector((0, 0, hz)))]
def f_hook(k, t):
    if k == 's55a' and 'drawer' in _LIFE:
        u = min(max((t + 0.2) / (129 / 30 + 0.4), 0), 1); d = 0.16 * u * u * (3 - 2 * u)       # 16 cm, gentle start and stop
        for o, l0 in _LIFE['drawer']: o.location = l0 + Vector((0, d, 0))
    if k in SNOW_OF and 'snow' in _LIFE:
        for o, l0 in _LIFE['snow']: o.location = l0 + Vector((0.08 * t, 0.03 * t, -0.5 * t))
ANIM_SETUP = globals().get('ANIM_SETUP', []) + [f_setup]
ANIM_HOOKS = globals().get('ANIM_HOOKS', []) + [f_hook]
if os.environ.get('ANIM'):
    exec(open(os.path.join(_here, 'anim_moves.py')).read())
