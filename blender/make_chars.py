# Headless Blender + MPFB (MakeHuman, CC0 assets): builds the scene's characters as rigged GLBs.
# Realistic bodies + MakeHuman system clothes; the head is shrunk so the scene's smooth green mannequin head covers it.
import bpy, os, sys, zipfile, json, bmesh, glob
from mathutils import Vector
OUT = sys.argv[sys.argv.index('--') + 1]; PACK = sys.argv[sys.argv.index('--') + 2]
COMM = sys.argv[sys.argv.index('--') + 3] if len(sys.argv) > sys.argv.index('--') + 3 else ''
os.makedirs(OUT, exist_ok=True)
PKG = 'bl_ext.user_default.mpfb'
import addon_utils
if not addon_utils.check(PKG)[1]: bpy.ops.preferences.addon_enable(module=PKG)
print('[addon]', addon_utils.check(PKG))
home = bpy.utils.extension_path_user(PKG, create=True); data = os.path.join(home, 'data'); os.makedirs(data, exist_ok=True)
with zipfile.ZipFile(PACK) as z: z.extractall(data)
for sub in sorted(os.listdir(data)): print('[data]', sub, len(os.listdir(os.path.join(data, sub))) if os.path.isdir(os.path.join(data, sub)) else '')
print('[clothes]', sorted(os.listdir(os.path.join(data, 'clothes'))) if os.path.isdir(os.path.join(data, 'clothes')) else 'none')
import importlib
HS = importlib.import_module(PKG + '.services.humanservice').HumanService
AS = importlib.import_module(PKG + '.services.assetservice').AssetService
TS = importlib.import_module(PKG + '.services.targetservice').TargetService

