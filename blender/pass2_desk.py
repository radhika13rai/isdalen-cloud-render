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
        w = smooth(t / 1.7); off = D19 * (1 - w)
        cam = cams['s19']; cam.location = cam.location + off
        cam.data.dof.focus_distance = ((CAMINFO['s19'][3] + off) - cam.location).length
    ANIM_HOOKS.append(p19_hook)
except Exception as e:
    import traceback; traceback.print_exc(); log('print19', e)

# ---------------- 20a-c: dust motes drifting in the lamp light ----------------
try:
    MOTE = bpy.data.materials.new('mote'); MOTE.use_nodes = True; mbs = MOTE.node_tree.nodes['Principled BSDF']
    mbs.inputs['Base Color'].default_value = (0.9, 0.86, 0.8, 1); mbs.inputs['Emission Color'].default_value = (1.0, 0.85, 0.65, 1); mbs.inputs['Emission Strength'].default_value = 0.6
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1); mote_src = bpy.context.object; mote_src.data.materials.append(MOTE); mote_src.hide_render = True
    MOTES = []
    rnd = random.Random(20)
    for i in range(70):
        o = mote_src.copy(); sc.collection.objects.link(o); o.hide_render = True; o.visible_shadow = False
        MOTES.append((o, rnd.random(), rnd.random(), rnd.random(), rnd.uniform(0.0002, 0.00055), rnd.uniform(0, 6.28)))
    def motes_setup(k):
        on = k in ('s20a', 's20b', 's20c')
        for o, *_ in MOTES: o.hide_render = not on
    ANIM_SETUP.append(motes_setup)
    def motes_hook(k, t):
        if k not in ('s20a', 's20b', 's20c'): return
        L0, K0, lens0, F0 = CAMINFO[k]; fw = (K0 - L0).normalized(); rg = fw.cross(Vector((0, 0, 1))).normalized(); up = rg.cross(fw).normalized()
        tw = 18.0 / lens0
        for o, a, b, c, r_, ph in MOTES:
            d = 0.07 + 0.22 * c
            p_ = L0 + fw * d + rg * ((a - 0.5) * 2 * tw * d) + up * ((b - 0.5) * 2 * tw * d * 0.5625)
            p_ += Vector((0.0015 * math.sin(0.7 * t + ph), 0.0015 * math.cos(0.5 * t + ph * 1.3), 0.004 * t + 0.001 * math.sin(1.1 * t + ph)))
            o.location = p_; o.scale = (r_, r_, r_)
    ANIM_HOOKS.append(motes_hook)
except Exception as e:
    import traceback; traceback.print_exc(); log('motes', e)
