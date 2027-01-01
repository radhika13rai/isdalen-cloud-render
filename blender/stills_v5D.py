# Isdal v5, batch D stills (2027-01-01).
#   STN: Bergen station left-luggage lockers — 11 (row, low push), 44 (door open on two suitcases, key in the lock),
#        45 (detective lifting one case down, low angle), P1/P2 (user 2026-12-31: suitcase centred on the floor, then the
#        camera pans to the open locker and racks focus so the suitcase goes slightly soft — start and end frames).
#        Built on stills_E.py (v2 Section E). Lockers: "80's Soviet Auto Luggage Lockers" by roganzu (CC BY 4.0), letters/sign
#        removed; key: "Old Key" by meerschaumdigital (CC BY 4.0); suitcases: Poly Haven vintage_suitcase (CC0);
#        floor concrete_floor_worn_001, HDRI dresden_station_night (Poly Haven CC0).
#   MAP: 12 (nine pale ID cards fanned over a dark map of Europe), 28 (one pin at Isdalen, thin lines fading out),
#        29 (close on the pin and its shadow). Coastlines: Natural Earth 1:50m (public domain), scene/maps/europe_ne50.json.
# cycles.yml: script=stills_v5D.py shots=STN_11_44_P1_P2 | STN_45 | MAP_12_28_29
import os, sys, math, json
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = os.environ.get('SHOTS', 'MAP_12_28_29').replace(':', '_').replace(',', '_')
_base, *_list = _spec.split('_'); V5 = [x for x in _list if x]
from mathutils import Vector, Matrix

