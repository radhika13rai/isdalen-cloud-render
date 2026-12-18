# quick look-test of the CC BY bust "Nadia Valeska" by pinckneyb (Sketchfab) before building the hotel close-up
import bpy, os, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index('--') + 1:]; OUT = a[0]; SAMP = int(a[3]) if len(a) > 3 else 64
here = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1])); PROPS = os.path.join(here, '..', 'scene', 'props')
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(PROPS, 'head_nadia_pinckneyb.glb'))
ms = [o for o in sc.objects if o.type == 'MESH']; bpy.context.view_layer.update()
lo = Vector((min((o.matrix_world @ Vector(c)).x for o in ms for c in o.bound_box), min((o.matrix_world @ Vector(c)).y for o in ms for c in o.bound_box), min((o.matrix_world @ Vector(c)).z for o in ms for c in o.bound_box)))
hi = Vector((max((o.matrix_world @ Vector(c)).x for o in ms for c in o.bound_box), max((o.matrix_world @ Vector(c)).y for o in ms for c in o.bound_box), max((o.matrix_world @ Vector(c)).z for o in ms for c in o.bound_box)))
print('[isd] bbox', tuple(round(v, 3) for v in lo), tuple(round(v, 3) for v in hi))
s = 0.5 / (hi.z - lo.z); root = [o for o in sc.objects if o.parent is None]
for r in root: r.scale = r.scale * s
bpy.context.view_layer.update()
for m in bpy.data.materials:
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.use_nodes else None
    if b: b.inputs['Roughness'].default_value = 0.5; b.inputs['Subsurface Weight'].default_value = 0.15; b.inputs['Subsurface Radius'].default_value = (0.01, 0.004, 0.002)
c = (lo + hi) / 2 * s; top = hi.z * s
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.02, 0.018, 0.016, 1)
def lamp(n, loc, e, size, col):
    L = bpy.data.lights.new(n, 'AREA'); L.energy = e; L.size = size; L.color = col; o = bpy.data.objects.new(n, L); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((c.x, c.y, top - 0.15)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
lamp('key', (c.x - 0.6, c.y - 0.9, top + 0.2), 60, 0.4, (1.0, 0.78, 0.55)); lamp('fill', (c.x + 0.9, c.y - 0.6, top - 0.1), 8, 1.0, (0.7, 0.8, 1.0))
sc.render.engine = 'CYCLES'; sc.cycles.samples = SAMP; sc.cycles.use_denoising = True; sc.render.resolution_x = 1280; sc.render.resolution_y = 720
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium Low Contrast'
cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam; cd.lens = 85
for i, (ang, el) in enumerate(((-90, 0.0), (-55, 0.02), (-20, 0.0), (0, 0.0))):
    r = 1.3; t = Vector((c.x, c.y, top - 0.14)); p = t + Vector((math.cos(math.radians(ang)) * r, math.sin(math.radians(ang)) * r, el))
    # the bust faces some axis; try all four sides
    cam.location = p; cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, f'h{i}.png'); bpy.ops.render.render(write_still=True)
