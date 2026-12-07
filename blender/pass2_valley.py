# ===== second pass (valley): fog drift, grass sway, character motion, fog projection =====
# exec'd inside stills_B.py just before the ANIMATION block, only when ANIM=1.
# Fills ANIM_SETUP (fn(k), once per shot) and ANIM_HOOKS (fn(k, t), every frame, before breathing is layered on).
ARCH = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'archive')
def smooth(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def win(t, a, b): return smooth((t - a) / max(1e-6, b - a))

# ---------------- fog: drifting 4D noise x height density, per-shot thickening, a rolling bank for 21a ----------------
gpos = vn.nodes.new('ShaderNodeNewGeometry')
fmap = vn.nodes.new('ShaderNodeMapping'); FSC = Vector((0.11, 0.16, 0.24)); fmap.inputs['Scale'].default_value = FSC
vn.links.new(gpos.outputs['Position'], fmap.inputs['Vector'])
fnz = vn.nodes.new('ShaderNodeTexNoise'); fnz.noise_dimensions = '4D'; fnz.inputs['Scale'].default_value = 1.0
fnz.inputs['Detail'].default_value = 4.0; fnz.inputs['Roughness'].default_value = 0.55
vn.links.new(fmap.outputs[0], fnz.inputs['Vector'])
fmr = vn.nodes.new('ShaderNodeMapRange'); fmr.inputs['From Min'].default_value = 0.3; fmr.inputs['From Max'].default_value = 0.7
fmr.inputs['To Min'].default_value = 0.35; fmr.inputs['To Max'].default_value = 1.7
vn.links.new(fnz.outputs['Fac'], fmr.inputs['Value'])
def mnode(op, a, b=None, v=None):
    n_ = vn.nodes.new('ShaderNodeMath'); n_.operation = op
    vn.links.new(a, n_.inputs[0])
    if b is not None: vn.links.new(b, n_.inputs[1])
    elif v is not None: n_.inputs[1].default_value = v
    return n_
fogmul = vn.nodes.new('ShaderNodeValue'); fogmul.outputs[0].default_value = 1.0
d1 = mnode('MULTIPLY', dm.outputs[0], fmr.outputs[0]); d2 = mnode('MULTIPLY', d1.outputs[0], fogmul.outputs[0])
# bank: a slab of dense fog near the ground, centred on a moving line across the camera's right vector
bdot = vn.nodes.new('ShaderNodeVectorMath'); bdot.operation = 'DOT_PRODUCT'; vn.links.new(gpos.outputs['Position'], bdot.inputs[0])
bank_c = vn.nodes.new('ShaderNodeValue'); bank_c.outputs[0].default_value = -1e4
bank_amp = vn.nodes.new('ShaderNodeValue'); bank_amp.outputs[0].default_value = 0.0
b1 = mnode('SUBTRACT', bdot.outputs['Value'], bank_c.outputs[0]); b2 = mnode('ABSOLUTE', b1.outputs[0])
bmr = vn.nodes.new('ShaderNodeMapRange'); bmr.inputs['From Min'].default_value = 0.0; bmr.inputs['From Max'].default_value = 2.2
bmr.inputs['To Min'].default_value = 1.0; bmr.inputs['To Max'].default_value = 0.0; vn.links.new(b2.outputs[0], bmr.inputs['Value'])
bsep = vn.nodes.new('ShaderNodeSeparateXYZ'); vn.links.new(gpos.outputs['Position'], bsep.inputs[0])
GZS = GZ(*SITE)
bzr = vn.nodes.new('ShaderNodeMapRange'); bzr.inputs['From Min'].default_value = GZS + 0.4; bzr.inputs['From Max'].default_value = GZS + 2.6
bzr.inputs['To Min'].default_value = 1.0; bzr.inputs['To Max'].default_value = 0.0; vn.links.new(bsep.outputs['Z'], bzr.inputs['Value'])
b3 = mnode('MULTIPLY', bmr.outputs[0], bzr.outputs[0]); b4 = mnode('MULTIPLY', b3.outputs[0], fmr.outputs[0]); b5 = mnode('MULTIPLY', b4.outputs[0], bank_amp.outputs[0])
dsum = mnode('ADD', d2.outputs[0], b5.outputs[0]); vn.links.new(dsum.outputs[0], pv.inputs['Density'])
WIND = Vector((0.55, 0.2, 0.0))   # m/s
EXP0 = sc.view_settings.exposure; SUN0 = sun.energy; ENV0 = wn.nodes['Background'].inputs['Strength'].default_value
def fog_hook(k, t):
    off = WIND * t
    fmap.inputs['Location'].default_value = Vector((-off.x * FSC.x, -off.y * FSC.y, 0))
    fnz.inputs['W'].default_value = 0.07 * t
    m_ = 1.0; sun.energy = SUN0; wn.nodes['Background'].inputs['Strength'].default_value = ENV0
    if k == 's16a': m_ = 1.0 + 0.75 * win(t, 3.2, 6.1)
    elif k == 's16b': m_ = 1.0 + 0.35 * win(t, 0.6, 2.8)
    elif k == 's21b': m_ = 1.0 + 0.6 * win(t, 0.6, 3.0)
    elif k == 's14b':
        m_ = 1.0 - 0.18 * win(t, 1.5, 6.0); sun.energy = SUN0 * (1 + 0.25 * win(t, 1.5, 6.0))
        wn.nodes['Background'].inputs['Strength'].default_value = ENV0 * (1 + 0.1 * win(t, 1.5, 6.0))
    fogmul.outputs[0].default_value = m_
    sc.view_settings.exposure = EXP0 + (0.55 * win(t, 0.6, 3.0) if k == 's21b' else 0.0)
    if k == 's21a':
        L0, K0 = CAMINFO['s21a'][0], CAMINFO['s21a'][1]; f_ = (K0 - L0).normalized(); rg = f_.cross(Vector((0, 0, 1))).normalized()
        bdot.inputs[1].default_value = rg; c0 = rg.dot(K0)
        bank_c.outputs[0].default_value = c0 - 4.5 + 9.0 * (t / 3.2); bank_amp.outputs[0].default_value = 0.16
    else: bank_amp.outputs[0].default_value = 0.0
ANIM_HOOKS.append(fog_hook)

# ---------------- grass/heather sway: rotate each instance by travelling noise ----------------
try:
    gpos_n = N.new('GeometryNodeInputPosition')
    gsc = N.new('ShaderNodeVectorMath'); gsc.operation = 'SCALE'; gsc.inputs[3].default_value = 0.7; L.new(gpos_n.outputs[0], gsc.inputs[0])
    gofs = N.new('ShaderNodeVectorMath'); gofs.operation = 'ADD'; L.new(gsc.outputs[0], gofs.inputs[0])
    gnz = N.new('ShaderNodeTexNoise'); gnz.inputs['Scale'].default_value = 1.0; gnz.inputs['Detail'].default_value = 2.0; L.new(gofs.outputs[0], gnz.inputs['Vector'])
    gsub = N.new('ShaderNodeVectorMath'); gsub.operation = 'SUBTRACT'; gsub.inputs[1].default_value = (0.5, 0.5, 0.5); L.new(gnz.outputs['Color'], gsub.inputs[0])
    gmask = N.new('ShaderNodeVectorMath'); gmask.operation = 'MULTIPLY'; gmask.inputs[1].default_value = (1.0, 1.0, 0.25); L.new(gsub.outputs[0], gmask.inputs[0])
    gamp = N.new('ShaderNodeVectorMath'); gamp.operation = 'SCALE'; gamp.inputs[3].default_value = 0.0; L.new(gmask.outputs[0], gamp.inputs[0])
    e2r = N.new('FunctionNodeEulerToRotation'); L.new(gamp.outputs[0], e2r.inputs[0])
    roti = N.new('GeometryNodeRotateInstances'); L.new(ip.outputs[0], roti.inputs['Instances']); L.new(e2r.outputs[0], roti.inputs['Rotation'])
    for l_ in list(ng.links):
        if l_.from_node == ip and l_.to_node == jn: ng.links.remove(l_)
    L.new(roti.outputs[0], jn.inputs[0])
    def grass_hook(k, t):
        sway = 0.25 * math.sin(2 * math.pi * 0.4 * t)
        gofs.inputs[1].default_value = (0.9 * t + sway, 0.3 * t + sway * 0.4, 0.05 * t)
        gust = 1.0 + 0.9 * math.exp(-(((t + 1.3) % 5.0) - 2.5) ** 2 / 0.35)
        gamp.inputs[3].default_value = 0.17 * gust * (1.0 + 0.35 * math.sin(2 * math.pi * 0.4 * t + 1.0))
    ANIM_HOOKS.append(grass_hook)
except Exception as e:
    import traceback; traceback.print_exc(); log('grass sway', e)

# ---------------- characters: pose snapshots and blends ----------------
def snap(a): return ({pb.name: pb.matrix_basis.copy() for pb in a.pose.bones}, a.location.copy(), a.rotation_euler.copy())
def put(a, S):
    for pb in a.pose.bones: pb.matrix_basis = S[0][pb.name].copy()
    a.location = S[1].copy(); a.rotation_euler = S[2].copy(); bpy.context.view_layer.update()
def blend(a, A, B, w):
    for pb in a.pose.bones:
        ma, mb = A[0][pb.name], B[0][pb.name]
        pb.matrix_basis = Matrix.Translation(ma.to_translation().lerp(mb.to_translation(), w)) @ ma.to_quaternion().slerp(mb.to_quaternion(), w).to_matrix().to_4x4()
    a.location = A[1].lerp(B[1], w)
def rest(a):
    for pb in a.pose.bones: pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
def xaxis(a): return (a.matrix_world.to_3x3().normalized() @ Vector((1, 0, 0))).normalized()
try:
    # cop B: kneeling (current) -> reaching down to set marker 6; and a standing pose for 13b
    KB = snap(copb)
    aim(copb, 'spine_01', cdir(copb, 0, 0.42, 1.0)); aim(copb, 'spine_03', cdir(copb, 0, 0.5, 1.0))
    aim(copb, 'upperarm_l', cdir(copb, 0.12, 0.8, -0.6)); aim(copb, 'lowerarm_l', cdir(copb, 0.02, 0.55, -0.85)); aim(copb, 'hand_l', cdir(copb, 0.0, 0.3, -1.0))
    RB_ = snap(copb)
    rest(copb); copb.location.z = H(copb.location.x, copb.location.y) - 0.01; bpy.context.view_layer.update()
    arms_down(copb, 'l', 0.1, 0.13, 0.3); arms_down(copb, 'r', 0.1, 0.13, 0.3)
    SB = snap(copb); put(copb, KB)
    # cop A: standing pose (current) is the base of a slow walk along the edge
    SA = snap(copa)
    # detective: kneeling (current); a pose with the right hand up at the hat brim
    KD = snap(det)
    aim(det, 'upperarm_r', cdir(det, -0.25, 0.75, 0.3)); aim(det, 'lowerarm_r', cdir(det, 0.5, 0.35, 0.8)); aim(det, 'hand_r', cdir(det, 0.3, 0.6, 0.75))
    aim(det, 'neck_01', cdir(det, 0, 0.95, 0.35))
    BD = snap(det); put(det, KD)
except Exception as e:
    import traceback; traceback.print_exc(); log('pose setup', e)
def chars_setup(k):
    for a_, S in ((copb, KB), (copa, SA), (det, KD)): put(a_, S)
ANIM_SETUP.append(chars_setup)
def chars_hook(k, t):
    if k == 's13a':
        w = win(t, 0.4, 1.8) * (1 - win(t, 2.6, 3.9)); blend(copb, KB, RB_, w)
        # detective shifts his weight
        put(det, KD); sd = xaxis(det); det.location = KD[1] + sd * 0.025 * math.sin(2 * math.pi * t / 4.6)
        # officer A walks ~2 m along the edge, turned 90 degrees to his left
        put(copa, SA); copa.rotation_euler.z = SA[2].z - math.radians(90); bpy.context.view_layer.update()
        fw = (copa.matrix_world.to_3x3().normalized() @ Vector((0, -1, 0))); fw.z = 0; fw.normalize()
        e_ = win(t, 0.2, 0.9); dist = 0.44 * max(0.0, t - 0.55) if t > 0.9 else 0.44 * 0.35 * e_ * (t - 0.2) / 0.7
        ph = 2 * math.pi * 0.72 * t; ax = xaxis(copa); A = e_
        p_ = SA[1] + fw * dist; copa.location = Vector((p_.x, p_.y, H(p_.x, p_.y) - 0.01 + 0.012 * A * abs(math.sin(ph))))
        for s_, sg in (('l', 1), ('r', -1)):
            turn(copa, f'thigh_{s_}', ax, -sg * math.radians(17) * A * math.sin(ph))
            turn(copa, f'calf_{s_}', ax, math.radians(28) * A * max(0.0, math.sin(ph * sg + 1.1 * sg)) ** 1.5)
            turn(copa, f'upperarm_{s_}', ax, sg * math.radians(11) * A * math.sin(ph))
    elif k == 's13b':
        w = win(t, 0.15, 1.6); blend(copb, KB, SB, w)
    elif k == 's14a':
        w = win(t, 0.7, 1.6) * (1 - win(t, 2.1, 3.3)); blend(det, KD, BD, w)
    elif k == 's14b':
        put(det, KD)
        turn(det, 'neck_01', Vector((0, 0, 1)), math.radians(9) * win(t, 0.3, 3.6))
        turn(det, 'head', xaxis(det), math.radians(8) * win(t, 3.6, 6.8))
ANIM_HOOKS.append(chars_hook)

# ---------------- 14b: breath vapour (small volume puffs from the mouth) ----------------
try:
    BRM = bpy.data.materials.new('breath'); BRM.use_nodes = True; bt = BRM.node_tree; bt.nodes.remove(bt.nodes['Principled BSDF'])
    bpv = bt.nodes.new('ShaderNodeVolumePrincipled'); bpv.inputs['Color'].default_value = (0.92, 0.94, 0.96, 1)
    btc = bt.nodes.new('ShaderNodeTexCoord'); bgr = bt.nodes.new('ShaderNodeTexGradient'); bgr.gradient_type = 'SPHERICAL'
    bmp = bt.nodes.new('ShaderNodeMapping'); bt.links.new(btc.outputs['Object'], bmp.inputs[0]); bt.links.new(bmp.outputs[0], bgr.inputs[0])
    bnz = bt.nodes.new('ShaderNodeTexNoise'); bnz.noise_dimensions = '4D'; bnz.inputs['Scale'].default_value = 3.5; bnz.inputs['Detail'].default_value = 5; bt.links.new(btc.outputs['Object'], bnz.inputs['Vector'])
    bm1 = bt.nodes.new('ShaderNodeMath'); bm1.operation = 'MULTIPLY'; bt.links.new(bgr.outputs[0], bm1.inputs[0]); bt.links.new(bnz.outputs['Fac'], bm1.inputs[1])
    bden = bt.nodes.new('ShaderNodeMath'); bden.operation = 'MULTIPLY'; bden.inputs[1].default_value = 0.0; bt.links.new(bm1.outputs[0], bden.inputs[0])
    bt.links.new(bden.outputs[0], bpv.inputs['Density']); bt.links.new(bpv.outputs[0], bt.nodes['Material Output'].inputs['Volume'])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=24, ring_count=12); puff = bpy.context.object; puff.name = 'breath'; puff.data.materials.append(BRM)
    puff.hide_render = True; puff.visible_shadow = False
    MOUTH = [None]
    def breath_setup(k):
        if k != 's14b': return
        bpy.context.view_layer.update(); dg_b = bpy.context.evaluated_depsgraph_get()
        bod = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == det and o.name.endswith('.body'))
        ev = bod.evaluated_get(dg_b); mw_ = ev.matrix_world; hp = det.matrix_world @ det.pose.bones['head'].head
        fh = Vector((SITE[0] - DET[0], SITE[1] - DET[1], 0)).normalized()
        pts = [mw_ @ v.co for v in ev.data.vertices]; pts = [p_ for p_ in pts if (p_ - hp).length < 0.2 and p_.z > hp.z - 0.03]
        nose = max(pts, key=lambda p_: p_.dot(fh)); MOUTH[0] = nose + Vector((0, 0, -0.035)) + fh * 0.01; log('mouth', tuple(round(c, 3) for c in MOUTH[0]))
    ANIM_SETUP.append(breath_setup)
    def breath_hook(k, t):
        puff.hide_render = True; return   # breath vapour disabled: read as a blurry ball in front of the face (2026-12-07)
        ph_ = (t + 1.0) % 3.6; on = ph_ < 1.7; puff.hide_render = not on
        if not on: return
        fh = Vector((SITE[0] - DET[0], SITE[1] - DET[1], 0)).normalized(); fwd_ = Vector((fh.x, fh.y, -0.3)).normalized()
        upv_ = Vector((0, 0, 1)); mouth = MOUTH[0]
        s = ph_ / 1.7; r_ = 0.025 + 0.11 * s
        puff.location = mouth + fwd_ * (0.02 + 0.09 * s) + upv_ * (-0.09 * s); puff.scale = (r_, r_ * 0.8, r_ * 0.8)
        bden.inputs[1].default_value = 220.0 * math.sin(math.pi * min(1, s * 1.15)) ** 1.5 * (1 - s) ** 0.5
        bnz.inputs['W'].default_value = 0.6 * t
    ANIM_HOOKS.append(breath_hook)
