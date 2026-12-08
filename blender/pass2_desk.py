# ===== second pass (desk): 19 archive print + camera pass over it, 20a-c lamp dust motes =====
# exec'd inside stills_B_EVD2.py just before the ANIMATION block, only when ANIM=1.
ARCH = os.path.join(os.path.dirname(CHARS.rstrip('/')), 'archive')
def smooth(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)

# ---------------- 19: aged print of Gardenal (phenobarbital) tablets beside the ten-print card ----------------
try:
    _c, _s = math.cos(math.radians(-6)), math.sin(math.radians(-6))
    def P19(u, v): return (X19 + u * _c - v * _s, u * _s + v * _c)
    img19 = bpy.data.images.load(os.path.join(ARCH, 'gardenal.jpg'))
    PW = 0.085; PH = PW * img19.size[1] / img19.size[0]
    pc19 = P19(-0.055, 0.065 + PH / 2 - 0.004)          # lies just over the top edge of the card
    prot = math.radians(-6 + 5)
    PRM = bpy.data.materials.new('print19'); PRM.use_nodes = True; pn = PRM.node_tree; pbs = pn.nodes['Principled BSDF']
    pim = pn.nodes.new('ShaderNodeTexImage'); pim.image = img19; pim.extension = 'EXTEND'
    phs = pn.nodes.new('ShaderNodeHueSaturation'); phs.inputs['Saturation'].default_value = 0.45; phs.inputs['Value'].default_value = 0.92
    pn.links.new(pim.outputs['Color'], phs.inputs['Color'])
    ptn = pn.nodes.new('ShaderNodeMix'); ptn.data_type = 'RGBA'; ptn.blend_type = 'MULTIPLY'; ptn.inputs['Factor'].default_value = 0.55
    pn.links.new(phs.outputs['Color'], ptn.inputs[6]); ptn.inputs[7].default_value = (1.0, 0.84, 0.62, 1)
    pn.links.new(ptn.outputs[2], pbs.inputs['Base Color']); pbs.inputs['Roughness'].default_value = 0.38
    bpy.ops.mesh.primitive_plane_add(size=1, location=(pc19[0], pc19[1], 0.00135)); pr = bpy.context.object; pr.name = 'print19'
    pr.scale = (PW, PH, 1); pr.rotation_euler = (0, 0, prot); pr.data.materials.append(PRM)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(pc19[0], pc19[1], 0.0013)); pb_ = bpy.context.object; pb_.name = 'print19_border'
    pb_.scale = (PW + 0.009, PH + 0.009, 1); pb_.rotation_euler = (0, 0, prot); pb_.data.materials.append(paper('print_border', 0xe6dcc4, 0.5))
    sol_ = pb_.modifiers.new('s', 'SOLIDIFY'); sol_.thickness = 0.0003
    D19 = Vector((pc19[0], pc19[1], 0)) - Vector((CAMINFO['s19'][1].x, CAMINFO['s19'][1].y, 0))
    def p19_hook(k, t):
        if k != 's19': return
        w = smooth(t / 2.6); off = D19 * 1.2 * (1 - w)          # camera plan v2: bigger, slower slide onto the print
        cam = cams['s19']; cam.location = cam.location + off
        cam.data.dof.focus_distance = ((CAMINFO['s19'][3] + off) - cam.location).length
    ANIM_HOOKS.append(p19_hook)
except Exception as e:
    import traceback; traceback.print_exc(); log('print19', e)

# 20a-c dust motes removed 2026-12-07 (hand-made spheres; use real assets only)
