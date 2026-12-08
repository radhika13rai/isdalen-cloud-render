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

# ---------------- characters: CMU motion capture (mocap.cs.cmu.edu), retargeted by bone direction ----------------
_HERE = os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1]))
if _HERE not in sys.path: sys.path.insert(0, _HERE)
from bvh_fk import BVH
MOC = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'mocap'); _CL = {}
def clip(n):
    if n not in _CL: _CL[n] = BVH(os.path.join(MOC, n + '.bvh'))
    return _CL[n]
MAP = [('spine_01', 'LowerBack', 'Spine1'), ('spine_03', 'Spine1', 'Neck1'), ('neck_01', 'Neck1', 'Head'),
       ('upperarm_l', 'LeftArm', 'LeftForeArm'), ('lowerarm_l', 'LeftForeArm', 'LeftHand'), ('hand_l', 'LeftHand', 'LeftFingerBase'),
       ('upperarm_r', 'RightArm', 'RightForeArm'), ('lowerarm_r', 'RightForeArm', 'RightHand'), ('hand_r', 'RightHand', 'RightFingerBase'),
       ('thigh_l', 'LeftUpLeg', 'LeftLeg'), ('calf_l', 'LeftLeg', 'LeftFoot'), ('foot_l', 'LeftFoot', 'LeftToeBase'),
       ('thigh_r', 'RightUpLeg', 'RightLeg'), ('calf_r', 'RightLeg', 'RightFoot'), ('foot_r', 'RightFoot', 'RightToeBase')]
ARMS = {'upperarm_l', 'lowerarm_l', 'hand_l', 'upperarm_r', 'lowerarm_r', 'hand_r'}
# 23_03 ping-pong window stops at 3.05 s: the CMU take has a marker glitch at 3.13 s (head jumps ~3 cm in one frame)
SCALE_M = 0.0565          # metres per BVH unit (CMU hip height ~17 units ~ 0.96 m)
def snap(a): return ({pb.name: pb.matrix_basis.copy() for pb in a.pose.bones}, a.location.copy(), a.rotation_euler.copy())
def put(a, S):
    for pb in a.pose.bones: pb.matrix_basis = S[0][pb.name].copy()
    a.location = S[1].copy(); a.rotation_euler = S[2].copy()
BASE = {'copa': snap(copa), 'copb': snap(copb), 'det': snap(det)}
ARM_OF = {'copa': copa, 'copb': copb, 'det': det}
def seg_src(sg, t):
    t0, t1, cn, s0, s1, mode = sg
    if mode == 'pp':
        span = s1 - s0; x = (t - t0) % (2 * span); return s0 + (x if x < span else 2 * span - x)
    return s0 + (s1 - s0) * (min(max(t, t0), t1) - t0) / max(1e-6, t1 - t0)
def track_eval(segs, t):
    """joint positions of the active segment, crossfaded (0.35 s) from the previous segment"""
    i = max([k for k, sg in enumerate(segs) if t >= sg[0]] or [0])
    def P(k): sg = segs[k]; c = clip(sg[2]); return c.fk(seg_src(sg, t) / c.frame_time)
    cur = P(i)
    if i > 0 and t - segs[i][0] < 0.35:
        w = smooth((t - segs[i][0]) / 0.35); prv = P(i - 1)
        return {n: prv[n].lerp(cur[n], w) for n in cur}, True
    return cur, False
from retarget_rot import apply_rot
CHILD.update({'pelvis': 'spine_01'})
BODY_ROT = {'pelvis', 'spine_01', 'spine_03', 'neck_01', 'thigh_l', 'calf_l', 'foot_l', 'thigh_r', 'calf_r', 'foot_r'}
def _slerp_rots(A, B, w): return {n: A[n].to_quaternion().slerp(B[n].to_quaternion(), w).to_matrix() for n in B}
def rot_eval(segs, t):
    """joint world rotations of the active segment, crossfaded (0.35 s) from the previous one"""
    i = max([k for k, sg in enumerate(segs) if t >= sg[0]] or [0])
    def R(k): sg = segs[k]; c = clip(sg[2]); return c.fk_rot(seg_src(sg, t) / c.frame_time)
    cur = R(i)
    if i > 0 and t - segs[i][0] < 0.35: return _slerp_rots(R(i - 1), cur, smooth((t - segs[i][0]) / 0.35))
    return cur
def heading(Pj):
    r = Pj['RightUpLeg'] - Pj['LeftUpLeg']; r.z = 0; r.normalize(); return Vector((0, 0, 1)).cross(r).normalized()
# per shot: name -> dict(all=segs, arms=segs|None, move=bool, anchor=(clip, src_t), yaw=deg)
SHOTMOC = {
    # officer B: walks up, bends at the waist, sets the marker down with his left hand, straightens (CMU 69_74)
    's13a': {'copb': dict(all=[(0, 4.6, '69_74', 0.3, 4.9, 'lin')], move=True, anchor=('69_74', 2.8)),
             'copa': dict(all=[(0, 4.6, '82_08', 6.0, 10.6, 'lin')], move=True, anchor=('82_08', 6.0), yaw=-90),
             'det':  dict(all=[(0, 4.6, '23_03', 2.0, 3.05, 'pp')], move=False, anchor=('23_03', 2.4))},
    's13b': {'copb': dict(all=[(0, 1.8, '69_74', 6.3, 8.1, 'lin')], move=True, anchor=('69_74', 6.4)),
             'copa': dict(all=[(0, 1.8, '82_08', 1.0, 2.8, 'lin')], move=False, anchor=('82_08', 1.0)),
             'det':  dict(all=[(0, 1.8, '23_03', 2.0, 3.05, 'pp')], move=False, anchor=('23_03', 2.4))},
    's14a': {'det':  dict(all=[(0, 3.7, '23_03', 2.0, 3.05, 'pp')],
                          # arms held still in the framed crouch pose, following the torso (user: no hand movement; hat-touch and reach both looked wrong)
                          arms_hold=True,
                          move=False, anchor=('23_03', 2.4)),
             'copa': dict(all=[(0, 3.7, '82_08', 1.0, 4.7, 'lin')], move=False, anchor=('82_08', 1.0))},
    # 14b is a close-up framed on the v1 pose: keep that pose, add the mocap's upper-body motion as scaled deltas
    's14b': {'det':  dict(all=[(0, 7.0, '23_03', 2.0, 3.05, 'pp')], move=False, anchor=('23_03', 2.4), delta=0.35, bones=('spine_01', 'spine_03', 'neck_01'))},
}
def mocap_setup(k):
    for n_, a_ in ARM_OF.items(): put(a_, BASE[n_])