except Exception as e:
    import traceback; traceback.print_exc(); log('breath', e)

# ---------------- 16a: the Svartediget postcard hangs faint in the fog behind the boulder ----------------
try:
    img16 = bpy.data.images.load(os.path.join(ARCH, 'svartediget_186.jpg'))
    L0, K0 = CAMINFO['s16a'][0], CAMINFO['s16a'][1]
    camm = K0 + Matrix.Rotation(math.radians(-25 * 0.5), 4, 'Z') @ (L0 - K0)
    away = (K0 - camm); away.z = 0; away.normalize()
    pc16 = K0 + away * 9.0 + Vector((0, 0, 2.4))
    W16 = 8.0; H16 = W16 * img16.size[1] / img16.size[0]
    bpy.ops.mesh.primitive_plane_add(size=1); pj = bpy.context.object; pj.name = 'proj16'; pj.scale = (W16, H16, 1)
    pj.location = pc16; pj.rotation_mode = 'QUATERNION'; pj.rotation_quaternion = (camm - pc16).to_track_quat('Z', 'Y')
    for vis_ in ('visible_shadow', 'visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter'):
        try: setattr(pj, vis_, False)
        except Exception: pass
    PJ = bpy.data.materials.new('proj16'); PJ.use_nodes = True; pt = PJ.node_tree; pt.nodes.remove(pt.nodes['Principled BSDF'])
    pim = pt.nodes.new('ShaderNodeTexImage'); pim.image = img16; pim.extension = 'CLIP'
    pbw = pt.nodes.new('ShaderNodeRGBToBW'); pt.links.new(pim.outputs['Color'], pbw.inputs[0])
    ptint = pt.nodes.new('ShaderNodeMix'); ptint.data_type = 'RGBA'; ptint.blend_type = 'MULTIPLY'; ptint.inputs['Factor'].default_value = 1.0
    pt.links.new(pbw.outputs[0], ptint.inputs[6]); ptint.inputs[7].default_value = (1.0, 0.86, 0.66, 1)
    pem = pt.nodes.new('ShaderNodeEmission'); pem.inputs['Strength'].default_value = 1.1; pt.links.new(ptint.outputs[2], pem.inputs['Color'])
    ptr = pt.nodes.new('ShaderNodeBsdfTransparent')
    # soft oval edge mask x fade
    ptc = pt.nodes.new('ShaderNodeTexCoord'); pmp = pt.nodes.new('ShaderNodeMapping'); pmp.inputs['Location'].default_value = (-1.0, -1.0, 0); pmp.inputs['Scale'].default_value = (2.0, 2.0, 1.0)
    pt.links.new(ptc.outputs['UV'], pmp.inputs[0])
    pln = pt.nodes.new('ShaderNodeVectorMath'); pln.operation = 'LENGTH'; pt.links.new(pmp.outputs[0], pln.inputs[0])
    pmr = pt.nodes.new('ShaderNodeMapRange'); pmr.inputs['From Min'].default_value = 0.3; pmr.inputs['From Max'].default_value = 1.0; pmr.inputs['To Min'].default_value = 1.0; pmr.inputs['To Max'].default_value = 0.0
    pt.links.new(pln.outputs['Value'], pmr.inputs['Value'])
    pfade = pt.nodes.new('ShaderNodeMath'); pfade.operation = 'MULTIPLY'; pfade.inputs[1].default_value = 0.0; pt.links.new(pmr.outputs[0], pfade.inputs[0])
    pmix = pt.nodes.new('ShaderNodeMixShader'); pt.links.new(pfade.outputs[0], pmix.inputs[0]); pt.links.new(ptr.outputs[0], pmix.inputs[1]); pt.links.new(pem.outputs[0], pmix.inputs[2])
    pt.links.new(pmix.outputs[0], pt.nodes['Material Output'].inputs['Surface']); pj.data.materials.append(PJ)
    pj.hide_render = True
    def proj_hook(k, t):
        pj.hide_render = (k != 's16a')
        pfade.inputs[1].default_value = 0.26 * win(t, 1.0, 2.3) * (1 - win(t, 4.3, 5.5))
    ANIM_HOOKS.append(proj_hook)
