# Minimal BVH reader + forward kinematics (works in any Blender: uses mathutils only).
# Returns world joint positions in Blender axes (Z up), BVH units.
from mathutils import Vector, Matrix, Euler
import math

class BVH:
    def __init__(self, path):
        tok = open(path).read().split()
        self.names, self.parent, self.offset, self.chans, self.end = [], [], [], [], {}
        i = 0; stack = []
        while i < len(tok):
            t = tok[i]
            if t in ('ROOT', 'JOINT'):
                self.names.append(tok[i + 1]); self.parent.append(stack[-1] if stack else -1); self.offset.append(None); self.chans.append([]); i += 2
            elif t == 'End':
                # End Site: record offset for the current joint as its tip
                j = len(self.names) - 1; k = tok.index('OFFSET', i); self.end[stack[-1] if stack else j] = Vector([float(x) for x in tok[k + 1:k + 4]])
                i = tok.index('}', k) + 1; continue
            elif t == '{':
                stack.append(len(self.names) - 1); i += 1
            elif t == '}':
                stack.pop(); i += 1
            elif t == 'OFFSET':
                self.offset[-1] = Vector([float(x) for x in tok[i + 1:i + 4]]); i += 4
            elif t == 'CHANNELS':
                n = int(tok[i + 1]); self.chans[-1] = tok[i + 2:i + 2 + n]; i += 2 + n
            elif t == 'MOTION':
                nf = int(tok[i + 2]); ft = float(tok[i + 5]); i += 6
                nc = sum(len(c) for c in self.chans)
                vals = [float(x) for x in tok[i:i + nf * nc]]
                self.frames = [vals[k * nc:(k + 1) * nc] for k in range(nf)]; self.frame_time = ft; break
            else: i += 1
        self.idx = {n: k for k, n in enumerate(self.names)}

    def fk(self, f):
        """world positions (Blender Z-up) of every joint at frame f (0-based, clamped)"""
        f = max(0, min(len(self.frames) - 1, int(f))); row = self.frames[f]; c = 0
        W = []
        for j, ch in enumerate(self.chans):
            loc = Vector(self.offset[j]); R = Matrix.Identity(3)
            for name in ch:
                v = row[c]; c += 1
                if name.endswith('position'):
                    if j == 0: loc[{'X': 0, 'Y': 1, 'Z': 2}[name[0]]] = v
                else:
                    R = R @ Matrix.Rotation(math.radians(v), 3, name[0])
            if j == 0 and any(n.endswith('position') for n in ch): pass
            M = Matrix.Translation(loc) @ R.to_4x4()
            W.append(M if self.parent[j] < 0 else W[self.parent[j]] @ M)
        conv = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # BVH Y-up -> Blender Z-up
        return {n: (conv @ W[k]).to_translation() for k, n in enumerate(self.names)}

    def nframes(self): return len(self.frames)

    # ---- rotations (for twist-preserving retarget) ----
    _C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))     # BVH Y-up -> Blender Z-up

    def fk_rot(self, f):
        """world rotation (3x3, Blender axes) of every joint at frame f, relative to the BVH rest pose (rest = identity)"""
        f = max(0, min(len(self.frames) - 1, int(f))); row = self.frames[f]; c = 0; W = []
        for j, ch in enumerate(self.chans):
            R = Matrix.Identity(3)
            for name in ch:
                v = row[c]; c += 1
                if name.endswith('rotation'): R = R @ Matrix.Rotation(math.radians(v), 3, name[0])
            W.append(R if self.parent[j] < 0 else W[self.parent[j]] @ R)
        C = self._C; Ct = C.transposed()
        return {n: C @ W[k] @ Ct for k, n in enumerate(self.names)}

    def rest(self):
        """joint positions of the BVH rest pose (Blender axes, BVH units)"""
        P = []
        for j in range(len(self.names)):
            o = Vector(self.offset[j]); P.append(o if self.parent[j] < 0 else P[self.parent[j]] + o)
        return {n: self._C @ P[k] for k, n in enumerate(self.names)}