if _base == 'STN':
    _src = open(os.path.join(HERE, 'stills_E.py')).read()
    _src = _src[:_src.index('# =================== 39:')]
    exec(compile(_src, 'stills_E', 'exec'), globals())
    _flat0 = flat
    def flat(name, rgb, rough=0.8, **kw):
        m = _flat0(name, rgb, rough); b = m.node_tree.nodes['Principled BSDF']
        for k_, v_ in kw.items(): b.inputs[k_].default_value = v_
        return m
    ONLY = ['d' + k for k in V5]
    HDRI.update({k: 'dresden_station_night' for k in ONLY}); WORLD.update({k: (0.45, 0.3, 0xd8e4ff, 90) for k in ONLY})
    T_ST = ph_tex('concrete_floor_worn_001')
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -4, 0)); fl_ = bpy.context.object; fl_.scale = (18, 14, 1)
    FLM = pbr('stn_floor', T_ST, 9, lin(0x8e8e8a), rough_mul=1.0); fl_.data.materials.append(FLM)
    # 1970 station floor, not clean: grime patches, tracked dirt toward the lockers, fine grit, dust along the locker base
    fn_ = FLM.node_tree.nodes; fk_ = FLM.node_tree.links; fb_ = fn_['Principled BSDF']
    src_ = fb_.inputs['Base Color'].links[0].from_socket
    gtc = fn_.new('ShaderNodeTexCoord')
    g1 = fn_.new('ShaderNodeTexNoise'); g1.inputs['Scale'].default_value = 3.2; g1.inputs['Detail'].default_value = 12; g1.inputs['Roughness'].default_value = 0.65; fk_.new(gtc.outputs['Object'], g1.inputs['Vector'])
    g2 = fn_.new('ShaderNodeTexNoise'); g2.inputs['Scale'].default_value = 60; g2.inputs['Detail'].default_value = 4; fk_.new(gtc.outputs['Object'], g2.inputs['Vector'])
    r1 = fn_.new('ShaderNodeValToRGB'); r1.color_ramp.elements[0].position = 0.5; r1.color_ramp.elements[1].position = 0.62; fk_.new(g1.outputs['Fac'], r1.inputs['Fac'])
    r2 = fn_.new('ShaderNodeValToRGB'); r2.color_ramp.elements[0].position = 0.55; r2.color_ramp.elements[1].position = 0.75; fk_.new(g2.outputs['Fac'], r2.inputs['Fac'])
    sepz = fn_.new('ShaderNodeSeparateXYZ'); fk_.new(gtc.outputs['Object'], sepz.inputs['Vector'])
    wallb = fn_.new('ShaderNodeMapRange'); wallb.inputs['From Min'].default_value = 0.0; wallb.inputs['From Max'].default_value = -0.55; wallb.inputs['To Min'].default_value = 0.0; wallb.inputs['To Max'].default_value = 1.0
    fk_.new(sepz.outputs['Y'], wallb.inputs['Value'])      # plane local Y: 0 at the far edge... use world-ish falloff toward the lockers
    m1 = fn_.new('ShaderNodeMix'); m1.data_type = 'RGBA'; m1.blend_type = 'MULTIPLY'; m1.inputs['Factor'].default_value = 0.75
    fk_.new(src_, m1.inputs[6]); m1.inputs[7].default_value = (0.36, 0.32, 0.27, 1)
    mk = fn_.new('ShaderNodeMath'); mk.operation = 'MAXIMUM'; fk_.new(r1.outputs['Color'], mk.inputs[0]); fk_.new(r2.outputs['Color'], mk.inputs[1])
    inv = fn_.new('ShaderNodeMapRange'); inv.inputs['To Min'].default_value = 0.3; inv.inputs['To Max'].default_value = 0.85; fk_.new(mk.outputs[0], inv.inputs['Value'])   # even grime everywhere, darker stains (not pale clouds)
    fk_.new(inv.outputs[0], m1.inputs['Factor']); fk_.new(m1.outputs[2], fb_.inputs['Base Color'])
    random.seed(1970)
    BUTT = flat('butt', lin(0xd9d2c0), 0.8); FILT = flat('filter', lin(0xb07a3a), 0.8); SCRAP = paper('floor_scrap', 0xc9bfa5, 0.6); GUM = flat('gum', lin(0x2a2622), 0.6)
    for k_ in range(34):                      # cigarette ends near the lockers and the benches
        x_ = random.uniform(-3.2, 4.2); y_ = random.uniform(-2.6, -0.5)
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.0042, depth=random.uniform(0.018, 0.03), location=(x_, y_, 0.0042), rotation=(math.pi / 2, 0, random.uniform(0, 6.3)))
        b__ = bpy.context.object; b__.data.materials.append(BUTT if random.random() < 0.6 else FILT)
    for k_ in range(14):                      # torn tickets and paper scraps, crumpled
        bpy.ops.mesh.primitive_plane_add(size=1, location=(random.uniform(-3, 4), random.uniform(-2.8, -0.55), 0.002)); p__ = bpy.context.object
        p__.scale = (random.uniform(0.03, 0.07), random.uniform(0.02, 0.05), 1); p__.rotation_euler.z = random.uniform(0, 6.3); bpy.ops.object.transform_apply(scale=True)
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=8); bpy.ops.object.mode_set(mode='OBJECT')
        for v_ in p__.data.vertices: v_.co.z += abs(noise.noise(v_.co * 60)) * 0.006
        p__.data.materials.append(SCRAP)
    for k_ in range(40):                      # flattened gum and dark spots
        bpy.ops.mesh.primitive_circle_add(vertices=12, radius=random.uniform(0.006, 0.02), fill_type='NGON', location=(random.uniform(-3.5, 4.5), random.uniform(-3, -0.5), 0.0006))
        bpy.context.object.data.materials.append(GUM)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -0.52, 0.0008)); du_ = bpy.context.object; du_.scale = (8, 0.16, 1)     # dust and grit along the locker base
    DU = bpy.data.materials.new('base_dust'); DU.use_nodes = True; dn = DU.node_tree.nodes; dl = DU.node_tree.links; db = dn['Principled BSDF']
    db.inputs['Base Color'].default_value = (0.08, 0.07, 0.06, 1); db.inputs['Roughness'].default_value = 1.0
    dtc = dn.new('ShaderNodeTexCoord'); dgr = dn.new('ShaderNodeTexGradient'); dsep = dn.new('ShaderNodeSeparateXYZ'); dl.new(dtc.outputs['Generated'], dsep.inputs['Vector'])
    dz_ = dn.new('ShaderNodeTexNoise'); dz_.inputs['Scale'].default_value = 40; dl.new(dtc.outputs['Object'], dz_.inputs['Vector'])
    dm_ = dn.new('ShaderNodeMath'); dm_.operation = 'MULTIPLY'; dl.new(dsep.outputs['Y'], dm_.inputs[0]); dl.new(dz_.outputs['Fac'], dm_.inputs[1])
    dl.new(dm_.outputs[0], db.inputs['Alpha']); du_.data.materials.append(DU)
    # NSB luggage lockers as at Norwegian stations around 1970 (user 2027-01-01: build from 1970 photos). References:
    # Oslo Østbanestasjonen oppbevaringsbokser 1953 and 1970s (Norsk Folkemuseum / Oslo Museum via Europeana), SJ station
    # lockers 1960s-70s (Järnvägsmuseet). Free-standing painted-steel banks on a dark plinth; every door has a chrome
    # coin-and-key lock, an enamel number plate and a printed instruction card; big cells below for suitcases.
    Y0, D = -0.45, 0.60
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, Y0 + D + 0.01, 2.5)); wl_ = bpy.context.object; wl_.scale = (18, 5, 1); wl_.rotation_euler = (math.pi / 2, 0, 0)
    wl_.data.materials.append(flat('stn_wall', lin(0x4e5a55), 0.75))
    def paint_mat():
        m = bpy.data.materials.new('nsb_paint'); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; out = N['Material Output']; pb = N['Principled BSDF']
        pb.inputs['Base Color'].default_value = (*lin(0x5b8d88), 1); pb.inputs['Roughness'].default_value = 0.45
        mt = N.new('ShaderNodeBsdfPrincipled'); mt.inputs['Base Color'].default_value = (*lin(0x8d9092), 1); mt.inputs['Metallic'].default_value = 1.0; mt.inputs['Roughness'].default_value = 0.35
        tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (40, 40, 28); L.new(tc.outputs['Object'], mp.inputs['Vector'])
        nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3; nz.inputs['Detail'].default_value = 12; L.new(mp.outputs['Vector'], nz.inputs['Vector'])
        rp = N.new('ShaderNodeValToRGB'); rp.color_ramp.elements[0].position = 0.74; rp.color_ramp.elements[1].position = 0.76; L.new(nz.outputs['Fac'], rp.inputs['Fac'])
        mx = N.new('ShaderNodeMixShader'); L.new(rp.outputs['Color'], mx.inputs[0]); L.new(pb.outputs[0], mx.inputs[1]); L.new(mt.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs['Surface'])
        gp = N.new('ShaderNodeNewGeometry'); sz = N.new('ShaderNodeSeparateXYZ'); L.new(gp.outputs['Position'], sz.inputs['Vector'])
        gz = N.new('ShaderNodeMapRange'); gz.inputs['From Min'].default_value = 0.0; gz.inputs['From Max'].default_value = 0.6; gz.inputs['To Min'].default_value = 0.55; gz.inputs['To Max'].default_value = 1.0; L.new(sz.outputs['Z'], gz.inputs['Value'])
        dn = N.new('ShaderNodeTexNoise'); dn.inputs['Scale'].default_value = 7; L.new(tc.outputs['Object'], dn.inputs['Vector'])
        mm = N.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; L.new(gz.outputs[0], mm.inputs[0]); mm.inputs[1].default_value = 1.0
        cm = N.new('ShaderNodeMix'); cm.data_type = 'RGBA'; cm.blend_type = 'MULTIPLY'; L.new(mm.outputs[0], cm.inputs['Factor'])
        cm.inputs[6].default_value = (*lin(0x5b8d88), 1); cm.inputs[7].default_value = (*lin(0x6e6656), 1)
        inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(gz.outputs[0], inv.inputs[1]); L.new(inv.outputs[0], cm.inputs['Factor'])
        L.new(cm.outputs[2], pb.inputs['Base Color']); return m
    PAINT = paint_mat(); INTM = flat('nsb_inside', lin(0x3e4447), 0.6); PLM = flat('nsb_plinth', lin(0x262626), 0.7)
    CHR = flat('chrome', lin(0xc8ccd0), 0.18, **{'Metallic': 1.0}); ENAM = flat('enamel', lin(0xeeeae0), 0.25); BLK = flat('blk', lin(0x141414), 0.5)
    SIGNB = flat('sign_blue', lin(0x1d3a6e), 0.3); WHT = flat('sign_white', lin(0xf2f2ee), 0.4); CARDM = paper('nsb_card', 0xe8e2d0, 0.35)
    FONT_M = bpy.data.fonts.load(os.path.join(os.path.dirname(CHARS.rstrip('/')), 'fonts', 'Montserrat-Bold.ttf'))
    def box(c, sz, m, bev=0.0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object; o.scale = sz; bpy.ops.object.transform_apply(scale=True)
        if bev: bv = o.modifiers.new('b', 'BEVEL'); bv.width = bev; bv.segments = 2
        o.data.materials.append(m); return o
    def vtext(body, loc, size, font, m, align='CENTER'):
        o = text(body, loc, size, font, m, 0.0, math.pi / 2); o.data.align_x = align; o.data.align_y = 'CENTER'; return o
    COLS, CW, T_ = 4, 0.46, 0.02; ROWS = [0.56, 0.56, 0.36, 0.36]; PL, TP = 0.10, 0.06
    BW = COLS * CW + (COLS + 1) * T_; HT = PL + sum(ROWS) + (len(ROWS) + 1) * T_
    banks = []; num = 100
    for bi_, bx in enumerate([(-2 + k) * (BW + 0.05) for k in range(5)]):
        yc = Y0 + D / 2; cells = {}
        box((bx, yc + 0.02, PL / 2), (BW - 0.06, D - 0.06, PL), PLM)
        for sx in (-1, 1): box((bx + sx * (BW / 2 - T_ / 2), yc, PL + (HT - PL) / 2), (T_, D, HT - PL), PAINT, 0.003)
        box((bx, Y0 + D - 0.005, PL + (HT - PL) / 2), (BW, 0.01, HT - PL), INTM)
        box((bx, yc, HT + TP / 2), (BW + 0.02, D + 0.02, TP), PAINT, 0.004)
        for c in range(1, COLS): box((bx - BW / 2 + T_ / 2 + c * (CW + T_), yc, PL + (HT - PL) / 2), (T_, D, HT - PL), PAINT, 0.002)
        z = PL
        for r, rh in enumerate(ROWS + [None]):
            box((bx, yc, z + T_ / 2), (BW, D, T_), PAINT, 0.002)
            if rh is None: break
            z0 = z + T_
            for c in range(COLS):
                x0 = bx - BW / 2 + T_ + c * (CW + T_); xm = x0 + CW / 2; num += 1; g = []
                g.append(box((xm, Y0 - 0.007, z0 + rh / 2), (CW - 0.006, 0.014, rh - 0.006), PAINT, 0.002))
                g.append(box((xm - 0.01, Y0 - 0.0145, z0 + rh / 2 - 0.01), (CW - 0.11, 0.002, rh - 0.11), PAINT, 0.001))     # pressed panel
                lz = z0 + rh * 0.55; lx = x0 + CW - 0.042
                g.append(box((lx, Y0 - 0.024, lz), (0.046, 0.02, 0.105), CHR, 0.003))
                bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.0085, depth=0.008, location=(lx, Y0 - 0.037, lz - 0.022), rotation=(math.pi / 2, 0, 0)); kb = bpy.context.object; kb.data.materials.append(CHR); g.append(kb)
                g.append(box((lx, Y0 - 0.0342, lz - 0.022), (0.0016, 0.001, 0.009), BLK))
                g.append(box((lx, Y0 - 0.0342, lz + 0.03), (0.026, 0.001, 0.0035), BLK))            # coin slot
                g.append(vtext('1 KR', (lx, Y0 - 0.0345, lz + 0.043), 0.0065, FONT_M, BLK))
                g.append(box((x0 + 0.05, Y0 - 0.0155, z0 + rh - 0.04), (0.052, 0.002, 0.03), ENAM, 0.001))
                g.append(vtext(str(num), (x0 + 0.05, Y0 - 0.0168, z0 + rh - 0.04), 0.019, FONT_M, BLK))
                if rh > 0.5:
                    bpy.ops.mesh.primitive_plane_add(size=1, location=(xm - 0.04, Y0 - 0.0158, z0 + rh - 0.13)); cd_ = bpy.context.object; cd_.scale = (0.11, 0.07, 1); cd_.rotation_euler = (math.pi / 2, 0, 0); cd_.data.materials.append(CARDM); g.append(cd_)
                    for li, ln_ in enumerate(['OPPBEVARINGSBOKS', 'Legg bagasjen inn, lukk døren,', 'legg på 1 kr og drei nøkkelen.', 'Maks. 24 timer.   NSB']):
                        g.append(vtext(ln_, (xm - 0.04, Y0 - 0.0162, z0 + rh - 0.108 - li * 0.013), 0.0068 if li else 0.0085, FONT_T, BLK))
                cells[(c, r)] = dict(door=g, x0=x0, z0=z0, rh=rh, num=num)
            z = z0 + rh
        banks.append(cells)
    SGN = box((0, Y0 + 0.02, HT + TP + 0.12), (1.5, 0.025, 0.17), SIGNB, 0.004)
    vtext('OPPBEVARINGSBOKSER', (0, Y0 + 0.006, HT + TP + 0.12), 0.085, FONT_M, WHT)
    for sx in (-0.6, 0.6): box((sx, Y0 + 0.1, HT + TP + 0.02), (0.02, 0.02, 0.05), BLK)
    HC = banks[2][(1, 1)]                                                   # hero cell: centre bank, chest height
    door = HC['door']; dlo, dhi = group_bbox(door[:1]); dlo = Vector((dlo.x, dlo.y, dlo.z)); dhi = Vector((dhi.x, Y0, dhi.z))
    clo = Vector((HC['x0'], Y0, HC['z0'])); chi = Vector((HC['x0'] + CW, Y0 + D, HC['z0'] + HC['rh']))
    cx = (clo.x + chi.x) / 2; cz0 = clo.z + 0.002; czm = (clo.z + chi.z) / 2; FY = Y0 - 0.014
    log('hero cell', HC['num'], tuple(round(v, 3) for v in clo), tuple(round(v, 3) for v in chi))
    # the locker key left in the lock: plain flat key, round bow, red numbered plastic tag
    lx, lz = HC['x0'] + CW - 0.042, HC['z0'] + HC['rh'] * 0.55 - 0.022; KEYM = flat('key_steel', lin(0xb9b3a4), 0.3, **{'Metallic': 1.0}); TAGM = flat('tag_red', lin(0x8a1c18), 0.4)
    K_ = [box((lx, Y0 - 0.052, lz), (0.0028, 0.03, 0.01), KEYM, 0.0005)]
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.013, depth=0.0028, location=(lx, Y0 - 0.075, lz), rotation=(0, math.pi / 2, 0)); K_.append(bpy.context.object); K_[-1].data.materials.append(KEYM)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.011, minor_radius=0.0012, location=(lx, Y0 - 0.082, lz - 0.02), rotation=(0, math.pi / 2, 0)); K_.append(bpy.context.object); K_[-1].data.materials.append(KEYM)
    K_.append(box((lx, Y0 - 0.082, lz - 0.055), (0.004, 0.028, 0.05), TAGM, 0.002))
    t_ = text(str(HC['num']), (lx + 0.0022, Y0 - 0.082, lz - 0.055), 0.014, FONT_M, WHT, math.pi / 2, math.pi / 2); t_.data.align_x = 'CENTER'; t_.data.align_y = 'CENTER'; K_.append(t_)
    DOORG = door + K_; DOOR0 = {o.name: o.matrix_world.copy() for o in DOORG}
    HINGE = Vector((dlo.x, dhi.y, 0))
    def set_door(ang):
        M = Matrix.Translation(HINGE) @ Matrix.Rotation(math.radians(ang), 4, 'Z') @ Matrix.Translation(-HINGE)
        for o in DOORG: o.matrix_world = M @ DOOR0[o.name]
        bpy.context.view_layer.update()
    cases = ph_model('vintage_suitcase'); var = variants(cases, r'suitcase_(\d+)'); vk = sorted(var)
    def lay(ms_, at, rotz, size):
        g_, lo_, hi_ = place(ms_, at, rotz, size=size); c_ = (lo_ + hi_) / 2
        M = Matrix.Translation(c_) @ Matrix.Rotation(math.radians(90), 4, 'X') @ Matrix.Translation(-c_)     # lie flat, handle toward the door
        for o in g_: o.matrix_world = M @ o.matrix_world
        bpy.context.view_layer.update(); lo_, hi_ = group_bbox(g_)
        for o in g_: o.matrix_world = Matrix.Translation((at[0] - (lo_.x + hi_.x) / 2, at[1] - (lo_.y + hi_.y) / 2, at[2] - lo_.z)) @ o.matrix_world
        bpy.context.view_layer.update(); return (g_, *group_bbox(g_))
    backC, _, bhi_ = lay(var[vk[-1]], (cx, -0.08, cz0), 0, 0.42)                        # both cases lying flat, stacked, so both read
    frontC, flo_, fhi_ = lay(var[vk[0]], (cx + 0.01, -0.11, bhi_.z + 0.001), math.radians(5), 0.38)
    pullC, plo_, phi_ = place(var[vk[0]], (cx, -0.66, cz0 + 0.02), math.radians(-4), size=0.38)    # 45: half drawn out of the cell
    floorC, aflo, afhi = place(var[vk[0]], (cx - 0.85, -1.3, 0), math.radians(14), size=0.62)       # P1/P2: taken out, on the floor
    lamp('stn_key', (cx + 1.6, -2.6, 3.3), (cx, -0.45, 1.1), 260, 2.2, (0.82, 0.9, 1.0))
    lamp('stn_top', (cx, -1.0, 2.6), (cx, -0.45, 1.0), 90, 1.6, (0.9, 0.95, 1.0))
    lamp('stn_row', (cx - 4.0, -1.6, 2.8), (cx - 2.0, -0.45, 1.0), 160, 3.0, (0.8, 0.88, 1.0))
    lamp('stn_cell', (cx, -0.55, chi.z - 0.08), (cx, 0.1, cz0), 4, 0.25, (1.0, 0.85, 0.65))
    C = Vector((cx, FY, czm))
    cams['d11'] = camera('d11', (cx + 3.4, -1.15, 0.38), (cx - 1.6, -0.45, 1.25), 28, tuple(C), 4.0)
    cams['d44'] = camera('d44', (cx + 0.5, -1.35, 1.45), (cx - 0.02, -0.15, cz0 + 0.12), 40, ((flo_.x + fhi_.x) / 2, flo_.y, fhi_.z), 2.8)
    fc = (aflo + afhi) / 2; camP = Vector((cx - 0.65, -3.1, 0.75)); cellc = Vector((cx, -0.3, czm))
    cams['dP1'] = camera('dP1', tuple(camP), tuple(fc), 28, tuple(fc), 1.8)
    cams['dP2'] = camera('dP2', tuple(camP), tuple(cellc + (fc - cellc) * 0.3), 28, tuple(cellc), 1.8)
    STATE = {'d11': (0, 'front'), 'd44': (-100, 'front'), 'dP1': (-100, 'floor'), 'dP2': (-100, 'floor'), 'd45': (-100, 'pull')}
    if '45' in V5:
        det, _ = import_cast('detective', (cx - 0.08, -1.02), (cx - 0.08, 1), False, hands=True)
        hc = Vector(((plo_.x + phi_.x) / 2, (plo_.y + phi_.y) / 2, phi_.z + 0.02))
        hand_to(det, 'r', hc, bend=0.05); hand_to(det, 'l', (plo_.x + 0.03, plo_.y + 0.02, plo_.z + 0.12), bend=0.1)
        curl_fingers(det, 'r', 50, 20); curl_fingers(det, 'l', 20, 10)
        log('45 hands', tuple(round(v, 3) for v in bone(det, 'hand_r')), tuple(round(v, 3) for v in hc))
        cams['d45'] = camera('d45', (cx + 0.95, -1.9, 0.45), (cx + 0.05, -0.7, 1.1), 30, tuple(hc), 2.8)   # from his right side: the reach and the case read
    def SHOT_STATE(k):
        ang, which = STATE[k]; set_door(ang)
        for grp, show in ((frontC, which == 'front'), (pullC, which == 'pull'), (floorC, which == 'floor')):
            for o in grp: o.hide_render = not show
    _r = _src  # keep
    _tail = open(os.path.join(HERE, 'stills_E.py')).read()
    _tail = _tail[_tail.index('def SHOT_PREP(k):'):_tail.index('# camera plan E')]
    _tail = _tail.replace("SHOT_PREP(k); sc.camera = cams[k]", "SHOT_PREP(k); SHOT_STATE(k); sc.camera = cams[k]").replace("f'{OUT}/{k}.png'", "f'{OUT}/v5_{k}.png'").replace("cy.denoiser = 'OPENIMAGEDENOISE'", "exec('try: cy.denoiser = \\'OPENIMAGEDENOISE\\'\\nexcept Exception: cy.use_denoising = False')")
    exec(compile(_tail, 'stills_E_tail', 'exec'), globals())

