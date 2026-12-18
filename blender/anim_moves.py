# Shared camera-move renderer for scenes without their own animation block (Section A: stills_A / EVD / OBJ / STREET).
# exec'd at the end of a scene script that defines: bpy, sc, r, cams, ONLY, OUT, log, MOVES and (optionally) SHOT_PREP(k).
# ANIM=1 renders PNG sequences OUT/<shot>/0001.png...; FRAMES=a-b limits the frame range (1-based, inclusive).
# Move keys (metres / degrees): fwd (camera + look), push (camera only), right0/right (lateral start offset / travel),
# up, dz (world vertical), orbit0/orbit (start angle / travel about the look point, + = clockwise from above),
# tilt (raise look point), rack_from (focus starts at this fraction of the focus distance, arrives at rack_t s),
# ffollow (focus point travels with the slide), cuts=(n, amp): n hard cuts, each segment drifting +-amp alternately.
import bpy, math, os, random
from mathutils import Vector, Matrix, Euler
FPS = 30; sc.render.fps = FPS; r.use_persistent_data = True
if not os.environ.get('PCT'): r.resolution_percentage = 100
def _ease(s, dur, T=0.4):
    d = (lambda x: x * x / (2 * T) if x < T else x - T / 2)
    return d(min(max(s, 0), dur)) / d(dur)
random.seed(20261214)     # same breathing phases in every 24-frame chunk (a fresh Blender per chunk must not re-roll them)
_BONES = []
for a_ in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
    for bn in ('spine_03', 'spine_02', 'neck_01'):
        pb_ = a_.pose.bones.get(bn)
        if pb_: _BONES.append((pb_, pb_.matrix_basis.copy(), {'spine_03': 1.2, 'spine_02': 0.7, 'neck_01': -0.6}[bn], random.uniform(0, 6.28), random.uniform(0.26, 0.32)))
# CALM (user, 2026-12-13: Section E "cuts and zooms abruptly"): constant-speed moves (no lurch from rest), speeds capped relative to
# the subject distance, and HANDLE extra frames before/after each shot so the edit can dissolve across every cut.
CALM = bool(globals().get('CALM') or os.environ.get('CALM'))
H = int(os.environ.get('HANDLE', globals().get('HANDLE', 0)))
def _calm(mv, D, dur):
    mv = dict(mv); D = max(D, 0.3)
    CP, CS, CO = globals().get('CAP_PUSH', 0.03), globals().get('CAP_SLIDE', 0.025), globals().get('CAP_ORBIT', 2.5)   # per-scene caps (user 2026-12-18: vary the moves)
    z = abs(mv.get('push', 0)) + abs(mv.get('fwd', 0)); cap = CP * D * dur        # approach <= 3 % of the subject distance per second
    if z > cap:
        for kk in ('push', 'fwd'): mv[kk] = mv.get(kk, 0) * cap / z
    for kk in ('right', 'up', 'dz'):
        cap = CS * D * dur
        if abs(mv.get(kk, 0)) > cap: mv[kk] = math.copysign(cap, mv[kk])
    if abs(mv.get('orbit', 0)) > CO * dur: mv['orbit'] = math.copysign(CO * dur, mv['orbit'])
    if abs(mv.get('tilt', 0)) > 0.6 * dur: mv['tilt'] = math.copysign(0.6 * dur, mv['tilt'])
    return mv
for k in ONLY:
    if k not in MOVES: log('no move for', k); continue
    dur, mv = MOVES[k]; nf = int(round(dur * FPS)) + 2 * H; fa, fb = 1, nf
    if os.environ.get('FRAMES'): fa, fb = [int(x) for x in os.environ['FRAMES'].split('-')]; fb = min(fb, nf)
    if 'SHOT_PREP' in globals(): SHOT_PREP(k)
    for h_ in globals().get('ANIM_SETUP', []): h_(k)
    cam = cams[k]; sc.camera = cam; bpy.context.view_layer.update()
    L0 = cam.matrix_world.to_translation(); fwd = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
    D0 = cam.data.dof.focus_distance; K0 = L0 + fwd * D0; F0 = K0.copy()
    if CALM: mv2 = _calm(mv, D0, dur); log('calm', k, 'D', round(D0, 2), {kk: round(vv, 3) for kk, vv in mv2.items() if isinstance(vv, (int, float))}); mv = mv2
    rgt = fwd.cross(Vector((0, 0, 1))).normalized(); upv = rgt.cross(fwd).normalized()
    os.makedirs(f'{OUT}/{k}', exist_ok=True)
    for f in range(fa, fb + 1):
        t = (f - 1 - H) / FPS; u = t / dur if CALM else _ease(t, dur)
        if mv.get('cuts'):                       # hard cuts: each segment drifts its own way, starting from the rest frame
            n, amp = mv['cuts']; seg = min(n - 1, int(t / (dur / n))); us = (t - seg * dur / n) / (dur / n)
            sl = (amp if seg % 2 == 0 else -amp) * (us - 0.5) + (seg - (n - 1) / 2) * amp * 0.6
        else:
            sl = mv.get('right0', 0) + mv.get('right', 0) * u
        loc = L0 + fwd * (mv.get('fwd', 0) * u + mv.get('push', 0) * u) + rgt * sl + upv * mv.get('up', 0) * u + Vector((0, 0, mv.get('dz', 0) * u))
        look = K0 + upv * mv.get('up', 0) * u + rgt * sl + fwd * mv.get('fwd', 0) * u
        ang = mv.get('orbit0', 0) + mv.get('orbit', 0) * u
        if ang: loc = look + Matrix.Rotation(math.radians(-ang), 4, 'Z') @ (loc - look)
        if mv.get('tilt'):
            dist = (look - loc).length; look = look + Vector((0, 0, math.tan(math.radians(mv['tilt'] * u)) * dist))
        q = (look - loc).to_track_quat('-Z', 'Y')
        br = Euler((math.radians(0.15) * math.sin(2 * math.pi * 0.2 * t + 0.7), math.radians(0.12) * math.sin(2 * math.pi * 0.17 * t + 2.1), math.radians(0.08) * math.sin(2 * math.pi * 0.23 * t))).to_quaternion()
        cam.location = loc; cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = q @ br
        Fp = F0 + (rgt * sl if mv.get('ffollow') else Vector()) + (fwd * mv.get('fwd', 0) * u)
        fd = (Fp - loc).length
        if mv.get('rack_from'):
            rt = mv.get('rack_t', dur - 0.5); w = min(1, max(0, (t - (rt - 0.6)) / 0.6)); w = w * w * (3 - 2 * w)
            fd = fd * (mv['rack_from'] + (1 - mv['rack_from']) * w)
        cam.data.dof.focus_distance = fd
        for pb_, base, amp, ph_, fr in _BONES: pb_.matrix_basis = base.copy()
        for h_ in globals().get('ANIM_HOOKS', []): h_(k, t)          # fog drift, grass sway, mocap
        for pb_, base, amp, ph_, fr in ([] if k in globals().get('NO_BREATH', ()) else _BONES):   # breathing on top (off where hands rest on things)
            pb_.matrix_basis = pb_.matrix_basis @ Matrix.Rotation(math.radians(amp) * math.sin(2 * math.pi * fr * t + ph_), 4, 'X')
        r.filepath = f'{OUT}/{k}/{f:04d}.png'; bpy.ops.render.render(write_still=True); log('frame', k, f, '/', nf)
    log('done', k)
