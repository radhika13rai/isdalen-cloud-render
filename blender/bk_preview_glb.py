# Cycles preview of one GLB:  blender -b -P blender/bk_preview_glb.py -- IN.glb OUT.png [FOCUS_OBJ_SUBSTR]
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=a[0])
sc = bpy.context.scene; ms = [o for o in sc.objects if o.type == 'MESH']
fo = [o for o in ms if len(a) > 2 and a[2] and o.name.endswith(a[2])] or ms
pts = [o.matrix_world @ Vector(c) for o in fo for c in o.bound_box]
lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)]); ctr = (lo + hi) / 2; s = hi - lo
flat = s.z < 0.05 * max(s.x, s.y)
cd = bpy.data.cameras.new('c'); cd.lens = 35; cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam); sc.camera = cam
r = max(s.x, s.y, s.z) * 1.25 + 0.3
d = Vector((0.0, -0.35, 1.0)) if flat else Vector((math.sin(math.radians(30)), -math.cos(math.radians(30)), 0.35))
cam.location = ctr + d.normalized() * r; cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Y').to_euler(); cd.clip_end = r * 20
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.8, 0.82, 0.85, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.6
sd = bpy.data.lights.new('sun', 'SUN'); sd.energy = 3; sl = bpy.data.objects.new('sun', sd); sc.collection.objects.link(sl); sl.rotation_euler = (math.radians(50), 0, math.radians(35))
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 960, 540; sc.view_settings.view_transform = 'AgX'
sc.render.filepath = a[1]; bpy.ops.render.render(write_still=True)
print('[prev]', a[0], [round(v, 2) for v in s], flush=True)
