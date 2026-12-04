# Headless Blender + MPFB (MakeHuman, CC0 assets): builds the scene's characters as rigged GLBs.
# Realistic bodies + MakeHuman system clothes; the head is shrunk so the scene's smooth green mannequin head covers it.
import bpy, os, sys, zipfile, json, bmesh, glob
from mathutils import Vector
OUT = sys.argv[sys.argv.index('--') + 1]; PACK = sys.argv[sys.argv.index('--') + 2]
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
CHARS = {
  'father': dict(macro=dict(gender=1.0, age=0.62, muscle=0.58, weight=0.55, height=0.62, proportions=0.6), clothes=['shoes03']),
  'girl1':  dict(macro=dict(gender=0.0, age=0.215, muscle=0.5, weight=0.48, height=0.55, proportions=0.5), clothes=['shoes02']),
  'girl2':  dict(macro=dict(gender=0.0, age=0.18, muscle=0.5, weight=0.5, height=0.5, proportions=0.5), clothes=['shoes02']),
  'cop_a':  dict(macro=dict(gender=1.0, age=0.6, muscle=0.6, weight=0.62, height=0.6, proportions=0.6), clothes=['male_elegantsuit01', 'shoes01']),
  'cop_b':  dict(macro=dict(gender=1.0, age=0.7, muscle=0.5, weight=0.7, height=0.55, proportions=0.55), clothes=['male_elegantsuit01', 'shoes06']),
}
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
    p = AS.find_asset_absolute_path(c + '/' + c + '.mhclo', 'clothes')
    if not p: print('[warn] missing clothes', c); continue
    HS.add_mhclo_asset(p, body, asset_type='Clothes', subdiv_levels=0); got.append(c)
  # keep the whole body (the tailored garments are grown from its skin): drop the clothes' delete-masks, keep the helper mask
  for m in list(body.modifiers):
    if m.type == 'MASK' and 'helper' not in m.name.lower() and 'joint' not in m.name.lower(): print('[mask] removed', m.name); body.modifiers.remove(m)
  for o in bpy.data.objects: bake_shapekeys(o)
  shrink_head(body)
  rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); rig.name = name
  bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in bpy.data.objects if o.type in ('MESH', 'ARMATURE')]
  bpy.context.view_layer.objects.active = rig
  f = os.path.join(OUT, name + '.glb')
  bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', use_selection=True, export_apply=True, export_skins=True, export_animations=False, export_morph=False, export_yup=True)
  report[name] = dict(clothes=got, bones=[b.name for b in rig.data.bones], meshes=[o.name for o in bpy.data.objects if o.type == 'MESH'], size=os.path.getsize(f),
                      height=max((rig.matrix_world @ b.head_local).z for b in rig.data.bones))
  print('[ok]', name, got, report[name]['size'])
json.dump(report, open(os.path.join(OUT, 'report.json'), 'w'), indent=1)
