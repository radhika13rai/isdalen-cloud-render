# Skin shader v2, after MPFB's "enhanced skin" (diffuse + noise pore bump + subsurface) plus MPFB's UV region masks
# (lips / face / ears / eyelids, CC0, shipped with MPFB) for lip colour and contour, a natural flush on cheeks, nose and
# ears, and slightly darker eyelids. Replaces the flat single-texture GLB skin.
import bpy, os
def _img(path):
    im = bpy.data.images.load(path, check_existing=True); im.colorspace_settings.name = 'Non-Color'; return im
def skin_v2(m, mask_dir, tone=(0.9, 0.8, 0.72), sat=1.15, lip=(0.6, 0.4, 0.4), flush=0.32, pores=0.22, sss=0.32, blue=None):
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = next((n for n in N if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None or not b.inputs['Base Color'].links: return False
    src = b.inputs['Base Color'].links[0].from_socket
    uv = N.new('ShaderNodeTexCoord')
    def mask(name):
        t = N.new('ShaderNodeTexImage'); t.image = _img(os.path.join(mask_dir, name)); L.new(uv.outputs['UV'], t.inputs['Vector']); return t.outputs['Color']
    # 1. colour: a little more saturation and warmth than the raw MakeHuman texture
    hs = N.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = sat; L.new(src, hs.inputs['Color'])
    warm = N.new('ShaderNodeMix'); warm.data_type = 'RGBA'; warm.blend_type = 'MULTIPLY'; warm.inputs['Factor'].default_value = 1.0
    L.new(hs.outputs['Color'], warm.inputs[6]); warm.inputs[7].default_value = (*tone, 1)
    # 2. flush on cheeks / nose (face mask) and ears
    fl = N.new('ShaderNodeMix'); fl.data_type = 'RGBA'; fl.blend_type = 'MULTIPLY'
    fm = N.new('ShaderNodeMath'); fm.operation = 'MULTIPLY'; fm.inputs[1].default_value = flush
    em = N.new('ShaderNodeMath'); em.operation = 'MAXIMUM'
    L.new(mask('mpfb_face.jpg'), em.inputs[0]); L.new(mask('mpfb_ears.jpg'), em.inputs[1]); L.new(em.outputs[0], fm.inputs[0])
    L.new(fm.outputs[0], fl.inputs['Factor']); L.new(warm.outputs[2], fl.inputs[6]); fl.inputs[7].default_value = (1.0, 0.72, 0.68, 1)
    # 3. eyelids slightly darker
    el = N.new('ShaderNodeMix'); el.data_type = 'RGBA'; el.blend_type = 'MULTIPLY'
    elm = N.new('ShaderNodeMath'); elm.operation = 'MULTIPLY'; elm.inputs[1].default_value = 0.35
    L.new(mask('mpfb_eyelids.jpg'), elm.inputs[0]); L.new(elm.outputs[0], el.inputs['Factor'])
    L.new(fl.outputs[2], el.inputs[6]); el.inputs[7].default_value = (0.82, 0.70, 0.68, 1)
    # 4. lips: own colour, contour from the mask edge, smoother and a touch glossier
    lm = mask('mpfb_lips.jpg')
    lr = N.new('ShaderNodeMapRange'); lr.inputs['From Min'].default_value = 0.25; lr.inputs['From Max'].default_value = 0.75; L.new(lm, lr.inputs['Value'])
    lc = N.new('ShaderNodeMix'); lc.data_type = 'RGBA'; lc.blend_type = 'MULTIPLY'
    lw = N.new('ShaderNodeMath'); lw.operation = 'MULTIPLY'; lw.inputs[1].default_value = 0.6; L.new(lr.outputs[0], lw.inputs[0])
    L.new(lw.outputs[0], lc.inputs['Factor']); L.new(el.outputs[2], lc.inputs[6]); lc.inputs[7].default_value = (*lip, 1)
    out_col = lc.outputs[2]
    if blue is not None:   # extras: tint after the detail so they keep lips/flush structure
        bw = N.new('ShaderNodeRGBToBW'); mr = N.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 0.62; mr.inputs['To Max'].default_value = 1.05
        vs = N.new('ShaderNodeVectorMath'); vs.operation = 'SCALE'; vs.inputs[0].default_value = blue
        L.new(out_col, bw.inputs[0]); L.new(bw.outputs[0], mr.inputs['Value']); L.new(mr.outputs[0], vs.inputs['Scale']); out_col = vs.outputs[0]
    L.new(out_col, b.inputs['Base Color'])
    # 5. roughness: skin 0.48, lips 0.3, varied by fine noise
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 900; nz.inputs['Detail'].default_value = 6
    L.new(uv.outputs['Object'], nz.inputs['Vector'])
    rr = N.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.42; rr.inputs['To Max'].default_value = 0.56; L.new(nz.outputs['Fac'], rr.inputs['Value'])
    rl = N.new('ShaderNodeMix'); rl.data_type = 'FLOAT'; L.new(lr.outputs[0], rl.inputs['Factor']); L.new(rr.outputs[0], rl.inputs[2]); rl.inputs[3].default_value = 0.3
    L.new(rl.outputs[0], b.inputs['Roughness'])
    # 6. pores: noise bump (as MPFB enhanced skin)
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = pores; bp.inputs['Distance'].default_value = 0.0004
    nz2 = N.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 2200; nz2.inputs['Detail'].default_value = 4; L.new(uv.outputs['Object'], nz2.inputs['Vector'])
    L.new(nz2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    # 7. subsurface
    b.inputs['Subsurface Weight'].default_value = sss
    b.inputs['Subsurface Radius'].default_value = (1.0, 0.35, 0.2); b.inputs['Subsurface Scale'].default_value = 0.008
    b.inputs['Specular IOR Level'].default_value = 0.5
    try: b.inputs['Coat Weight'].default_value = 0.0
    except Exception: pass
    return True

# per-character tone (multiplies the MakeHuman texture, which is very pale): weathered detective, ruddy father
TONES = {'woman': (0.92, 0.82, 0.75), 'detective': (0.86, 0.73, 0.63), 'father': (0.9, 0.74, 0.64), 'cop_a': (0.88, 0.78, 0.69),
         'cop_b': (0.9, 0.8, 0.72), 'girl1': (0.94, 0.84, 0.78), 'girl2': (0.93, 0.82, 0.76)}
LIPS = {'woman': (0.6, 0.36, 0.37), 'girl1': (0.66, 0.42, 0.42), 'girl2': (0.66, 0.42, 0.42)}
