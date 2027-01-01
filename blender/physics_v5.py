# Isdal v5 (2027-01-01, user: "clothes and labels and its strings need proper building with physics").
# Real cloth simulation helpers, run headless in the build scripts; each sim is stepped frame by frame, then frozen
# (cloth modifier applied) so later ray casts and renders see the settled shape.
import bpy, bmesh, math, random
from mathutils import Vector

def _step(n, start=1):
    sc = bpy.context.scene; sc.frame_start = start; sc.frame_end = max(sc.frame_end, start + n)
    for f in range(start, start + n + 1): sc.frame_set(f)

def collider(o, dist=0.004, fric=80.0):
    if not any(m.type == 'COLLISION' for m in o.modifiers): o.modifiers.new('collision', 'COLLISION')
    c = o.collision; c.thickness_outer = max(dist, 0.004); c.thickness_inner = 0.05; c.cloth_friction = 80.0; c.damping = 0.9; return o

def _freeze(o, mod_name):
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
        bpy.ops.object.modifier_apply(modifier=mod_name)

def drop_cloth(o, frames=70, mass=0.15, tension=12, bending=0.4, self_col=False, pin=None, shrink=0.0, quality=7):
    """drop a garment/cloth mesh under gravity onto the colliders already in the scene, settle, freeze"""
    cl = o.modifiers.new('cloth', 'CLOTH'); o.modifiers.move(len(o.modifiers) - 1, 0)
    s = cl.settings; s.quality = quality; s.mass = mass; s.tension_stiffness = s.compression_stiffness = tension
    s.shear_stiffness = tension * 0.4; s.bending_stiffness = bending; s.air_damping = 1.5; s.tension_damping = s.compression_damping = 8
    if shrink: s.shrink_min = shrink
    if pin: s.vertex_group_mass = pin; s.pin_stiffness = 1.0
    es = [(o.data.vertices[e.vertices[0]].co - o.data.vertices[e.vertices[1]].co).length for e in o.data.edges]; el = sorted(es)[len(es) // 2] if es else 0.005
    c = cl.collision_settings; c.friction = 80.0; c.distance_min = 0.0025; c.collision_quality = 4; c.use_self_collision = self_col; c.self_distance_min = min(0.002, el * 0.3)   # distances must stay below the edge length or the cloth crumples/explodes
    cl.point_cache.frame_start = 1; cl.point_cache.frame_end = frames
    o0 = [tuple(round(x, 3) for x in (o.matrix_world @ v.co)) for v in list(o.data.vertices)[:1]]
    _step(frames)
    dg = bpy.context.evaluated_depsgraph_get(); me = o.evaluated_get(dg).to_mesh(); ws = [o.matrix_world @ v.co for v in me.vertices]
    print('[phys]', o.name, 'verts', len(ws), 'start', o0, 'after z', round(min(w.z for w in ws), 3), round(max(w.z for w in ws), 3), 'x', round(min(w.x for w in ws), 3), round(max(w.x for w in ws), 3), 'frame', bpy.context.scene.frame_current, 'grav', tuple(bpy.context.scene.gravity), 'ug', bpy.context.scene.use_gravity)
    o.evaluated_get(dg).to_mesh_clear(); _freeze(o, cl.name); return o

def sim_threads(roots, coll_objs, mat, lmin=0.004, lmax=0.012, width=0.0005, seg=10, frames=60, radius=0.00016, lift=0.0008, name='thread'):
    """loose snipped threads: each a thin cloth strip pinned at its root (the cut seam), falling limp onto the fabric;
    after the sim the strip centreline becomes a round thread curve. roots: list of (point, out_dir)."""
    for o in coll_objs: collider(o, 0.0006, 5.0)
    strips = []
    for k, (p, d) in enumerate(roots):
        L = random.uniform(lmin, lmax); d = (Vector(d).normalized() + Vector((random.uniform(-.5, .5), random.uniform(-.5, .5), 0.9))).normalized()
        side = d.cross(Vector((0, 0, 1))); side = (side if side.length > 1e-4 else Vector((1, 0, 0))).normalized() * width / 2
        bm = bmesh.new(); rows = []
        for i in range(seg + 1):
            q = Vector(p) + Vector((0, 0, lift)) + d * (L * i / seg)
            rows.append((bm.verts.new(q - side), bm.verts.new(q + side)))
        for a, b in zip(rows, rows[1:]): bm.faces.new((a[0], a[1], b[1], b[0]))
        me = bpy.data.meshes.new(f'{name}{k}'); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(f'{name}{k}', me); bpy.context.scene.collection.objects.link(o)
        vg = o.vertex_groups.new(name='pin'); vg.add([0, 1], 1.0, 'REPLACE')
        cl = o.modifiers.new('cloth', 'CLOTH'); s = cl.settings; s.quality = 10; s.mass = 0.002; s.bending_stiffness = random.uniform(0.0005, 0.004)
        s.tension_stiffness = s.compression_stiffness = 40; s.air_damping = 0.6; s.vertex_group_mass = 'pin'; s.pin_stiffness = 1.0
        c = cl.collision_settings; c.distance_min = 0.0004; c.collision_quality = 5
        cl.point_cache.frame_start = 1; cl.point_cache.frame_end = frames; strips.append(o)
    _step(frames)
    out = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in strips:
        me = o.evaluated_get(dg).to_mesh(); pts = [(o.matrix_world @ ((me.vertices[2 * i].co + me.vertices[2 * i + 1].co) / 2)) for i in range(len(me.vertices) // 2)]
        o.evaluated_get(dg).to_mesh_clear()
        cu = bpy.data.curves.new(o.name + 'c', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radius * random.uniform(0.8, 1.3); cu.bevel_resolution = 2
        sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1); sp.use_endpoint_u = True; sp.order_u = 3
        for q, pt in zip(sp.points, pts): q.co = (*pt, 1)
        co = bpy.data.objects.new(o.name + 'c', cu); bpy.context.scene.collection.objects.link(co); cu.materials.append(mat); out.append(co)
        bpy.data.objects.remove(o)
    return out
