# Weathered zinc (user 2026-12-31: the plain grey read as nothing). Real old zinc sheet: crystal "spangle" flakes,
# chalky white oxide patches, darker water streaks running down the sides, soldered seams catching the light.
import bpy
def zinc_material(name='zinc'):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N['Principled BSDF']; b.inputs['Metallic'].default_value = 1.0
    tc = N.new('ShaderNodeNewGeometry'); mp = N.new('ShaderNodeMapping'); L.new(tc.outputs['Position'], mp.inputs[0])     # world metres: the coffin never moves
    def node(t, **kw):
        n = N.new(t)
        for k, v in kw.items(): n.inputs[k].default_value = v
        return n
    sp = node('ShaderNodeTexVoronoi', Scale=70.0); L.new(mp.outputs[0], sp.inputs['Vector'])          # spangle crystals ~2-3 cm
    sp2 = node('ShaderNodeTexVoronoi', Scale=70.0); sp2.feature = 'DISTANCE_TO_EDGE'; L.new(mp.outputs[0], sp2.inputs['Vector'])
    ox = node('ShaderNodeTexNoise', Scale=2.2, Detail=8.0, Roughness=0.62); L.new(mp.outputs[0], ox.inputs['Vector'])   # white oxide clouds
    st = N.new('ShaderNodeMapping'); st.inputs['Scale'].default_value = (14.0, 14.0, 1.2); L.new(tc.outputs['Position'], st.inputs[0])
    sk = node('ShaderNodeTexNoise', Scale=3.0, Detail=6.0); L.new(st.outputs[0], sk.inputs['Vector'])  # vertical streaks
    def ramp(src, sock, stops):
        r = N.new('ShaderNodeValToRGB'); L.new(src.outputs[sock], r.inputs[0]); e = r.color_ramp.elements
        e[0].position, e[0].color = stops[0]; e[1].position, e[1].color = stops[1]
        for p, c in stops[2:]: x = e.new(p); x.color = c
        return r
    base = ramp(sp, 'Color', [(0.0, (0.50, 0.52, 0.53, 1)), (1.0, (0.60, 0.62, 0.63, 1))])
    oxr = ramp(ox, 'Fac', [(0.52, (0, 0, 0, 1)), (0.68, (1, 1, 1, 1))])
    skr = ramp(sk, 'Fac', [(0.35, (1, 1, 1, 1)), (0.62, (0, 0, 0, 1))])
    m1 = N.new('ShaderNodeMix'); m1.data_type = 'RGBA'; L.new(oxr.outputs['Color'], m1.inputs['Factor'])
    L.new(base.outputs['Color'], m1.inputs[6]); m1.inputs[7].default_value = (0.80, 0.81, 0.80, 1)    # chalky zinc oxide
    m2 = N.new('ShaderNodeMix'); m2.data_type = 'RGBA'; m2.blend_type = 'MULTIPLY'
    f2 = node('ShaderNodeMath', Value=0.0); f2.operation = 'MULTIPLY'; L.new(skr.outputs['Color'], f2.inputs[0]); f2.inputs[1].default_value = 0.55
    L.new(f2.outputs[0], m2.inputs['Factor']); L.new(m1.outputs[2], m2.inputs[6]); m2.inputs[7].default_value = (0.42, 0.42, 0.40, 1)
    L.new(m2.outputs[2], b.inputs['Base Color'])
    rr = ramp(ox, 'Fac', [(0.45, (0.38, 0.38, 0.38, 1)), (0.70, (0.85, 0.85, 0.85, 1))])               # oxide is matte, bare zinc semi-dull
    rs = N.new('ShaderNodeMath'); rs.operation = 'ADD'; L.new(rr.outputs['Color'], rs.inputs[0]); sd = N.new('ShaderNodeMath'); sd.operation = 'MULTIPLY'; sd.inputs[1].default_value = 0.2; L.new(sp.outputs['Distance'], sd.inputs[0]); L.new(sd.outputs[0], rs.inputs[1])     # close-up: no leopard spots (2026-12-31)
    rc = N.new('ShaderNodeMath'); rc.operation = 'MULTIPLY_ADD'; L.new(rs.outputs[0], rc.inputs[0]); rc.inputs[1].default_value = 0.8; rc.inputs[2].default_value = 0.0
    cl = N.new('ShaderNodeClamp'); L.new(rc.outputs[0], cl.inputs['Value']); cl.inputs['Min'].default_value = 0.3; cl.inputs['Max'].default_value = 0.9
    L.new(cl.outputs[0], b.inputs['Roughness'])
    mt = ramp(ox, 'Fac', [(0.52, (1, 1, 1, 1)), (0.70, (0.25, 0.25, 0.25, 1))]); L.new(mt.outputs['Color'], b.inputs['Metallic'])
    bp = node('ShaderNodeBump', Strength=0.05, Distance=0.001); L.new(sp2.outputs['Distance'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    m['capped'] = False
    return m
