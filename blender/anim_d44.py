# Shot 44 motion (user approved the still 2026-12-27): "After that, she vanished into the city,"
# exec'd from stills_BERGEN.py when ANIM is set and SHOTS=d44. Writes OUT/d44/%04d.png (FRAMES=a-b limits the range).
# - Camera: starts on the approved framing and cranes slowly up and back (calm, no handheld, no orbit).
# - The crowd walks: every walker moves along their heading at their own pace, legs stepping in time with the distance
#   covered (no gliding); oncoming walkers who would touch are slowed so nobody walks through anybody.
# - She walks on into the crowd and her crimson fades to the same white as everyone else by the end of the line.
# - Traffic in the lanes drives at a calm city pace along the bending road; parked cars stay put.
import random
FPS = 30; H = 5; D = 2.25                                    # VO 4:14.57-4:16.82
sc.render.fps = FPS; r.resolution_percentage = int(os.environ.get('PCT', '50' if os.environ.get('LITE') == 'test' else '100'))
N = int(round(D * FPS)); NF = H + N + H
def tsec(f): return (f - 1 - H) / FPS                      # frame -> seconds from the start of the line (handles are negative / > D)

# ---- camera: approved d44 framing at t=0, then up 0.6 m/s and back 0.25 m/s, look point drifting 0.15 m/s ahead ----
Z = Vector((0, 0, 1))
def cam_at(t):
    tt = max(-H / FPS, t)
    return _cp + (-_dR * 0.25 + Z * 0.6) * tt, _lk + _dR * 0.15 * tt
FOC = _Q + _dR * 4.0 + Vector((0, 0, 1.0))
cam = cams['d44']; sc.camera = cam

# ---- walkers ----
rnd = random.Random(4401)
W = []
for w in WALKERS:
    if w['only'] != 'd44': continue
    arm = w['arm']; d = Vector((w['face'][0], w['face'][1], 0)); d.normalize()
    props = [o for o in w['objs'] if o is not arm and o.parent is not arm and o.name in bpy.data.objects]
    her = w['name'] == 'woman'
    umb = any(o.name.startswith('Cone') for o in props)
    W.append(dict(arm=arm, props=props, p0=arm.location.copy(), pp0=[o.location.copy() for o in props], d=d, k=w['k'], sz=w['sz'],
                  v=1.15 if her else rnd.uniform(1.0, 1.4), her=her, r=0.42 if umb else 0.28))
def pos(w, t): return w['p0'] + w['d'] * (w['v'] * t)
TS = [tsec(f) for f in range(1, NF + 1)]
for it in range(40):                                        # slow down whoever would walk into someone
    hit = False
    for i in range(len(W)):
        for j in range(i + 1, len(W)):
            a, b = W[i], W[j]; lim = a['r'] + b['r']
            if (a['p0'] - b['p0']).length < lim: continue    # already side by side in the approved still
            if min(((pos(a, t) - pos(b, t)) * Vector((1, 1, 0))).length for t in TS) < lim:
                v_ = b if not b['her'] else a; v_['v'] = v_['v'] * 0.5 if v_['v'] > 0.2 else 0.0; hit = True
    if not hit: break
log('d44 anim walkers', len(W), 'resolve passes', it, 'stopped', sum(1 for w in W if w['v'] == 0))
sg = {'l': 1, 'r': -1}
def legs(arm, k, s):
    """leg half of walk_pose at stride s (0 = passing, 1 = full stride); k picks the front leg"""
    f, b_ = ('l', 'r') if k > 0 else ('r', 'l')
    aim(arm, f'thigh_{f}', cdir(arm, sg[f] * 0.04, 0.42 * s, -1)); aim(arm, f'calf_{f}', cdir(arm, sg[f] * 0.03, 0.14 * s, -1)); aim(arm, f'foot_{f}', cdir(arm, 0, 1, -0.45 - 0.5 * (1 - s)))
    aim(arm, f'thigh_{b_}', cdir(arm, sg[b_] * 0.04, -0.30 * s, -1)); aim(arm, f'calf_{b_}', cdir(arm, sg[b_] * 0.03, -0.75 * s - 0.1 * (1 - s), -1)); aim(arm, f'foot_{b_}', cdir(arm, 0, 0.55, -1))
def place_walker(w, t):
    dist = w['v'] * t; p = w['p0'] + w['d'] * dist; p.z = zat(p.x, p.y)
    dl = p - w['arm'].location; w['arm'].location = p
    for o, q0 in zip(w['props'], w['pp0']): o.location = q0 + (p - w['p0'])
    if w['v'] > 0:
        step = 0.72 * max(w['sz'], 0.6) * w['arm'].scale.x       # one step = front foot to front foot of the other leg
        ph = math.pi / 2 + math.pi * dist / step; s_ = math.sin(ph)
        legs(w['arm'], w['k'] if s_ >= 0 else -w['k'], abs(s_) * w['sz'])

# ---- her fade: crimson (already part-faded) -> the crowd's white crayon ----
_fr = M_FADE.node_tree.nodes['crayon_color'].color_ramp; _wr = M_CRAY.node_tree.nodes['crayon_color'].color_ramp
C0 = [tuple(e.color) for e in _fr.elements]; C1 = [tuple(e.color) for e in _wr.elements]
def fade(t):
    x = min(1.0, max(0.0, (t - 0.35) / 1.75)); x = x * x * (3 - 2 * x)
    for e, a, b in zip(_fr.elements, C0, C1): e.color = [a_ * (1 - x) + b_ * x for a_, b_ in zip(a, b)]

# ---- traffic ----
VSPD = 4.0                                                   # m/s, ~14 km/h: rush-hour crawl
def place_vehicles(t):
    for v in VEHS:
        if v['parked']: continue
        u = v['u'] + v['hd'] * VSPD * t
        p_, T_ = _road_at(u, v['v']); z_ = zat(p_.x, p_.y); ang = math.atan2(T_.y * v['hd'], T_.x * v['hd'])
        Mw = Matrix.Scale(SC, 4) @ Matrix.Translation(Vector((p_.x, p_.y, z_ + 0.02))) @ Matrix.Rotation(ang, 4, 'Z')
        for o in v['objs']: o.matrix_world = Mw

# ---- render ----
for o in bpy.data.objects:
    if 'only' in o: o.hide_render = o['only'] != 'd44'
if 'd44' in PRE_RENDER: PRE_RENDER['d44']()
fa, fb = 1, NF
if os.environ.get('FRAMES'): fa, fb = [int(x) for x in os.environ['FRAMES'].split('-')]; fb = min(fb, NF)
os.makedirs(f'{OUT}/d44', exist_ok=True)
for f in range(fa, fb + 1):
    t = tsec(f)
    for w in W: place_walker(w, t)
    place_vehicles(t); fade(t)
    c, l = cam_at(t); cam.location = c * SC; cam.rotation_euler = (l - c).to_track_quat('-Z', 'Y').to_euler()
    cam.data.dof.focus_distance = (FOC - c).length * SC
    bpy.context.view_layer.update()
    r.filepath = f'{OUT}/d44/{f:04d}.png'; bpy.ops.render.render(write_still=True); log('frame', f, round(t, 2))
