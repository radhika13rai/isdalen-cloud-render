# ===== second pass, Section A: fog drift + grass sway (valley scene only) and CMU mocap walking (family / woman) =====
# Generated from pass2_valley.py (Section B) so both sections move the same way. exec'd by stills_A.py / stills_STREET.py when ANIM=1.
if 'GZ' not in globals():
    if 'ter' in globals():
        def GZ(x, y):
            o = Vector((x, y, 200)) - ter.location
            hit, loc_, *_ = ter.ray_cast(o, Vector((0, 0, -1)))
            return (loc_ + ter.location).z if hit else H(x, y)
    else:
        def GZ(x, y): return 0.0          # flat street
if 'SITE' not in globals(): SITE = (0.0, 0.0)
CHILD.update({'foot_l': 'ball_l', 'foot_r': 'ball_r'})   # feet are retargeted too (as in stills_B)
ANIM_HOOKS = globals().get('ANIM_HOOKS', []); ANIM_SETUP = globals().get('ANIM_SETUP', [])
# ===== second pass (valley): fog drift, grass sway, character motion, fog projection =====
# exec'd inside stills_B.py just before the ANIMATION block, only when ANIM=1.
# Fills ANIM_SETUP (fn(k), once per shot) and ANIM_HOOKS (fn(k, t), every frame, before breathing is layered on).
ARCH = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'archive')
def smooth(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def win(t, a, b): return smooth((t - a) / max(1e-6, b - a))

# ---------------- fog: drifting 4D noise x height density, per-shot thickening, a rolling bank for 21a ----------------
try:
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
        if k == 's01': m_ = 1.25 - 0.45 * win(t, 0.0, 3.0)        # 1: fog thins as the camera drifts in
        fogmul.outputs[0].default_value = m_
        bank_amp.outputs[0].default_value = 0.0
    ANIM_HOOKS.append(fog_hook)
except NameError as e:
    log('no valley fog in this scene', e)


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
ARM_OF = {n_: globals()[v_] for n_, v_ in (('father', 'fa'), ('girl1', 'g1'), ('girl2', 'g2'), ('woman', 'wa')) if v_ in globals()}
BASE = {n_: snap(a_) for n_, a_ in ARM_OF.items()}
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
    # CMU 82_08: the actor stands until ~8.5 s and walks at ~0.9 m/s from 9.2 s to 13.6 s (measured from the root track)
    # 3: the family walks up the trail; the father stops mid-step at 3.8 s ("stops dead"), the girls one step later
    's03': {'father': dict(all=[(0, 3.8, '82_08', 9.4, 13.2, 'lin'), (3.8, 5.3, '82_08', 13.2, 13.2, 'lin')], move=True, anchor=('82_08', 9.4)),
            'girl1':  dict(all=[(0, 4.3, '82_08', 9.2, 13.5, 'lin'), (4.3, 5.3, '82_08', 13.5, 13.5, 'lin')], move=True, anchor=('82_08', 9.2)),
            'girl2':  dict(all=[(0, 4.3, '82_08', 9.3, 13.6, 'lin'), (4.3, 5.3, '82_08', 13.6, 13.6, 'lin')], move=True, anchor=('82_08', 9.3))},
    # 11a: the woman walks away down the street
    's11a': {'woman': dict(keep=('neck_01',), all=[(0, 4.2, '82_08', 9.3, 13.5, 'lin')], move=True, anchor=('82_08', 9.3))},
    # 11b: she has stopped under the lamp: standing (82_08 standing part, breathing only)
    's11b': {'woman': dict(keep=('neck_01',), all=[(0, 3.5, '82_08', 1.0, 4.5, 'lin')], move=False, anchor=('82_08', 1.0))},
    # 12: her reflection walks right to left across the window and is gone by ~5 s; she holds once out of frame
    's12':  {'woman': dict(keep=('neck_01',), all=[(0, 4.4, '82_08', 9.2, 13.6, 'lin'), (4.4, 7.2, '82_08', 13.6, 13.6, 'lin')], move=True, anchor=('82_08', 9.2))},
}
def mocap_setup(k):
    # rest pose from the start, placement from this shot's SHOT_PREP (the woman stands somewhere else in each street shot)
    for n_, a_ in ARM_OF.items():
        loc_, rot_ = a_.location.copy(), a_.rotation_euler.copy()
        put(a_, BASE[n_]); a_.location = loc_; a_.rotation_euler = rot_
        BASE[n_] = (BASE[n_][0], loc_, rot_)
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
        for bn in spec.get('keep', ()):          # bones held in the framed pose (the woman's neck: 82_08 tips her head back on this rig)
            if bn in a_.pose.bones: a_.pose.bones[bn].matrix_basis = B[0][bn].copy()
        bpy.context.view_layer.update()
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