else:
    _src = open(os.path.join(HERE, 'stills_EVD.py')).read()
    _src = _src[:_src.index("log('assets')")]
    exec(compile(_src, 'stills_EVD', 'exec'), globals())
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.006, 0.0065, 0.008, 1)
    MP = json.load(open(os.path.join(os.path.dirname(CHARS.rstrip('/')), 'maps', 'europe_ne50.json')))
    X0, X1, Y0, Y1 = MP['bounds']; MW = 1.6; KX = MW / (X1 - X0); KY = KX / math.cos(math.radians(54)); MH = (Y1 - Y0) * KY
    def P(lon, lat): return ((lon - X0) * KX - MW / 2, (lat - Y0) * KY - MH / 2)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0)); sh = bpy.context.object; sh.scale = (MW + 0.12, MH + 0.12, 1)
    SEA = bpy.data.materials.new('map_sea'); SEA.use_nodes = True; sn = SEA.node_tree.nodes; sl = SEA.node_tree.links; sb = sn['Principled BSDF']; sb.inputs['Roughness'].default_value = 0.97; sb.inputs['Specular IOR Level'].default_value = 0.15
    stc = sn.new('ShaderNodeTexCoord'); snz = sn.new('ShaderNodeTexNoise'); snz.inputs['Scale'].default_value = 9; snz.inputs['Detail'].default_value = 8; sl.new(stc.outputs['Object'], snz.inputs['Vector'])
    sr = sn.new('ShaderNodeValToRGB'); sr.color_ramp.elements[0].color = (*lin(0x0e141b), 1); sr.color_ramp.elements[1].color = (*lin(0x18212b), 1); sl.new(snz.outputs['Fac'], sr.inputs['Fac']); sl.new(sr.outputs['Color'], sb.inputs['Base Color'])
    sfz = sn.new('ShaderNodeTexNoise'); sfz.inputs['Scale'].default_value = 900; sl.new(stc.outputs['Object'], sfz.inputs['Vector']); sbm = sn.new('ShaderNodeBump'); sbm.inputs['Strength'].default_value = 0.05
    sl.new(sfz.outputs['Fac'], sbm.inputs['Height']); sl.new(sbm.outputs['Normal'], sb.inputs['Normal']); sh.data.materials.append(SEA)
    LAND = flat('map_land', lin(0x26303c), 0.9); COAST = flat('map_coast', lin(0x7f8c99), 0.6)
    COASTS = []
    for i, ring in enumerate(MP['rings']):
        for kind in ('fill', 'line'):
            cu = bpy.data.curves.new(f'r{i}{kind}', 'CURVE'); cu.dimensions = '2D'
            sp = cu.splines.new('POLY'); sp.points.add(len(ring) - 1); sp.use_cyclic_u = True
            for q, (lo_, la_) in zip(sp.points, ring): q.co = (*P(lo_, la_), 0, 1)
            if kind == 'fill': cu.fill_mode = 'BOTH'; cu.materials.append(LAND)
            else: cu.fill_mode = 'NONE'; cu.bevel_depth = 0.00045; cu.materials.append(COAST)
            o = bpy.data.objects.new(cu.name, cu); sc.collection.objects.link(o); o.location.z = 0.0004 if kind == 'fill' else 0.0007
            if kind == 'line': COASTS.append(o)
    # 12: nine pale ID cards fanned across the map (her nine identities)
    NAMES = ['Genevieve Lancier', 'Claudia Tielt', 'Vera Schlosseneck', 'Claudia Nielsen', 'Alexia Zarna-Merchez',
             'Elisabeth Leenhouwfr', 'Finella Lorck', 'Alexia Zerner-Merches', 'Vera Jarle']
    IDP = paper('idcard', 0xddd4be, 0.3); PHOTO = flat('id_photo', lin(0x7d7d78), 0.8)
    piv = Vector((*P(9.0, 41.0), 0))
    for i, nm in enumerate(NAMES):
        a = math.radians(-50 + i * 12.5); c_ = piv + Matrix.Rotation(a, 3, 'Z') @ Vector((0, 0.56, 0)); a += math.pi / 2 + math.radians((i * 37 % 9) - 4); R = Matrix.Rotation(a, 3, 'Z'); z = 0.0015 + i * 0.0009
        card((c_.x, c_.y), 0.15, 0.098, a, IDP, z)
        def o_(dx, dy, dz=0.0004): v = c_ + R @ Vector((dx, dy, 0)); return (v.x, v.y, z + dz)
        bpy.ops.mesh.primitive_plane_add(size=1, location=o_(-0.047, 0.004)); ph_ = bpy.context.object; ph_.scale = (0.036, 0.046, 1); ph_.rotation_euler.z = a; ph_.data.materials.append(PHOTO)
        text('PASS / IDENTITET', o_(-0.022, 0.032), 0.0062, FONT_T, INK, a)
        text(nm, o_(-0.022, 0.012), 0.0072, FONT_T, INK, a)
        text('Nr. ' + str(4100 + 37 * i), o_(-0.022, -0.006), 0.0055, FONT_T, INK, a)
        text('______________', o_(-0.022, -0.026), 0.0055, FONT_T, INK, a)
    # 28/29: one pin at Isdalen; thin pale lines run out toward where she travelled and fade to nothing
    pin = Vector((*P(5.37, 60.41), 0.0012))
    def fade_line(lon, lat, reach=0.7, width=0.0011, n=48):
        b = Vector((*P(lon, lat), 0.0012)); d = (b - pin); L = d.length * reach; d.normalize(); side = Vector((-d.y, d.x, 0)) * width / 2
        import bmesh as _bm
        bm = _bm.new(); fa = bm.verts.layers.float.new('fade'); vs_ = []
        for k in range(n + 1):
            t = k / n; p_ = pin + d * (0.012 + L * t)
            row = (bm.verts.new(p_ - side), bm.verts.new(p_ + side))
            for v in row: v[fa] = 0.9 * (1 - t) ** 1.3
            vs_.append(row)
        for r0, r1 in zip(vs_, vs_[1:]): bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
        me = bpy.data.meshes.new('line'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('line', me); sc.collection.objects.link(o)
        o.data.materials.append(LINEM); return o
    LINEM = bpy.data.materials.new('fade_ink'); LINEM.use_nodes = True; ln = LINEM.node_tree.nodes; ll = LINEM.node_tree.links; lb = ln['Principled BSDF']
    lb.inputs['Base Color'].default_value = (*lin(0xd9dee3), 1); lb.inputs['Roughness'].default_value = 0.6
    at_ = ln.new('ShaderNodeAttribute'); at_.attribute_name = 'fade'; ll.new(at_.outputs['Fac'], lb.inputs['Alpha'])
    for lon, lat, reach in ((10.75, 59.91, 0.75), (5.73, 58.97, 0.8), (10.40, 63.43, 0.7), (2.35, 48.86, 0.55), (9.99, 53.55, 0.6), (7.59, 47.56, 0.5), (4.35, 50.85, 0.55)):
        fade_line(lon, lat, reach * 0.42)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.0011, depth=0.05, location=pin + Vector((0.0026, 0, 0.0245)))
    nd = bpy.context.object; nd.rotation_euler = (0, math.radians(6), 0); nd.data.materials.append(flat('steel', lin(0xb8bcc0), 0.25, **{'Metallic': 1.0}))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0068, location=pin + Vector((0.0052, 0, 0.051))); hd_ = bpy.context.object
    hd_.data.materials.append(flat('pin_head', lin(0x8a1c18), 0.3)); bpy.ops.object.shade_smooth()
    cams = {}
    cams['d12'] = camera('d12', (0.0, -0.75, 1.65), (0.02, -0.05, 0.0), 40, (piv.x, piv.y + 0.5, 0.0), 8.0)
    cams['d28'] = camera('d28', tuple(pin + Vector((0.14, -0.38, 0.36))), tuple(pin + Vector((0.035, -0.09, 0.02))), 45, tuple(pin), 4.0)
    cams['d29'] = camera('d29', tuple(pin + Vector((0.11, -0.16, 0.075))), tuple(pin + Vector((0.0, 0.012, 0.03))), 70, tuple(pin + Vector((0.004, 0, 0.03))), 4.0)
    lamp('mapkey', (-0.7, -0.8, 1.7), (0, 0, 0), 28, 0.9, (1.0, 0.92, 0.82))
    lamp('pinkey', tuple(pin + Vector((-0.45, 0.22, 0.3))), tuple(pin), 110, 0.06, (1.0, 0.88, 0.7))
    r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y = 1920, 1080
    cy = sc.cycles; cy.samples = SAMPLES; cy.use_denoising = True; cy.use_adaptive_sampling = True; cy.max_bounces = 8
    try: cy.denoiser = 'OPENIMAGEDENOISE'
    except Exception as e: log('denoiser', e); cy.use_denoising = False
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception as e: log('look', e)
    sc.view_settings.exposure = float(os.environ.get('EXPO', '0.0'))
    if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
    for k in ['d' + x for x in V5]:
        for o in COASTS: o.hide_render = (k == 'd29')      # raised coast lines read as wire in the macro; the land edge carries the coast
        sc.view_settings.exposure = float(os.environ.get('EXPO', '0.0')) + {'d28': -2.5, 'd29': -3.0}.get(k, 0.0)   # keep the map dark under the pin lamp
        sc.camera = cams[k]; r.filepath = f'{OUT}/v5_{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
