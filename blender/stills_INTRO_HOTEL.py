# ISDAL v2 — new opening, shots 7 and 8 (agreed 2026-12-18): a Bergen hotel lounge, 1970. One witness hears her say
# "Ich komme bald" to a man. 7: the witness sharp, the woman and the man soft behind him. 8: over the man's shoulder
# onto her speaking; his face is never shown.
# User 2026-12-18: the existing woman (chars_v2), upgraded for the close-up (subdivided skin, wet eyes, soft key light).
# Assets: Poly Haven CC0 only (reading_room HDRI, as her earlier hotel lobby s28a; dark_wooden_planks; ArmChair_01,
# Sofa_01, ClassicConsole_01, CoffeeTable_01, Chandelier_01, mantel_clock_01, Lantern_01), placed and scaled only.
# Cast: MakeHuman CC0 / CC BY clothes (scene/chars_v2 woman + cop_a as the man, scene/chars_funeral witness).
import os, sys
_here = os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1]))
_srcF = open(os.path.join(_here, 'stills_F.py')).read()
exec(compile(_srcF[:_srcF.index('# =================== 54')], 'stills_F_head', 'exec'))

ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['i07', 'i08']
HOT = ('i07', 'i08')
for k in HOT: HDRI[k] = 'reading_room'
HR = float(os.environ.get('HOTEL_ROT', '270'))
WORLD.update({k: (0.22, 0.55, 0xffd9b0, HR) for k in HOT})      # evening: the room dim and warm, lamps do the work
os.environ.setdefault('EXPO', '0.0')
CH_V2 = CHARS; CH_FUN = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'chars_funeral')

# ---------- the room: dark wood floor, a carpet, furniture for depth ----------
T_FLOOR = ph_tex('dark_wooden_planks')
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 2, 0)); fl = bpy.context.object; fl.scale = (16, 16, 1)
fl.data.materials.append(pbr('hfloor', T_FLOOR, 8, lin(0x5a4636), rough_mul=0.8))
RUG = noisy('rug', lin(0x5a2a22), lin(0x2a1410), 0.95, 40, 0.5)
box('rug', (-1.9, 3.2, 0.004), (3.2, 2.4, 0.008), RUG)
# back wall far behind the pair (warm panelling tone) so the deep background is a room, not the bare HDRI
WALL = noisy('hwall', lin(0x6b5440), lin(0x3a2a1e), 0.7, 6, 0.4)
box('backwall', (-2.0, 8.2, 1.6), (12, 0.1, 3.2), WALL)
box('sidewall', (-6.2, 3.0, 1.6), (0.1, 12, 3.2), WALL)
place(ph_model('Sofa_01'), (-3.0, 7.4, 0), math.pi, size=2.0, axis=0)
place(ph_model('CoffeeTable_01'), (-3.0, 6.3, 0), 0, size=1.0, axis=0)
place(ph_model('ArmChair_01'), (-4.9, 5.2, 0), math.radians(120), size=0.9, axis=2)
ct_, clo_, chi_ = place(ph_model('ClassicConsole_01'), (0.95, 0.65, 0), math.radians(90), size=1.5, axis=0)    # the reception counter by the witness
place(ph_model('mantel_clock_01'), (0.95, 1.0, chi_.z), math.radians(-90), size=0.3, axis=0)
place(ph_model('GothicCabinet_01'), (0.2, 7.85, 0), math.pi, size=1.9, axis=2)
place(ph_model('anthurium_botany_01'), (-4.4, 7.4, 0), 0, size=0.9, axis=2)
ch_, _, _ = place(ph_model('Chandelier_01'), (-2.2, 3.6, 2.35), 0, size=0.75, axis=2)
ln_, llo, lhi = place(ph_model('Lantern_01'), (-3.6, 6.3, 0.45), 0, size=0.32, axis=2)        # a lit lamp on the table behind her
# practical lights: chandelier bulbs, the lantern, wall sconces; a soft warm key on her face from the lounge side
lamp('chand', (-2.2, 3.6, 2.6), (-2.2, 3.6, 0), 120, 0.4, (1.0, 0.72, 0.45), 'POINT')
lamp('lantern', ((llo.x + lhi.x) / 2, (llo.y + lhi.y) / 2, llo.z + 0.45 * (lhi.z - llo.z)), (-3, 6, 0), 25, 0.05, (1.0, 0.62, 0.32), 'POINT')
for sx in (-4.4, 0.2):
    lamp('sconce', (sx, 8.05, 2.0), (sx, 7, 1.5), 30, 0.08, (1.0, 0.6, 0.3), 'POINT')

