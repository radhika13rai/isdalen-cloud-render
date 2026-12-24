# Motion test: shot 41 (reception, side on) -> hidden cut -> shot 42 (street, she steps out). User 2026-12-24.
# exec'd from stills_BERGEN.py when ANIM is set and SHOTS=h4142. Writes OUT/h4142/%04d.png (FRAMES=a-b limits the range).
# One sideways truck in the same world direction (+out, towards the street) and the same screen direction in both shots.
# The cover: a hotel guest standing close to the lens at the end of 41, a pedestrian close to the lens at the start of 42;
# the cut happens on a frame where the frame is fully covered. Low quality for the test: 50 % size, samples from the run input.
import random
FPS = 30; H = 5; D41, D42, V = 4.9, 2.4, 0.3            # durations (s, from the VO), truck speed (m/s, calm)
sc.render.fps = FPS; r.resolution_percentage = int(os.environ.get('PCT', '50' if os.environ.get('LITE') == 'test' else '100'))   # full quality unless lite=test
N41 = int(round(D41 * FPS)); N42 = int(round(D42 * FPS)); NF = H + N41 + N42 + H
def p41(t):                                              # approved h41 framing at t=0, trucking towards the front wall
    c = _LV(2.6, 4.4 - V * t, 1.45); l = _LV(-2.0, 3.3 - V * t * 0.5, 1.35); return c, l
def p42(t):                                              # approved h42 framing at the END (t=D42), trucking away from the facade
    back = _o * (V * (D42 - t)); c = _W + _t * 6.0 + _o * 2.6 + Vector((0, 0, 1.5)) - back
    l = _W - _t * 0.6 - _o * 0.2 + Vector((0, 0, 1.3)) - back * 0.5; return c, l
FOC41 = _LV(-2.0, 3.9, 1.2); FOC42 = _W + Vector((0, 0, 1.2))
# the covers: a guest / a pedestrian WALKING across, close to the lens (user 2026-12-24: the block must last a fraction of a
# second; static covers blocked for a whole second). They cross the lens axis exactly on the cut frame, moving towards the
# building (-out), the same screen direction as the camera's truck, so each wipe takes about half a second.
WV = 1.3                                                  # walking speed (m/s)
c1, l1 = p41(D41); d1 = (l1 - c1); d1.z = 0; d1.normalize(); g1 = c1 + d1 * 0.40   # v4: at 0.32 the lens clipped into his sleeve (black frames)
c2, l2 = p42(0.0); d2 = (l2 - c2); d2.z = 0; d2.normalize(); g2 = c2 + d2 * 0.36   # v4: at 0.41 his side-on profile left a fifth of the frame open     # 35 mm vs 24 mm: further away for the same screen size
wo = -_o; wo.z = 0; wo.normalize()
cov1 = walker('pa_m1', 0, 0, 1, 1, at=(g1.x, g1.y, _GZ), face=(wo.x, wo.y), only='h41', scl=1.06)
cov2 = walker('pa_m2', 0, 0, 1, 1, at=(g2.x, g2.y, ground_at(g2.x, g2.y)), face=(wo.x, wo.y), only='h42', scl=1.04)
A1 = next(o for o in cov1 if o.type == 'ARMATURE'); A2 = next(o for o in cov2 if o.type == 'ARMATURE')
B1 = A1.location.copy() + wo * 0.06; B2 = A2.location.copy() - wo * 0.075   # v3: 0.12 overshot (a third of the frame showed)   # v5 check: a sliver still showed at the right edge on both cut frames -> both 4 cm back
# v2 check: the guest blurred to near-black brown, the street man to blue-grey -> a soft light on the guest's back near the cut
gl_ = bpy.data.lights.new('cover_fill', 'POINT'); gl_.shadow_soft_size = 0.15 * SC; gl_.color = lin(0xd8dce6)[:3]
GL = bpy.data.objects.new('cover_fill', gl_); sc.collection.objects.link(GL)
def cover_at(A, B, cov, dt):                              # dt: seconds from the cut; hidden when well out of frame
    A.location = B + wo * (WV * dt)
    for o in cov: o['vis'] = abs(dt) < 0.9
log('covers', [round(x, 2) for x in g1], [round(x, 2) for x in g2])
cd = bpy.data.cameras.new('cut'); cam = bpy.data.objects.new('cut', cd); sc.collection.objects.link(cam); sc.camera = cam
cd.sensor_width = 36; cd.dof.use_dof = True; cd.dof.aperture_fstop = 260.0; cd.clip_start = 0.00012; cd.clip_end = 50
rain = bpy.data.objects.get('rain'); R0 = rain.location.copy() if rain else None
fa, fb = 1, NF
if os.environ.get('FRAMES'): fa, fb = [int(x) for x in os.environ['FRAMES'].split('-')]; fb = min(fb, NF)
os.makedirs(f'{OUT}/h4142', exist_ok=True)
for f in range(fa, fb + 1):
    i = f - 1
    if i < H + N41: k = 'h41'; t = (i - H) / FPS; c, l = p41(t); foc = FOC41; cd.lens = 24; cd.shift_y = 0.0
    else: k = 'h42'; t = (i - H - N41) / FPS; c, l = p42(t); foc = FOC42; cd.lens = 35; cd.shift_y = 0.07
    cover_at(A1, B1, cov1, t - D41 if k == 'h41' else 9); cover_at(A2, B2, cov2, t if k == 'h42' else 9)
    GL.location = (c + Vector((0, 0, 0.05)) - d1 * 0.08) * SC; gl_.energy = (3.5 * SC * SC) if (k == 'h41' and t > D41 - 0.9) else 0.0   # v3: lit from above, his near side went black
    for o in bpy.data.objects:
        if 'only' in o: o.hide_render = o['only'] != k or not o.get('vis', True)
    cam.location = c * SC; cam.rotation_euler = (l - c).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.focus_distance = (foc - c).length * SC
    if rain:                                             # fresh drizzle every frame (static streaks would hang in the air)
        rr = random.Random(1000 + f); rain.location = R0 + (_t * rr.uniform(-1.5, 1.5) + _o * rr.uniform(-0.6, 0.6) + Vector((0, 0, rr.uniform(-0.8, 0.8)))) * SC
    r.filepath = f'{OUT}/h4142/{f:04d}.png'; bpy.ops.render.render(write_still=True); log('frame', f, k, round(t, 2))