# age: 0 = 1 yr, 0.1875 = 11 yrs, 0.5 = 25 yrs, 1 = 90 yrs
CHARS = {   # 1970 Norway: MakeHuman community clothes (CC0 / CC BY, see CREDITS.md); skin = real texture (blue extras are tinted in the scene)
  'woman':  dict(macro=dict(gender=0.0, age=0.64, muscle=0.45, weight=0.45, height=0.42, proportions=0.65), clothes=['turtle_neck', 'elvs_disco_pencilskirt1', 'botastaconbajo', 'coat'],
                 skin=['middleage_caucasian_female', 'lightskinfemale_natural_makeup', 'young_caucasian_female'], hair=['ponytail01', 'bob02'], brows='eyebrow011'),
  'detective': dict(macro=dict(gender=1.0, age=0.8, muscle=0.55, weight=0.6, height=0.62, proportions=0.6), clothes=['jacket_tie_pants', 'mens_trench_coat_elv1', 'boots_ankle_male', 'm_trilby_hat'],
                 skin=['old_caucasian_male', 'middleage_caucasian_male'], hair=['short04'], brows='eyebrow001'),
  'father': dict(macro=dict(gender=1.0, age=0.74, muscle=0.58, weight=0.55, height=0.62, proportions=0.6), clothes=['sweater_fisherman', 'pants_wool', 'boots_ankle_male', 'knitted_hat_01'],
                 skin=['middleage_caucasian_male', 'young_caucasian_male'], hair=['short02', 'short04'], brows='eyebrow003'),
  'girl1':  dict(macro=dict(gender=0.0, age=0.215, muscle=0.5, weight=0.48, height=0.55, proportions=0.5), clothes=['f_lusekofta', 'pants_wool', 'boots_ankle', 'knitted_hat_01'],
                 skin=['young_caucasian_female'], hair=['ponytail01'], brows='eyebrow010'),
  'girl2':  dict(macro=dict(gender=0.0, age=0.18, muscle=0.5, weight=0.5, height=0.5, proportions=0.5), clothes=['knitted_sweater_01', 'pants_wool', 'boots_ankle', 'elvs_beanie_slouch'],
                 skin=['young_caucasian_female'], hair=['long01', 'ponytail01'], brows='eyebrow010'),
  'cop_a':  dict(macro=dict(gender=1.0, age=0.6, muscle=0.6, weight=0.62, height=0.6, proportions=0.6), clothes=['jacket_tie_pants', 'mens_trench_coat_elv1', 'boots_ankle_male', 'uniform_cap'],
                 skin=['middleage_caucasian_male'], hair=['short01'], brows='eyebrow001'),
  'cop_b':  dict(macro=dict(gender=1.0, age=0.55, muscle=0.5, weight=0.6, height=0.58, proportions=0.55), clothes=['uniform_jacket', 'uniform_pants', 'boots_ankle_male', 'uniform_cap'],
                 skin=['young_caucasian_male', 'middleage_caucasian_male'], hair=['short02'], brows='eyebrow002'),
}
# Individual faces from MakeHuman's own face targets (CC0, shipped with MPFB). Without these every character shares
# the default MakeHuman face. Names without an l-/r- prefix but with a side-specific target are applied to both sides.
# race: ancestry mix of the base face (MakeHuman default is 1/3 each, which made everyone look alike).
FACE = {
  'woman':     dict(race=dict(caucasian=0.88, asian=0.04, african=0.08), t={'head-oval': 0.6, 'cheek-bones-incr': 0.45, 'nose-scale-horiz-decr': 0.3,
                    'nose-point-width-decr': 0.35, 'nose-greek-incr': 0.25, 'mouth-upperlip-volume-incr': 0.3, 'mouth-lowerlip-volume-incr': 0.2,
                    'eye-scale-incr': 0.2, 'eye-trans-out': 0.15, 'chin-width-decr': 0.25, 'eyebrows-angle-up': 0.2, 'forehead-scale-vert-decr': 0.2}),
  'detective': dict(race=dict(caucasian=0.97, asian=0.0, african=0.03), t={'head-rectangular': 0.6, 'chin-width-incr': 0.45, 'chin-prominent-incr': 0.35,
                    'nose-hump-incr': 0.55, 'nose-scale-vert-incr': 0.35, 'nose-point-down': 0.25, 'eye-bag-incr': 0.5, 'eye-scale-decr': 0.15,
                    'eyebrows-trans-down': 0.4, 'forehead-scale-vert-incr': 0.3, 'mouth-upperlip-volume-decr': 0.4, 'mouth-lowerlip-volume-decr': 0.2,
                    'cheek-volume-decr': 0.3, 'ear-scale-incr': 0.25}),
  'father':    dict(race=dict(caucasian=1.0, asian=0.0, african=0.0), t={'head-square': 0.5, 'nose-flaring-incr': 0.4,
                    'nose-scale-horiz-incr': 0.35, 'nose-curve-concave': 0.3, 'cheek-volume-incr': 0.12, 'chin-height-decr': 0.25, 'ear-flap-incr': 0.35,
                    'eye-scale-decr': 0.2, 'eye-trans-in': 0.1, 'mouth-scale-horiz-incr': 0.25, 'eyebrows-trans-up': 0.2}),
  'girl1':     dict(race=dict(caucasian=0.95, asian=0.03, african=0.02), t={'head-oval': 0.5, 'nose-point-up': 0.35, 'eye-scale-incr': 0.3,
                    'mouth-scale-horiz-decr': 0.2, 'cheek-volume-incr': 0.3, 'chin-height-decr': 0.15}),
  'girl2':     dict(race=dict(caucasian=0.92, asian=0.05, african=0.03), t={'head-round': 0.5, 'nose-scale-horiz-incr': 0.25, 'nose-scale-vert-decr': 0.2,
                    'eye-trans-out': 0.25, 'eyebrows-angle-up': 0.35, 'mouth-upperlip-volume-decr': 0.2, 'ear-scale-incr': 0.2}),
  'cop_a':     dict(race=dict(caucasian=0.9, asian=0.08, african=0.02), t={'head-invertedtriangular': 0.5, 'head-scale-vert-incr': 0.3, 'head-scale-horiz-decr': 0.15,
                    'nose-scale-vert-incr': 0.3, 'nose-point-down': 0.4, 'nose-width1-decr': 0.3, 'chin-prognathism-incr': 0.35, 'chin-height-incr': 0.3,
                    'eye-trans-in': 0.2, 'eye-height2-decr': 0.25, 'mouth-scale-horiz-decr': 0.2, 'cheek-bones-incr': 0.3}),
  'cop_b':     dict(race=dict(caucasian=0.85, asian=0.0, african=0.15), t={'head-round': 0.6, 'nose-point-up': 0.5, 'nose-scale-vert-decr': 0.3,
                    'nose-scale-horiz-incr': 0.2, 'cheek-volume-incr': 0.35, 'mouth-scale-horiz-decr': 0.15, 'mouth-lowerlip-volume-incr': 0.35,
                    'chin-cleft-incr': 0.5, 'eye-scale-incr': 0.1, 'eyebrows-trans-down': 0.2, 'ear-lobe-incr': 0.4}),
}
SIDED = ('eye-', 'cheek-', 'ear-')
FACE_GAIN = 1.8      # first build (gain 1) changed the faces too little to tell people apart
def apply_face(body, name):
  f = FACE.get(name)
  if not f: return
  for tn, w in f['t'].items():
    names = ['l-' + tn, 'r-' + tn] if tn.startswith(SIDED) else [tn]
    for n in names:
      p = TS.target_full_path(n)
      if not p or os.path.basename(p).split('.')[0] != n: print('[warn] no target', n, p); continue
      TS.load_target(body, p, weight=min(1.0, w * FACE_GAIN), name=n)
  print('[face]', name, len(f['t']), 'targets')
