# Isdal v5 (2026-12-30): place the user's own cast (.blend files from "Isdal woman" folder, decrypted into $USERCAST)
# into a scene, as-is: their clothes, materials and stance poses are kept. Every file has the same 22-bone skeleton
# (hips, spine, chest, chest2, neck, head, clav/uarm/farm/hand.L/R, thigh/shin/foot/toe.L/R), facing -Y.
# exec() this after stills_F's head; it defines uc_load, uc_copy, uc_place, uc_aim, uc_head.
import bpy, os, math
from mathutils import Vector, Matrix, Quaternion
UC = os.environ.get('USERCAST', '')
_SKIP_COLL = ('set', 'turntable', 'bare', 'lit from behind')
def uc_load(fname, light=False):
    """Append one character file; return its kept objects (armature + everything that follows it), not yet in the scene."""
    with bpy.data.libraries.load(os.path.join(UC, fname), link=False) as (src, dst):
        dst.objects = list(src.objects); dst.collections = list(src.collections)
    cols = [c for c in dst.collections if c]
    skip = set()
    for c in cols:
        if c.hide_render or any(k in c.name.lower() for k in _SKIP_COLL):
            skip.update(c.all_objects)
    objs = [o for o in dst.objects if o and o not in skip and (o.type == 'ARMATURE' or not o.hide_render)]
    arm = next(o for o in objs if o.type == 'ARMATURE')
    keep = [o for o in objs if o is arm or (o.type in ('MESH', 'CURVE') and (o.find_armature() == arm or _under(o, arm)))]
    for c in cols: bpy.data.collections.remove(c)
    for o in objs:
        if o not in keep and o.users == 0: bpy.data.objects.remove(o)
    if light:      # crowds: no subdivision while posing, once at render; keeps 16 officers inside a 16 GB runner
        for o in keep:
            for md in getattr(o, 'modifiers', []):
                if md.type == 'SUBSURF': md.levels = 0; md.render_levels = min(md.render_levels, 1)
    print('[uc] loaded', fname, 'objects', len(keep), flush=True)
    return keep
def _under(o, a):
    p = o.parent
    while p:
        if p == a: return True
        p = p.parent
    return False
def uc_copy(objs):
    """Linked duplicate: new objects with their own skeleton and pose, the same mesh data."""
    m = {o: o.copy() for o in objs}
    for o, c in m.items():
        if o.parent in m: c.parent = m[o.parent]
        elif o.parent is not None: c.parent = None; c.matrix_basis = o.matrix_basis.copy()     # the original already sits under its own placement empty
        for md in c.modifiers:
            if md.type == 'ARMATURE' and md.object in m: md.object = m[md.object]
    return list(m.values())
def uc_place(objs, at, face_to, tag, scale=1.0, frame=None):
    """Put a character in the scene at `at` (x, y), facing `face_to`, under an empty; bake its pose so it can be changed."""
    col = bpy.data.collections.new(tag); bpy.context.scene.collection.children.link(col)
    for o in objs: col.objects.link(o)
    root = bpy.data.objects.new(tag, None); col.objects.link(root)
    for o in objs:
        if o.parent is None: o.parent = root; o.matrix_parent_inverse = Matrix()
    d = Vector(face_to) - Vector(at)
    root.location = (at[0], at[1], 0.0); root.rotation_euler.z = math.atan2(d.y, d.x) + math.pi / 2; root.scale = (scale,) * 3
    arm = next(o for o in objs if o.type == 'ARMATURE')
    act = arm.animation_data.action if arm.animation_data else None   # pose straight from the action: no whole-scene frame change
    if act:
        arm.pose.apply_pose_from_action(act, evaluation_time=float(frame if frame is not None else act.frame_range[0]))
        basis = {pb.name: pb.matrix_basis.copy() for pb in arm.pose.bones}
        arm.animation_data.action = None
        for pb in arm.pose.bones: pb.matrix_basis = basis[pb.name]
    bpy.context.view_layer.update()
    mw = arm.matrix_world; pbs = arm.pose.bones                     # which way the feet really point (a walk frame can turn the body)
    fw = sum(((mw @ pbs[f'toe.{s_}'].head) - (mw @ pbs[f'foot.{s_}'].head) for s_ in ('L', 'R')), Vector()); fw.z = 0
    if fw.length > 1e-4:
        err = math.atan2(d.y, d.x) - math.atan2(fw.y, fw.x)
        root.rotation_euler.z += math.atan2(math.sin(err), math.cos(err)); bpy.context.view_layer.update()
        print('[uc]', tag, 'facing fix', round(math.degrees(math.atan2(math.sin(err), math.cos(err))), 1), flush=True)
    hp = arm.matrix_world @ arm.pose.bones['hips'].head            # a walk frame carries the hips along the path: bring them back over `at`
    root.location.x += at[0] - hp.x; root.location.y += at[1] - hp.y; bpy.context.view_layer.update()
    return arm
def uc_aim(arm, b, d, amt=1.0):
    """Turn bone b so it points along world direction d."""
    bpy.context.view_layer.update(); pb = arm.pose.bones[b]; mw = arm.matrix_world
    cur = (mw @ pb.tail - mw @ pb.head).normalized()
    q = Quaternion().slerp(cur.rotation_difference(Vector(d).normalized()), amt)
    R = mw.to_3x3().normalized(); qa = R.inverted() @ q.to_matrix() @ R
    M = pb.matrix.copy(); pb.matrix = Matrix.Translation(M.to_translation()) @ (qa @ M.to_3x3()).to_4x4()
    bpy.context.view_layer.update()
def uc_head(arm, b='head'):
    bpy.context.view_layer.update(); return arm.matrix_world @ arm.pose.bones[b].head
def uc_feet_together_frame(objs, lo=1, hi=180, step=3):
    """Frame of a walk where the feet pass each other: a calm standing step."""
    arm = next(o for o in objs if o.type == 'ARMATURE'); col = bpy.data.collections.new('uc_probe')
    bpy.context.scene.collection.children.link(col); col.objects.link(arm); sc = bpy.context.scene; best = (9, lo)
    for f in range(lo, hi, step):
        sc.frame_set(f); dl = (arm.matrix_world @ arm.pose.bones['foot.L'].head - arm.matrix_world @ arm.pose.bones['foot.R'].head).length
        best = min(best, (dl, f))
    col.objects.unlink(arm); bpy.data.collections.remove(col); sc.frame_set(1); return best[1]