except Exception as e:
    import traceback; traceback.print_exc(); log('proj16', e)

# ---------------- 17: the ribbon's loose end flutters; a dew drop on the satin ----------------
try:
    rbase = [v.co.copy() for v in rob.data.vertices]
    xe = max(w_.x for w_ in rbase); xs = min(w_.x for w_ in rbase)
    def rib_hook(k, t):
        if k != 's17': return
        for v, b in zip(rob.data.vertices, rbase):
            u = (b.x - xs) / max(1e-6, xe - xs); w = smooth((u - 0.72) / 0.28)
            if w <= 0: continue
            v.co = b + Vector((0, 0.0012 * w * math.sin(2 * math.pi * 1.1 * t + u * 9), 0.0028 * w * math.sin(2 * math.pi * 1.3 * t + u * 7 + 0.6)))
        rob.data.update()
    ANIM_HOOKS.append(rib_hook)
    DEW = bpy.data.materials.new('dew'); DEW.use_nodes = True; dbs = DEW.node_tree.nodes['Principled BSDF']
    dbs.inputs['Transmission Weight'].default_value = 1.0; dbs.inputs['Roughness'].default_value = 0.0; dbs.inputs['IOR'].default_value = 1.33
    mid = pts_[17]; bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0019, segments=24, ring_count=12, location=(mid[0], mid[1], surf(mid[0], mid[1]) + 0.0072))
    dew = bpy.context.object; dew.scale = (1, 1, 0.6); dew.data.materials.append(DEW)
    for p_ in dew.data.polygons: p_.use_smooth = True
except Exception as e:
    import traceback; traceback.print_exc(); log('ribbon flutter', e)