def first_asset(names, kind, ext):
  for n in names:
    cp = os.path.join(COMM, n, n + ext) if COMM else ''
    if cp and os.path.exists(cp): return cp
    for cand in (os.path.join(data, kind, n, n + ext),):
      if os.path.exists(cand): return cand
    p = AS.find_asset_absolute_path(n + '/' + n + ext, kind)
    if p: return p
  hits = sorted(glob.glob(os.path.join(data, kind, '*', '*' + ext)))
  print('[warn] none of', names, 'in', kind, '; have', [os.path.basename(h) for h in hits][:30])
  return None
def clear():
  bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
  for c in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.images): [c.remove(x) for x in list(c) if x.users == 0]
def macro_dict(m, race=None):
  d = TS.get_default_macro_info_dict(); d.update(m)
  if race: d['race'] = dict(race)
  return d
def bake_shapekeys(o):
  if o.type == 'MESH' and o.data.shape_keys:
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.shape_key_remove(all=True, apply_mix=True); o.select_set(False)
def shrink_head(body, k=0.8):
  vg = body.vertex_groups.get('head')
  if not vg: print('[warn] no head group'); return
  idx = vg.index; me = body.data; ws = {}
  for v in me.vertices:
    for g in v.groups:
      if g.group == idx and g.weight > 0.05: ws[v.index] = g.weight
  if not ws: return
  c = sum((me.vertices[i].co for i in ws), Vector()) / len(ws)
  for i, w in ws.items(): v = me.vertices[i]; v.co = c + (v.co - c) * (1 - (1 - k) * min(1, w * 1.3))
  print('[head] shrunk', len(ws), 'verts')

if os.environ.get('HAIRTEST'):     # test sheet: every hair asset in the pack on girl1 and the father (no clothes but a sweater)
  hairs = sorted({os.path.basename(os.path.dirname(h)) for h in glob.glob(os.path.join(data, 'hair', '*', '*.mhclo'))})
  print('[hairs]', hairs)
  base = CHARS
  CHARS = {}
  for h in hairs:
    for who in ('girl1', 'father'):
      sp = dict(base[who]); sp['hair'] = [h]; sp['clothes'] = [sp['clothes'][0]]; CHARS[who + '__' + h] = sp
      FACE[who + '__' + h] = FACE[who]
