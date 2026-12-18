# ISDAL v2 — new opening, shot 6 (user 2026-12-18): the police album. Black card pages, photo corners, three
# black-and-white prints of the funeral (made from our own renders i01, i02, i05), a white-ink date, under a desk lamp.
# Assets: Poly Haven CC0 (WoodenTable_02, desk_lamp_arm_01, reading_room HDRI); handwriting font Homemade Apple (Apache 2.0).
import os, sys
_here = os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1]))
_srcF = open(os.path.join(_here, 'stills_F.py')).read()
exec(compile(_srcF[:_srcF.index('# =================== 54')], 'stills_F_head', 'exec'))
import bmesh

ONLY = os.environ.get('SHOTS', '').split(',') if os.environ.get('SHOTS') else ['i06']
HDRI['i06'] = 'reading_room'; WORLD['i06'] = (0.05, 0.4, 0xffd9b0, 200)
os.environ.setdefault('EXPO', '0.0')
PR = os.path.join(PROPS, 'intro_prints')

# ---------- table, lamp ----------
tb, tlo, thi = place(ph_model('WoodenTable_02'), (0, 0.1, 0), 0, size=1.5, axis=0); TT = thi.z
lp, llo, lhi = place(ph_model('desk_lamp_arm_01'), (-0.55, 0.42, TT), math.radians(-30), size=0.55, axis=2)
lamp('bulb', (-0.3, 0.2, TT + 0.42), (0, 0, TT), 18, 0.05, (1.0, 0.74, 0.46), 'POINT')
lamp('desk_key', (-0.45, 0.25, TT + 0.55), (0.05, 0, TT), 22, 0.3, (1.0, 0.78, 0.52))
lamp('room_fill', (1.2, -1.2, TT + 1.2), (0, 0, TT), 6, 2.0, (0.75, 0.82, 1.0))

# ---------- the album: leather cover, black card pages with a soft gutter ----------
PW, PD = 0.30, 0.235
LEATHER = noisy('leather', lin(0x2b1d16), lin(0x140c08), 0.55, 220, 0.5)
box('cover', (0, 0, TT + 0.004), (2 * PW + 0.02, PD + 0.02, 0.008), LEATHER)
CARD = noisy('card', lin(0x1b1a1a), lin(0x0c0b0b), 0.95, 900, 0.35)
_cb = pbsdf(CARD); _cn = CARD.node_tree; _bp = _cn.nodes.new('ShaderNodeBump'); _bp.inputs['Strength'].default_value = 0.25; _bp.inputs['Distance'].default_value = 0.0005
_nz = _cn.nodes.new('ShaderNodeTexNoise'); _nz.inputs['Scale'].default_value = 2500; _nz.inputs['Detail'].default_value = 8
_cn.links.new(_nz.outputs['Fac'], _bp.inputs['Height']); _cn.links.new(_bp.outputs['Normal'], _cb.inputs['Normal']); _cb.inputs['Specular IOR Level'].default_value = 0.25   # matte card fibres
def page(sign):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=2, size=1, location=(0, 0, 0)); g = bpy.context.object
    for v in g.data.vertices:
        x = (v.co.x + 0.5) * PW; y = v.co.y * PD
        v.co = Vector((sign * x, y, 0.016 * (1 - math.exp(-x / 0.022)) + 0.003 * x / PW))
    g.location = (0, 0, TT + 0.009); g.data.materials.append(CARD)
    for p_ in g.data.polygons: p_.use_smooth = True
    sm = g.modifiers.new('th', 'SOLIDIFY'); sm.thickness = 0.006; sm.offset = -1 if sign > 0 else 1     # mirrored page has flipped normals: keep the thickness below the surface
    return g
page(1); page(-1)
def page_z(x): x = abs(x); return TT + 0.009 + 0.016 * (1 - math.exp(-x / 0.022)) + 0.003 * x / PW

