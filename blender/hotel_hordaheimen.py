# Detailed architectural-model build of Hotell Hordaheimen, C. Sundts gate 18 / Strandgaten 77+75, Bergen (user 2026-12-19).
# Footprint = Matrikkelen plots 165/49 + 165/47; eaves and roof top from Kartverket's 1 m surface model (CC BY 4.0).
# Facade rhythm is a plausible 1918 Bergen hotel (architect Ingolf Danielsen; no facade drawing was found): shop-front ground
# floor, four window storeys, string course, cornice, mansard roof with dormers, flat top with chimneys.
# Use: exec this file, then build_hotel(json_path, materials_dict or None) -> list of objects (real metres, origin = model origin).
import bpy, bmesh, json, math
from mathutils import Vector

def _lin(h):
    c = [((h >> s) & 255) / 255 for s in (16, 8, 0)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1,)

def _wood(name, a, b, scale=140, rough=0.55):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes['Principled BSDF']
    w = nt.nodes.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value = scale; w.inputs['Distortion'].default_value = 6; w.inputs['Detail'].default_value = 4
    rp = nt.nodes.new('ShaderNodeValToRGB'); rp.color_ramp.elements[0].color = _lin(a); rp.color_ramp.elements[1].color = _lin(b)
    nt.links.new(w.outputs['Fac'], rp.inputs['Fac']); nt.links.new(rp.outputs['Color'], bs.inputs['Base Color']); bs.inputs['Roughness'].default_value = rough
    return m

HOTEL_ROOMS = []                                           # dusk: lit rooms behind the ground-floor windows: (centre, outward, along, width, height)
HOTEL_LIT = []
HOTEL_LOBBY = {}                                           # dusk: reception lobby behind the main door (shots 41/42)                                             # lit windows: (centre, outward, width, height, ground floor?) for light spill

def hotel_materials():
    g = bpy.data.materials.new('hotel_glass'); g.use_nodes = True; b = g.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = _lin(0x2b2622); b.inputs['Roughness'].default_value = 0.15
    return {'wall': _wood('hotel_birch', 0xbf8a55, 0xdcaa72, 8.0), 'trim': _wood('hotel_maple', 0xd9b88c, 0xead0a8, 8.0),
            'roof': _wood('hotel_walnut', 0x6e4a30, 0x8c6143, 8.0), 'glass': g, 'lit': _lit()}

def _lit():
    # calm golden bulb light behind the glass (user 2026-12-21): warm 2700 K tone, brighter in the middle like a lamp in the room
    m = bpy.data.materials.new('hotel_lit_glass'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = _lin(0x3a2a18); b.inputs['Roughness'].default_value = 0.2
    gc = nt.nodes.new('ShaderNodeTexCoord'); gr = nt.nodes.new('ShaderNodeTexGradient'); gr.gradient_type = 'SPHERICAL'
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.9, 0.9, 0.9)
    nt.links.new(gc.outputs['Generated'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], gr.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color = _lin(0xa8591a); ramp.color_ramp.elements[1].color = _lin(0xffb854)
    nt.links.new(gr.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = 1.6
    return m

def _clear_glass():
    # see-through shop glass for the dusk rooms: mostly transparent (lets lamp light and shadows through), a little reflection
    m = bpy.data.materials.get('hotel_room_glass')
    if m: return m
    m = bpy.data.materials.new('hotel_room_glass'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial'); mx = nt.nodes.new('ShaderNodeMixShader'); tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    gl = nt.nodes.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.04; mx.inputs['Fac'].default_value = 0.12
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs['Surface'])
    return m

def _box(bm, c, x, y, z, ax, ay):
    """box centred at c, size (x along ax, y along ay, z up)"""
    az = Vector((0, 0, 1)); vs = []
    for sz in (-1, 1):
        for sy in (-1, 1):
            for sx in (-1, 1):
                vs.append(bm.verts.new(c + ax * (sx * x / 2) + ay * (sy * y / 2) + az * (sz * z / 2)))
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in f])

def _obj(name, bm, mat, col):
    me = bpy.data.meshes.new(name); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
    me.materials.append(mat); o = bpy.data.objects.new(name, me); col.objects.link(o); return o

