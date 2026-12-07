# Twist-preserving retarget of a CMU BVH pose onto the MPFB/game rig (pelvis, spine_01.., thigh_l..).
# Each target bone gets the source joint's world rotation (delta from the BVH rest pose), applied to the
# target's rest orientation after swinging the target rest bone onto the source rest bone. Unlike pure
# direction aiming this keeps the limb roll, so knees and feet point the way the actor's did.
import math
from mathutils import Vector, Matrix, Quaternion
RMAP = [('pelvis', 'Hips', None), ('spine_01', 'LowerBack', 'Spine1'), ('spine_03', 'Spine1', 'Neck1'), ('neck_01', 'Neck1', 'Head'),
        ('upperarm_l', 'LeftArm', 'LeftForeArm'), ('lowerarm_l', 'LeftForeArm', 'LeftHand'), ('hand_l', 'LeftHand', 'LeftFingerBase'),
        ('upperarm_r', 'RightArm', 'RightForeArm'), ('lowerarm_r', 'RightForeArm', 'RightHand'), ('hand_r', 'RightHand', 'RightFingerBase'),
        ('thigh_l', 'LeftUpLeg', 'LeftLeg'), ('calf_l', 'LeftLeg', 'LeftFoot'), ('foot_l', 'LeftFoot', 'LeftToeBase'),
        ('thigh_r', 'RightUpLeg', 'RightLeg'), ('calf_r', 'RightLeg', 'RightFoot'), ('foot_r', 'RightFoot', 'RightToeBase')]
ARMS = {'upperarm_l', 'lowerarm_l', 'hand_l', 'upperarm_r', 'lowerarm_r', 'hand_r'}
def heading(P):
    r = P['RightUpLeg'] - P['LeftUpLeg']; r.z = 0; r.normalize(); return Vector((0, 0, 1)).cross(r).normalized()
def yaw_between(a, b):
    return Matrix.Rotation(math.atan2(a.x * b.y - a.y * b.x, a.dot(b)), 3, 'Z')
_REST = {}
def src_rest(clip):
    if id(clip) not in _REST: _REST[id(clip)] = clip.rest()
    return _REST[id(clip)]
def apply_rot(arm, child_of, Rsrc, clip, Q, Rarm=None, clip_arm=None, Qarm=None, only=None):
    """Rsrc: clip.fk_rot(frame); Q: 3x3 yaw taking source world into scene world.
    Rarm/clip_arm/Qarm optionally drive the arm bones from another clip."""
    import bpy
    A = arm.matrix_world.to_3x3().normalized(); Ai = A.inverted()
    ft_rest = (A @ Vector((0, -1, 0))); ft_rest.z = 0; ft_rest.normalize()
    for tb, j0, j1 in RMAP:
        if tb not in arm.pose.bones or (only and tb not in only): continue
        use_arm = Rarm is not None and tb in ARMS
        R, cl, Qx = (Rarm, clip_arm, Qarm) if use_arm else (Rsrc, clip, Q)
        rs = src_rest(cl)
        Q0 = yaw_between(heading(rs), ft_rest)                # source rest facing -> target rest facing
        bone = arm.data.bones[tb]; Rest = bone.matrix_local.to_3x3()
        if j1:
            ch = arm.data.bones[child_of[tb]]
            rt = A @ (ch.head_local - bone.head_local).normalized()
            rsrc = (Q0 @ (rs[j1] - rs[j0])).normalized()
            Csw = rt.rotation_difference(rsrc).to_matrix()
        else:
            Csw = Matrix.Identity(3)
        W = Qx @ R[j0] @ Q0.transposed() @ Csw @ A @ Rest
        pb = arm.pose.bones[tb]; bpy.context.view_layer.update()
        M = pb.matrix.copy(); pb.matrix = Matrix.Translation(M.to_translation()) @ (Ai @ W).to_4x4()
    bpy.context.view_layer.update()