# ---------- prints: silver gelatin, B/W, white border, a little gloss; black paper photo corners ----------
def print_mat(name, img, rough=0.28):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = pbsdf(m)
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(os.path.join(PR, img)); tx.extension = 'CLIP'
    uv = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    bd = 0.06                                                                          # white border as a fraction of the print
    mp.inputs['Scale'].default_value = (1 + 2 * bd, 1 + 2 * bd, 1); mp.inputs['Location'].default_value = (-bd, -bd, 0)
    nt.links.new(uv.outputs['UV'], mp.inputs[0]); nt.links.new(mp.outputs[0], tx.inputs[0])
    bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(tx.outputs['Color'], bw.inputs[0])
    cv = nt.nodes.new('ShaderNodeMapRange'); cv.inputs['From Min'].default_value = 0.02; cv.inputs['From Max'].default_value = 0.6   # print contrast
    cv.inputs['To Min'].default_value = 0.012; cv.inputs['To Max'].default_value = 0.78; nt.links.new(bw.outputs[0], cv.inputs['Value'])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; nt.links.new(tx.outputs['Alpha'], mx.inputs['Factor'])
    mx.inputs[6].default_value = (*lin(0xe8e2d4), 1)                                    # the paper border, a touch warm with age
    sv = nt.nodes.new('ShaderNodeCombineColor'); [nt.links.new(cv.outputs[0], sv.inputs[i]) for i in range(3)]
    tint = nt.nodes.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs['Factor'].default_value = 1.0
    nt.links.new(sv.outputs[0], tint.inputs[6]); tint.inputs[7].default_value = (*lin(0xf2ebdc), 1)
    nt.links.new(tint.outputs[2], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough; b.inputs['Specular IOR Level'].default_value = 0.45 if rough < 0.4 else 0.3
    return m
CORNER = flat('corner', lin(0x080808), 0.9)
def mount(img, cx, cy, w, rot_deg, rough=0.28):
    h = w * 9 / 16 * 1.0
    z = page_z(cx) + 0.0012
    bpy.ops.mesh.primitive_plane_add(size=1, location=(cx, cy, z)); p_ = bpy.context.object; p_.scale = (w, h, 1); p_.rotation_euler.z = math.radians(rot_deg)
    p_.data.materials.append(print_mat('print_' + img, img, rough))
    R = Matrix.Rotation(math.radians(rot_deg), 3, 'Z')
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = Vector((cx, cy, 0)) + R @ Vector((sx * w / 2, sy * h / 2, 0))
            e1 = R @ Vector((-sx * 0.017, 0, 0)); e2 = R @ Vector((0, -sy * 0.017, 0))     # a black paper triangle over the print's corner
            me = bpy.data.meshes.new('corner'); me.from_pydata([(c.x, c.y, z + 0.0006), (c.x + e1.x, c.y + e1.y, z + 0.0006), (c.x + e2.x, c.y + e2.y, z + 0.0006)], [], [(0, 1, 2)])
            k_ = bpy.data.objects.new('corner', me); sc.collection.objects.link(k_); k_.data.materials.append(CORNER)
    return p_
P5 = mount('i05.jpg', 0.155, 0.005, 0.2, -1.2)                  # the photograph the flash took: right page, large
mount('i01.jpg', -0.16, 0.055, 0.16, 1.5, 0.62)     # matte: no lamp glare (user 2026-12-18)                         # left page: the sixteen
mount('i02.jpg', -0.15, -0.075, 0.12, -2.0, 0.62)                       # and the grave
# white-ink date under the big print, as police albums were labelled
FONT_H = bpy.data.fonts.load(get('https://github.com/google/fonts/raw/main/apache/homemadeapple/HomemadeApple-Regular.ttf', f'{CACHE}/fonts/HomemadeApple.ttf'))
WINK = flat('white_ink', lin(0xd8d4cc), 0.7)
t_ = text('Bergen, februar 1971', Vector((0.085, -0.088, page_z(0.15) + 0.0008)), 0.012, FONT_H, WINK, math.radians(-1.0))

# ---------- camera: three-quarter overhead from the near right, the big print sharp ----------
FOC = Vector((0.15, 0.0, page_z(0.15)))
cams['i06'] = camera('i06', (0.46, -0.42, TT + 0.5), tuple(FOC + Vector((-0.01, 0.005, 0))), 70, tuple(FOC), 3.5)     # user 2026-12-18: the photograph bigger in frame

def F_INTRO(k): pass
_tail = _src[_src.index('def SHOT_PREP(k):'):_src.index('# camera plan E')]
_tail = _tail.replace("if 'FIG_PREP' in globals() and k in ('s47b', 's52a', 's52b'): FIG_PREP(k)", "F_INTRO(k)")
assert 'F_INTRO(k)' in _tail
exec(compile(_tail, 'stills_E_tail', 'exec'))

# ---------- motion: overhead turn while lowering toward the page ----------
CALM = True; HANDLE = 5; CAP_ORBIT = 9.0; CAP_SLIDE = 0.06; CAP_PUSH = 0.05
MOVES = {'i06': (3.4, dict(orbit=12, push=0.05))}     # turn while easing in: the print stays large
if os.environ.get('ANIM'):
    exec(open(os.path.join(_here, 'anim_moves.py')).read())
