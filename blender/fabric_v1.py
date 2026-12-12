# Poly Haven CC0 scanned fabrics on the MakeHuman garments (agreed with the user 2026-12-13).
# Keeps each garment's approved colour; adds the real scanned weave: colour variation, normal map, roughness.
# Texture scale comes from Poly Haven's measured size (dimensions in mm), applied in object space.
import bpy, json, os, urllib.request

FABRIC = {   # garment key (start of mesh name after 'char.') -> Poly Haven asset
    'coat': 'terlenka', 'turtle_neck': 'knitted_fleece', 'elvs_disco_pencilskirt1': 'poly_wool_herringbone',
    'mens_trench_coat': 'poly_wool_herringbone', 'jacket_tie_pants': 'poly_wool_herringbone',
    'sweater_fisherman': 'knitted_fleece', 'f_lusekofta': 'knitted_fleece', 'knitted_sweater': 'knitted_fleece',
    'pants_wool': 'poly_wool_herringbone', 'uniform_jacket': 'poly_wool_herringbone', 'uniform_pants': 'poly_wool_herringbone',
    'botastaconbajo': 'brown_leather', 'boots_ankle': 'brown_leather',
}
UA = {'User-Agent': 'Mozilla/5.0'}
_INFO = {}

def _get(url, dst):
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        for i in range(4):
            try:
                urllib.request.urlretrieve(url, dst + '.part'); os.replace(dst + '.part', dst); break
            except Exception:
                if i == 3: raise
    return dst

def _maps(aid, cache, res='2k'):
    if aid in _INFO: return _INFO[aid]
    f = json.loads(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/files/{aid}', headers=UA), timeout=60).read())
    info = json.loads(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/info/{aid}', headers=UA), timeout=60).read())
    out = {'size': max(info.get('dimensions') or [270, 270]) / 1000.0}
    for key, name in (('diff', 'Diffuse'), ('nor', 'nor_gl'), ('rough', 'Rough')):
        if name in f and res in f[name]:
            fmt = 'jpg' if 'jpg' in f[name][res] else list(f[name][res])[0]
            out[key] = _get(f[name][res][fmt]['url'], f'{cache}/{aid}/{aid}_{key}_{res}.{fmt}')
    _INFO[aid] = out
    return out

def _img(nt, path, cs, vec):
    n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(path, check_existing=True)
    n.image.colorspace_settings.name = cs; n.projection = 'BOX'; n.projection_blend = 0.35
    nt.links.new(vec, n.inputs[0]); return n

def fabricize(m, aid, cache, dims=(1.0, 1.0, 1.0), var=(0.72, 1.12), nstr=0.9):
    """Add the scanned fabric to material m, keeping m's own colour. dims: the garment's rest-pose size in metres."""
    if not m or not m.use_nodes or m.get('fabric'): return False
    t = _maps(aid, cache); nt = m.node_tree
    b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None or 'diff' not in t: return False
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    # 'Generated' = rest-pose (undeformed) box coords 0..1: the weave stays glued to the cloth when the rig moves
    mp.inputs['Scale'].default_value = tuple(max(x, 0.01) / t['size'] for x in dims)
    nt.links.new(tc.outputs['Generated'], mp.inputs[0])
    d = _img(nt, t['diff'], 'sRGB', mp.outputs[0])
    # colour: garment colour x (fabric luminance remapped around 1) -> real weave variation, approved hue kept
    bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(d.outputs[0], bw.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = var
    nt.links.new(bw.outputs[0], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0
    bc = b.inputs['Base Color']
    if bc.is_linked: nt.links.new(bc.links[0].from_socket, mix.inputs['A'])
    else: mix.inputs['A'].default_value = bc.default_value
    nt.links.new(mr.outputs[0], mix.inputs['B']); nt.links.new(mix.outputs['Result'], bc)
    if 'rough' in t:
        r = _img(nt, t['rough'], 'Non-Color', mp.outputs[0]); nt.links.new(r.outputs[0], b.inputs['Roughness'])
    if 'nor' in t:
        n = _img(nt, t['nor'], 'Non-Color', mp.outputs[0]); nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr
        nt.links.new(n.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])
    if aid != 'brown_leather':
        b.inputs['Sheen Weight'].default_value = 0.35; b.inputs['Sheen Roughness'].default_value = 0.5
    m['fabric'] = aid
    return True

def apply(objs, cache, log=print):
    """objs: the imported character's objects. Each material is changed once (materials can be shared)."""
    done = set()
    for o in objs:
        if o.type != 'MESH': continue
        key = o.name.lower().split('.', 1)[-1]
        aid = next((v for k, v in FABRIC.items() if key.startswith(k)), None)
        if not aid: continue
        from mathutils import Vector
        sc_ = o.matrix_world.to_scale(); bb = [Vector(c) for c in o.bound_box]
        dims = tuple((max(v[i] for v in bb) - min(v[i] for v in bb)) * abs(sc_[i]) for i in range(3))
        for m in o.data.materials:
            if m and m.name not in done:
                try:
                    ok = fabricize(m, aid, cache, dims); done.add(m.name); log('fabric', o.name, aid, ok)
                except Exception as e:
                    log('fabric failed', o.name, aid, e)