if os.environ.get('CHARSET') == 'funeral':  # 2026-12-18: new opening - sixteen Bergen police officers at her funeral (Feb 1971), their photographer, the hotel witness
  U, T = ['uniform_jacket', 'uniform_pants', 'boots_ankle_male', 'uniform_cap'], ['jacket_tie_pants', 'mens_trench_coat_elv1', 'boots_ankle_male', 'uniform_cap']
  CHARS = {
    'pol_1': dict(macro=dict(gender=1.0, age=0.5, muscle=0.6, weight=0.55, height=0.66, proportions=0.6), clothes=U, skin=['young_caucasian_male'], hair=['short02'], brows='eyebrow002'),
    'pol_2': dict(macro=dict(gender=1.0, age=0.78, muscle=0.45, weight=0.72, height=0.52, proportions=0.55), clothes=T, skin=['old_caucasian_male', 'middleage_caucasian_male'], hair=['short04'], brows='eyebrow007'),
    'pol_3': dict(macro=dict(gender=1.0, age=0.62, muscle=0.55, weight=0.6, height=0.6, proportions=0.6), clothes=U, skin=['middleage_caucasian_male'], hair=['short01'], brows='eyebrow005'),
    'pol_4': dict(macro=dict(gender=1.0, age=0.42, muscle=0.5, weight=0.45, height=0.7, proportions=0.62), clothes=T, skin=['young_caucasian_male'], hair=['short03'], brows='eyebrow001'),
    'pol_5': dict(macro=dict(gender=1.0, age=0.7, muscle=0.5, weight=0.66, height=0.56, proportions=0.55), clothes=U, skin=['middleage_caucasian_male', 'old_caucasian_male'], hair=['short02'], brows='eyebrow003'),
    'pol_6': dict(macro=dict(gender=1.0, age=0.55, muscle=0.62, weight=0.58, height=0.63, proportions=0.6), clothes=T, skin=['middleage_caucasian_male'], hair=['short03'], brows='eyebrow002'),
    'pol_7': dict(macro=dict(gender=1.0, age=0.35, muscle=0.5, weight=0.5, height=0.72, proportions=0.58), clothes=U, skin=['young_caucasian_male'], hair=['short01'], brows='eyebrow004'),
    'pol_8': dict(macro=dict(gender=1.0, age=0.82, muscle=0.4, weight=0.7, height=0.5, proportions=0.58), clothes=T, skin=['old_caucasian_male', 'middleage_caucasian_male'], hair=['short04'], brows='eyebrow006'),
    'pol_9': dict(macro=dict(gender=1.0, age=0.58, muscle=0.65, weight=0.68, height=0.62, proportions=0.58), clothes=U, skin=['middleage_caucasian_male'], hair=['short03'], brows='eyebrow008'),
    'pol_10': dict(macro=dict(gender=1.0, age=0.46, muscle=0.5, weight=0.42, height=0.6, proportions=0.58), clothes=T, skin=['young_caucasian_male'], hair=['short02'], brows='eyebrow003'),
    'pol_11': dict(macro=dict(gender=1.0, age=0.72, muscle=0.55, weight=0.64, height=0.66, proportions=0.58), clothes=U, skin=['old_caucasian_male', 'middleage_caucasian_male'], hair=['short04'], brows='eyebrow001'),
    'pol_12': dict(macro=dict(gender=1.0, age=0.4, muscle=0.58, weight=0.55, height=0.55, proportions=0.58), clothes=U, skin=['young_caucasian_male'], hair=['short03'], brows='eyebrow005'),
    'pol_13': dict(macro=dict(gender=1.0, age=0.66, muscle=0.48, weight=0.75, height=0.57, proportions=0.58), clothes=T, skin=['middleage_caucasian_male'], hair=['short01'], brows='eyebrow007'),
    'pol_14': dict(macro=dict(gender=1.0, age=0.52, muscle=0.6, weight=0.5, height=0.68, proportions=0.58), clothes=U, skin=['middleage_caucasian_male'], hair=['short02'], brows='eyebrow002'),
    'pol_15': dict(macro=dict(gender=1.0, age=0.88, muscle=0.4, weight=0.6, height=0.52, proportions=0.58), clothes=T, skin=['old_caucasian_male', 'middleage_caucasian_male'], hair=['short04'], brows='eyebrow009'),
    'pol_16': dict(macro=dict(gender=1.0, age=0.38, muscle=0.52, weight=0.47, height=0.64, proportions=0.58), clothes=T, skin=['young_caucasian_male'], hair=['short01'], brows='eyebrow004'),
    'photog': dict(macro=dict(gender=1.0, age=0.58, muscle=0.5, weight=0.6, height=0.6, proportions=0.6), clothes=['jacket_tie_pants', 'mens_trench_coat_elv1', 'boots_ankle_male', 'fedora01'],
                   skin=['middleage_caucasian_male'], hair=['short01'], brows='eyebrow005'),
    'witness': dict(macro=dict(gender=1.0, age=0.6, muscle=0.5, weight=0.62, height=0.58, proportions=0.6), clothes=['male_elegantsuit01', 'shoes02'],
                    skin=['middleage_caucasian_male'], hair=['short04', 'short01'], brows='eyebrow001'),
  }
  FACE.update({
    'pol_1': dict(race=dict(caucasian=0.95, asian=0.03, african=0.02), t={'head-oval': 0.5, 'nose-scale-vert-incr': 0.3, 'nose-width1-decr': 0.25, 'chin-prominent-incr': 0.35,
                  'cheek-bones-incr': 0.35, 'eye-trans-out': 0.15, 'mouth-scale-horiz-decr': 0.2, 'ear-scale-decr': 0.2}),
    'pol_2': dict(race=dict(caucasian=1.0, asian=0.0, african=0.0), t={'head-square': 0.55, 'cheek-volume-incr': 0.35, 'nose-scale-horiz-incr': 0.35, 'nose-flaring-incr': 0.3,
                  'eye-bag-incr': 0.6, 'chin-height-decr': 0.3, 'mouth-lowerlip-volume-incr': 0.25, 'eyebrows-trans-down': 0.35, 'ear-scale-incr': 0.35}),
    'pol_3': dict(race=dict(caucasian=0.92, asian=0.05, african=0.03), t={'head-rectangular': 0.45, 'nose-hump-incr': 0.45, 'nose-point-down': 0.3, 'chin-width-incr': 0.35,
                  'eye-scale-decr': 0.2, 'mouth-upperlip-volume-decr': 0.3, 'forehead-scale-vert-incr': 0.25}),
    'pol_4': dict(race=dict(caucasian=0.9, asian=0.04, african=0.06), t={'head-invertedtriangular': 0.45, 'head-scale-horiz-decr': 0.2, 'nose-point-up': 0.3, 'nose-scale-vert-decr': 0.2,
                  'eye-scale-incr': 0.2, 'cheek-volume-decr': 0.35, 'chin-cleft-incr': 0.4, 'eyebrows-angle-up': 0.25, 'ear-flap-incr': 0.35}),
    'pol_5': dict(race=dict(caucasian=0.97, asian=0.0, african=0.03), t={'head-round': 0.5, 'cheek-volume-incr': 0.25, 'nose-curve-concave': 0.3, 'nose-scale-horiz-incr': 0.2,
                  'eye-bag-incr': 0.45, 'mouth-scale-horiz-incr': 0.3, 'chin-prognathism-incr': 0.25, 'eyebrows-trans-up': 0.25}),
    'pol_6': dict(race=dict(caucasian=0.93, asian=0.02, african=0.05), t={'head-triangular': 0.35, 'nose-greek-incr': 0.4, 'nose-scale-vert-incr': 0.2, 'cheek-bones-incr': 0.45,
                  'eye-trans-in': 0.2, 'eye-height2-decr': 0.2, 'mouth-lowerlip-volume-decr': 0.25, 'chin-height-incr': 0.3}),
    'pol_7': dict(race=dict(caucasian=0.87, asian=0.0, african=0.13), t={'head-oval': 0.44, 'mouth-upperlip-volume-decr': 0.35, 'cheek-volume-decr': 0.23, 'eyebrows-trans-up': 0.37, 'chin-cleft-incr': 0.38, 'nose-hump-incr': 0.26, 'eye-trans-in': 0.4, 'ear-scale-incr': 0.4, 'forehead-scale-vert-incr': 0.3}),
    'pol_8': dict(race=dict(caucasian=0.87, asian=0.02, african=0.11), t={'head-round': 0.35, 'eye-bag-incr': 0.31, 'chin-prognathism-incr': 0.45, 'mouth-lowerlip-volume-incr': 0.39, 'ear-scale-incr': 0.29, 'nose-point-up': 0.34, 'forehead-scale-vert-incr': 0.22, 'eyebrows-trans-down': 0.5, 'cheek-volume-decr': 0.46}),
    'pol_9': dict(race=dict(caucasian=0.89, asian=0.04, african=0.07), t={'head-square': 0.45, 'cheek-bones-incr': 0.24, 'chin-prognathism-incr': 0.35, 'nose-hump-incr': 0.49, 'forehead-scale-vert-incr': 0.28, 'ear-scale-incr': 0.51, 'mouth-scale-horiz-decr': 0.51, 'eye-scale-decr': 0.35, 'eyebrows-angle-up': 0.28}),
    'pol_10': dict(race=dict(caucasian=0.91, asian=0.04, african=0.05), t={'head-rectangular': 0.56, 'eyebrows-trans-up': 0.23, 'chin-height-decr': 0.33, 'nose-point-down': 0.3, 'mouth-lowerlip-volume-incr': 0.22, 'eye-scale-incr': 0.27, 'cheek-volume-decr': 0.27, 'ear-lobe-incr': 0.2, 'forehead-scale-vert-incr': 0.2}),
    'pol_11': dict(race=dict(caucasian=0.99, asian=0.01, african=0.0), t={'head-triangular': 0.4, 'cheek-volume-incr': 0.53, 'nose-point-down': 0.44, 'eye-height2-decr': 0.44, 'chin-prominent-incr': 0.45, 'eyebrows-trans-down': 0.47, 'forehead-scale-vert-decr': 0.32, 'mouth-scale-horiz-decr': 0.4, 'ear-lobe-incr': 0.23}),
    'pol_12': dict(race=dict(caucasian=0.98, asian=0.01, african=0.01), t={'head-invertedtriangular': 0.57, 'forehead-scale-vert-decr': 0.38, 'chin-prominent-incr': 0.34, 'eyebrows-trans-up': 0.21, 'nose-point-down': 0.25, 'eye-height2-decr': 0.28, 'ear-scale-incr': 0.31, 'mouth-lowerlip-volume-incr': 0.34, 'cheek-volume-incr': 0.33}),
    'pol_13': dict(race=dict(caucasian=0.98, asian=0.0, african=0.02), t={'head-diamond': 0.54, 'nose-point-up': 0.43, 'chin-prominent-incr': 0.44, 'cheek-volume-decr': 0.52, 'eye-scale-incr': 0.31, 'mouth-lowerlip-volume-incr': 0.52, 'eyebrows-trans-up': 0.49, 'ear-lobe-incr': 0.42, 'forehead-scale-vert-decr': 0.33}),
    'pol_14': dict(race=dict(caucasian=0.98, asian=0.02, african=0.0), t={'head-oval': 0.49, 'mouth-upperlip-volume-decr': 0.43, 'nose-point-down': 0.48, 'ear-lobe-incr': 0.38, 'eye-trans-in': 0.39, 'eyebrows-trans-down': 0.3, 'chin-cleft-incr': 0.45, 'forehead-scale-vert-decr': 0.39, 'cheek-bones-incr': 0.5}),
    'pol_15': dict(race=dict(caucasian=0.86, asian=0.14, african=0.0), t={'head-oval': 0.38, 'mouth-lowerlip-volume-incr': 0.51, 'eye-trans-out': 0.32, 'nose-point-down': 0.47, 'cheek-bones-incr': 0.48, 'chin-height-decr': 0.34, 'eyebrows-angle-up': 0.32, 'ear-lobe-incr': 0.36, 'forehead-scale-vert-decr': 0.39}),
    'pol_16': dict(race=dict(caucasian=0.95, asian=0.0, african=0.05), t={'head-round': 0.6, 'eyebrows-trans-up': 0.2, 'ear-scale-incr': 0.51, 'forehead-scale-vert-decr': 0.54, 'nose-width1-decr': 0.52, 'chin-prominent-incr': 0.43, 'cheek-volume-incr': 0.21, 'mouth-scale-horiz-decr': 0.23, 'eye-trans-in': 0.38}),
    'photog': dict(race=dict(caucasian=0.96, asian=0.02, african=0.02), t={'head-oval': 0.4, 'nose-hump-incr': 0.3, 'eye-scale-decr': 0.15, 'cheek-volume-decr': 0.2, 'chin-width-decr': 0.2}),
    'witness': dict(race=dict(caucasian=0.95, asian=0.03, african=0.02), t={'head-rectangular': 0.4, 'nose-scale-horiz-incr': 0.25, 'nose-point-down': 0.25, 'eye-bag-incr': 0.35,
                  'eyebrows-trans-down': 0.3, 'mouth-scale-horiz-incr': 0.2, 'chin-prominent-incr': 0.25, 'cheek-volume-incr': 0.2, 'ear-scale-incr': 0.2}),
  })
