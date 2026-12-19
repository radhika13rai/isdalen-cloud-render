# Saves Hotell Hordaheimen on its own as a .blend (real metres, wood model materials, a light and a camera) + a preview render.
import bpy, os, sys, math
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]; OUT = argv[0]; SAMPLES = int(argv[3]) if len(argv) > 3 else 64
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
exec(open(os.path.join(HERE, 'hotel_hordaheimen.py')).read())
objs = build_hotel(os.path.join(HERE, 'data', 'hotel_hordaheimen.json'))
import json; D = json.load(open(os.path.join(HERE, 'data', 'hotel_hordaheimen.json'))); G = D['ground']
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, G - 0.3)); pl = bpy.context.object; pl.name = 'ground_card'
m = bpy.data.materials.new('card'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.7, 0.69, 0.66, 1); pl.data.materials.append(m)
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.5
sd = bpy.data.lights.new('sun', 'SUN'); sd.energy = 3.5; sd.angle = math.radians(5); so = bpy.data.objects.new('sun', sd); sc.collection.objects.link(so); so.rotation_euler = (math.radians(50), 0, math.radians(215))
P = [Vector((x, y, 0)) for x, y in D['outline']]; cen = sum(P, Vector()) / len(P)
cd = bpy.data.cameras.new('cam'); cd.lens = 35; co = bpy.data.objects.new('cam', cd); sc.collection.objects.link(co)
co.location = cen + Vector((-38, -42, G + 30)); co.rotation_euler = (cen + Vector((0, 0, G + 9)) - co.location).to_track_quat('-Z', 'Y').to_euler(); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.view_settings.view_transform = 'AgX'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'hotel_hordaheimen.blend'), compress=True)
for i, off in enumerate((Vector((-38, -42, 30)), Vector((45, 30, 22)))):
    co.location = cen + off + Vector((0, 0, G)); co.rotation_euler = (cen + Vector((0, 0, G + 9)) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, f'h0{i + 1}.png'); bpy.ops.render.render(write_still=True)
print('[isd] saved hotel blend + previews', flush=True)
