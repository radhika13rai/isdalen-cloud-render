# Inspect one BlendKit CC0 asset on a runner (the phone has no room for them):
#   blender -b --disable-autoexec -P bk_inspect.py -- OUT CACHE NAME
# Writes OUT/NAME.json (meshes, size, tris, images), OUT/NAME_tex_*.jpg (diffuse textures, max 2048 px, for finding signage)
# and OUT/NAME_preview.png (quick Cycles render, 3/4 front view).
import bpy, sys, os, json, math
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
OUT, CACHE, NAME = argv[0], argv[1], argv[2]
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blendkit_v1 as BK

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
meshes = BK.load(NAME, CACHE)
for o in meshes: o.hide_render = False; o.hide_viewport = False
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
size = hi - lo; ctr = (lo + hi) / 2

imgs = []
for im in bpy.data.images:
    if im.type != 'IMAGE': continue
    w, h = im.size
    rec = dict(name=im.name, packed=bool(im.packed_file), path=im.filepath, size=[w, h], colorspace=im.colorspace_settings.name,
               users=[m.name for m in bpy.data.materials if m.node_tree and any(n.type == 'TEX_IMAGE' and n.image == im for n in m.node_tree.nodes)])
    imgs.append(rec)
    if w and h and rec['colorspace'] in ('sRGB', 'Filmic sRGB', 'AgX Base sRGB'):   # colour maps only: those are where lettering lives
        try:
            c = im.copy(); s = min(1.0, 2048 / max(w, h)); c.scale(max(1, int(w * s)), max(1, int(h * s)))
            fn = os.path.join(OUT, f'{NAME}_tex_{len(imgs):02d}.jpg'); c.filepath_raw = fn; c.file_format = 'JPEG'; c.save()
            rec['dump'] = os.path.basename(fn)
        except Exception as e:
            rec['dump_err'] = str(e)
info = dict(name=NAME, n_mesh=len(meshes), tris=sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes),
            size=[round(v, 3) for v in size], lo=[round(v, 3) for v in lo],
            objs=[(o.name, [round(d, 2) for d in o.dimensions], [m.name for m in o.data.materials if m]) for o in meshes[:60]],
            images=imgs)
json.dump(info, open(os.path.join(OUT, NAME + '.json'), 'w'), indent=1)
print('[isd] inspect', NAME, info['n_mesh'], info['tris'], info['size'], flush=True)

# quick look: neutral overcast light, camera 3/4 from the front (-Y), whole asset in frame
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.8, 0.82, 0.85, 1)
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.data.energy = 2.5; sun.rotation_euler = (math.radians(50), 0, math.radians(30))
cd = bpy.data.cameras.new('cam'); cd.lens = 35; cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
r = max(size.x, size.z, size.y * 0.6) * 1.25 + 0.2
d = Vector((math.sin(math.radians(25)), -math.cos(math.radians(25)), 0.25)).normalized()
cam.location = ctr + d * r
cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.filepath = os.path.join(OUT, NAME + '_preview.png'); bpy.ops.render.render(write_still=True)