if os.environ.get('CHARSET') == 'street':   # 2026-12-14: distinct passers-by for the Section E street (user: "same old characters")
  CHARS = {
    'pa_m1': dict(macro=dict(gender=1.0, age=0.7, muscle=0.5, weight=0.7, height=0.55, proportions=0.55), clothes=['male_elegantsuit01', 'mens_trench_coat_elv1', 'shoes02', 'fedora01'],
                  skin=['middleage_caucasian_male', 'old_caucasian_male'], hair=['short03', 'short01'], brows='eyebrow005'),
    'pa_m2': dict(macro=dict(gender=1.0, age=0.4, muscle=0.5, weight=0.4, height=0.68, proportions=0.6), clothes=['male_casualsuit04', 'knitted_sweater_02', 'boots_ankle_male', 'elvs_beanie_slouch'],
                  skin=['young_caucasian_male'], hair=['short02'], brows='eyebrow002'),
    'pa_m3': dict(macro=dict(gender=1.0, age=0.9, muscle=0.35, weight=0.55, height=0.45, proportions=0.5), clothes=['male_worksuit01', 'sweater_fisherman', 'boots_ankle_male', 'knitted_hat_01'],
                  skin=['old_caucasian_male'], hair=['short04'], brows='eyebrow007'),
    'pa_f1': dict(macro=dict(gender=0.0, age=0.52, muscle=0.45, weight=0.5, height=0.5, proportions=0.6), clothes=['female_elegantsuit01', 'coat', 'botastaconbajo'],
                  skin=['young_caucasian_female', 'middleage_caucasian_female'], hair=['bob01', 'bob02'], brows='eyebrow009'),
    'pa_f2': dict(macro=dict(gender=0.0, age=0.82, muscle=0.35, weight=0.68, height=0.38, proportions=0.5), clothes=['female_casualsuit01', 'coat', 'boots_ankle', 'knitted_hat_01'],
                  skin=['old_caucasian_female', 'middleage_caucasian_female'], hair=['short02', 'bob01'], brows='eyebrow012'),
    'pa_f3': dict(macro=dict(gender=0.0, age=0.38, muscle=0.5, weight=0.42, height=0.6, proportions=0.6), clothes=['female_casualsuit02', 'knitted_sweater_02', 'boots_ankle', 'elvs_beanie_slouch'],
                  skin=['young_caucasian_female'], hair=['long01', 'ponytail01'], brows='eyebrow010'),
  }
  FACE.update({
    'pa_m1': dict(race=dict(caucasian=0.95, asian=0.02, african=0.03), t={'head-round': 0.5, 'cheek-volume-incr': 0.4, 'nose-scale-horiz-incr': 0.3, 'nose-point-up': 0.2,
                  'chin-height-decr': 0.3, 'mouth-lowerlip-volume-incr': 0.3, 'eye-bag-incr': 0.4, 'eyebrows-trans-up': 0.2}),
    'pa_m2': dict(race=dict(caucasian=0.9, asian=0.06, african=0.04), t={'head-oval': 0.6, 'head-scale-horiz-decr': 0.2, 'nose-scale-vert-incr': 0.25, 'nose-width1-decr': 0.3,
                  'chin-prominent-incr': 0.3, 'cheek-bones-incr': 0.4, 'eye-trans-out': 0.2, 'mouth-scale-horiz-decr': 0.2}),
    'pa_m3': dict(race=dict(caucasian=1.0, asian=0.0, african=0.0), t={'head-triangular': 0.4, 'nose-hump-incr': 0.4, 'nose-point-down': 0.45, 'ear-scale-incr': 0.45,
                  'eye-scale-decr': 0.25, 'cheek-volume-decr': 0.45, 'chin-prognathism-incr': 0.3, 'eyebrows-trans-down': 0.3}),
    'pa_f1': dict(race=dict(caucasian=0.9, asian=0.04, african=0.06), t={'head-heart': 0.5, 'nose-point-width-decr': 0.4, 'nose-scale-vert-decr': 0.2, 'eye-scale-incr': 0.25,
                  'mouth-upperlip-volume-incr': 0.35, 'cheek-bones-incr': 0.3, 'chin-width-decr': 0.35, 'eyebrows-angle-up': 0.3}),
    'pa_f2': dict(race=dict(caucasian=0.98, asian=0.02, african=0.0), t={'head-square': 0.4, 'cheek-volume-incr': 0.3, 'nose-scale-horiz-incr': 0.3, 'nose-curve-concave': 0.3,
                  'eye-bag-incr': 0.5, 'mouth-scale-horiz-incr': 0.2, 'chin-height-incr': 0.2, 'ear-lobe-incr': 0.4}),
    'pa_f3': dict(race=dict(caucasian=0.85, asian=0.1, african=0.05), t={'head-oval': 0.5, 'nose-point-up': 0.4, 'nose-scale-horiz-decr': 0.25, 'eye-trans-in': 0.15,
                  'eye-scale-incr': 0.3, 'mouth-lowerlip-volume-incr': 0.25, 'chin-cleft-incr': 0.2, 'forehead-scale-vert-incr': 0.2}),
  })
