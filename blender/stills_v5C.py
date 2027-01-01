# Isdal v5, batch C stills (2026-12-31): the evidence table. Reuses the v2 evidence sets as they are
# (stills_EVD.py: wig, banknotes, coded notebook, suitcases, passports; stills_B_EVD2.py: ten-print card, sweater, boot,
# coat) and adds v5 props and new camera angles on top. V5BASE picks the set: EVD (shots 13, 14, 34) or EVD2 (25, 35, 36, 37).
# New assets: Poly Haven "Round Spectacles" by Sean Buckley (CC0), lenses tinted dark as her sunglasses.
# cycles.yml: script=stills_v5C.py shots=EVD_13_14_34  or  shots=EVD2_25_35_36_37
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = os.environ.get('SHOTS', 'EVD_13_14_34').replace(':', '_').replace(',', '_')   # no colons/commas: the shot list names the artifact
_base, *_list = _spec.split('_')
V5 = ['c' + x.strip() for x in _list if x.strip()]
_src = open(os.path.join(HERE, 'stills_EVD.py' if _base == 'EVD' else 'stills_B_EVD2.py')).read()
_src = _src[:_src.index("ONLY = os.environ.get('SHOTS'")]          # build the set, skip the v2 render loop
if _base == 'EVD2' and os.environ.get('PHYS', '1') == '1':
    # v5 physics (user 2027-01-01): garments dropped as real cloth onto the slate instead of squashed + noise; the snipped
    # label threads simulated as limp strands pinned at the seam
    exec(open(os.path.join(HERE, 'physics_v5.py')).read(), globals())
    _src = _src.replace("desk.data.materials.append(pbr('slate', T_SLATE, 3.0, lin(0x232427), 1.1))",
                        "desk.data.materials.append(pbr('slate', T_SLATE, 3.0, lin(0x232427), 1.1)); collider(desk, 0.002, 12.0)")
    _src = _src.replace("def garment(glb, part, cx, cy, rz, sat=0.35, tint=None, lining=None, flat_=0.05, name='garm'):",
                        "def garment(glb, part, cx, cy, rz, sat=0.35, tint=None, lining=None, flat_=0.12, name='garm'):")
    _src = _src.replace("zmin = min(v.co.z for v in vs); me_.transform(Matrix.Translation(Vector((cx, cy, -zmin + 0.002)))); nk = nk + Vector((cx, cy, -zmin + 0.002))",
                        "zmin = min(v.co.z for v in vs); me_.transform(Matrix.Translation(Vector((cx, cy, -zmin + 0.012)))); nk = nk + Vector((cx, cy, -zmin + 0.012))")
    _a = _src.index("    ss = o_.modifiers.new('s', 'SUBSURF'); ss.levels = ss.render_levels = 2"); _b = _src.index("    so = o_.modifiers.new('t', 'SOLIDIFY'); so.thickness = 0.003")
    _src = _src[:_a] + '''    for f_ in me_.polygons: f_.use_smooth = True
    _nki = min(range(len(me_.vertices)), key=lambda i: (me_.vertices[i].co - nk).length)
    drop_cloth(o_, frames=int(os.environ.get('CLOTHF', '70')), bending=0.35 if 'sweater' in name else 0.9, tension=10 if 'sweater' in name else 18)
    nk = o_.data.vertices[_nki].co.copy()                                  # follow the back neck through the sim
    ss = o_.modifiers.new('s', 'SUBSURF'); ss.levels = ss.render_levels = 1
''' + _src[_b:]
    _a = _src.index("    for sx_ in (-w / 2, w / 2):\n        for k in range(6):"); _b = _src.index("    return Vector((nk.x, nk.y - down, z))")
    _src = _src[:_a] + '''    _roots = []
    for sx_ in (-w / 2, w / 2):
        for k in range(7): _roots.append((Vector((nk.x + sx_ + random.uniform(-0.0012, 0.0012), nk.y - down + random.uniform(-h / 2, h / 2), z + 0.0004)), Vector((sx_, random.uniform(-1, 1), 0))))
    for k in range(4): _roots.append((Vector((nk.x + random.uniform(-w / 2, w / 2), nk.y - down + random.choice((-h / 2, h / 2)), z + 0.0004)), Vector((0, random.choice((-1, 1)), 0))))
    _gar = [o for o in bpy.data.objects if o.type == 'MESH' and (o.name.startswith('sweater') or o.name.startswith('coat'))]
    sim_threads(_roots, _gar, THR, 0.004, 0.016)
''' + _src[_b:]
exec(compile(_src, _base, 'exec'), globals())
from mathutils import Vector, Matrix

