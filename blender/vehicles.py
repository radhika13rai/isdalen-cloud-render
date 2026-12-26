# Period vehicles for the Bergen white-model shots (user 2026-12-26: real car models, turned into the model look).
# Sketchfab, all CC BY (credits in scene/vehicles/CREDITS.txt). load_vehicle() imports one GLB, drops props that are not
# the car, scales it to its real length, turns it so its nose points along local +X, puts it on z=0 and remaps materials:
# body -> the scene's white crayon, glass -> dark glass, tyres -> rubber; a single textured material keeps its dark parts
# (windows, tyres, grille) as dark and everything else as crayon.
import bpy, math
from mathutils import Vector, Matrix

VEH = {   # file, real length (m), front axis in the file (or the turn in degrees that brings the nose to +X), drop test
    'beetle':  ('beetle.glb', 4.08, '-Y', lambda n, z0, z1, top: n.startswith(('bag_', 'surf_', 'det_06', 'det_07', 'det_08')) or z0 > top - 2.0),
    'opel':    ('opel.glb', 4.60, 42.5, lambda n, z0, z1, top: False),
    'peugeot': ('peugeot.glb', 4.45, '-Y', lambda n, z0, z1, top: False),
    'fintail': ('fintail.glb', 4.73, '+X', lambda n, z0, z1, top: False),   # textured PS1 model: plain crayon + glass band (GLASS_BAND)
    'bus':     ('bus.glb', 11.3, '-Y', lambda n, z0, z1, top: False),
}
GLASS_BAND = {'fintail': (0.90, 1.40)}   # metres: side/front/back faces in this band become glass (texture mask looked dirty)
_ROT = {'+X': 0.0, '-X': math.pi, '+Y': -math.pi / 2, '-Y': math.pi / 2}

def _tex_mask_material(src, body, dark):
    """crayon body where the original texture is light, dark glass where it is dark (single-material models)"""
    img = None
    if src and src.use_nodes:
        for nd in src.node_tree.nodes:
            if nd.type == 'TEX_IMAGE' and nd.image: img = nd.image; break
    if img is None: return body
    m = body.copy(); m.name = body.name + '_' + (src.name[:12] if src else 'x'); nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); col = bsdf.inputs['Base Color']
    src_link = col.links[0].from_socket if col.links else None
    ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = img
    uv = nt.nodes.new('ShaderNodeUVMap'); nt.links.new(uv.outputs['UV'], ti.inputs['Vector'])
    hs = nt.nodes.new('ShaderNodeSeparateColor'); hs.mode = 'HSV'; nt.links.new(ti.outputs['Color'], hs.inputs['Color'])
    # glass / tyres / grille = dark AND grey (low saturation); a dark but coloured body paint stays crayon
    sv = nt.nodes.new('ShaderNodeMath'); sv.operation = 'MAXIMUM'
    s1 = nt.nodes.new('ShaderNodeMapRange'); s1.inputs['From Min'].default_value = 0.25; s1.inputs['From Max'].default_value = 0.45; nt.links.new(hs.outputs['Green'], s1.inputs['Value'])
    v1 = nt.nodes.new('ShaderNodeMapRange'); v1.inputs['From Min'].default_value = 0.22; v1.inputs['From Max'].default_value = 0.38; nt.links.new(hs.outputs['Blue'], v1.inputs['Value'])
    nt.links.new(s1.outputs['Result'], sv.inputs[0]); nt.links.new(v1.outputs['Result'], sv.inputs[1])
    rp = sv
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs['B'].default_value = dark
    nt.links.new(rp.outputs['Value'], mx.inputs['Factor'])
    mx.inputs['A'].default_value = (0.06, 0.07, 0.08, 1); mx.inputs['B'].default_value = (1, 1, 1, 1)
    if src_link:
        mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs['Factor'].default_value = 1.0
        nt.links.new(src_link, mul.inputs['A']); nt.links.new(mx.outputs['Result'], mul.inputs['B']); nt.links.new(mul.outputs['Result'], col)
    else: nt.links.new(mx.outputs['Result'], col)
    return m

def load_vehicle(folder, key, body, glass, tyre, log=print):
    fn, real_len, front, drop = VEH[key]
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{folder}/{fn}')
    new = [o for o in bpy.data.objects if o not in before]; bpy.context.view_layer.update()
    new_names = [o.name for o in new]
    meshes = [o for o in new if o.type == 'MESH']
    def bb(o): return [o.matrix_world @ Vector(c) for c in o.bound_box]
    top = max(p.z for o in meshes for p in bb(o))
    keep = []
    for o in meshes:
        ps = bb(o)
        if drop(o.name, min(p.z for p in ps), max(p.z for p in ps), top): bpy.data.objects.remove(o)
        else: keep.append(o)
    # bake world transforms into the mesh data and drop the import hierarchy
    for o in keep:
        mw = o.matrix_world.copy(); o.parent = None; o.data = o.data.copy(); o.data.transform(mw); o.matrix_world = Matrix.Identity(4)
    keep_names = {o.name for o in keep}
    for n in new_names:
        if n not in keep_names and n in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[n])
    R = Matrix.Rotation(_ROT[front] if isinstance(front, str) else math.radians(front), 4, 'Z')
    for o in keep: o.data.transform(R)
    pts = [Vector(v.co) for o in keep for v in o.data.vertices]
    mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
    s = real_len / max(mx.x - mn.x, 1e-6); c = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    T = Matrix.Scale(s, 4) @ Matrix.Translation(-c)
    for o in keep:
        o.data.transform(T)
        mats = list(o.data.materials); o.data.materials.clear()
        for m in mats:
            nm = (m.name if m else '').lower() + ' ' + o.name.lower()
            if 'glass' in nm: o.data.materials.append(glass)
            elif any(k in nm for k in ('tire', 'tyre', 'wheel', 'rubber')): o.data.materials.append(tyre)
            elif key in GLASS_BAND: o.data.materials.append(body)
            elif len(mats) == 1 and len(keep) <= 6: o.data.materials.append(_tex_mask_material(m, body, (1, 1, 1, 1)))
            else: o.data.materials.append(body)
        for p in o.data.polygons: p.use_smooth = True
        if key in GLASS_BAND:
            pz = [(o.matrix_world @ Vector(v.co)).z for v in o.data.vertices]
            if max(pz) - min(pz) < 0.8: o.data.materials[0] = tyre; continue                     # the four wheel blocks
            g0, g1 = GLASS_BAND[key]; o.data.materials.append(glass); gi = len(o.data.materials) - 1
            for p in o.data.polygons:
                if g0 < p.center.z < g1 and abs(p.normal.z) < 0.75: p.material_index = gi
    dims = (mx - mn) * s
    log('vehicle', key, 'parts', len(keep), 'size', [round(d, 2) for d in dims])
    return keep, dims
