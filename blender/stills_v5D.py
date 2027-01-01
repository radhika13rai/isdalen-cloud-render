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
    ONLY = ['d' + k for k in V5]
    HDRI.update({k: 'dresden_station_night' for k in ONLY}); WORLD.update({k: (0.45, 0.3, 0xd8e4ff, 90) for k in ONLY})
    T_ST = ph_tex('concrete_floor_worn_001')
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -4, 0)); fl_ = bpy.context.object; fl_.scale = (18, 14, 1)
    FLM = pbr('stn_floor', T_ST, 9, lin(0x8e8e8a), rough_mul=1.0); fl_.data.materials.append(FLM)
    # 1970 station floor, not clean: grime patches, tracked dirt toward the lockers, fine grit, dust along the locker base
    fn_ = FLM.node_tree.nodes; fk_ = FLM.node_tree.links; fb_ = fn_['Principled BSDF']
    src_ = fb_.inputs['Base Color'].links[0].from_socket
    gtc = fn_.new('ShaderNodeTexCoord')
    g1 = fn_.new('ShaderNodeTexNoise'); g1.inputs['Scale'].default_value = 0.9; g1.inputs['Detail'].default_value = 10; g1.inputs['Roughness'].default_value = 0.65; fk_.new(gtc.outputs['Object'], g1.inputs['Vector'])
    g2 = fn_.new('ShaderNodeTexNoise'); g2.inputs['Scale'].default_value = 60; g2.inputs['Detail'].default_value = 4; fk_.new(gtc.outputs['Object'], g2.inputs['Vector'])
    r1 = fn_.new('ShaderNodeValToRGB'); r1.color_ramp.elements[0].position = 0.42; r1.color_ramp.elements[1].position = 0.68; fk_.new(g1.outputs['Fac'], r1.inputs['Fac'])
    r2 = fn_.new('ShaderNodeValToRGB'); r2.color_ramp.elements[0].position = 0.55; r2.color_ramp.elements[1].position = 0.75; fk_.new(g2.outputs['Fac'], r2.inputs['Fac'])
    sepz = fn_.new('ShaderNodeSeparateXYZ'); fk_.new(gtc.outputs['Object'], sepz.inputs['Vector'])
    wallb = fn_.new('ShaderNodeMapRange'); wallb.inputs['From Min'].default_value = 0.0; wallb.inputs['From Max'].default_value = -0.55; wallb.inputs['To Min'].default_value = 0.0; wallb.inputs['To Max'].default_value = 1.0
    fk_.new(sepz.outputs['Y'], wallb.inputs['Value'])      # plane local Y: 0 at the far edge... use world-ish falloff toward the lockers
    m1 = fn_.new('ShaderNodeMix'); m1.data_type = 'RGBA'; m1.blend_type = 'MULTIPLY'; m1.inputs['Factor'].default_value = 0.75
    fk_.new(src_, m1.inputs[6]); m1.inputs[7].default_value = (0.42, 0.38, 0.33, 1)
    mk = fn_.new('ShaderNodeMath'); mk.operation = 'MAXIMUM'; fk_.new(r1.outputs['Color'], mk.inputs[0]); fk_.new(r2.outputs['Color'], mk.inputs[1])
    inv = fn_.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; fk_.new(mk.outputs[0], inv.inputs[1])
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
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0.47, 2.5)); wl_ = bpy.context.object; wl_.scale = (18, 5, 1); wl_.rotation_euler = (math.pi / 2, 0, 0)
    wl_.data.materials.append(flat('stn_wall', lin(0x4e5a55), 0.75))
    LKM = [m for m in glb('lockers_80s.glb') if 'Alphabet' not in m.name]     # no Cyrillic sign or cell letters
    W_ = 1.54; units = []
    for ox in (-2 * W_, -W_, 0.0, W_, 2 * W_):
        g_ = []
        for m in LKM:
            o = m.copy(); sc.collection.objects.link(o); o.matrix_world = Matrix.Translation((ox, 0, 0)) @ m.matrix_world
            o.hide_render = o.hide_viewport = False; g_.append(o)
        units.append(g_)
    hero = units[2]
    door = [o for o in hero if o.name.startswith('Door_Mid_Down002')]
    dlo, dhi = group_bbox(door); cell = [o for o in hero if o.name.startswith('Cell_Mid_Down2')]; clo, chi = group_bbox(cell)
    cx = (clo.x + chi.x) / 2; cz0 = clo.z + 0.012; czm = (clo.z + chi.z) / 2; FY = dlo.y
    log('hero door', tuple(round(v, 3) for v in dlo), tuple(round(v, 3) for v in dhi), 'cell', tuple(round(v, 3) for v in clo), tuple(round(v, 3) for v in chi))
    K_, klo, khi = place(glb('old_key.glb'), (dhi.x - 0.05, FY - 0.035, czm - 0.012), math.radians(90), size=0.075, axis=None)
    for o in K_:
        for m in o.data.materials:
            b_ = pbsdf(m)
            if b_: b_.inputs['Metallic'].default_value = 1.0; b_.inputs['Roughness'].default_value = 0.35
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
    _tail = _tail.replace("SHOT_PREP(k); sc.camera = cams[k]", "SHOT_PREP(k); SHOT_STATE(k); sc.camera = cams[k]").replace("f'{OUT}/{k}.png'", "f'{OUT}/v5_{k}.png'")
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