# ---------- cast ----------
MAN_AT, WOM_AT = Vector((-1.85, 2.35)), Vector((-2.57, 2.65))      # the pair side by side from the witness: his back three-quarters to us, her face toward us
WIT_AT = Vector((0.45, 0.05))
exec(compile(open(os.path.join(_here, 'v5_cast.py')).read(), 'v5_cast', 'exec'))
if UC:      # user's own cast (2026-12-30): Isdal Woman v4, the man = older detective's build in hat and coat (face never shown), witness = chambermaid
    W_ = uc_load('woman_v4.blend'); wf_ = 1      # first frame of her walk: feet together, arms down
    for o in W_:      # her bare thighs pushed out through the skirt and coat (user 2026-12-31): hide the legs above the skirt hem
        if o.type == 'MESH' and o.name.startswith('Legs and feet'):
            vg = o.vertex_groups.new(name='uc_thigh'); mw_ = o.matrix_world
            vg.add([v.index for v in o.data.vertices if (mw_ @ v.co).z > 0.44], 1.0, 'REPLACE')
            mk = o.modifiers.new('hide_thigh', 'MASK'); mk.vertex_group = 'uc_thigh'; mk.invert_vertex_group = True
            o.modifiers.move(o.modifiers.find('hide_thigh'), 0)     # first, on the rest shape
    wo = uc_place(W_, tuple(WOM_AT), tuple(MAN_AT), 'woman', frame=wf_)
    man = uc_place(uc_load('detective_older.blend'), tuple(MAN_AT), tuple(WOM_AT), 'man')
    wit = uc_place(uc_load('chambermaid.blend'), tuple(WIT_AT), (-2.5, 0.8), 'witness')
    for o in [c for c in bpy.data.objects if c.find_armature() == wit or c.parent == wit]:     # her white cap merged into the white head from this side and read as a crack (user 2026-12-31: fix)
        if o.name.startswith('Maid cap'): o.hide_render = True
    turn(wo, 'head', cdir(wo, 1, 0, 0), math.radians(-5)); turn(wo, 'head', cdir(wo, 0, 1, 0), math.radians(4))
    log('uc woman frame', wf_)