ANIM_SETUP.append(mocap_setup)
def mocap_hook(k, t):
    for n_, spec in SHOTMOC.get(k, {}).items():
        a_ = ARM_OF[n_]; B = BASE[n_]
        if spec.get('delta'):
            put(a_, B); bpy.context.view_layer.update()
            ca = clip(spec['anchor'][0]); PA = ca.fk(spec['anchor'][1] / ca.frame_time); Pall, _ = track_eval(spec['all'], t)
            for tb, j0, j1 in MAP:
                if tb not in spec['bones'] or tb not in a_.pose.bones: continue
                vr, vn = PA[j1] - PA[j0], Pall[j1] - Pall[j0]
                if vr.length < 0.3 or vn.length < 0.3: continue
                mw = a_.matrix_world; pbs = a_.pose.bones
                d0 = (mw @ pbs[CHILD[tb]].head - mw @ pbs[tb].head).normalized()
                R = Quaternion().slerp(vr.rotation_difference(vn), spec['delta'])   # same yaw frame for both: heading-invariant
                try: aim(a_, tb, (R.to_matrix() @ d0).normalized())
                except Exception: pass
            continue
        for pb in a_.pose.bones: pb.matrix_basis = Matrix.Identity(4)
        a_.location = B[1].copy(); a_.rotation_euler = B[2].copy(); bpy.context.view_layer.update()
        ca = clip(spec['anchor'][0]); PA = ca.fk(spec['anchor'][1] / ca.frame_time)
        ft = (a_.matrix_world.to_3x3().normalized() @ Vector((0, -1, 0))); ft.z = 0; ft.normalize()
        ft = Matrix.Rotation(math.radians(spec.get('yaw', 0)), 3, 'Z') @ ft
        fs = heading(PA); ang = math.atan2(fs.x * ft.y - fs.y * ft.x, fs.dot(ft)); Q = Matrix.Rotation(ang, 3, 'Z')
        Pall, _ = track_eval(spec['all'], t); Parm = track_eval(spec['arms'], t)[0] if spec.get('arms') else None
        if spec['move']:
            d = Q @ (Pall['Hips'] - PA['Hips']) * SCALE_M; a_.location = Vector((B[1].x + d.x, B[1].y + d.y, B[1].z))
            bpy.context.view_layer.update()
        # body (pelvis, spine, neck, legs): full joint rotations incl. twist, so knees and feet point the right way;
        # arms: bone directions (the CMU wrist/forearm roll does not transfer cleanly to this A-pose rig)
        ca_all = clip(spec['all'][0][2])
        apply_rot(a_, CHILD, rot_eval(spec['all'], t), ca_all, Q, only=BODY_ROT)
        if spec.get('arms_hold'):
            for bn in ['clavicle_l', 'clavicle_r']:
                if bn in a_.pose.bones: a_.pose.bones[bn].matrix_basis = B[0][bn].copy()
            bpy.context.view_layer.update()
            # fixed rest pose for the whole shot: arms hang wide and slightly forward, hands clear outside the knees
            for sd_ in 'lr': arms_down(a_, sd_, fwd=spec.get('hold_fwd', 0.3), out=spec.get('hold_out', 0.42), bend=0.3)
        for tb, j0, j1 in MAP:
            if tb not in ARMS or spec.get('arms_hold'): continue
            if Parm is not None and tb in ARMS:
                # arms come from another clip: turn that clip's facing onto the body clip's facing, frame by frame
                ha, hb = heading(Parm), heading(Pall); aa = math.atan2(ha.x * hb.y - ha.y * hb.x, ha.dot(hb))
                v = Q @ (Matrix.Rotation(aa, 3, 'Z') @ (Parm[j1] - Parm[j0]))
            else:
                v = Q @ (Pall[j1] - Pall[j0])
            if v.length < 0.3 or tb not in a_.pose.bones: continue
            try: aim(a_, tb, v.normalized())
            except Exception: pass
        mw = a_.matrix_world; pbs = a_.pose.bones
        gx, gy = a_.location.x, a_.location.y
        low = min([(mw @ pbs[b].head).z for b in ('ball_l', 'ball_r') if b in pbs] + [(mw @ pbs[b].head).z - 0.055 for b in ('calf_l', 'calf_r')])
        a_.location.z -= low - (GZ(gx, gy) + 0.02); bpy.context.view_layer.update()
ANIM_HOOKS.append(mocap_hook)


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
    # dew drop removed 2026-12-07 (invented prop)
except Exception as e:
    import traceback; traceback.print_exc(); log('ribbon flutter', e)