def build_hotel(path, mats=None, col=None):
    D = json.load(open(path)); P = [Vector((x, y, 0)) for x, y in D['outline']]; street = D['street']
    Z0 = D['ground'] - 0.3; EAVE = D['eave']; TOP = D['top']; n = len(P)
    mats = mats or hotel_materials(); col = col or bpy.context.scene.collection
    area = sum(P[i].x * P[(i + 1) % n].y - P[(i + 1) % n].x * P[i].y for i in range(n)) / 2
    GF, FH, NF = 4.2, 3.1, 4                                   # ground floor, upper floor height, upper floors
    # ---- body ----
    bm = bmesh.new(); vs = [bm.verts.new(p + Vector((0, 0, Z0))) for p in P]
    f0 = bm.faces.new(vs if area > 0 else vs[::-1]); f0.normal_flip()
    ex = bmesh.ops.extrude_face_region(bm, geom=[f0]); top = [e for e in ex['geom'] if isinstance(e, bmesh.types.BMVert)]
    for v in top: v.co.z = D['ground'] + EAVE
    body = _obj('hotel_body', bm, mats['wall'], col)
    # ---- facade openings, glass, mullions, sills, bands ----
    cut = bmesh.new(); gl = bmesh.new(); tr = bmesh.new(); dor = bmesh.new(); dgl = bmesh.new(); lit = bmesh.new(); rgl = bmesh.new(); drw = bmesh.new(); _rng = __import__("random").Random(18)
    G = D['ground']; edges = []
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]; L = (b - a).length; t = (b - a).normalized()
        out = Vector((t.y, -t.x, 0))
        q = (a + b) / 2 + out * 0.5; inside = False
        for k2 in range(n):
            u, w2 = P[k2], P[(k2 + 1) % n]
            if (u.y > q.y) != (w2.y > q.y) and q.x < (w2.x - u.x) * (q.y - u.y) / (w2.y - u.y + 1e-12) + u.x: inside = not inside
        if inside: out = -out
        edges.append((a, b, L, t, out))
        # bands on every edge: plinth, string course over the shop floor, cornice
        for zc, hgt, pr in ((G + 0.35, 0.7, 0.07), (G + GF + 0.12, 0.25, 0.12), (G + EAVE - 0.25, 0.5, 0.42), (G + EAVE + 0.06, 0.12, 0.55)):
            Lmax = max((P[(k + 1) % n] - P[k]).length for k in range(n))
            if zc == G + 0.35 and street[i] and L == Lmax and L >= 3.0:           # plinth stops either side of the main door
                nb_ = max(1, int((L - 1.6) / 2.7)); st_ = (L - 1.6) / nb_; dc_ = 0.8 + st_ * (nb_ // 2 + 0.5); hw_ = 0.85
                for s0, s1 in ((-pr * 0.6, dc_ - hw_), (dc_ + hw_, L + pr * 0.6)):
                    _box(tr, a + t * ((s0 + s1) / 2) + out * (pr / 2) + Vector((0, 0, zc)), s1 - s0, pr, hgt, t, out)
                continue
            _box(tr, (a + b) / 2 + out * (pr / 2) + Vector((0, 0, zc)), L + pr * 1.2, pr, hgt, t, out)
        if not street[i] or L < 3.0: continue
        nb = max(1, int((L - 1.6) / 2.7)); step = (L - 1.6) / nb
        door_bay = nb // 2 if L == max(e2 for e2 in [(P[(k + 1) % n] - P[k]).length for k in range(n)] if True) else -1
        for k in range(nb):
            c = a + t * (0.8 + step * (k + 0.5))
            # ground floor: shop windows, the main door in the middle of the longest street front
            if k == door_bay: w, h, s = 1.7, 3.1, 0.0
            else: w, h, s = min(2.1, step - 0.6), 2.6, 0.7
            ops = [(w, h, G + s, True)] + [(1.15, 1.7, G + GF + FH * f + 0.9, False) for f in range(NF)]
            for w_, h_, zb, shop in ops:
                cc = c + Vector((0, 0, zb + h_ / 2))
                _box(cut, cc, w_, 0.9, h_, t, out)
                lit_ = shop or _rng.random() < 0.3                                   # every ground-floor window lit, about a third above
                room_ = bool(shop) and globals().get('DUSK', False)                  # dusk: a real lit room behind every ground-floor window
                in_lobby = door_bay >= 0 and abs(k - door_bay) <= 1                 # the door bay and its two neighbours open into the lobby
                if room_ and in_lobby:
                    if k != door_bay: _box(rgl, cc - out * 0.16, w_, 0.02, h_, t, out)  # lobby windows; the door itself stands open
                elif room_:
                    _box(cut, cc - out * 2.1 + Vector((0, 0, 0.25)), min(w_ + 1.0, step - 0.35), 3.6, h_ + 0.5, t, out)   # the room
                    _box(rgl, cc - out * 0.16, w_, 0.02, h_, t, out)
                    HOTEL_ROOMS.append((cc.copy(), out.copy(), t.copy(), w_, h_, zb))
                else: _box(lit if lit_ else gl, cc - out * 0.16, w_, 0.03, h_, t, out)      # glass set 16 cm into the wall
                if lit_: HOTEL_LIT.append((cc.copy(), out.copy(), w_, h_, bool(shop)))
                if k == door_bay and shop and globals().get('DUSK', False):
                    # a real entrance, not a window (user 2026-12-23): fanlight, two panelled leaves (one swung open inward),
                    # a walnut surround, a stone step
                    ft = zb + h_ - 0.6                                                # top of the leaves; fanlight above
                    _box(drw, cc - out * 0.13 + Vector((0, 0, ft - cc.z + 0.04)), w_, 0.12, 0.08, t, out)        # head of the leaves
                    _box(drw, cc - out * 0.13 + Vector((0, 0, ft - cc.z + 0.3)), 0.05, 0.05, 0.6, t, out)        # fanlight bar
                    _box(rgl, cc - out * 0.16 + Vector((0, 0, ft - cc.z + 0.3)), w_, 0.02, 0.6, t, out)           # fanlight glass
                    lw = w_ / 2; base = Vector((cc.x, cc.y, zb))
                    lc = base - t * (lw / 2) - out * 0.16 + Vector((0, 0, (ft - zb) / 2))                         # closed left leaf
                    _box(drw, lc, lw - 0.02, 0.06, ft - zb, t, out)
                    _box(rgl, lc + out * 0.035 + Vector((0, 0, (ft - zb) * 0.18)), lw - 0.22, 0.01, (ft - zb) * 0.5, t, out)
                    # right leaf swung OUT about 110 deg on its hinge at the right jamb: a door leaf standing open into the street,
                    # its glass panel and handle visible, the opening behind her left clear so the lit vestibule shows
                    import math as _m
                    th = _m.radians(110); d_ = (-t * _m.cos(th) + out * _m.sin(th)).normalized(); n_ = Vector((d_.y, -d_.x, 0))
                    if n_.dot(t) < 0: n_ = -n_                                                           # face toward the +t side (camera)
                    hinge = base + t * (w_ / 2 - 0.02) + out * 0.02
                    ho = hinge + d_ * (lw / 2) + Vector((0, 0, (ft - zb) / 2))
                    _box(drw, ho, lw - 0.02, 0.06, ft - zb, d_, n_)
                    _box(rgl, ho + n_ * 0.035 + Vector((0, 0, (ft - zb) * 0.18)), lw - 0.22, 0.01, (ft - zb) * 0.5, d_, n_)
                    _box(drw, ho + n_ * 0.04 + Vector((0, 0, -(ft - zb) * 0.3)), lw - 0.24, 0.02, (ft - zb) * 0.22, d_, n_)    # raised panel
                    _box(tr, ho + n_ * 0.06 + d_ * (lw / 2 - 0.1) + Vector((0, 0, 1.05 - (ft - zb) / 2)), 0.03, 0.05, 0.22, d_, n_)   # handle
                    _box(tr, lc + out * 0.06 + t * (lw / 2 - 0.1) + Vector((0, 0, 1.05 - (ft - zb) / 2)), 0.03, 0.05, 0.22, t, out)   # handle
                    for sg in (-1, 1):                                                                              # surround (jambs + head)
                        _box(drw, base + t * (sg * (w_ / 2 + 0.09)) + out * 0.05 + Vector((0, 0, h_ / 2 + 0.05)), 0.18, 0.12, h_ + 0.1, t, out)
                    _box(drw, base + out * 0.05 + Vector((0, 0, h_ + 0.12)), w_ + 0.36, 0.14, 0.2, t, out)
                    _box(tr, base + out * 0.22 + Vector((0, 0, 0.07)), w_ + 0.5, 0.44, 0.14, t, out)                   # stone step
                    HOTEL_LOBBY['door_top'] = zb + h_
                else:
                    _box(tr, cc - out * 0.13, 0.07, 0.05, h_, t, out)                     # vertical mullion
                    _box(tr, cc - out * 0.13 + Vector((0, 0, h_ * (0.18 if shop else 0.2))), w_, 0.05, 0.07, t, out)   # transom
                if zb > G + 0.5: _box(tr, c + Vector((0, 0, zb - 0.05)) + out * 0.06, w_ + 0.22, 0.2, 0.08, t, out)  # sill
            if k == door_bay and globals().get('DUSK', False):                  # the reception lobby: 3 bays wide, 7.2 m deep, 3.8 m high
                LW = 3 * step - 0.4
                _box(cut, c - out * (0.4 + 3.6) + Vector((0, 0, G + 1.9)), LW, 7.2, 3.8, t, out)
                HOTEL_LOBBY.update(door=c + Vector((0, 0, G)), t=t.copy(), out=out.copy(), w=LW, d0=0.4, d1=7.6, h=3.8, step=step)
            # dormer in the mansard above every bay
            dc = c - out * 0.9 + Vector((0, 0, G + EAVE + 1.25))
            _box(dor, dc, 1.4, 1.5, 1.6, t, out)
            _box(dgl, dc + out * 0.76, 0.95, 0.03, 1.05, t, out)
            rt = dc + Vector((0, 0, 0.8))                                              # gable roof: triangular prism
            q = [rt + t * 0.82 + out * 0.82, rt - t * 0.82 + out * 0.82, rt + out * 0.82 + Vector((0, 0, 0.55)),
                 rt + t * 0.82 - out * 0.9, rt - t * 0.82 - out * 0.9, rt - out * 0.9 + Vector((0, 0, 0.55))]
            qv = [dor.verts.new(v) for v in q]
            for f in ((0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)): dor.faces.new([qv[i] for i in f])
    cutter = _obj('hotel_cut', cut, mats['glass'], col)
    bo = body.modifiers.new('openings', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = cutter; bo.solver = 'EXACT'; bo.use_self = True
    bpy.context.view_layer.objects.active = body; body.select_set(True)
    bpy.ops.object.modifier_apply(modifier='openings'); bpy.data.objects.remove(cutter)
    objs = [body, _obj('hotel_glass', gl, mats['glass'], col), _obj('hotel_lit_glass', lit, mats.get('lit') or _lit(), col), _obj('hotel_room_glass', rgl, _clear_glass(), col), _obj('hotel_door', drw, mats['roof'], col), _obj('hotel_trim', tr, mats['trim'], col)]
    # ---- mansard roof: inset from the cornice, rising to the flat top read from the scan ----
    bm = bmesh.new(); vs = [bm.verts.new(p + Vector((0, 0, G + EAVE + 0.12))) for p in P]
    f0 = bm.faces.new(vs); f0.normal_update()
    if f0.normal.z < 0: f0.normal_flip()
    bmesh.ops.inset_individual(bm, faces=[f0], thickness=1.6, depth=TOP - EAVE - 0.12, use_even_offset=True)
    roof = _obj('hotel_roof', bm, mats['roof'], col)
    sol = roof.modifiers.new('thick', 'SOLIDIFY'); sol.thickness = 0.15; sol.offset = -1
    objs.append(roof)
    # chimneys on the flat top
    ch = bmesh.new(); cen = sum(P, Vector()) / n
    for i, f in ((0, 0.3), (n // 2, 0.35)):
        p = P[i].lerp(cen, 0.75); _box(ch, p + Vector((0, 0, G + TOP + 0.6)), 0.9, 0.6, 1.4, Vector((1, 0, 0)), Vector((0, 1, 0)))
    objs.append(_obj('hotel_chimneys', ch, mats['trim'], col))
    objs.append(_obj('hotel_dormers', dor, mats['roof'], col)); objs.append(_obj('hotel_dormer_glass', dgl, mats['glass'], col))
    # name board over the main door (real name, model-maker's raised letters)
    a, b, L, t, out = max([e for e, s in zip(edges, street) if s], key=lambda e: e[2])
    cu = bpy.data.curves.new('hotel_sign', 'FONT'); cu.body = 'HOTELL HORDAHEIMEN'; cu.size = 0.55; cu.extrude = 0.03; cu.align_x = 'CENTER'
    so = bpy.data.objects.new('hotel_sign', cu); col.objects.link(so); so.data.materials.append(mats['trim'])
    so.location = (a + b) / 2 + out * 0.14 + Vector((0, 0, G + GF - 0.55))
    so.rotation_euler = (math.radians(90), 0, math.atan2(out.x, -out.y)); objs.append(so)   # letters face the street, reading left to right
    for o in objs:
        for p in o.data.polygons if o.type == 'MESH' else []: p.use_smooth = False
    return objs