if _base == 'EVD':
    # ---- 13: overhead over the wig, the fanned banknotes and the open coded notebook (existing props) ----
    cams['c13'] = camera('c13', (WX + 0.2, -0.16, 1.05), (WX + 0.2, -0.08, 0.0), 32, (WX + 0.2, -0.1, 0.05), 6.3)
    cams['c13'].rotation_euler.z += math.radians(14)

    # ---- 14: a 1970 police index card in a case folder: NAME left blank, red UKJENT stamp, '56 YEARS LATER' typed in the margin ----
    IX = 8.0; a14 = math.radians(3)
    card((IX - 0.01, 0.01), 0.33, 0.24, math.radians(-4), paper('folder14', 0xc9a86a, 0.45), 0.0006)
    card((IX, 0.0), 0.127, 0.076, a14, paper('icard', 0xebe3cd, 0.3), 0.0016)
    def o14(dx, dy, z=0.0019): return (IX + math.cos(a14) * dx - math.sin(a14) * dy, math.sin(a14) * dx + math.cos(a14) * dy, z)
    text('BERGEN POLITIKAMMER  -  KRIMINALAVD.', o14(-0.059, 0.028), 0.0047, FONT_T, INK, a14)
    text('Sak nr. 1970/2389', o14(-0.059, 0.019), 0.0042, FONT_T, INK, a14)
    text('NAVN:', o14(-0.059, 0.006), 0.0052, FONT_T, INK, a14)
    text('_______________________', o14(-0.043, 0.0055), 0.0052, FONT_T, INK, a14)
    text('Funnet:  Isdalen, 29.11.1970', o14(-0.059, -0.008), 0.0042, FONT_T, INK, a14)
    text('Alder:  ca. 30 - 40 år', o14(-0.059, -0.017), 0.0042, FONT_T, INK, a14)
    text('Nasjonalitet:  ?', o14(-0.059, -0.026), 0.0042, FONT_T, INK, a14)
    STAMP = flat('stamp_red', lin(0x9a2420), 0.7)
    st14 = text('UKJENT', o14(0.03, -0.004, 0.0021), 0.0135, FONT_T, STAMP, a14 + math.radians(-11), align='CENTER')
    for dy_ in (0.0105, -0.0035):                                     # the stamp's frame lines
        bpy.ops.mesh.primitive_plane_add(size=1, location=o14(0.0305, dy_ + 0.001, 0.0021)); fl = bpy.context.object
        fl.scale = (0.05, 0.0009, 1); fl.rotation_euler.z = a14 + math.radians(-11); fl.data.materials.append(STAMP)
    text('56 YEARS LATER', o14(0.0585, -0.034, 0.0021), 0.0036, FONT_T, INK, a14 + math.pi / 2)
    cams['c14'] = camera('c14', (IX + 0.05, -0.15, 0.1), (IX + 0.004, 0.001, 0.0), 65, o14(-0.04, 0.006), 4.0)
    lamp('k14', (IX - 0.3, -0.12, 0.35), (IX, 0, 0), 9, 0.2, (1.0, 0.86, 0.68)); lamp('f14', (IX + 0.35, 0.25, 0.25), (IX, 0, 0), 1.5, 0.4, (0.75, 0.82, 1.0))

    # ---- 34: her suitcase laid open, folded clothes, the sunglasses with grey fingerprint powder on one lens ----
    SX = 10.0; S34 = 0.75; R34 = math.radians(-8)
    srcs = {k: next(m for m in SC_ if f'suitcase_01_{k}' in m.name) for k in ('bottom', 'top', 'handle')}
    LAY = Matrix.Rotation(math.radians(-90), 4, 'X')                 # back of the case on the table, the lid up
    HINGE = Matrix.Translation((0, 0, 0.005)) @ Matrix.Rotation(math.radians(104), 4, 'X') @ Matrix.Translation((0, 0, -0.005))
    PLACE = Matrix.Translation((SX, 0.0, 0.129 * S34)) @ Matrix.Rotation(R34, 4, 'Z') @ Matrix.Scale(S34, 4) @ Matrix.Translation((-0.458, -0.27, 0))
    for k, m in srcs.items():
        o = m.copy(); sc.collection.objects.link(o); o.hide_render = o.hide_viewport = False
        o.matrix_world = PLACE @ (HINGE if k == 'top' else Matrix()) @ LAY @ m.matrix_world
    def W34(x, y, z): return PLACE @ Vector((x, y, z))              # case coordinates (x 0.11-0.8 along, y 0-0.54 deep, z up from the rim)
    # folded clothes filling the base (knitted fleece, dark blue-grey), two layers with a soft fold
    for i, (y0, y1, colr) in enumerate(((0.03, 0.27, 0x2c3440), (0.27, 0.52, 0x4a3c34))):
        c_ = W34(0.46, (y0 + y1) / 2, -0.03 - 0.004 * i)
        bpy.ops.mesh.primitive_cube_add(size=1, location=c_); fo = bpy.context.object; fo.rotation_euler.z = R34
        fo.scale = (0.64 * S34, (y1 - y0 - 0.01) * S34, 0.05 * S34)
        bv = fo.modifiers.new('b', 'BEVEL'); bv.width = 0.012; bv.segments = 4; fo.data.materials.append(pbr(f'fold{i}', T_FELT, 6, lin(colr), 1.0))
        bpy.ops.object.shade_smooth()
    SPEC = ph_model('round_spectacles')
    sp_src = SPEC[0]; spg = sp_src.copy(); sc.collection.objects.link(spg); spg.hide_render = spg.hide_viewport = False
    gpos = W34(0.40, 0.30, -0.012); spg.matrix_world = Matrix.Translation(gpos) @ Matrix.Rotation(R34 + math.pi + math.radians(25), 4, 'Z') @ sp_src.matrix_world
    for i, m in enumerate(spg.data.materials):
        if m and 'glass' in m.name:
            t = m.copy(); spg.data.materials[i] = t; b = t.node_tree.nodes['Principled BSDF']
            b.inputs['Base Color'].default_value = (0.05, 0.04, 0.03, 1); b.inputs['Roughness'].default_value = 0.05
            for l in list(t.node_tree.links):
                if l.to_socket == b.inputs['Alpha']: t.node_tree.links.remove(l)
            b.inputs['Alpha'].default_value = 1.0; b.inputs['Transmission Weight'].default_value = 0.55
    bpy.context.view_layer.update()
    pts = [spg.matrix_world @ Vector(c) for c in spg.bound_box]; slo = min(p.z for p in pts); spg.location.z += gpos.z - slo
    bpy.context.view_layer.update(); pts = [spg.matrix_world @ Vector(c) for c in spg.bound_box]
    # the lenses stand upright facing local -Y (measured: glass at y 0..0.007, x +-0.055); powder sits on the front of the right lens
    Rw = spg.matrix_world.to_3x3().normalized(); fwd = (Rw @ Vector((0, -1, 0))).normalized()
    lens_c = spg.matrix_world @ Vector((0.031, -0.0035, 0.0))
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=0.0205, fill_type='NGON', location=lens_c); pw = bpy.context.object
    pw.rotation_euler = fwd.to_track_quat('Z', 'Y').to_euler()
    PW = bpy.data.materials.new('powder'); PW.use_nodes = True; pn = PW.node_tree.nodes; pl = PW.node_tree.links; pb = pn['Principled BSDF']
    pb.inputs['Base Color'].default_value = (0.62, 0.62, 0.6, 1); pb.inputs['Roughness'].default_value = 0.95
    tc = pn.new('ShaderNodeTexCoord')
    mpo = pn.new('ShaderNodeMapping'); mpo.inputs['Location'].default_value = (0.25, 0.45, 0); mpo.inputs['Scale'].default_value = (1 / 0.011, 1 / 0.014, 1); pl.new(tc.outputs['Object'], mpo.inputs['Vector'])
    gr = pn.new('ShaderNodeTexGradient'); gr.gradient_type = 'SPHERICAL'; pl.new(mpo.outputs['Vector'], gr.inputs['Vector'])      # the oval of one fingertip
    wv = pn.new('ShaderNodeTexWave'); wv.wave_type = 'RINGS'; wv.rings_direction = 'SPHERICAL';   # default ring direction is X, which drew straight bands
    wv.inputs['Scale'].default_value = 7; wv.inputs['Distortion'].default_value = 0.8
    wv.inputs['Detail'].default_value = 1; wv.inputs['Detail Scale'].default_value = 0.8; wn = pn.new('ShaderNodeTexNoise'); wn.inputs['Scale'].default_value = 1.6; wn.inputs['Detail'].default_value = 3; pl.new(mpo.outputs['Vector'], wn.inputs['Vector'])
    wo = pn.new('ShaderNodeVectorMath'); wo.operation = 'MULTIPLY_ADD'; wo.inputs[1].default_value = (0.35, 0.35, 0.0); pl.new(wn.outputs['Color'], wo.inputs[0]); pl.new(mpo.outputs['Vector'], wo.inputs[2])
    sy = pn.new('ShaderNodeVectorMath'); sy.operation = 'MULTIPLY'; sy.inputs[1].default_value = (1.0, 0.62, 1.0); pl.new(wo.outputs[0], sy.inputs[0])   # squashed in Y: ridges sweep across like a loop print
    pl.new(sy.outputs[0], wv.inputs['Vector'])   # Blender rings: ~3.2 x scale per unit; unit = 11 mm, so ridges ~0.5 mm apart
    nz = pn.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 900; nz.inputs['Detail'].default_value = 6; pl.new(tc.outputs['Object'], nz.inputs['Vector'])
    rg = pn.new('ShaderNodeMapRange'); rg.inputs['From Min'].default_value = 0.5; rg.inputs['From Max'].default_value = 0.78; pl.new(wv.outputs['Fac'], rg.inputs['Value'])   # thin sharp ridges
    m1 = pn.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; pl.new(rg.outputs[0], m1.inputs[0]); pl.new(gr.outputs['Fac'], m1.inputs[1])
    mm = pn.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; pl.new(m1.outputs[0], mm.inputs[0]); pl.new(nz.outputs['Fac'], mm.inputs[1])
    rr = pn.new('ShaderNodeMapRange'); rr.inputs['From Min'].default_value = 0.08; rr.inputs['From Max'].default_value = 0.3; rr.inputs['To Max'].default_value = 0.7
    pl.new(mm.outputs[0], rr.inputs['Value']); pl.new(rr.outputs[0], pb.inputs['Alpha']); pw.data.materials.append(PW)
    cams['c34'] = camera('c34', tuple(lens_c + fwd * 0.16 + Vector((0, 0, 0.05)) + (Rw @ Vector((0.04, 0, 0)))), tuple(lens_c + Vector((-0.004, 0, 0))), 90, tuple(lens_c), 5.6)
    lamp('rake34', tuple(lens_c + (Rw @ Vector((-0.25, 0, 0))) + fwd * 0.06 + Vector((0, 0, 0.03))), tuple(lens_c), 6, 0.05, (1.0, 0.95, 0.88))
    lamp('k34', tuple(lens_c + fwd * 0.3 + Vector((-0.25, 0, 0.35))), tuple(lens_c), 14, 0.25, (1.0, 0.86, 0.68))
    lamp('r34', tuple(lens_c + Vector((0.3, 0.35, 0.12))), tuple(lens_c), 5, 0.15, (0.75, 0.82, 1.0))