else:
  CHARS = CH_V2
  wo, wbody = import_cast('woman', tuple(WOM_AT), tuple(MAN_AT), False); arms_down(wo, 'l', 0.1, 0.12, 0.3); arms_down(wo, 'r', 0.05, 0.13, 0.25)
  TINTS['mens_trench_coat'] = (0x26272b, 0.45)      # charcoal, not the detective's beige
  man, _ = import_cast('cop_a', tuple(MAN_AT), tuple(WOM_AT), False, drop=('cap',))
  arms_down(man, 'l', 0.05, 0.08, 0.15); arms_down(man, 'r', 0.05, 0.08, 0.15)
  CHARS = CH_FUN
  wit, _ = import_cast('witness', tuple(WIT_AT), (-2.5, 0.8), False)     # near profile, looking left across the frame at them
  arms_down(wit, 'l', 0.12, 0.1, 0.35); arms_down(wit, 'r', 0.12, 0.1, 0.35)
  CHARS = CH_V2
  # the woman looks up at the man, a touch of tilt
  turn(wo, 'head', cdir(wo, 1, 0, 0), math.radians(-5)); turn(wo, 'head', cdir(wo, 0, 1, 0), math.radians(4))

  # ---------- the woman, upgraded for the close-up ----------
  for o in objs_of(wo):
      nm = o.name.lower()
      if o is wbody or 'eyebrow' in nm or 'eyelash' in nm:
          sm = o.modifiers.new('sub', 'SUBSURF'); sm.levels = 0; sm.render_levels = 1
      if 'high-poly' in nm:     # MakeHuman's eyeballs
          for m in o.data.materials:
              b = pbsdf(m)
              if b: b.inputs['Roughness'].default_value = 0.22; b.inputs['Coat Weight'].default_value = 0.25; b.inputs['Coat Roughness'].default_value = 0.12     # user 2026-12-18: less shine
      if 'ponytail' in nm:
          sm = o.modifiers.new('sub', 'SUBSURF'); sm.levels = 0; sm.render_levels = 1     # rounder cards, fewer cracks
          for m in o.data.materials:
              tint_mat(m, lin(0x2e2018), 0.2, 0.85); b = pbsdf(m)     # dark brown as in her other scenes
              if not b: continue
              nt = m.node_tree; b.inputs['Roughness'].default_value = 0.38; b.inputs['Sheen Weight'].default_value = 0.0     # sheen frosted it grey
              wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'; wv.inputs['Scale'].default_value = 900; wv.inputs['Distortion'].default_value = 6
              bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.35; bp.inputs['Distance'].default_value = 0.001
              nt.links.new(wv.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])     # fine strands along the hair
      if o is wbody:
          for m in o.data.materials:
              b = pbsdf(m)
              if b:
                  b.inputs['Sheen Weight'].default_value = 0.12; b.inputs['Sheen Roughness'].default_value = 0.4     # fine peach fuzz on the cheek edge
                  b.inputs['Specular IOR Level'].default_value = 0.3; desat(m, 0.82, 0.98)     # less orange, less shine
  for a_ in (man, wit):
      for o in objs_of(a_):
          if o.name.lower().endswith('body') or 'body.' in o.name.lower():
              sm = o.modifiers.new('sub', 'SUBSURF'); sm.levels = 0; sm.render_levels = 1

hb = lambda a, b='head': a.matrix_world @ a.pose.bones[b].head
W_HEAD, M_HEAD, T_HEAD = hb(wo), hb(man), hb(wit)
W_EYE = W_HEAD + Vector((0, 0, 0.09)) + (MAN_AT - WOM_AT).normalized().to_3d() * 0.08
log('heads', tuple(round(v, 2) for v in W_HEAD), tuple(round(v, 2) for v in M_HEAD), tuple(round(v, 2) for v in T_HEAD))

# key on her: soft warm source low and to the side, so half her face falls into shadow (the film keeps her half-hidden)
d_mw = (WOM_AT - MAN_AT).normalized(); side = Vector((-d_mw.y, d_mw.x))
KEY8 = lamp('her_key', tuple(W_EYE + (side * 1.5 + d_mw * 0.25).to_3d() + Vector((0, 0, 0.3))), tuple(W_EYE), 20, 0.6, (1.0, 0.84, 0.68))     # from her far side: the near cheek falls into shadow
RIM8 = lamp('her_rim', tuple(W_EYE + (-side * 0.6 + d_mw * 1.2).to_3d() + Vector((0, 0, 0.6))), tuple(W_EYE), 4, 0.4, (1.0, 0.7, 0.45))
lamp('wit_key', tuple(T_HEAD + Vector((-0.9, -0.9, 0.5))), tuple(T_HEAD), 30, 1.0, (1.0, 0.82, 0.62))

