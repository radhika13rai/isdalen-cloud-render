# Isdal v5 look (2026-12-30): every cast member becomes a white mannequin - skin and eyeballs one smooth white,
# no hair, brows or lashes. Run with exec() after the cast is imported, before rendering. Env MQ=0 turns it off.
import bpy, os
if os.environ.get('MQ', '1') == '1':
    MQW = bpy.data.materials.new('v5_mannequin'); MQW.use_nodes = True
    _b = MQW.node_tree.nodes['Principled BSDF']
    _b.inputs['Base Color'].default_value = (0.80, 0.80, 0.78, 1); _b.inputs['Roughness'].default_value = 0.32
    _b.inputs['Coat Weight'].default_value = 0.25; _b.inputs['Subsurface Weight'].default_value = 0.03
    _hid = _skin = 0
    for o in bpy.data.objects:
        if o.type != 'MESH' or not any(m.type == 'ARMATURE' for m in o.modifiers): continue
        n = o.name.lower()
        if any(k in n for k in ('eyebrow', 'eyelash', 'hair', 'short0', 'bob0', 'ponytail', 'braid')):
            o.hide_render = True; o.hide_viewport = True; _hid += 1; continue
        if n.endswith('body') or 'eyes' in n or 'high-poly' in n:
            for i in range(len(o.data.materials)): o.data.materials[i] = MQW
            _skin += 1
    print('[v5] mannequin: skin', _skin, 'hidden hair/brows', _hid, flush=True)