else:
    # ---- 35: the ten-print card under the desk lamp; its name line left blank ----
    for o in bpy.data.objects:
        if o.type == 'FONT' and 'UKJENT KVINNE' in o.data.body: o.data.body = 'Navn: ____________________   Sak nr. 1970/2389'
    cams['c35'] = camera('c35', P(-0.14, -0.16) + (0.2,), P(-0.01, 0.01) + (0.0,), 55, P(-0.07, 0.038) + (0.001,), 4.5)
    lamp('k35', P(-0.3, 0.15) + (0.4,), P(0, 0) + (0.0,), 10, 0.15, (1.0, 0.84, 0.62))
    # ---- 25: the garments laid out in a row, each with its label cut out: low along the row, sweater sharp, boot and coat beyond ----
    cams['c25'] = camera('c25', (X20 + 0.75, -0.95, 0.55), (X20b - 0.25, 0.05, 0.0), 32, tuple(gp20), 5.6)
    lamp('row25', (X20b, -0.9, 0.9), (X20b, 0, 0), 60, 2.5, (1.0, 0.86, 0.68))
    # ---- 36: close on the coat's satin lining at the neck, where its label was cut away ----
    cams['c36'] = camera('c36', (X20c - 0.1, gp20c.y - 0.16, 0.13), tuple(gp20c), 60, tuple(gp20c), 5.0)
    # ---- 37: macro on the cut edge of the sweater's label seam, loose threads lit from the side ----
    cams['c37'] = camera('c37', tuple(gp20 + Vector((0.04, -0.075, 0.07))), tuple(gp20), 100, tuple(gp20), 8.0)
    cams['c25'] = cams['s20b']; cams['c37'] = cams['s20a']   # use the angles approved in v2 (boot shaft, sweater label)
    lamp('rake37', tuple(gp20 + Vector((-0.22, 0.02, 0.04))), tuple(gp20), 4, 0.05, (1.0, 0.84, 0.62))

sc.view_settings.exposure = float(os.environ.get('EXPO', str(sc.view_settings.exposure)))
if os.environ.get('PCT'): r.resolution_percentage = int(os.environ['PCT'])
for k in V5:
    sc.camera = cams[k]; r.filepath = f'{OUT}/v5_{k}.png'; log('render', k); bpy.ops.render.render(write_still=True); log('done', k)