# ---------- cameras ----------
# 7: the witness close and sharp on the right, in near-profile; the pair soft in the lounge on the left
C7 = Vector((0.05, -1.15, 1.58))
cams['i07'] = camera('i07', tuple(C7), (-0.5, 2.0, 1.45), 30, tuple(T_HEAD + Vector((0, 0, 0.08))), 1.4)
# 8: over his right shoulder onto her face; his head and shoulder a dark soft shape at frame left
C8 = (M_HEAD.xy - d_mw * 0.55 + side * -0.68).to_3d() + Vector((0, 0, W_EYE.z + 0.06))     # at her eye level past his shoulder (she is a head shorter)
cams['i08'] = camera('i08', tuple(C8), tuple(W_EYE + Vector((0, 0, -0.03)) + (side * 0.12).to_3d()), 75, tuple(W_EYE), 2.0)
log('cams', tuple(round(v, 2) for v in C7), tuple(round(v, 2) for v in C8))
# a lit wall lamp far behind her, beside her head: warm bokeh so the background reads as a room
ray = (W_EYE - Vector(C8)); ray.z = 0; ray.normalize(); tw = (-5.9 - W_EYE.x) / ray.x if abs(ray.x) > 1e-3 else 3.0
LP8 = W_EYE + ray * tw + Vector((-ray.y, ray.x, 0)) * 1.4; LP8.z = 1.65
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, location=tuple(LP8)); sh8 = bpy.context.object; sh8.name = 'sconce8'; sh8.scale = (1, 1, 1.3)
sh8.data.materials.append(emis('sconce8', (1.0, 0.7, 0.42), 3.0)); lamp('sconce8L', tuple(LP8), tuple(LP8 - Vector((0, 0, 1))), 20, 0.1, (1.0, 0.6, 0.3), 'POINT')
WORLD['i08'] = (0.12, 0.55, 0xffd9b0, HR)          # darker room in the close-up; the lamps carry it

def F_INTRO(k):     # the close-up: room lights low so her one side light shapes the face
    for n_, e_ in (('chand', 120), ('sconce', 30), ('sconce.001', 30), ('wit_key', 30)):
        if n_ in bpy.data.lights: bpy.data.lights[n_].energy = e_ * (0.15 if k == 'i08' else 1.0)
_tail = _src[_src.index('def SHOT_PREP(k):'):_src.index('# camera plan E')]
_tail = _tail.replace("if 'FIG_PREP' in globals() and k in ('s47b', 's52a', 's52b'): FIG_PREP(k)", "F_INTRO(k)")
assert 'F_INTRO(k)' in _tail
if not UC: exec(compile(open(os.path.join(_here, 'v5_mannequin.py')).read(), 'v5_mannequin', 'exec'))
exec(compile(_tail, 'stills_E_tail', 'exec'))

# ---------- motion (user 2026-12-18) ----------
CALM = True; HANDLE = 5; CAP_ORBIT = 9.0; CAP_SLIDE = 0.06
D_PAIR = (W_HEAD + Vector((0, 0, 0.09)) - C7).length; D_WIT = (T_HEAD + Vector((0, 0, 0.08)) - C7).length
v8 = Vector(C8) - W_EYE; orb_sign = 1 if Vector((v8.y, -v8.x, 0)).dot((-side).to_3d()) > 0 else -1     # arc away from his head: more of her face
MOVES = {
    'i07': (8.0, dict(right0=-0.15, right=0.3, rack_from=D_WIT / D_PAIR, rack_t=4.2)),   # track past the witness; focus pulls from him to the pair
    'i08': (8.6, dict(orbit=orb_sign * 11, push=0.05)),                                 # slow arc round his shoulder onto her face
}
def h_setup(k):
    if k == 'i07': cams['i07'].data.dof.focus_distance = D_PAIR       # the rack ends on the pair (starts on the witness)
_HB = {}
def h_hook(k, t):
    if k != 'i08': return                               # small speaking nods of her head (no mouth rig on the MakeHuman cast)
    pb_ = wo.pose.bones['head']
    if 'b' not in _HB: _HB['b'] = pb_.matrix_basis.copy()
    a_ = math.radians(1.6 * math.sin(2 * math.pi * 0.55 * t) * min(1, max(0, (t - 0.8) / 0.6)) + 0.6 * math.sin(2 * math.pi * 0.23 * t + 1.0))
    pb_.matrix_basis = _HB['b'] @ Matrix.Rotation(a_, 4, 'X')
ANIM_SETUP = globals().get('ANIM_SETUP', []) + [h_setup]
ANIM_HOOKS = globals().get('ANIM_HOOKS', []) + [h_hook]
if os.environ.get('ANIM'):
    exec(open(os.path.join(_here, 'anim_moves.py')).read())