if os.environ.get('CHARSET') == 'mannequin':  # 2026-12-24: bare full human body (no clothes, hair, eyes) for the puppet-bank mannequin
  CHARS = {'mannequin': dict(macro=dict(gender=1.0, age=0.5, muscle=0.62, weight=0.5, height=0.6, proportions=0.7), clothes=[], skin=[], hair=[], brows='', bare=True)}
if os.environ.get('CHARSET') == 'isdal3':  # 2026-12-28: new Isdal film - white-mannequin woman, dark 1970 dress + light coat; four outfit options to compare
  W = dict(gender=0.0, age=0.6, muscle=0.45, weight=0.42, height=0.45, proportions=0.7)
  CHARS = {k: dict(macro=W, clothes=c, skin=[], hair=['bob02', 'bob01'], brows='', parts=('hair',)) for k, c in {
    'w_a': ['dress_shift', 'coat', 'shoes_loafers_f'], 'w_b': ['elvs_hippydress1', 'f_coat_duffle', 'peeptoepumps'],
    'w_c': ['f_dress_01', 'coat', 'peeptoepumps'], 'w_d': ['dress_shift', 'f_coat_duffle', 'shoes_loafers_f']}.items()}
report = {}
for name, spec in CHARS.items():
  clear()
  body = HS.create_human(True, True, True, True, 0.1, macro_dict(spec['macro'], FACE.get(name, {}).get('race')))
  body.name = name + '.body'
  apply_face(body, name)        # before rigging and clothes, so both fit the new face
  HS.add_builtin_rig(body, 'game_engine', import_weights=True)
  got = []
  for c in spec['clothes']:
    p = os.path.join(COMM, c, c + '.mhclo') if COMM and os.path.exists(os.path.join(COMM, c, c + '.mhclo')) else AS.find_asset_absolute_path(c + '/' + c + '.mhclo', 'clothes')
    if not p: print('[warn] missing clothes', c); continue
    HS.add_mhclo_asset(p, body, asset_type='Clothes', subdiv_levels=0); got.append(c)
  sk = first_asset(spec['skin'], 'skins', '.mhmat') if spec['skin'] else None
  if sk: HS.set_character_skin(sk, body, skin_type='GAMEENGINE'); got.append('skin:' + os.path.basename(sk))
  for kind, names, at in () if spec.get('bare') else tuple(x for x in (('eyes', ['brown', 'high-poly', 'low-poly'], 'Eyes'), ('hair', spec['hair'], 'Hair'), ('eyebrows', [spec['brows'], 'eyebrow001'], 'Eyebrows'), ('eyelashes', ['eyelashes01', 'eyelashes02'], 'Eyelashes')) if x[0] in spec.get('parts', (x[0],))):
    p = first_asset(names, kind, '.mhclo')
    if p:
      try: HS.add_mhclo_asset(p, body, asset_type=at, subdiv_levels=0, material_type='MAKESKIN'); got.append(kind + ':' + os.path.basename(p))
      except Exception as e: print('[warn]', kind, e)
  print('[mods]', [(m.type, m.name) for m in body.modifiers])   # clothes' delete-masks stay: no body poking through
  for o in bpy.data.objects: bake_shapekeys(o)
  rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); rig.name = name
  bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in bpy.data.objects if o.type in ('MESH', 'ARMATURE')]
  bpy.context.view_layer.objects.active = rig
  f = os.path.join(OUT, name + '.glb')
  bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', use_selection=True, export_apply=True, export_skins=True, export_animations=False, export_morph=False, export_yup=True)
  report[name] = dict(clothes=got, bones=[b.name for b in rig.data.bones], meshes=[o.name for o in bpy.data.objects if o.type == 'MESH'], size=os.path.getsize(f),
                      height=max((rig.matrix_world @ b.head_local).z for b in rig.data.bones))
  print('[ok]', name, got, report[name]['size'])
json.dump(report, open(os.path.join(OUT, 'report.json'), 'w'), indent=1)
