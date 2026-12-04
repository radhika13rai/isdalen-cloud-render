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
  'woman':  dict(macro=dict(gender=0.0, age=0.56, muscle=0.45, weight=0.45, height=0.42, proportions=0.65), clothes=['turtle_neck', 'elvs_disco_pencilskirt1', 'botastaconbajo', 'coat'],
                 skin=['lightskinfemale_natural_makeup', 'middleage_caucasian_female', 'young_caucasian_female'], hair=['ponytail01', 'bob02'], brows='eyebrow011'),
  'detective': dict(macro=dict(gender=1.0, age=0.68, muscle=0.55, weight=0.6, height=0.62, proportions=0.6), clothes=['jacket_tie_pants', 'mens_trench_coat_elv1', 'boots_ankle_male', 'm_trilby_hat'],
                 skin=['middleage_caucasian_male', 'old_caucasian_male', 'young_caucasian_male'], hair=['short02', 'short04'], brows='eyebrow001'),
  'father': dict(macro=dict(gender=1.0, age=0.62, muscle=0.58, weight=0.55, height=0.62, proportions=0.6), clothes=['sweater_fisherman', 'pants_wool', 'boots_ankle_male', 'knitted_hat_01'],
                 skin=['middleage_caucasian_male', 'young_caucasian_male'], hair=['short04', 'short02'], brows='eyebrow003'),
  'girl1':  dict(macro=dict(gender=0.0, age=0.215, muscle=0.5, weight=0.48, height=0.55, proportions=0.5), clothes=['f_lusekofta', 'pants_wool', 'boots_ankle', 'knitted_hat_01'],
                 skin=['young_caucasian_female'], hair=['braid01', 'ponytail01'], brows='eyebrow010'),
  'girl2':  dict(macro=dict(gender=0.0, age=0.18, muscle=0.5, weight=0.5, height=0.5, proportions=0.5), clothes=['knitted_sweater_01', 'pants_wool', 'boots_ankle', 'elvs_beanie_slouch'],
                 skin=['young_caucasian_female'], hair=['bob01', 'ponytail01'], brows='eyebrow010'),
  'cop_a':  dict(macro=dict(gender=1.0, age=0.6, muscle=0.6, weight=0.62, height=0.6, proportions=0.6), clothes=['jacket_tie_pants', 'mens_trench_coat_elv1', 'boots_ankle_male', 'uniform_cap'],
                 skin=['middleage_caucasian_male'], hair=['short02'], brows='eyebrow001'),
  'cop_b':  dict(macro=dict(gender=1.0, age=0.55, muscle=0.5, weight=0.6, height=0.58, proportions=0.55), clothes=['uniform_jacket', 'uniform_pants', 'boots_ankle_male', 'uniform_cap'],
                 skin=['young_caucasian_male', 'middleage_caucasian_male'], hair=['short02'], brows='eyebrow002'),
}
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
def macro_dict(m):
  d = TS.get_default_macro_info_dict(); d.update(m); return d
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

report = {}
for name, spec in CHARS.items():
  clear()
  body = HS.create_human(True, True, True, True, 0.1, macro_dict(spec['macro']))
  body.name = name + '.body'
  HS.add_builtin_rig(body, 'game_engine', import_weights=True)
  got = []
  for c in spec['clothes']:
    p = os.path.join(COMM, c, c + '.mhclo') if COMM and os.path.exists(os.path.join(COMM, c, c + '.mhclo')) else AS.find_asset_absolute_path(c + '/' + c + '.mhclo', 'clothes')
    if not p: print('[warn] missing clothes', c); continue
    HS.add_mhclo_asset(p, body, asset_type='Clothes', subdiv_levels=0); got.append(c)
  sk = first_asset(spec['skin'], 'skins', '.mhmat')
  if sk: HS.set_character_skin(sk, body, skin_type='GAMEENGINE'); got.append('skin:' + os.path.basename(sk))
  for kind, names, at in (('eyes', ['brown', 'high-poly', 'low-poly'], 'Eyes'), ('hair', spec['hair'], 'Hair'), ('eyebrows', [spec['brows'], 'eyebrow001'], 'Eyebrows'), ('eyelashes', ['eyelashes01', 'eyelashes02'], 'Eyelashes')):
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
